"""Paraphrases of one question must reach the same clause (QA: "How long is the initial waiting
period under this policy?" lost clause 6.2 while "What is the initial waiting period?" found it).

The real failure, rebuilt with fixed vectors: the right clause is the BEST vector match for every
phrasing (embeddings understand "initial" ~ "first thirty days"), but it lacks the query's words,
so the keyword search ranks it last. RRF averaged that away and FUSED_TOP_K cut it before the
reranker ever saw it.
"""

import hashlib

import pytest
from rag_fakes import FakeChat, FakeEmbeddings, cites_first, make_chunk, rag_settings, vec
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.models import Policy, PolicyChunk
from app.rag.retriever import keep_best_vector_hits, rrf_fuse
from app.rag.service import RetrievalService

TARGET = (
    "6.2. First Thirty Days Waiting Period: expenses related to the treatment of any illness within "
    "30 days from the first commencement date shall be excluded, except claims due to an accident."
)
# Distractors carry the query's words (initial, waiting, period, policy, long, under, start) and are
# decent vector matches, so they win on keyword rank and fill the fused top-k.
DISTRACTORS = [
    "6 Waiting Period: no payment under the policy till the expiry of the waiting period below; "
    "pre-existing diseases are excluded until 36 months.",
    "6.3. Specific waiting period: listed conditions are excluded for 24 months under this policy.",
    "10.16 Renewal of policy: the waiting period under this policy is not applied again on renewal.",
    "10.15 Portability: the initial waiting period already served under the policy is credited.",
    "10.17 Premium in installments: the policy period is long; how long a grace period is allowed.",
    "8 Moratorium period: after 60 months under this policy no claim is contested, how long it ran.",
    "10.19 Free look period: an initial period at the start of the policy to review its terms.",
    "3. Definitions: waiting period means the period under the policy during which cover is limited.",
]
QUERY_VEC = vec(c=1)
TARGET_VEC = vec(c=1)  # vector #1 for every phrasing
DISTRACTOR_VECS = [vec(c=1, a=0.3 + 0.1 * i) for i in range(len(DISTRACTORS))]

# a specific illness against a clause that says "any illness" (QA round 4)
FEVER_PHRASINGS = [
    "Right after I take this policy, when can I make a claim for a fever?",
    "If I get a fever right after buying this policy, can I claim for it?",
    "Is a fever covered in the first month of the policy?",
]
PHRASINGS = [
    *FEVER_PHRASINGS,
    "What is the initial waiting period?",
    "How long is the initial waiting period under this policy?",
    "Tell me the duration of the initial waiting period.",
    "Is there an initial waiting period under this policy, and how long is it?",
    "What is the waiting period at the start of the policy?",
]


@pytest.fixture
async def session_factory(test_database_url: str):
    engine = create_async_engine(test_database_url, poolclass=NullPool)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with factory() as session:
        policy = Policy(policy_code="POL-P", name="POL-P", is_active=True, rules={})
        session.add(policy)
        await session.flush()
        rows = [("6 Waiting Period > 6.2", TARGET, TARGET_VEC)] + [
            (f"Section {i}", body, emb)
            for i, (body, emb) in enumerate(zip(DISTRACTORS, DISTRACTOR_VECS, strict=True))
        ]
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
    try:
        yield factory
    finally:
        async with factory() as session:
            await session.execute(text("TRUNCATE policies CASCADE"))
            await session.commit()
        await engine.dispose()


class ClauseAwareReranker:
    """Stands in for the cross-encoder: it recognises the right clause when it is a candidate
    (the real bge reranker scored it 0.91-0.99 for every phrasing once it was in the pool)."""

    name = "clause-aware"

    async def rerank(self, query, chunks, top_n):
        scored = [
            c.model_copy(update={"rerank_score": 1.0 if "30 days" in c.content else 0.1})
            for c in chunks
        ]
        return sorted(scored, key=lambda c: -(c.rerank_score or 0))[:top_n]


def service(factory, **settings) -> tuple[RetrievalService, FakeChat]:
    chat = FakeChat(structured=cites_first())
    return (
        RetrievalService(
            session_factory=factory,
            embeddings=FakeEmbeddings({q: QUERY_VEC for q in PHRASINGS}),
            chat_model_factory=chat,
            reranker=ClauseAwareReranker(),
            cache=None,
            settings=rag_settings(fused_top_k=4, rerank_top_n=3, **settings),
        ),
        chat,
    )


