"""Tests for PDF and SQL specialists (requires live LLM)."""

import pytest

from src.agents.specialists import PDFSpecialist, SQLSpecialist
from src.config import Settings


@pytest.mark.live_llm
def test_specialists_sample_questions() -> None:
    """PDF and SQL specialists answer 5 sample questions using their tools."""
    settings = Settings(_env_file=None)
    pdf_agent = PDFSpecialist(settings=settings)
    sql_agent = SQLSpecialist(settings=settings)

    sql_questions = [
        "What was AAPL revenue in Q4 2026?",
        "What was MSFT net income in Q1 2027?",
        "What was TSLA EPS in Q3 2026?",
    ]
    for q in sql_questions:
        ans = sql_agent.run(q)
        assert isinstance(ans, str) and len(ans.strip()) > 0

    pdf_questions = [
        "What advertising services does Apple describe in its annual report?",
        "In which U.S. states does Tesla have manufacturing facilities?",
    ]
    for q in pdf_questions:
        ans = pdf_agent.run(q)
        assert isinstance(ans, str) and len(ans.strip()) > 0
