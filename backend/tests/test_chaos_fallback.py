"""Chaos test: the primary LLM provider is down for a whole claim run.

The real `build_chat_model` (OpenAI primary with the circuit breaker, Groq fallback) drives the real
graph on the real MCP servers. Every OpenAI call fails with a connection error; Groq answers. The
claim must still reach the human approval with the same decision and amount as on a healthy day,
the breaker must stop calling OpenAI after its threshold, and every node must report the fallback
model in `models_used` (that is what the "fallback" badge and the dashboard read). Provider calls are
patched: nothing goes to the network."""

from decimal import Decimal
from typing import Any

import httpx
import openai
from agent_helpers import agent_deps, initial_state, make_agent_world, mcp_world, standard_llm
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langchain_groq import ChatGroq
from langchain_openai import ChatOpenAI
from langgraph.checkpoint.memory import InMemorySaver
from mcp_helpers import FakeRag
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.graph import build_graph
from app.core.config import Settings
from app.core.llm import CircuitBreaker, build_chat_model

_REQUEST = httpx.Request("POST", "https://api.openai.com/v1/chat/completions")


class GroqBrain:
    """Answers like Groq would, from the same script the healthy-path tests use: a forced tool call
    for a structured answer (the schema is the only tool), otherwise the coverage ReAct steps."""

    def __init__(self, chunk_id: str, model_name: str) -> None:
        script = standard_llm(chunk_id)
        self.structured = {cls.__name__: spec for cls, spec in script.structured.items()}
        self.react = list(script.react)
        self.model_name = model_name
        self.calls: list[str] = []

    def answer(self, messages: list[Any], tools: list[dict[str, Any]]) -> AIMessage:
        names = [t["function"]["name"] for t in tools]
        if len(names) == 1 and names[0] in self.structured:
            name = names[0]
            spec = self.structured[name]
            parsed: BaseModel = spec(messages) if callable(spec) else spec
            self.calls.append(name)
            message = AIMessage(
                content="",
                tool_calls=[
                    {"name": name, "args": parsed.model_dump(mode="json"), "id": f"call-{name}"}
                ],
            )
        else:
            self.calls.append("react")
            message = self.react.pop(0) if self.react else AIMessage(content="done")
            message = message.model_copy()
        message.response_metadata = {"model_name": self.model_name}
        return message


async def test_a_claim_completes_on_the_fallback_when_the_primary_is_down(
    session: AsyncSession, settings: Settings, monkeypatch
) -> None:
    world = await make_agent_world(session)
    brain = GroqBrain(str(world.chunk.id), settings.fallback_model)
    primary_calls = {"n": 0}

    async def openai_down(self, messages, stop=None, run_manager=None, **kwargs):
        primary_calls["n"] += 1
        raise openai.APIConnectionError(request=_REQUEST)

    async def groq_up(self, messages, stop=None, run_manager=None, **kwargs):
        message = brain.answer(messages, kwargs.get("tools") or [])
        return ChatResult(generations=[ChatGeneration(message=message)])

    monkeypatch.setattr(ChatOpenAI, "_agenerate", openai_down)
    monkeypatch.setattr(ChatGroq, "_agenerate", groq_up)

    breaker = CircuitBreaker(failure_threshold=3, window_seconds=60, cooldown_seconds=300)
    model = build_chat_model(settings, breaker)
    config = {"configurable": {"thread_id": "chaos-1"}, "recursion_limit": 40}

    async with mcp_world(session, FakeRag(world.chunk)) as provider:
        deps = agent_deps(session, provider, model)  # type: ignore[arg-type]
        graph = build_graph(deps, InMemorySaver())
        final = await graph.ainvoke(initial_state(world, "chaos-1"), config)

    # same outcome as the healthy run (test_agents_graph: partial approval, Rs 44,175)
    assert not final.get("errors")
    decision = final["decision"]
    assert decision["decision"] == "partial_approve"
    assert Decimal(decision["payable_amount"]) == Decimal("44175.00")
    assert (await graph.aget_state(config)).next == ("approval",)  # waiting for the human

    # the breaker opened after 3 failures: later calls skipped OpenAI instead of waiting on it
    assert primary_calls["n"] == 3
    assert len(brain.calls) > primary_calls["n"]
    assert breaker.is_open
    assert {"SupervisorChoice", "CoverageLLMOutput", "RiskLLMOutput", "react"} <= set(brain.calls)

    # every node that used a model says it was the fallback
    assert final["models_used"]
    assert set(final["models_used"].values()) == {settings.fallback_model}
