"""A named illness plus the time since the policy started must reach the 30-day waiting clause
(QA: "Two weeks after buying the policy I got dengue and was hospitalised. Is it covered?" was
answered from the coverage clauses; the waiting-period clause was not retrieved at all).

Rebuilt with fixed vectors: for an illness question the waiting clause is the WORST vector match
(the question is about an illness and a hospital stay) and has no shared words, while the coverage
and definition clauses match well. Only the extra time-since-purchase search finds it.
"""

import hashlib

import pytest
from rag_fakes import FakeChat, FakeEmbeddings, cites_first, rag_settings, vec
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.models import Policy, PolicyChunk
from app.rag.rewriter import WAITING_PERIOD_QUERY, aspect_queries
from app.rag.service import RetrievalService

WAITING = (
    "6.2. First Thirty Days Waiting Period: expenses related to the treatment of any illness within "
    "30 days from the first policy commencement date shall be excluded, except claims arising due "
    "to an accident."
)
COVERAGE = [
    "4. Coverage: hospitalisation expenses for an illness or injury are covered when the insured "
    "person is hospitalised for more than 24 hours.",
    "3. Definitions: illness means a sickness or disease that needs medical treatment, such as an "
    "infection or fever.",
    "2. Operative clause: the company will pay for hospitalisation of the insured person for an "
    "illness or injury during the policy period.",
    "4.5 Post hospitalisation: expenses for 60 days after discharge are covered.",
    "3. Definitions: in-patient care means treatment for which the insured person was hospitalised.",
    "10.14 Migration: the policy can be migrated to another plan of the company.",
]
ILLNESS_VEC = vec(a=1)  # every illness question
WAITING_VEC = vec(b=1)  # the waiting clause, and the waiting-period search
COVERAGE_VECS = [vec(a=1, c=0.2 + 0.15 * i) for i in range(len(COVERAGE))]

ILLNESS_QUESTIONS = [
    "Two weeks after buying the policy I got dengue and was hospitalised. Is it covered?",
    "I bought the policy 10 days ago and now I have typhoid. Can I claim?",
    "Within a month of taking the policy I was admitted for malaria. Will you pay?",
    "Right after I took the policy I was hospitalised with jaundice. Is that covered?",
    "Three weeks after the policy started I got pneumonia and was admitted. Can I claim?",
    "In the first month of my policy I was admitted for viral fever. Is it payable?",
    "I just bought this policy and got chikungunya. Will it be covered?",
]


# Live (POL-AS): for the waiting-period search 6.2 was vector #1 but keyword #16, because the
# definitions repeat "waiting period", "treatment", "illness" and "policy". A definition was the
# RRF #1 of that search, and keeping the RRF #1 kept the definition, not 6.2.
DEFINITIONS = [
    "3. Definitions: waiting period means a period from the first policy commencement date "
    "during which treatment of an illness is not covered; the waiting period for any illness "
    "starts on the policy commencement date.",
    "3. Definitions: policy commencement date means the first date of the policy; treatment "
    "of any illness after the waiting period and the commencement date is covered.",
]
DEFINITION_VECS = [vec(a=1, b=1, d=0.3), vec(a=1, b=1, d=0.6)]


async def _make_factory(test_database_url: str, extra: list[tuple[str, str, list[float]]]):
    engine = create_async_engine(test_database_url, poolclass=NullPool)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with factory() as session:
        policy = Policy(policy_code="POL-W", name="POL-W", is_active=True, rules={})
        session.add(policy)
        await session.flush()
        rows = (
            [("6 Waiting Period > 6.2", WAITING, WAITING_VEC)]
            + [
                (f"Section {i}", body, emb)
                for i, (body, emb) in enumerate(zip(COVERAGE, COVERAGE_VECS, strict=True))
            ]
            + extra
        )
        for index, (section, body, embedding) in enumerate(rows):
            session.add(
                PolicyChunk(
                    policy_id=policy.id,
                    chunk_index=index,
                    content=body,
                    section_path=section,
                    page_start=1,
                    page_end=1,
                    content_hash=hashlib.sha256(body.encode()).hexdigest(),
                    embedding=embedding,
                )
            )
        await session.commit()
    return engine, factory


async def _drop(engine, factory) -> None:
    async with factory() as session:
        await session.execute(text("TRUNCATE policies CASCADE"))
        await session.commit()
    await engine.dispose()


