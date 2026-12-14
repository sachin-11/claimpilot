from functools import lru_cache
from typing import Literal

from pydantic import SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class RagSettings(BaseSettings):
    """Retrieval / answering knobs. Every field can be overridden from .env (VECTOR_TOP_K=30)."""

    model_config = SettingsConfigDict(
        env_file=("../.env", ".env"), env_file_encoding="utf-8", extra="ignore"
    )

    # Retrieval. The switches exist for evaluation (vector-only / keyword-only baselines).
    vector_search_enabled: bool = True
    keyword_search_enabled: bool = True
    vector_top_k: int = 20
    keyword_top_k: int = 20
    fused_top_k: int = 20
    rrf_k: int = 60
    # The top hits of EACH search always reach the reranker, whatever their fused rank. RRF
    # averages the two ranks, so a clause that is vector #1 but keyword #23 (it lacks the query's
    # words, e.g. "initial" vs "First Thirty Days") fell below FUSED_TOP_K and was never reranked.
    keep_top_per_retriever: int = 3
    # The best vector hits always stay in the final top-n, after reranking too. The cross-encoder
    # misses "any illness" -> "a fever" (scored the right clause 0.0001 and dropped it), embeddings
    # do not. 0 = off.
    keep_vector_top_in_results: int = 1
    # extra deterministic searches for implied aspects (time since purchase -> waiting period)
    aspect_queries: bool = True
    hnsw_ef_search: int = 100  # candidates the HNSW index looks at before filters apply
    max_keyword_terms: int = 12

    # Reranking
    reranker: Literal["none", "local", "cohere"] = "none"
    rerank_top_n: int = 5
    cohere_api_key: SecretStr | None = None
    cohere_rerank_model: str = "rerank-v3.5"
    local_rerank_model: str = "BAAI/bge-reranker-base"
    rerank_max_chars: int = 2000  # clause text sent to the reranker per candidate

    # Query rewriting
    multi_query: bool = False
    multi_query_count: int = 2
    max_history_turns: int = 6  # last N chat messages used to rewrite a follow-up

    # Answering
    max_citation_text_chars: int = 200

    # Semantic cache
    cache_enabled: bool = True
    cache_sim_threshold: float = 0.95
    cache_ttl_seconds: int = 86_400
    cache_max_entries_per_filter: int = 200
    cache_prefix: str = "rag:cache"

    @model_validator(mode="after")
    def at_least_one_search(self) -> "RagSettings":
        if not (self.vector_search_enabled or self.keyword_search_enabled):
            raise ValueError("enable vector and/or keyword search")
        return self


@lru_cache
def get_rag_settings() -> RagSettings:
    return RagSettings()