@pytest.mark.parametrize("question", PHRASINGS)
async def test_every_phrasing_cites_the_first_thirty_days_clause(session_factory, question) -> None:
    svc, _ = service(session_factory)

    result = await svc.answer(question, ["POL-P"], use_cache=False)

    used = [c.content for c in result.chunks_used]
    assert TARGET in used, f"clause 6.2 missing for {question!r}: {used}"
    assert result.citations and result.citations[0].supporting_text  # cited, not "not covered"
    assert result.chunks_used[0].content == TARGET  # the reranker puts it first
    assert not result.cache_hit


async def test_without_the_guarantee_rrf_drops_the_clause(session_factory) -> None:
    """Shows the test catches the bug: with keep_top_per_retriever=0 the clause never reaches the
    reranker for at least one phrasing."""
    svc, _ = service(session_factory, keep_top_per_retriever=0)
    missing = []
    for question in PHRASINGS:
        result = await svc.answer(question, ["POL-P"], use_cache=False)
        if TARGET not in [c.content for c in result.chunks_used]:
            missing.append(question)
    assert missing, "fixture no longer reproduces the RRF cut-off"


def test_rrf_keeps_each_lists_top_hits_within_top_k() -> None:
    chunks = [make_chunk(n) for n in range(1, 11)]
    target = chunks[9]
    vector_hits = [target, *chunks[:8]]  # target is vector #1 ...
    keyword_hits = [*chunks[:8], target]  # ... and keyword #9

    plain = rrf_fuse(vector_hits, keyword_hits, top_k=4)
    kept = rrf_fuse(vector_hits, keyword_hits, top_k=4, keep_per_list=1)

    assert target.chunk_id not in {c.chunk_id for c in plain}
    assert target.chunk_id in {c.chunk_id for c in kept}
    assert len(kept) == 4
    scores = [c.fused_score for c in kept]
    assert scores == sorted(scores, reverse=True)  # still in fused order


class WordOverlapReranker:
    """Stands in for the cross-encoder's weakness: it scores by shared words, so a clause about
    "any illness" gets ~0 for a question about "a fever" (the real one gave 6.2 0.0001-0.0005)."""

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


def biased_service(factory, **settings) -> RetrievalService:
    return RetrievalService(
        session_factory=factory,
        embeddings=FakeEmbeddings({q: QUERY_VEC for q in PHRASINGS}),
        chat_model_factory=FakeChat(structured=cites_first()),
        reranker=WordOverlapReranker(),
        cache=None,
        settings=rag_settings(fused_top_k=6, rerank_top_n=3, **settings),
    )


@pytest.mark.parametrize("question", FEVER_PHRASINGS)
async def test_fever_questions_keep_the_any_illness_clause_after_reranking(
    session_factory, question
) -> None:
    result = await biased_service(session_factory).answer(question, ["POL-P"], use_cache=False)

    assert TARGET in [c.content for c in result.chunks_used], question
    assert not result.cache_hit


async def test_a_word_matching_reranker_drops_the_clause_without_the_vector_guarantee(
    session_factory,
) -> None:
    """The fixture reproduces the bug: without the guarantee the clause is reranked away."""
    svc = biased_service(session_factory, keep_vector_top_in_results=0)
    dropped = []
    for question in FEVER_PHRASINGS:
        result = await svc.answer(question, ["POL-P"], use_cache=False)
        if TARGET not in [c.content for c in result.chunks_used]:
            dropped.append(question)
    assert dropped, "fixture no longer reproduces the reranker drop"


def test_keep_best_vector_hits_replaces_the_weakest_entry_and_keeps_the_order() -> None:
    a, b, c, d = (make_chunk(n) for n in range(1, 5))
    best = d.model_copy(update={"vector_rank": 1})
    reranked = [a, b, c]  # the reranker dropped the vector #1 hit

    kept = keep_best_vector_hits(reranked, [a, b, c, best], top_n=3, keep=1)

    assert [x.chunk_id for x in kept] == [a.chunk_id, b.chunk_id, best.chunk_id]
    # already present, or switched off: nothing changes
    assert keep_best_vector_hits([best, a, b], [a, b, best], top_n=3, keep=1)[0] is best
    assert keep_best_vector_hits(reranked, [a, b, c, best], top_n=3, keep=0) == reranked


def test_protected_lists_are_kept_together() -> None:
    """Regression: keeping the aspect hit in a second step pushed out the vector #1 hit."""
    from app.rag.retriever import best_vector_hits, keep_chunks

    a, b, c, d, e = (make_chunk(n) for n in range(1, 6))
    vector_best = d.model_copy(update={"vector_rank": 1})
    aspect_best = e
    kept = keep_chunks([a, b, c], [*best_vector_hits([vector_best], 1), aspect_best], top_n=3)
    assert {x.chunk_id for x in kept} >= {vector_best.chunk_id, aspect_best.chunk_id}
    assert len(kept) == 3
