"""Centralized Pydantic configuration for AurumQuorumRAG."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables / .env."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # LLM
    openai_api_key: str = ""
    openai_base_url: str | None = "http://localhost:11434/v1"
    llm_model: str = "granite4:latest"
    llm_temperature: float = 0.0

    # Retrieval & Reranking models (one config change to bge-large-en-v1.5 / bge-reranker-large)
    embedding_model: str = "BAAI/bge-small-en-v1.5"
    reranker_model: str = "BAAI/bge-reranker-base"

    # PostgreSQL (read-only app role vs admin role for schema/seed)
    postgres_url: str = "postgresql://aurum_ro:aurum_ro_pass@localhost:5432/aurum_quorum_rag"
    postgres_admin_url: str = (
        "postgresql://aurum_admin:aurum_admin_pass@localhost:5432/aurum_quorum_rag"
    )

    # Qdrant
    qdrant_url: str = "http://localhost:16333"
    qdrant_collection: str = "aurum_quorum_docs"

    # Redis
    redis_url: str = "redis://localhost:6379/0"

    # Ingestion & Retrieval parameters
    chunk_size: int = 800
    chunk_overlap: int = 150
    bm25_corpus_path: Path = Path("data/bm25_corpus.json")
    rrf_k: int = 60
    fetch_k: int = 20
    top_k: int = 4

    # Semantic cache & SQL/Supervisor limits
    cache_similarity_threshold: float = 0.95
    cache_ttl_seconds: int = 86400
    sql_row_cap: int = 50
    supervisor_max_iterations: int = 5


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()
