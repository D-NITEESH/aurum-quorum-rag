"""Smoke tests for B1 setup: core imports and default configuration."""

from src.config import Settings


def test_smoke_imports_and_config() -> None:
    """Core packages import cleanly and Settings defaults match B1 spec."""
    import fastapi  # noqa: F401
    import fitz  # noqa: F401
    import langchain  # noqa: F401
    import psycopg2  # noqa: F401
    import qdrant_client  # noqa: F401
    import rank_bm25  # noqa: F401
    import redis  # noqa: F401
    import sentence_transformers  # noqa: F401
    import tiktoken  # noqa: F401

    settings = Settings(_env_file=None)
    assert settings.embedding_model == "BAAI/bge-small-en-v1.5"
    assert settings.reranker_model == "BAAI/bge-reranker-base"
    assert settings.llm_model == "granite4:latest"
    assert settings.chunk_size == 800
    assert settings.chunk_overlap == 150
    assert settings.rrf_k == 60
    assert settings.fetch_k == 20
    assert settings.top_k == 4
    assert settings.cache_similarity_threshold == 0.95
    assert settings.cache_ttl_seconds == 86400
    assert settings.sql_row_cap == 50
    assert settings.supervisor_max_iterations == 5
