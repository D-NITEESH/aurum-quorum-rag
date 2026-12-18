-- Schema and read-only role for AurumQuorumRAG (PostgreSQL 15)

CREATE TABLE IF NOT EXISTS companies (
    ticker VARCHAR(10) PRIMARY KEY,
    name TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS financial_metrics (
    id SERIAL PRIMARY KEY,
    ticker VARCHAR(10) NOT NULL REFERENCES companies(ticker) ON DELETE CASCADE,
    quarter VARCHAR(20) NOT NULL,
    revenue_millions NUMERIC(14, 2) NOT NULL,
    net_income_millions NUMERIC(14, 2) NOT NULL,
    eps NUMERIC(10, 4) NOT NULL,
    source_url TEXT NOT NULL,
    fetched_on DATE NOT NULL,
    UNIQUE (ticker, quarter)
);

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'aurum_ro') THEN
        CREATE ROLE aurum_ro WITH LOGIN PASSWORD 'aurum_ro_pass';
    END IF;
END
$$;

ALTER ROLE aurum_ro SET statement_timeout = '5000';
ALTER ROLE aurum_ro SET default_transaction_read_only = on;

GRANT USAGE ON SCHEMA public TO aurum_ro;
GRANT SELECT ON companies, financial_metrics TO aurum_ro;
REVOKE INSERT, UPDATE, DELETE, TRUNCATE ON ALL TABLES IN SCHEMA public FROM aurum_ro;
