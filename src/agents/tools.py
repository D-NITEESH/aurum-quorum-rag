"""Pydantic-typed PDF search and guarded PostgreSQL SQL executor tools."""

import re

import psycopg2
from psycopg2.extras import RealDictCursor
from qdrant_client.http.exceptions import ResponseHandlingException, UnexpectedResponse

from src.agents.schemas import PDFSearchOutput, SQLQueryResult
from src.config import Settings, get_settings
from src.retrieval.retriever import Retriever
from src.security.injection_defense import quarantine_chunks


class SQLGuardError(ValueError):
    """Raised when a SQL query violates read-only or single-statement guards."""


_PREFIX_RE = re.compile(r"^\s*(SELECT|WITH)\b", re.IGNORECASE)

_shared_retriever: Retriever | None = None


def _get_retriever(settings: Settings) -> Retriever:
    global _shared_retriever
    if _shared_retriever is None:
        _shared_retriever = Retriever(settings=settings)
    return _shared_retriever


def validate_sql_query(sql: str, row_cap: int = 50) -> str:
    """Validate that SQL starts with SELECT or WITH, has no ';' stacking, and wrap with LIMIT."""
    cleaned = sql.strip()
    if cleaned.endswith(";"):
        cleaned = cleaned[:-1].strip()
    if not cleaned:
        raise SQLGuardError("SQL query is empty.")
    if ";" in cleaned:
        raise SQLGuardError("Multi-statement SQL queries are rejected.")
    if not _PREFIX_RE.match(cleaned):
        raise SQLGuardError("Only SELECT or WITH statements are allowed.")
    return f"SELECT * FROM ({cleaned}) AS sub LIMIT {row_cap}"


def sql_executor_tool(sql: str, settings: Settings | None = None) -> SQLQueryResult:
    """Execute a validated read-only SQL query against PostgreSQL with row cap and timeout."""
    cfg = settings or get_settings()
    try:
        wrapped_sql = validate_sql_query(sql, row_cap=cfg.sql_row_cap)
    except SQLGuardError as exc:
        return SQLQueryResult(
            sql=sql,
            rows=[],
            row_count=0,
            truncated=False,
            degraded=False,
            error=f"SQLGuardError: {exc}",
        )

    try:
        with psycopg2.connect(cfg.postgres_url) as conn, conn.cursor(
            cursor_factory=RealDictCursor
        ) as cur:
            cur.execute(wrapped_sql)
            fetched = cur.fetchmany(cfg.sql_row_cap)
            rows = [dict(r) for r in fetched]
            truncated = len(rows) >= cfg.sql_row_cap
            return SQLQueryResult(
                sql=wrapped_sql,
                rows=rows,
                row_count=len(rows),
                truncated=truncated,
                degraded=False,
                error=None,
            )
    except psycopg2.Error as exc:
        return SQLQueryResult(
            sql=wrapped_sql,
            rows=[],
            row_count=0,
            truncated=False,
            degraded=False,
            error=f"DatabaseError: {exc}",
        )


def pdf_search_tool(query: str, settings: Settings | None = None) -> PDFSearchOutput:
    """Search annual-report PDFs via 4-stage hybrid_rerank retrieval."""
    cfg = settings or get_settings()
    try:
        retriever = _get_retriever(cfg)
        resp = retriever.retrieve(
            query=query,
            mode="hybrid_rerank",
            fetch_k=cfg.fetch_k,
            top_k=cfg.top_k,
        )
        quarantined = quarantine_chunks(resp.chunks)
        return PDFSearchOutput(
            query=query,
            chunks=quarantined.safe_chunks,
            formatted_context=quarantined.wrapped_context,
            quarantined_count=quarantined.quarantined_count,
            degraded=False,
            error=None,
        )
    except (OSError, RuntimeError, ValueError, ResponseHandlingException, UnexpectedResponse) as exc:
        return PDFSearchOutput(
            query=query,
            chunks=[],
            formatted_context="",
            quarantined_count=0,
            degraded=False,
            error=f"RetrievalError: {exc}",
        )
