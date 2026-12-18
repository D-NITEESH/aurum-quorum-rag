"""Pydantic schemas for retrieval, tools, specialists, supervisor, and cache."""

from typing import Any, Literal

from pydantic import BaseModel, Field


class RetrievedChunk(BaseModel):
    """Single retrieved document chunk with metadata and relevance score."""

    chunk_id: str
    text: str
    source_id: str
    ticker: str
    page: int
    score: float = 0.0


class RetrievalResponse(BaseModel):
    """Output returned by Retriever.retrieve()."""

    query: str
    mode: Literal["bm25", "dense", "hybrid", "hybrid_rerank"]
    chunks: list[RetrievedChunk]


class PDFSearchInput(BaseModel):
    """Input schema for pdf_search_tool."""

    query: str = Field(..., description="Natural-language search query for annual reports.")


class PDFSearchOutput(BaseModel):
    """Output schema for pdf_search_tool."""

    query: str
    chunks: list[RetrievedChunk] = Field(default_factory=list)
    formatted_context: str = ""
    quarantined_count: int = 0
    degraded: bool = False
    error: str | None = None


class SQLQueryInput(BaseModel):
    """Input schema for sql_executor_tool."""

    sql: str = Field(
        ...,
        description="Read-only PostgreSQL SELECT or WITH query against companies/financial_metrics.",
    )


class SQLQueryResult(BaseModel):
    """Output schema for sql_executor_tool."""

    sql: str
    rows: list[dict[str, Any]] = Field(default_factory=list)
    row_count: int = 0
    truncated: bool = False
    degraded: bool = False
    error: str | None = None


class RouteDecision(BaseModel):
    """Pydantic routing decision returned by the Supervisor LLM."""

    next_action: Literal["CALL_PDF_AGENT", "CALL_SQL_AGENT", "FINISH"]
    instructions: str
    final_answer: str | None = None


class TraceStep(BaseModel):
    """Single step in the execution trace."""

    iteration: int
    action: str
    input: str
    output: str
    degraded: bool = False


class SupervisorResponse(BaseModel):
    """Output returned by Supervisor.run()."""

    answer: str
    trace: list[TraceStep] = Field(default_factory=list)
    cache_hit: bool = False
    degraded: bool = False
    latency_ms: float


class ChatResponse(BaseModel):
    """Unified response returned by pipeline.handle_query()."""

    answer: str
    trace: list[TraceStep] = Field(default_factory=list)
    cache_hit: bool = False
    degraded: bool = False
    blocked: bool = False
    latency_ms: float


class CacheEntry(BaseModel):
    """Semantic cache entry stored in Redis (or RAM fallback)."""

    query_hash: str
    query: str
    embedding: list[float]
    answer: str
    tickers: list[str] = Field(default_factory=list)
    quarters: list[str] = Field(default_factory=list)
    years: list[str] = Field(default_factory=list)
    created_at: float


class CacheStats(BaseModel):
    """Cache runtime statistics exposed via /api/cache/stats."""

    backend: Literal["redis", "ram"]
    degraded: bool
    hits: int
    misses: int
    hit_p50_ms: float | None = None
    hit_p95_ms: float | None = None
    miss_p50_ms: float | None = None
    miss_p95_ms: float | None = None
    entries: int
