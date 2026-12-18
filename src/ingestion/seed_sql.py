"""Seed PostgreSQL financial_metrics and companies from data/seed/financials.csv."""

import csv
import logging
from pathlib import Path

import psycopg2

from src.config import get_settings

logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
logger = logging.getLogger(__name__)

COMPANY_NAMES: dict[str, str] = {
    "AAPL": "Apple Inc.",
    "MSFT": "Microsoft Corporation",
    "TSLA": "Tesla, Inc.",
    "AMZN": "Amazon.com, Inc.",
    "GOOGL": "Alphabet Inc.",
}


def seed_database(csv_path: Path, db_url: str) -> int:
    """Create schema + read-only role, truncate tables, and load financials.csv."""
    schema_path = Path(__file__).with_name("schema.sql")
    schema_sql = schema_path.read_text(encoding="utf-8")

    with csv_path.open("r", encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))

    if not rows:
        raise ValueError(f"No rows found in {csv_path}")

    with psycopg2.connect(db_url) as conn:
        with conn.cursor() as cur:
            cur.execute(schema_sql)
            cur.execute("TRUNCATE TABLE financial_metrics, companies RESTART IDENTITY CASCADE;")

            tickers_in_csv = sorted({row["ticker"].strip().upper() for row in rows})
            for ticker in tickers_in_csv:
                cur.execute(
                    "INSERT INTO companies (ticker, name) VALUES (%s, %s);",
                    (ticker, COMPANY_NAMES.get(ticker, ticker)),
                )

            for row in rows:
                cur.execute(
                    """
                    INSERT INTO financial_metrics (
                        ticker, quarter, revenue_millions, net_income_millions,
                        eps, source_url, fetched_on
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s);
                    """,
                    (
                        row["ticker"].strip().upper(),
                        row["quarter"].strip(),
                        row["revenue_millions"].strip(),
                        row["net_income_millions"].strip(),
                        row["eps"].strip(),
                        row["source_url"].strip(),
                        row["fetched_on"].strip(),
                    ),
                )

            cur.execute("SELECT COUNT(*) FROM financial_metrics;")
            inserted_count = int(cur.fetchone()[0])

        conn.commit()

    logger.info("Seeded %d rows into financial_metrics from %s", inserted_count, csv_path)
    return inserted_count


if __name__ == "__main__":
    settings = get_settings()
    count = seed_database(Path("data/seed/financials.csv"), settings.postgres_admin_url)
    print(f"Seeded financial_metrics rows: {count}")
