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
