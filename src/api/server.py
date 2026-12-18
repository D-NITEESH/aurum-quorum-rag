"""Thin FastAPI server exposing /api/chat, /api/health, /api/cache/stats, and /docs."""

import psycopg2
import redis
from fastapi import FastAPI
from pydantic import BaseModel, Field
from qdrant_client import QdrantClient
from qdrant_client.http.exceptions import ResponseHandlingException, UnexpectedResponse

from src.agents.pipeline import handle_query
from src.agents.schemas import CacheStats, ChatResponse
from src.config import get_settings
from src.llm.cache import SemanticCache

app = FastAPI(
    title="finsight-agent-rag",
    description="Multi-agent financial RAG API (Supervisor + PDF/SQL + Semantic Cache + 3-Layer Security)",
    version="0.1.0",
)

_cache: SemanticCache | None = None


def get_cache() -> SemanticCache:
    """Return a shared SemanticCache instance for API requests."""
    global _cache
    if _cache is None:
        _cache = SemanticCache(settings=get_settings())
    return _cache


class ChatRequest(BaseModel):
    """Request body for POST /api/chat."""

    query: str = Field(..., min_length=1)
    chat_history: list[dict] = Field(default_factory=list)


class HealthResponse(BaseModel):
    """Service health status for Postgres, Qdrant, and Redis."""

    status: str
    postgres: str
    qdrant: str
    redis: str


@app.post("/api/chat", response_model=ChatResponse)
def chat(req: ChatRequest) -> ChatResponse:
    """Run the shared handle_query pipeline (Layer 1 -> Cache -> Supervisor -> Layer 3)."""
    return handle_query(
        req.query,
        chat_history=req.chat_history or None,
        settings=get_settings(),
        cache=get_cache(),
    )


@app.get("/api/health", response_model=HealthResponse)
def health() -> HealthResponse:
    """Check connectivity to PostgreSQL, Qdrant, and Redis."""
    cfg = get_settings()

    pg_status = "ok"
    try:
        with psycopg2.connect(cfg.postgres_url, connect_timeout=2) as conn, conn.cursor() as cur:
            cur.execute("SELECT 1;")
    except psycopg2.Error as exc:
        pg_status = f"error: {exc}"

    qdrant_status = "ok"
    try:
        QdrantClient(url=cfg.qdrant_url, timeout=2).get_collections()
    except (OSError, ResponseHandlingException, UnexpectedResponse) as exc:
        qdrant_status = f"error: {exc}"

    redis_status = "ok"
    try:
        redis.Redis.from_url(cfg.redis_url, socket_connect_timeout=2, socket_timeout=2).ping()
    except redis.RedisError as exc:
        redis_status = f"error: {exc}"

    overall = "ok" if all(s == "ok" for s in (pg_status, qdrant_status, redis_status)) else "degraded"
    return HealthResponse(
        status=overall,
        postgres=pg_status,
        qdrant=qdrant_status,
        redis=redis_status,
    )


@app.get("/api/cache/stats", response_model=CacheStats)
def cache_stats() -> CacheStats:
    """Return runtime semantic cache statistics."""
    return get_cache().stats()
