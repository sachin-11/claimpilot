"""Query rewriting: follow-ups -> standalone questions, and optional multi-query."""

import logging
import re
from collections.abc import Callable

from langchain_core.messages import HumanMessage, SystemMessage

from app.observability.tracing import callback_config
from app.rag.config import RagSettings
from app.rag.schemas import ChatTurn

logger = logging.getLogger(__name__)

REWRITE_SYSTEM = (
    "You rewrite the user's latest message into ONE standalone question about an insurance "
    "policy, using the conversation only to resolve references (pronouns, 'and for X?', "
    "'what about it?'). Keep policy names, amounts, periods and medical terms exactly. "
    "Do not answer the question. Output only the rewritten question."
)

MULTI_QUERY_SYSTEM = (
    "Write {n} alternative phrasings of the user's question for searching insurance policy "
    "wording. Use different vocabulary (synonyms, formal policy terms) but keep the meaning "
    "and every number or amount. Output one phrasing per line, no numbering, no extra text."
)


# Words that point back into the conversation. A question without any of them already stands on
# its own and is searched as typed: rewriting it only adds words ("... for the insurance policy")
# that can push the right clause out of the top results (QA: "What is the initial waiting period?"
# after two other questions lost clause 6.2).
_REFERENCE_RE = re.compile(
    r"\b(it|its|it's|this|that|these|those|they|them|their|there|same|above|previous|earlier|"
    r"also|too|else|another|again|one|ones|he|she|his|her|him)\b",
    re.IGNORECASE,
)
_FOLLOW_UP_START_RE = re.compile(r"^\s*(and|or|but|so|what about|how about|then)\b", re.IGNORECASE)
_MIN_STANDALONE_WORDS = 4


# A question that says how long ago the policy started ("two weeks after buying", "10 days ago",
# "within a month", "right after I took the policy") is about the initial waiting period, whatever
# illness it names. The illness and "hospitalised" dominate the search, so the waiting-period
# clause was not retrieved at all (QA: dengue two weeks after buying -> "not covered").
_NUM = r"(?:\d+|a|an|one|two|three|four|five|six|few|couple of)"
_UNIT = r"(?:day|days|week|weeks|fortnight|month|months)"
# buying / starting the policy (not "after discharge" or "after admission")
_PURCHASE = r"(?:buy|buying|bought|purchas\w*|take|taking|took|start\w*|join\w*|issued)"
_THE_POLICY = r"(?:the|my|this|our|a)\s+(?:new\s+)?(?:policy|cover|insurance)"
_STARTED = rf"(?:(?:i\s+|we\s+)?{_PURCHASE}|{_THE_POLICY})"
_TIMING_PATTERNS = [
    rf"\b{_NUM}\s+{_UNIT}\s+(?:after|since|into)\s+{_STARTED}",  # two weeks after buying
    rf"\b{_PURCHASE}\b[^.?!]{{0,40}}?\b{_NUM}\s+{_UNIT}\s+ago\b",  # bought it 10 days ago
    rf"\bwithin\s+(?:the\s+)?(?:first\s+)?{_NUM}?\s*{_UNIT}\s+(?:of|after|from)\s+{_STARTED}",
    rf"\b(?:first|initial|opening)\s+(?:\d+\s+)?{_UNIT}\s+(?:of|after|in|under)\s+{_THE_POLICY}",
    rf"\b(?:right|just|soon|immediately|shortly)\s+after\s+{_STARTED}",  # right after I took
    rf"\b(?:just|recently|newly)\s+{_PURCHASE}\b",  # just bought
]
_TIMING_RE = re.compile("|".join(f"(?:{p})" for p in _TIMING_PATTERNS), re.IGNORECASE)
WAITING_PERIOD_QUERY = (
    "waiting period for treatment of any illness from the first policy commencement date"
)


def aspect_queries(query: str) -> list[str]:
    """Extra searches for an aspect the question implies but does not name (no LLM call).

    Today one aspect: time since the policy started -> the initial waiting period. The best hit of
    each extra search is kept in the final clauses, so the answer step can apply it."""
    return [WAITING_PERIOD_QUERY] if _TIMING_RE.search(query) else []


def needs_rewrite(query: str) -> bool:
    """True when the message likely depends on the conversation (a pronoun, "and for X?", or too
    short to stand alone). Deterministic, so a standalone question costs no LLM call."""
    words = re.findall(r"[\w']+", query)
    if len(words) < _MIN_STANDALONE_WORDS:
        return True
    return bool(_REFERENCE_RE.search(query) or _FOLLOW_UP_START_RE.search(query))


def _text(message) -> str:  # type: ignore[no-untyped-def]
    content = message.content
    if isinstance(content, list):  # some providers return content blocks
        content = " ".join(
            part.get("text", "") if isinstance(part, dict) else str(part) for part in content
        )
    return str(content).strip()


class QueryRewriter:
    def __init__(self, chat_model_factory: Callable[[], object], settings: RagSettings):
        self.chat_model_factory = chat_model_factory
        self.settings = settings

    async def rewrite(self, query: str, history: list[ChatTurn] | None) -> str:
        """Standalone version of `query`. With no history, or a question that already stands on
        its own, nothing is rewritten and no LLM call is made."""
        if not history or not needs_rewrite(query):
            return query
        recent = history[-self.settings.max_history_turns :]
        transcript = "\n".join(f"{turn.role}: {turn.content}" for turn in recent)
        messages = [
            SystemMessage(REWRITE_SYSTEM),
            HumanMessage(f"Conversation:\n{transcript}\n\nLatest question: {query}"),
        ]
        try:
            reply = await self.chat_model_factory().ainvoke(  # type: ignore[attr-defined]
                messages, **callback_config()
            )
            rewritten = _text(reply).strip('"').strip()
        except Exception:  # noqa: BLE001 - a failed rewrite must not fail the request
            logger.warning("rewrite_failed", exc_info=True)
            return query
        return rewritten or query

    async def alternatives(self, query: str) -> list[str]:
        """Extra phrasings for multi-query retrieval (empty list on any failure)."""
        n = self.settings.multi_query_count
        messages = [SystemMessage(MULTI_QUERY_SYSTEM.format(n=n)), HumanMessage(query)]
        try:
            reply = await self.chat_model_factory().ainvoke(messages)  # type: ignore[attr-defined]
        except Exception:  # noqa: BLE001
            logger.warning("multi_query_failed", exc_info=True)
            return []
        lines = [ln.strip(' -*\t"') for ln in _text(reply).splitlines()]
        seen = {query.lower()}
        variants: list[str] = []
        for line in lines:
            if line and line.lower() not in seen:
                seen.add(line.lower())
                variants.append(line)
        return variants[:n]
