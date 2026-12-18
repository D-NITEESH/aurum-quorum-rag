"""Offline schema and count tests for evaluation datasets and result files."""

import json
from pathlib import Path
from typing import Literal

from pydantic import BaseModel


class GoldenItem(BaseModel):
    """Schema for each row in evals/golden_set.json."""

    id: str
    question: str
    expected_route: Literal["pdf", "sql", "both"]
    ground_truth: str
    expected_source: str
    page: int | None = None
    verbatim_snippet: str | None = None
    reference_sql: str | None = None


def test_golden_set_schema_and_counts() -> None:
    """Verify evals/golden_set.json has 20 items (7 pdf, 8 sql, 5 both) and valid fields."""
    raw = json.loads(Path("evals/golden_set.json").read_text(encoding="utf-8"))
    items = [GoldenItem(**row) for row in raw]
    assert len(items) == 20

    pdf_items = [it for it in items if it.expected_route == "pdf"]
    sql_items = [it for it in items if it.expected_route == "sql"]
    both_items = [it for it in items if it.expected_route == "both"]
    assert len(pdf_items) == 7
    assert len(sql_items) == 8
    assert len(both_items) == 5

    for it in pdf_items + both_items:
        assert it.page is not None and it.page >= 1
        assert it.verbatim_snippet and len(it.verbatim_snippet) > 10
    for it in sql_items + both_items:
        assert it.reference_sql and it.reference_sql.strip().upper().startswith("SELECT")


def test_starter_questions_schema_and_count() -> None:
    """Verify evals/starter_questions.json has 10 PDF items with page and snippet."""
    raw = json.loads(Path("evals/starter_questions.json").read_text(encoding="utf-8"))
    assert len(raw) == 10
    for row in raw:
        assert row["expected_source"].endswith(".pdf")
        assert int(row["page"]) >= 1
        assert len(row["verbatim_snippet"]) > 10