@pytest.fixture
async def session_factory(test_database_url: str):
    engine, factory = await _make_factory(test_database_url, [])
    try:
        yield factory
    finally:
        await _drop(engine, factory)


@pytest.fixture
async def factory_with_definitions(test_database_url: str):
    extra = [
        (f"3. DEFINITIONS {i}", body, emb)
        for i, (body, emb) in enumerate(zip(DEFINITIONS, DEFINITION_VECS, strict=True))
    ]
    engine, factory = await _make_factory(test_database_url, extra)
    try:
        yield factory
    finally:
        await _drop(engine, factory)


class WordOverlapReranker:
    """The cross-encoder's weakness: it scores by shared words, so the waiting clause (no
    "dengue", no "hospitalised") gets the lowest score."""

    name = "word-overlap"

    async def rerank(self, query, chunks, top_n):
        words = {w.strip("?,.").lower() for w in query.split()}
        scored = [
            c.model_copy(
                update={
                    "rerank_score": len(
                        words & {w.strip("?,.:").lower() for w in c.content.split()}
                    )
                }
            )
            for c in chunks
        ]
        return sorted(scored, key=lambda c: -(c.rerank_score or 0))[:top_n]


def service(factory, **settings) -> RetrievalService:
    mapping = {q: ILLNESS_VEC for q in ILLNESS_QUESTIONS} | {WAITING_PERIOD_QUERY: WAITING_VEC}
    return RetrievalService(
        session_factory=factory,
        embeddings=FakeEmbeddings(mapping),
        chat_model_factory=FakeChat(structured=cites_first()),
        reranker=WordOverlapReranker(),
        cache=None,
        settings=rag_settings(fused_top_k=4, rerank_top_n=3, **settings),
    )


@pytest.mark.parametrize("question", ILLNESS_QUESTIONS)
async def test_illness_with_time_since_purchase_reaches_the_waiting_clause(
    session_factory, question
) -> None:
    result = await service(session_factory).answer(question, ["POL-W"], use_cache=False)

    used = [c.content for c in result.chunks_used]
    assert WAITING in used, f"30-day clause missing for {question!r}"
    assert not result.cache_hit


async def test_without_the_aspect_search_the_waiting_clause_is_often_missed(
    session_factory,
) -> None:
    """The fixture reproduces the bug: with aspect searches off the dengue question (and others)
    never get the clause. Questions that share words with it ("first", "policy", "bought") can
    still find it by keyword, like the real typhoid question did, which is fine."""
    svc = service(session_factory, aspect_queries=False)
    missed = []
    for question in ILLNESS_QUESTIONS:
        result = await svc.answer(question, ["POL-W"], use_cache=False)
        if WAITING not in [c.content for c in result.chunks_used]:
            missed.append(question)
    assert ILLNESS_QUESTIONS[0] in missed  # the reported dengue question
    assert len(missed) >= 2


@pytest.mark.parametrize("question", ILLNESS_QUESTIONS[:3])
async def test_the_aspect_search_keeps_its_vector_best_not_a_keyword_heavy_definition(
    factory_with_definitions, question
) -> None:
    svc = service(factory_with_definitions)
    # the scenario: the aspect search ranks a definition above the clause after fusion
    fused = await svc.retriever.hybrid(WAITING_PERIOD_QUERY, WAITING_VEC, policy_codes=["POL-W"])
    assert fused.chunks[0].content in DEFINITIONS
    assert fused.chunks[0].keyword_rank == 1

    result = await svc.answer(question, ["POL-W"], use_cache=False)

    assert WAITING in [c.content for c in result.chunks_used]


@pytest.mark.parametrize("question", ILLNESS_QUESTIONS)
def test_time_since_purchase_is_detected(question: str) -> None:
    assert aspect_queries(question) == [WAITING_PERIOD_QUERY]


@pytest.mark.parametrize(
    "question",
    [
        "Is dengue covered?",
        "What is the room rent limit?",
        "Are expenses 60 days after discharge covered?",  # post-hospitalisation, not purchase
        "Is a stay of 3 days of hospitalisation covered?",
        "What is covered within 30 days of discharge?",
        "How long is the waiting period for cataract?",
        "Is treatment abroad covered?",
    ],
)
def test_questions_without_a_purchase_time_get_no_extra_search(question: str) -> None:
    assert aspect_queries(question) == []
