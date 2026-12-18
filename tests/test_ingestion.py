"""Tests for B1 data ingestion: CSV schema, PDF chunking metadata, and SQL seed."""

import csv
from pathlib import Path

import psycopg2
import pytest
import tiktoken

from src.config import Settings
from src.ingestion.ingest_pdfs import extract_pdf_chunks


def test_csv_schema_and_tickers() -> None:
    """Verify financials.csv columns and 5-ticker coverage."""
    csv_path = Path("data/seed/financials.csv")
    assert csv_path.exists()

    with csv_path.open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        assert reader.fieldnames == [
            "ticker",
            "quarter",
            "revenue_millions",
            "net_income_millions",
            "eps",
            "source_url",
            "fetched_on",
        ]
        rows = list(reader)

    tickers = {r["ticker"] for r in rows}
    assert tickers == {"AAPL", "MSFT", "TSLA", "AMZN", "GOOGL"}
    assert len(rows) == 20


def test_chunking_preserves_metadata() -> None:
    """Verify PyMuPDF + tiktoken splitter produces <=800-token chunks with metadata."""
    chunks, tickers = extract_pdf_chunks(
        docs_dir=Path("data/documents"),
        chunk_size=800,
        chunk_overlap=150,
    )
    assert set(tickers) == {"AAPL", "MSFT", "TSLA"}
    assert len(chunks) > 0

    enc = tiktoken.get_encoding("cl100k_base")
    for chunk in chunks[:25]:
        assert chunk.source_id.endswith(".pdf")
        assert chunk.page >= 1
        assert chunk.ticker in {"AAPL", "MSFT", "TSLA"}
        assert len(enc.encode(chunk.text)) <= 800


@pytest.mark.integration
def test_seed_row_count_matches_csv() -> None:
    """Verify Postgres financial_metrics count matches CSV and queries work via read-only role."""
    settings = Settings(_env_file=None)
    csv_path = Path("data/seed/financials.csv")
    with csv_path.open("r", encoding="utf-8", newline="") as f:
        csv_rows = list(csv.DictReader(f))

    with psycopg2.connect(settings.postgres_url) as conn, conn.cursor() as cur:
        cur.execute("SELECT COUNT(*) FROM financial_metrics;")
        db_count = int(cur.fetchone()[0])
        assert db_count == len(csv_rows)

        for ticker in ("AAPL", "MSFT", "TSLA", "AMZN", "GOOGL"):
            cur.execute(
                "SELECT ticker, quarter, revenue_millions FROM financial_metrics WHERE ticker = %s;",
                (ticker,),
            )
            rows = cur.fetchall()
            assert len(rows) == 4
