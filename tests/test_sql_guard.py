"""Tests for SQL guard, read-only role enforcement, row cap, and explicit errors."""

import pytest

from src.agents.tools import SQLGuardError, sql_executor_tool, validate_sql_query
from src.config import Settings


def test_sql_guard_rejects_mutations_and_stacked() -> None:
    """DROP, UPDATE, and 'SELECT 1; DROP ...' are rejected before execution."""
    for bad_sql in (
        "DROP TABLE companies",
        "UPDATE financial_metrics SET eps = 0",
        "SELECT 1; DROP TABLE companies",
        "DELETE FROM financial_metrics",
        "",
    ):
        with pytest.raises(SQLGuardError):
            validate_sql_query(bad_sql)

    wrapped = validate_sql_query("SELECT ticker, eps FROM financial_metrics;", row_cap=50)
    assert wrapped == "SELECT * FROM (SELECT ticker, eps FROM financial_metrics) AS sub LIMIT 50"


@pytest.mark.integration
def test_sql_guard_data_modifying_cte_fails_at_role() -> None:
    """A data-modifying CTE passes prefix check and MUST fail at the Postgres read-only role."""
    settings = Settings(_env_file=None)
    res = sql_executor_tool(
        "WITH x AS (DELETE FROM financial_metrics RETURNING *) SELECT * FROM x",
        settings=settings,
    )
    assert res.error is not None
    assert "DatabaseError" in res.error
    assert res.rows == []


@pytest.mark.integration
def test_sql_executor_row_cap_and_truncated_flag() -> None:
    """Subquery LIMIT 50 + fetchmany(50) caps rows at 50 and sets truncated=True."""
    settings = Settings(_env_file=None)
    res = sql_executor_tool("SELECT n FROM generate_series(1, 60) AS n", settings=settings)
    assert res.error is None
    assert res.row_count == 50
    assert res.truncated is True


@pytest.mark.integration
def test_sql_executor_explicit_error_no_mock() -> None:
    """SQL syntax errors or DB outages return explicit errors with no hardcoded mock rows."""
    settings = Settings(_env_file=None)
    syntax_err = sql_executor_tool("SELECT * FROM nonexistent_table_xyz", settings=settings)
    assert syntax_err.error is not None
    assert syntax_err.rows == []

    bad_db = Settings(
        _env_file=None,
        postgres_url="postgresql://aurum_ro:aurum_ro_pass@localhost:59999/aurum_quorum_rag",
    )
    conn_err = sql_executor_tool("SELECT ticker FROM companies", settings=bad_db)
    assert conn_err.error is not None
    assert "DatabaseError" in conn_err.error
    assert conn_err.rows == []
