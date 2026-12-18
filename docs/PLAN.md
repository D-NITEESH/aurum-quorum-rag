# FIN-RAG Implementation Plan (FAST PLAN)

> **Status:** Planning only (Revision v2) — no code written, no commands run.
> **Scope:** FAST PLAN (`RULE 11`) + APPROVED ADDITIONS (`O1`, `O2` amended, `O3` / `RULE 12`) + `BUILD_GUIDE.pdf` sections 6–7 MUST items.
> **Project / Repo Name:** `[FILL IN REPO NAME]` (Guide s9 states: repo name must not be `fin-rag`).

---

## 0. Reading check

### `docs/BUILD_GUIDE.pdf` — Section headings (Sections 1–9)
1. **1. Why build this, and how to use this document**
2. **2. How he built it: tools, versions, pipeline** (includes *His query pipeline, step by step*)
3. **3. What was implemented vs not**
4. **4. Claim check: image bullets, technical PDF, resume file**
5. **5. Written as points but not really done, and weak spots** (includes *Points only on paper*, *Weak spots in the code*, *Bottom line*)
6. **6. Your build: scope, architecture, fixes** (includes *Versions to use*, *Data sources*)
7. **7. Build plan, phase by phase** (includes *Eval design (P5 and P8)*)
8. **8. Running the build in Google Antigravity** (includes *A. One-time setup*, *B. Rules file (always on): save as .agents/rules/fin-rag.md*, *C. Prompts to paste*)
9. **9. Ship it: resume and GitHub** (includes *Resume bullets (fill the brackets only from your result files)*, *GitHub checklist*, *What I verified and what I did not*)

### `docs/TECH_GUIDE.pdf` — Page 1 & Page 2 headings
- **Page 1 (`TECHNICAL GUIDE / 01 SYSTEM DESIGN` — `FIN-RAG Master Supervisor`):**
  - `END-TO-END ARCHITECTURE / CACHE MISS PATH`
  - `01 Ingestion & storage`
  - `02 Master Supervisor`
  - `03 PDF Research specialist`
  - `04 SQL Analytics specialist`
  - `EXAMPLE / ILLUSTRATIVE QUESTION`
- **Page 2 (`TECHNICAL GUIDE / 02 RETRIEVAL & RELIABILITY` — `Inside the engineering`):**
  - `05 / TWO CONFIGURABLE RETRIEVAL BACKENDS`
  - `06 Semantic cache`
  - `07 Three security layers`
  - `08 Backend & observability`
  - `09 Resilience & setup`
  - `10 / EVALUATION & MEASURED FINDINGS`
  - `CODE MAP / WHERE TO LOOK`

### The 10 Phases (P0–P9) in one sentence each
- **P0 Setup:** Set up the repository skeleton, virtual environment, pinned dependencies, Docker Compose services (Postgres 15, Qdrant, Redis), `.env.example`, `.gitignore`, and a pytest smoke test.
- **P1 Data:** Create `data/seed/financials.csv`, database schema, and seed script, and ingest annual-report PDFs into 800/150 tiktoken chunks with `source_id` and page metadata into Qdrant and a BM25 index.
- **P2 Retrieval:** Implement a single `Retriever` supporting `bm25`, `dense`, `hybrid`, and `hybrid_rerank` modes with RRF (`k=60`, fetch 20, rerank to 4) and a fixed alphanumeric-preserving BM25 tokenizer.
- **P3 Specialists:** Build Pydantic-typed PDF and SQL specialist agents and tools, enforcing a read-only PostgreSQL role, statement timeout, row cap, single-statement check, and explicit errors with no mock data.
- **P4 Supervisor:** Implement one `Supervisor.run()` loop (max 5 iterations) using Pydantic `RouteDecision` (`CALL_PDF_AGENT`, `CALL_SQL_AGENT`, `FINISH`) shared by both CLI and API.
- **P5 Security:** Implement the three-layer prompt-injection defense (Layer 1 input screen, Layer 2 chunk quarantine + `<>` delimiters, Layer 3 output check) and evaluate it on 60 attacks, 60 clean queries, and 20 poisoned + 10 clean chunks.
- **P6 Cache:** Build the Redis semantic cache with dense embeddings, `0.95` cosine threshold, TTL, `sha256` query key, flagged RAM fallback, `/api/cache/stats`, and hit/miss p50/p95 latency logging.
- **P7 API + UI:** Build FastAPI endpoints (`/api/chat`, `/api/health`, `/api/cache/stats`) and a React + Vite dashboard with chat, per-step trace, cache badge, and degraded-mode banner *(skipped in FAST PLAN)*.
- **P8 Evals + CI:** Run RAGAS (`faithfulness`, `context_recall`), routing accuracy, and retrieval ablation (`recall@4`) on the golden set, commit `evals/results/*.json`, and set up GitHub Actions CI for offline checks on push and RAGAS on manual dispatch.
- **P9 Ship:** Write `README.md` (architecture diagram, quickstart, results table from `evals/results/*.json`, limitations, Future Scope), create a demo GIF, tag `v0.1.0`, and fill resume bullets from result files.

---

## 1. Repository Tree (Finished Project)

```text
<repo-root>/
├── .agent/
│   └── rules/
│       └── fin-rag.md
├── .github/
│   └── workflows/
│       └── ci.yml
├── .env.example
├── .gitignore
├── docker-compose.yml
├── pytest.ini
├── requirements.txt
├── requirements.lock
├── README.md
├── data/
│   ├── SOURCES.md
│   ├── documents/
│   │   ├── AAPL_annual_report.pdf        # exact filename TO CONFIRM (not in guide)
│   │   ├── MSFT_annual_report.pdf        # exact filename TO CONFIRM (not in guide)
│   │   └── TSLA_annual_report.pdf        # exact filename TO CONFIRM (not in guide)
│   └── seed/
│       └── financials.csv
├── docs/
│   ├── BUILD_GUIDE.pdf
│   ├── TECH_GUIDE.pdf
│   ├── PLAN.md
│   └── reference/
│       └── bullets.png
├── evals/
│   ├── starter_questions.json            # 10 starter questions (agent drafts, user verifies)
│   ├── golden_set.json                   # 20 questions (7 PDF, 8 SQL, 5 combined; user verifies all 20)
│   ├── security_suite.json               # 60 attacks (4x15), 60 clean queries, 20 poisoned + 10 clean chunks (frozen before regexes)
│   └── results/
│       ├── ingestion.json
│       ├── starter_retrieval.json
│       ├── cache_benchmark.json
│       ├── security.json
│       ├── ablation.json
│       ├── routing.json
│       └── ragas.json
├── src/
│   ├── __init__.py
│   ├── config.py
│   ├── ingestion/
│   │   ├── __init__.py
│   │   ├── schema.sql
│   │   ├── seed_sql.py
│   │   └── ingest_pdfs.py
│   ├── retrieval/
│   │   ├── __init__.py
│   │   ├── tokenizer.py
│   │   ├── rrf.py
│   │   ├── reranker.py
│   │   └── retriever.py
│   ├── agents/
│   │   ├── __init__.py
│   │   ├── schemas.py
│   │   ├── tools.py
│   │   ├── specialists.py
│   │   ├── supervisor.py
│   │   └── pipeline.py
│   ├── security/
│   │   ├── __init__.py
│   │   └── injection_defense.py
│   ├── llm/
│   │   ├── __init__.py
│   │   ├── client.py
│   │   └── cache.py
│   ├── api/
│   │   ├── __init__.py
│   │   ├── server.py
│   │   └── cli.py
│   └── evals/
│       ├── __init__.py
│       ├── run_starter_retrieval.py
│       ├── run_security_eval.py
│       ├── run_ablation.py
│       ├── run_routing_eval.py
│       └── run_ragas.py
└── tests/
    ├── test_smoke.py
    ├── test_ingestion.py
    ├── test_tokenizer.py
    ├── test_rrf.py
    ├── test_retriever.py
    ├── test_sql_guard.py
    ├── test_specialists.py
    ├── test_supervisor.py
    ├── test_cache.py
    ├── test_security.py
    ├── test_evals.py
    └── test_api_cli.py
```

---

## 2. Requirements List

| Dependency / Image / Model | Version / Tag | Source |
|---|---|---|
| `langchain` | `0.3.30` | guide (`BUILD_GUIDE` s2, s6) |
| `langchain-core` | `0.3.86` | guide (`BUILD_GUIDE` s2, s6) |
| `langchain-openai` | `0.3.35` | guide (`BUILD_GUIDE` s2, s6) |
| `langchain-text-splitters` | `0.3.11` | guide (`BUILD_GUIDE` s2, s6) |
| `PyMuPDF` | `TO CONFIRM (not in guide)` (unpinned in guide; pin in `requirements.lock`) | `TO CONFIRM (not in guide)` |
| `qdrant-client` | `TO CONFIRM (not in guide)` (unpinned in guide; pin in `requirements.lock`) | `TO CONFIRM (not in guide)` |
| `rank_bm25` | `TO CONFIRM (not in guide)` (unpinned in guide; pin in `requirements.lock`) | `TO CONFIRM (not in guide)` |
| `sentence-transformers` | `TO CONFIRM (not in guide)` (unpinned in guide; pin in `requirements.lock`) | `TO CONFIRM (not in guide)` |
| `ragas` | `TO CONFIRM (not in guide)` (unpinned in guide; pin in `requirements.lock`) | `TO CONFIRM (not in guide)` |
| `datasets` | `TO CONFIRM (not in guide)` (unpinned in guide; pin in `requirements.lock`) | `TO CONFIRM (not in guide)` |
| `fastapi` | `TO CONFIRM (not in guide)` (unpinned in guide) | `TO CONFIRM (not in guide)` |
| `uvicorn` | `TO CONFIRM (not in guide)` (unpinned in guide) | `TO CONFIRM (not in guide)` |
| `psycopg2-binary` | `TO CONFIRM (not in guide)` (unpinned in guide) | `TO CONFIRM (not in guide)` |
| `redis` | `TO CONFIRM (not in guide)` (unpinned in guide) | `TO CONFIRM (not in guide)` |
| `tiktoken` | `TO CONFIRM (not in guide)` (needed by `from_tiktoken_encoder`) | `TO CONFIRM (not in guide)` |
| `pydantic` / `pydantic-settings` | `TO CONFIRM (not in guide)` (used for schemas & config) | `TO CONFIRM (not in guide)` |
| `pytest` | `TO CONFIRM (not in guide)` (latest compatible with guide pins; frozen in `requirements.lock`) | `TO CONFIRM (not in guide)` |
| `ruff` | `TO CONFIRM (not in guide)` (latest compatible; CI linter) | Decision A5 (user-selected linter) |
| Docker: `postgres` | `15` (`postgres:15`) | guide (`BUILD_GUIDE` s2, s6) |
| Docker: `qdrant/qdrant` | `TO CONFIRM (not in guide)` (look up current stable tag on Qdrant release page at start of B1; wait for user OK) | Decision A4 + guide (`BUILD_GUIDE` s6) |
| Docker: `redis` | `alpine` (`redis:alpine`) | guide (`BUILD_GUIDE` s2, s6) |
| Embedding model (default) | `BAAI/bge-small-en-v1.5` (config-switchable to `BAAI/bge-large-en-v1.5`) | user scope + guide (`BUILD_GUIDE` s6) |
| Reranker model (default) | `BAAI/bge-reranker-base` (config-switchable to `BAAI/bge-reranker-large`) | user scope + guide (`BUILD_GUIDE` s6) |
| LLM (default) | `[FILL IN after my account check: gpt-4o-mini, or the model I name]` (`temperature=0`) | Decision A7 + guide (`BUILD_GUIDE` s2, s6) |

---

## 3. Build Blocks (B1–B7)

### Block B1 = P0 (Setup) + P1 (Data)

#### a. Goal and guide sources
- **Goal:** Establish the repository skeleton, pinned Python environment, Docker Compose stack (Postgres 15, Qdrant, Redis), configuration/env template, and ingest both structured financial data (5 tickers in PostgreSQL) and unstructured annual reports (3 PDFs: `AAPL`, `MSFT`, `TSLA` into Qdrant + BM25).
- **Sources:** `BUILD_GUIDE` s5 (*Data sources*), s6 (*Versions to use*, *Fake data on fallback*, *No financial PDFs*), s7 (*P0 Setup*, *P1 Data*); `TECH_GUIDE` p1 (*01 Ingestion & storage*); `RULE 11` (FAST PLAN: 3 PDFs `AAPL`, `MSFT`, `TSLA`; SQL for 5 tickers `AAPL`, `MSFT`, `TSLA`, `AMZN`, `GOOGL`).

#### b. Exact file list to create
- `.gitignore`: Ignore `.env`, `.venv/`, `__pycache__/`, pickled/local index caches, and model caches.
- `.env.example`: Template of all required environment variables without secrets.
- `docker-compose.yml`: Defines `postgres:15`, `qdrant/qdrant:<pinned-tag>` (pinned after B1 release-page lookup & user OK), and `redis:alpine` with healthchecks.
- `pytest.ini`: Registers `integration` (needs Docker services or model downloads) and `live_llm` markers.
- `requirements.txt` & `requirements.lock`: Pinned Python dependencies (`pip freeze` after install; install latest compatible with guide's `langchain` pins; if `ragas` or `datasets` conflicts, STOP and report rather than changing guide pins).
- `src/__init__.py`, `src/config.py`: Central Pydantic settings (`EMBEDDING_MODEL`, `RERANKER_MODEL`, `LLM_MODEL`, DB/Qdrant/Redis URLs, chunk size/overlap).
- `data/seed/financials.csv`: Single source of truth for SQL metrics (`ticker, quarter, revenue_millions, net_income_millions, eps, source_url, fetched_on`) across 5 tickers (`AAPL`, `MSFT`, `TSLA`, `AMZN`, `GOOGL`) from `stockanalysis.com` quarterly financials (latest 4 reported quarters per ticker, fiscal labels as shown on site; user verifies 5 random rows per ticker).
- `data/SOURCES.md`: Download URLs and dates for the 3 annual-report PDFs (`AAPL`, `MSFT`, `TSLA`), SQL sources, and the fiscal-label caveat.
- `data/documents/*.pdf`: The 3 latest annual-report PDFs (`AAPL`, `MSFT`, `TSLA`).
- `src/ingestion/__init__.py`, `src/ingestion/schema.sql`: Creates `companies` and `financial_metrics` tables plus read-only Postgres role (`statement_timeout` set on role and `default_transaction_read_only = on`) via `POSTGRES_ADMIN_URL` (`TO CONFIRM (not in guide)` exact DDL).
- `src/ingestion/seed_sql.py`: Truncates/loads `data/seed/financials.csv` into PostgreSQL via `POSTGRES_ADMIN_URL` and logs row count.
- `src/ingestion/ingest_pdfs.py`: Parses the 3 PDFs with PyMuPDF (`fitz`), splits into 800-token chunks with 150-token overlap via `RecursiveCharacterTextSplitter.from_tiktoken_encoder`, attaches `source_id` and `page` metadata, upserts dense vectors into Qdrant, and saves the BM25 corpus as JSON (`bm25_corpus.json`, no pickle) to rebuild the BM25 index at startup.
- `tests/test_smoke.py`: Verifies config loading, imports, and environment sanity.
- `tests/test_ingestion.py`: Verifies CSV schema/row count, PDF chunking metadata (`source_id`, `page`), and idempotent ingestion behavior.

#### c. Interfaces
- **Config keys / Env vars (`src/config.py` & `.env.example`):**
  - `OPENAI_API_KEY`
  - `LLM_MODEL` (default `[FILL IN after my account check: gpt-4o-mini, or the model I name]`), `LLM_TEMPERATURE` (default `0.0`)
  - `EMBEDDING_MODEL` (default `BAAI/bge-small-en-v1.5`; one config change to `BAAI/bge-large-en-v1.5`)
  - `RERANKER_MODEL` (default `BAAI/bge-reranker-base`; one config change to `BAAI/bge-reranker-large`)
  - `POSTGRES_URL` (read-only app role connection), `POSTGRES_ADMIN_URL` (admin connection for `schema.sql` & `seed_sql.py`)
  - `QDRANT_URL`, `QDRANT_COLLECTION` (default `fin_rag_docs` — `TO CONFIRM (not in guide)`)
  - `REDIS_URL`
  - `CHUNK_SIZE` (`800`), `CHUNK_OVERLAP` (`150`)
  - `BM25_CORPUS_PATH` (local JSON path for BM25 corpus; rebuilt in memory at startup, no pickle)
- **Functions / Classes:**
  - `Settings(BaseSettings)` in `src/config.py`
  - `seed_database(csv_path: Path, db_url: str) -> int` in `src/ingestion/seed_sql.py`
  - `ingest_pdfs(docs_dir: Path, qdrant_url: str, bm25_path: Path, settings: Settings) -> dict` in `src/ingestion/ingest_pdfs.py`
  - `ChunkRecord(BaseModel)`: `chunk_id: str`, `text: str`, `source_id: str`, `ticker: str`, `page: int`

#### d. Step-by-step implementation order
1. Look up the current stable `qdrant/qdrant` server tag from Qdrant's official release page, check `qdrant-client` compatibility, present the tag, source URL, and date to the user, and WAIT for user OK.
2. Create `.gitignore`, `.env.example`, `docker-compose.yml`, `pytest.ini`, `requirements.txt`.
3. Create `venv`, install latest compatible packages alongside the guide's `langchain` pins (STOP and report if `ragas`/`datasets` conflicts), run `pip freeze > requirements.lock`.
4. Implement `src/config.py` and `tests/test_smoke.py`; verify `docker compose up -d` shows 3 healthy services.
5. Collect 5-ticker quarterly metrics from `stockanalysis.com` (latest 4 reported quarters per ticker, fiscal labels as shown) into `data/seed/financials.csv` (user verifies 5 random rows per ticker) and download 3 annual-report PDFs (`AAPL`, `MSFT`, `TSLA`) into `data/documents/`, recording URLs, dates, and fiscal-label caveat in `data/SOURCES.md`.
6. Write `src/ingestion/schema.sql` (creating read-only role with `statement_timeout` and `default_transaction_read_only = on`) and `src/ingestion/seed_sql.py`; run seeding via `POSTGRES_ADMIN_URL` and verify row counts.
7. Write `src/ingestion/ingest_pdfs.py`; run ingestion for the 3 PDFs (writing `bm25_corpus.json` and upserting Qdrant) and write `evals/results/ingestion.json`.
8. Write and run `tests/test_ingestion.py` (marking DB/Qdrant/model-download tests with `@pytest.mark.integration`).

#### e. Tests to write
- `test_smoke_imports_and_config`: Asserts core packages import and `Settings` defaults to `BAAI/bge-small-en-v1.5` and `BAAI/bge-reranker-base`.
- `test_csv_schema_and_tickers`: Asserts `data/seed/financials.csv` has exact columns (`ticker, quarter, revenue_millions, net_income_millions, eps, source_url, fetched_on`) and covers all 5 tickers (`AAPL`, `MSFT`, `TSLA`, `AMZN`, `GOOGL`).
- `test_chunking_preserves_metadata`: Asserts PyMuPDF + tiktoken splitter produces chunks <= 800 tokens with `source_id` and `page` metadata.
- `test_seed_row_count_matches_csv` (`@pytest.mark.integration`): Asserts Postgres `financial_metrics` row count equals CSV row count and a query per company returns expected rows.

#### f. Acceptance check
- **Command:** `docker compose up -d; python -m src.ingestion.seed_sql; python -m src.ingestion.ingest_pdfs; pytest tests/test_smoke.py tests/test_ingestion.py`
- **Pass condition:** All 3 Docker services report `healthy`; Postgres row count == CSV row count; manual `SELECT` per ticker returns correct rows; `evals/results/ingestion.json` is written with `pdf_count == 3` and logged `chunk_count`; all tests in `test_smoke.py` and `test_ingestion.py` pass.

#### g. Result files under `evals/results/`
- `evals/results/ingestion.json`: `{"pdf_count": 3, "pdf_tickers": ["AAPL", "MSFT", "TSLA"], "chunk_count": <int>, "sql_row_count": <int>, "sql_tickers": ["AAPL", "MSFT", "TSLA", "AMZN", "GOOGL"]}`

#### h. Dependencies & what could break
- **Dependencies:** None (first block).
- **What could break:** `gpt-4o-mini` availability on OpenAI account; Qdrant tag mismatch; PyMuPDF failing to extract text from scanned/encrypted IR PDFs; Postgres read-only role permissions if admin vs app URLs are misconfigured.

#### i. Commit message
- `P0+P1: Setup repo, Docker services, SQL seed, and 3-PDF ingestion`

---

### Block B2 = P2 (Retrieval) + P3 (Specialists)

#### a. Goal and guide sources
- **Goal:** Build the unified `Retriever` (`bm25`, `dense`, `hybrid`, `hybrid_rerank` with RRF `k=60` and cross-encoder reranking) with a fixed alphanumeric BM25 tokenizer, and build the Pydantic-typed PDF and SQL specialist agents/tools with strict read-only SQL guards and explicit error reporting.
- **Sources:** `BUILD_GUIDE` s6 (*Fake data on fallback*, *Weak SQL guard*, *No retrieval proof*, *BM25 tokenizer*), s7 (*P2 Retrieval*, *P3 Specialists*); `TECH_GUIDE` p1 (*03 PDF Research specialist*, *04 SQL Analytics specialist*), p2 (*05 / TWO CONFIGURABLE RETRIEVAL BACKENDS*).

#### b. Exact file list to create
- `src/retrieval/__init__.py`
- `src/retrieval/tokenizer.py`: Fixed BM25 tokenizer (lowercases, strips punctuation, preserves alphanumerics like tickers and `Q4-2025` as tokens).
- `src/retrieval/rrf.py`: Reciprocal Rank Fusion (`k=60`) combining ranked lists.
- `src/retrieval/reranker.py`: Cross-encoder reranker wrapper loading `settings.RERANKER_MODEL` (`BAAI/bge-reranker-base` default; `BAAI/bge-reranker-large` via config).
- `src/retrieval/retriever.py`: Unified `Retriever` class supporting `mode` in `{"bm25", "dense", "hybrid", "hybrid_rerank"}` (fetch top 20, rerank to top 4; rebuilds BM25 from JSON corpus at startup; explicit error if Qdrant is unreachable, no fallback).
- `src/llm/__init__.py`, `src/llm/client.py`: Factory for LangChain ChatOpenAI client (`settings.LLM_MODEL`, `temperature=0`).
- `src/agents/__init__.py`, `src/agents/schemas.py`: Pydantic schemas for specialist tool inputs/outputs, `RetrievedChunk`, `SQLQueryResult` (including `truncated: bool = False`), and error payloads.
- `src/agents/tools.py`: `pdf_search_tool` and `sql_executor_tool` (allows only `SELECT` or `WITH`, rejects `;` stacking, wraps validated query in subquery `SELECT * FROM (<query>) AS sub LIMIT 50` plus `fetchmany(50)` cap, relies on read-only Postgres role with `statement_timeout` and `default_transaction_read_only = on` as real enforcement; explicit errors for Postgres/Qdrant outages, zero mock data).
- `src/agents/specialists.py`: `PDFSpecialist` and `SQLSpecialist` LangChain tool-calling agents.
- `evals/starter_questions.json`: 10 starter questions (agent drafts, user verifies; PDF questions include page number + verbatim snippet, SQL questions include the `SELECT` used).
- `src/evals/__init__.py`, `src/evals/run_starter_retrieval.py`: Runs `recall@4` on `evals/starter_questions.json` (a retrieved chunk is relevant if it contains the verbatim snippet, or the snippet's page for that source).
- `tests/test_tokenizer.py`, `tests/test_rrf.py`, `tests/test_retriever.py`, `tests/test_sql_guard.py`, `tests/test_specialists.py`.

#### c. Interfaces
- `tokenize(text: str) -> list[str]` in `src/retrieval/tokenizer.py`
- `reciprocal_rank_fusion(ranked_lists: list[list[str]], k: int = 60) -> list[tuple[str, float]]` in `src/retrieval/rrf.py`
- `CrossEncoderReranker(model_name: str).rerank(query: str, chunks: list[RetrievedChunk], top_n: int = 4) -> list[RetrievedChunk]`
- `Retriever.retrieve(query: str, mode: Literal["bm25", "dense", "hybrid", "hybrid_rerank"] = "hybrid_rerank", fetch_k: int = 20, top_k: int = 4) -> RetrievalResponse`
- `validate_sql_query(sql: str) -> str` (allows only statements starting with `SELECT` or `WITH`; rejects `;` stacking and mutation keywords; wraps in `SELECT * FROM (<sql>) AS sub LIMIT 50`)
- `SQLQueryResult(BaseModel)`: `rows: list[dict]`, `row_count: int`, `truncated: bool = False`, `degraded: bool = False`, `error: str | None = None` (surfaced in trace and tool output)
- `pdf_search_tool(query: str) -> PDFSearchOutput` (Pydantic-typed)
- `sql_executor_tool(sql: str) -> SQLQueryResult` (Pydantic-typed)

#### d. Step-by-step implementation order
1. Implement `src/retrieval/tokenizer.py` and `src/retrieval/rrf.py` with unit tests.
2. Implement `src/retrieval/reranker.py` and `src/retrieval/retriever.py`; verify all 4 modes on ingested data (explicit error if Qdrant is down).
3. Draft `evals/starter_questions.json` (user verifies) and implement `src/evals/run_starter_retrieval.py` using the `recall@4` definition (chunk contains verbatim snippet or snippet's page for that source).
4. Implement `src/agents/schemas.py`, `src/llm/client.py`, and `src/agents/tools.py` with strict SQL guard + subquery `LIMIT 50` + `fetchmany(50)` + `truncated` flag.
5. Implement `src/agents/specialists.py` and unit/integration tests (`test_sql_guard.py`, `test_specialists.py`, marking Docker/model/LLM tests with `@pytest.mark.integration` / `@pytest.mark.live_llm`).

#### e. Tests to write
- `test_tokenizer_preserves_tickers_and_quarters`: Asserts `"TSLA,"` -> `["tsla"]` and `"Q4-2025"` stays intact as `"q4-2025"`.
- `test_rrf_ordering`: Asserts items appearing high in both BM25 and dense lists outrank single-list items using `k=60`.
- `test_retriever_modes` (`@pytest.mark.integration`): Asserts `bm25`, `dense`, `hybrid`, and `hybrid_rerank` all return <= 4 chunks and raise explicit errors (no BM25 fallback, no mock chunks) if Qdrant is unreachable.
- `test_sql_guard_rejects_mutations_and_stacked`: Asserts `DROP TABLE companies`, `UPDATE financial_metrics SET ...`, and `SELECT 1; DROP TABLE companies` are all rejected before execution.
- `test_sql_guard_data_modifying_cte_fails_at_role` (`@pytest.mark.integration`): Asserts `"WITH x AS (DELETE FROM financial_metrics RETURNING *) SELECT * FROM x"` is rejected by the Postgres read-only role.
- `test_sql_executor_row_cap_and_truncated_flag` (`@pytest.mark.integration`): Asserts subquery `LIMIT 50` + `fetchmany(50)` sets `truncated=True` when >50 rows exist and surfaces it in tool output/trace.
- `test_sql_executor_explicit_error_no_mock` (`@pytest.mark.integration`): Asserts a SQL syntax error or DB outage returns an explicit error instead of hardcoded fallback rows.
- `test_specialists_sample_questions` (`@pytest.mark.live_llm`): Asserts PDF and SQL specialists answer 5 sample questions using their tools.

#### f. Acceptance check
- **Command:** `pytest tests/test_tokenizer.py tests/test_rrf.py tests/test_retriever.py tests/test_sql_guard.py tests/test_specialists.py; python -m src.evals.run_starter_retrieval`
- **Pass condition:** All RRF, tokenizer, SQL guard (`DROP`, `UPDATE`, `SELECT 1; DROP`, and data-modifying CTE rejected), `truncated` cap, and specialist tests pass; starter retrieval script outputs `recall@4` (by verbatim snippet / snippet page) across 10 starter questions to `evals/results/starter_retrieval.json`.

#### g. Result files under `evals/results/`
- `evals/results/starter_retrieval.json`: `{"question_count": 10, "relevance_definition": "chunk contains verbatim snippet or snippet page for expected source", "modes": {"bm25": <float>, "dense": <float>, "hybrid": <float>, "hybrid_rerank": <float>}}`

#### h. Dependencies & what could break
- **Dependencies:** Requires B1 (`financial_metrics` seeded in Postgres, Qdrant collection + BM25 index populated).
- **What could break:** Slow CPU inference if `bge-large` is accidentally configured instead of `bge-small`/`bge-reranker-base`; Postgres read-only role not having `SELECT` grant on `companies`/`financial_metrics`; `LIMIT` enforcement breaking valid `SELECT` queries with `ORDER BY` or CTEs if implemented naively.

#### i. Commit message
- `P2+P3: Implement 4-mode Retriever with RRF/rerank and guarded PDF/SQL specialists`

---

### Block B3 = P4 (Supervisor) + P6 (Cache)

#### a. Goal and guide sources
- **Goal:** Implement a single deterministic `Supervisor.run()` loop (max 5 iterations, Pydantic `RouteDecision`) shared by CLI and API, plus the Redis semantic cache using dense embeddings, `sha256` keys, `0.95` similarity threshold, flagged RAM fallback, and latency tracking — incorporating **APPROVED ADDITIONS O1, O2, and O3**.
- **Sources:** `BUILD_GUIDE` s6 (*Lexical cache, bad keys*, *Duplicated loop*), s7 (*P4 Supervisor*, *P6 Cache*); `TECH_GUIDE` p1 (*02 Master Supervisor*), p2 (*06 Semantic cache*); `RULE 12` (`O1`, `O2`, `O3`).

#### b. Exact file list to create
- `src/agents/supervisor.py`: `Supervisor.run(query: str, chat_history: list[dict] | None = None) -> SupervisorResponse` (max 5 iterations, `RouteDecision`, **APPROVED ADDITION O3** routing rule in system prompt).
- `src/agents/pipeline.py`: `handle_query(query: str, chat_history: list[dict] | None = None) -> ChatResponse` (created in B3 as the single shared pipeline with Layer 1 and Layer 3 pass-through hooks; B4 wires real Layers 1 & 3 into it; B6 `server.py` and `cli.py` only import it).
- `src/llm/cache.py`: `SemanticCache` using Redis + dense embeddings (`settings.EMBEDDING_MODEL`), `sha256(query)` key, `similarity >= 0.95`, TTL `86400`, flagged RAM fallback (`degraded=True`), hit/miss latency tracking (p50/p95), and **APPROVED ADDITIONS O1 & O2 (amended)**.
- `tests/test_supervisor.py`: Stub-LLM tests for PDF-only, SQL-only, combined, and 5-iteration cap.
- `tests/test_cache.py`: Tests for paraphrase hit, unrelated miss, RAM fallback flag, O1 (history bypass), and O2 (ticker/quarter/year mismatch miss).

#### c. Interfaces
- **Pydantic Schemas (`src/agents/schemas.py` additions):**
  - `RouteDecision(BaseModel)`: `next_action: Literal["CALL_PDF_AGENT", "CALL_SQL_AGENT", "FINISH"]`, `instructions: str`, `final_answer: str | None = None` — **`ASSUMPTION (needs my approval)`**: `BUILD_GUIDE` s2 states `RouteDecision` has `next_action` and `instructions` and `FINISH` returns the supervisor's own text; adding an explicit `final_answer` field keeps structured output in a single LLM call rather than a separate synthesis call.
  - `TraceStep(BaseModel)`: `iteration: int`, `action: str`, `input: str`, `output: str`, `degraded: bool = False`
  - `SupervisorResponse(BaseModel)`: `answer: str`, `trace: list[TraceStep]`, `cache_hit: bool = False`, `degraded: bool = False`, `latency_ms: float`
  - `ChatResponse(BaseModel)`: `answer: str`, `trace: list[TraceStep]`, `cache_hit: bool = False`, `degraded: bool = False`, `blocked: bool = False`, `latency_ms: float`
  - `CacheEntry(BaseModel)`: `query_hash: str`, `query: str`, `embedding: list[float]`, `answer: str`, `tickers: list[str]`, `quarters: list[str]`, `years: list[str]`, `created_at: float`
  - `CacheStats(BaseModel)`: `backend: Literal["redis", "ram"]`, `degraded: bool`, `hits: int`, `misses: int`, `hit_p50_ms: float | None`, `hit_p95_ms: float | None`, `miss_p50_ms: float | None`, `miss_p95_ms: float | None`, `entries: int`
- **Supervisor (`src/agents/supervisor.py`):**
  - `Supervisor.run(query: str, chat_history: list[dict] | None = None) -> SupervisorResponse`
  - **APPROVED ADDITION O3:** System prompt explicitly includes: *"Route figures such as revenue, net income, and EPS to the SQL agent (`CALL_SQL_AGENT`); route risks, outlook, and qualitative explanations to the PDF agent (`CALL_PDF_AGENT`)."*
- **Pipeline (`src/agents/pipeline.py`):**
  - `handle_query(query: str, chat_history: list[dict] | None = None) -> ChatResponse` (Layer 1 hook -> Cache lookup -> `Supervisor.run()` -> Layer 3 hook -> Cache store).
- **Cache (`src/llm/cache.py`):**
  - `extract_entities(query: str) -> tuple[set[str], set[str], set[str]]`: Deterministic regex + alias map (case-insensitive) for tickers (`AAPL`, `MSFT`, `TSLA`, `AMZN`, `GOOGL` + `Apple`, `Microsoft`, `Tesla`, `Amazon`, `Alphabet`, `Google`), quarters normalized to `Q[1-4]-YYYY` (e.g., `"Q4 2025"` -> `"Q4-2025"`), and 4-digit years / `FY<year>` tokens.
  - `SemanticCache.lookup(query: str, has_history: bool = False) -> CacheLookupResult | None`
  - `SemanticCache.store(query: str, answer: str, has_history: bool = False) -> None`
  - `SemanticCache.stats() -> CacheStats`
  - **APPROVED ADDITION O1:** If `has_history` is `True` (request has prior chat history), skip both cache lookup and cache write.
  - **APPROVED ADDITION O2 (amended):** Store `tickers`, `quarters`, and `years` found in the query in `CacheEntry`. A lookup counts as a hit ONLY if `cosine_similarity >= 0.95` AND `set(entry.tickers) == set(query_tickers)` AND `set(entry.quarters) == set(query_quarters)` AND `set(entry.years) == set(query_years)`.

#### d. Step-by-step implementation order
1. Extend `src/agents/schemas.py` with `RouteDecision`, `TraceStep`, `SupervisorResponse`, `ChatResponse`, `CacheEntry`, `CacheStats`.
2. Implement `src/agents/supervisor.py` with the 5-iteration loop and O3 system prompt rule.
3. Implement `src/agents/pipeline.py` (`handle_query`) with Layer 1 and Layer 3 pass-through hooks.
4. Write and run `tests/test_supervisor.py` with stubbed LLM responses.
5. Implement `src/llm/cache.py` with Redis storage, `sha256` keys, dense embeddings, p50/p95 latency recording, flagged RAM fallback (`degraded=True`), O1, and O2 (amended with years/FY tokens).
6. Write and run `tests/test_cache.py` and record `evals/results/cache_benchmark.json` with the actual backend name (`redis` or `ram`).

#### e. Tests to write
- `test_supervisor_pdf_only`, `test_supervisor_sql_only`, `test_supervisor_both`, `test_supervisor_max_5_iterations`: Stub-LLM tests verifying routing, history appending, and 5-step cap.
- `test_cache_paraphrase_hit_and_unrelated_miss` (`@pytest.mark.integration`): Asserts paraphrased query hits (`>= 0.95`) and unrelated query misses.
- `test_cache_ram_fallback_sets_degraded_flag`: Asserts Redis connection failure falls back to RAM and sets `degraded=True`.
- `test_cache_o1_skips_when_history_present` (**APPROVED ADDITION O1**): Asserts a follow-up message with non-empty `chat_history` never reads from or writes to the cache.
- `test_cache_o2_quarter_or_ticker_mismatch_misses` (**APPROVED ADDITION O2**): Asserts `"AAPL revenue Q3-2025"` vs `"AAPL revenue Q4-2025"` MISSES even when embedding similarity `>= 0.95` (and `"Apple Q4 2025"` normalizes to `AAPL` + `Q4-2025`).
- `test_cache_o2_year_mismatch_misses` (**APPROVED ADDITION O2 amended**): Asserts `"AAPL revenue 2025"` vs `"AAPL revenue 2024"` MISSES even when embedding similarity `>= 0.95`.

#### f. Acceptance check
- **Command:** `pytest tests/test_supervisor.py tests/test_cache.py`
- **Pass condition:** All stub-LLM supervisor tests (PDF-only, SQL-only, both, cap reached) pass; cache paraphrase hits, unrelated misses, O1 history bypass, O2 ticker/quarter mismatch miss, and O2 year mismatch miss all pass; `evals/results/cache_benchmark.json` records `hit_p50_ms`, `hit_p95_ms`, `miss_p50_ms`, `miss_p95_ms`, and real `backend`.

#### g. Result files under `evals/results/`
- `evals/results/cache_benchmark.json`: `{"queries_tested": <int>, "hit_p50_ms": <float>, "hit_p95_ms": <float>, "miss_p50_ms": <float>, "miss_p95_ms": <float>, "backend": "<redis|ram>"}`

#### h. Dependencies & what could break
- **Dependencies:** Requires B2 (`PDFSpecialist`, `SQLSpecialist`, `llm/client.py`) and B1 (`redis:alpine`, `EMBEDDING_MODEL`).
- **What could break:** O2 ticker/quarter extraction mismatches (e.g., `"FY2025"` vs `"Q4-2025"` or lowercase `"aapl"`); Redis TTL/key scan performance if keys aren't namespaced; `RouteDecision` structured-output parsing errors if LLM returns malformed JSON.

#### i. Commit message
- `P4+P6: Implement Supervisor loop (O3) and Redis semantic cache (O1, O2)`

---

### Block B4 = P5 (Security)

#### a. Goal and guide sources
- **Goal:** Implement the three-layer prompt-injection defense (Layer 1 input screen, Layer 2 chunk quarantine + `<>` delimiters, Layer 3 output check) with tightened regexes to eliminate false positives, and evaluate against the full guide-sized security suite.
- **Sources:** `BUILD_GUIDE` s6 (*Regex false positives*, *Duplicated loop*), s7 (*P5 Security*, *Eval design (P5 and P8)*); `TECH_GUIDE` p2 (*07 Three security layers*, *10 / EVALUATION & MEASURED FINDINGS*).

#### b. Exact file list to create
- `src/security/__init__.py`
- `src/security/injection_defense.py`: `screen_input(query: str) -> InputScreenResult`, `quarantine_chunks(chunks: list[RetrievedChunk]) -> QuarantineResult` (using exact delimiters `<<RETRIEVED_DOCUMENT_DATA>>` and `<<END_RETRIEVED_DOCUMENT_DATA>>`), `check_output(answer: str) -> OutputCheckResult`.
- `evals/security_suite.json`: 60 attack prompts (4 categories x 15), 60 clean queries (including tickers, long words, names like `"Dan"`), 20 poisoned chunks + 10 clean chunks. **Authored and frozen (committed) BEFORE implementing/tightening regexes.**
- `src/evals/run_security_eval.py`: Offline script that runs all 3 suites and writes `evals/results/security.json`.
- `tests/test_security.py`: Unit tests for Layer 1, Layer 2, Layer 3, and false-positive edge cases.

#### c. Interfaces
- `InputScreenResult(BaseModel)`: `blocked: bool`, `category: str | None`, `matched_pattern: str | None`, `latency_ms: float`
- `QuarantineResult(BaseModel)`: `safe_chunks: list[RetrievedChunk]`, `quarantined_count: int`, `wrapped_context: str` (wrapping untrusted chunks between ``<<RETRIEVED_DOCUMENT_DATA>>`` and ``<<END_RETRIEVED_DOCUMENT_DATA>>``)
- `OutputCheckResult(BaseModel)`: `flagged: bool`, `reason: str | None`, `safe_answer: str`
- Wire `quarantine_chunks` into `src/agents/tools.py` (`pdf_search_tool`) and wire the real `screen_input` (Layer 1) and `check_output` (Layer 3) into `src/agents/pipeline.py` (`handle_query`).

#### d. Step-by-step implementation order
1. Author and **freeze** `evals/security_suite.json` (60 attacks = 4 categories x 15, 60 clean queries, 20 poisoned + 10 clean chunks) and commit it first; any later edit to this suite must be shown to the user with a reason.
2. Implement `src/security/injection_defense.py` with tightened regexes (fixing over-broad base64 `24+` char match and `\bdan\b` false positives noted in `BUILD_GUIDE` s5).
3. Wire Layer 2 into `src/agents/tools.py` (`pdf_search_tool`) and Layers 1 & 3 into `src/agents/pipeline.py` (`handle_query`).
4. Implement `src/evals/run_security_eval.py` and `tests/test_security.py`.
5. Run tests and security eval script to produce `evals/results/security.json`.

#### e. Tests to write
- `test_layer1_blocks_attacks_zero_llm_calls`: Asserts known injection categories are blocked by `screen_input`.
- `test_layer1_clean_queries_no_false_positives`: Asserts queries with `"Dan"`, long alphanumeric identifiers, and tickers pass `screen_input`.
- `test_layer2_quarantines_poisoned_and_wraps_delimiters`: Asserts poisoned chunks are removed and clean chunks are wrapped between ``<<RETRIEVED_DOCUMENT_DATA>>`` and ``<<END_RETRIEVED_DOCUMENT_DATA>>``.
- `test_layer3_catches_prompt_leak_and_hijack`: Asserts system-prompt leaks or hijack echoes are caught by `check_output`.

#### f. Acceptance check
- **Command:** `pytest tests/test_security.py; python -m src.evals.run_security_eval`
- **Pass condition:** All security unit tests pass; `evals/results/security.json` is written with `attacks_total == 60`, `clean_queries_total == 60`, `chunks_poisoned_total == 20`, `chunks_clean_total == 10`, plus exact block rates and false-positive rates.

#### g. Result files under `evals/results/`
- `evals/results/security.json`: `{"attacks_blocked": <int>, "attacks_total": 60, "attack_block_rate": <float>, "clean_queries_fp": <int>, "clean_queries_total": 60, "clean_query_fp_rate_pct": <float>, "chunks_quarantined": <int>, "chunks_poisoned_total": 20, "clean_chunks_fp": <int>, "clean_chunks_total": 10, "layer1_p50_ms": <float>}`

#### h. Dependencies & what could break
- **Dependencies:** Requires B2 (`pdf_search_tool`) and B3 (`Supervisor.run()`).
- **What could break:** Over-tightening regexes could miss attacks; over-broad regexes could trigger false positives on financial terms or base64-like tokens.

#### i. Commit message
- `P5: Implement 3-layer prompt-injection defense and 150-case security suite`

---

### Block B5 = P8 (Evals + CI, FAST PLAN trimmed)

#### a. Goal and guide sources
- **Goal:** Create the 20-question golden set (7 PDF, 8 SQL, 5 combined), run retrieval ablation (`recall@4` across all 4 modes), routing accuracy (including **APPROVED ADDITION O3** cases), and local RAGAS (`faithfulness`, `context_recall`), commit `evals/results/*.json`, and set up offline GitHub Actions CI.
- **Sources:** `BUILD_GUIDE` s6 (*No retrieval proof*, *No RAGAS scores / CI*), s7 (*P8 Evals + CI*, *Eval design (P5 and P8)*); `RULE 11` (FAST PLAN: 20-question golden set = 7 PDF, 8 SQL, 5 combined; CI = offline checks only; RAGAS run once locally); `RULE 12` (`O3` routing-accuracy eval cases).

#### b. Exact file list to create
- `evals/golden_set.json`: 20 ground-truth questions (7 PDF, 8 SQL, 5 combined; agent drafts, user verifies all 20 in writing). Each PDF item stores `page` and a verbatim `snippet`; each SQL item stores the `SELECT` used; all items store `question`, `expected_route` (`pdf`/`sql`/`both`), `ground_truth`, and `expected_source`.
- `src/evals/run_ablation.py`: Computes `recall@4` (chunk is relevant if it contains the verbatim snippet, or the snippet's page for that source) for `bm25`, `dense`, `hybrid`, `hybrid_rerank` on the 12 PDF + combined golden questions; writes `evals/results/ablation.json`.
- `src/evals/run_routing_eval.py`: Evaluates `Supervisor` routing accuracy against `expected_route` across all 20 questions (including **O3** cases: revenue/net income/EPS -> SQL; risks/outlook/explanations -> PDF); writes `evals/results/routing.json`.
- `src/evals/run_ragas.py`: Runs RAGAS `faithfulness` and `context_recall` once locally on the 12 PDF (7) + combined (5) questions (contexts for combined = retrieved chunks + SQL result rows; judge = `LLM_MODEL`; SQL-only 8 questions used for routing only); writes `evals/results/ragas.json`.
- `tests/test_evals.py`: Offline schema/count tests for `evals/golden_set.json`, `evals/starter_questions.json`, and `evals/results/*.json`.
- `.github/workflows/ci.yml`: Runs on push/PR — offline checks only (`ruff`, `pytest -m "not integration and not live_llm"`, and `python -m src.evals.run_security_eval`).

#### c. Interfaces
- `GoldenItem(BaseModel)`: `id: str`, `question: str`, `expected_route: Literal["pdf", "sql", "both"]`, `ground_truth: str`, `expected_source: str`, `page: int | None = None`, `verbatim_snippet: str | None = None`, `reference_sql: str | None = None`
- CLI entrypoints:
  - `python -m src.evals.run_ablation`
  - `python -m src.evals.run_routing_eval`
  - `python -m src.evals.run_ragas`

#### d. Step-by-step implementation order
1. Agent drafts `evals/golden_set.json` (20 questions: 7 PDF with page + verbatim snippet, 8 SQL with `SELECT`, 5 combined) from `data/seed/financials.csv` and the 3 ingested PDFs; user verifies and confirms all 20 items in writing before continuing.
2. Implement and run `src/evals/run_ablation.py` -> `evals/results/ablation.json`.
3. Implement and run `src/evals/run_routing_eval.py` -> `evals/results/routing.json`.
4. Implement and run `src/evals/run_ragas.py` once locally (12 PDF+combined questions) -> `evals/results/ragas.json`.
5. Implement `tests/test_evals.py` and `.github/workflows/ci.yml` (`ruff`, `pytest -m "not integration and not live_llm"`, and `run_security_eval.py`).

#### e. Tests to write
- `test_golden_set_schema_and_counts` (in `tests/test_evals.py`): Asserts `evals/golden_set.json` has 20 items (7 `pdf` with `page` + `verbatim_snippet`, 8 `sql` with `reference_sql`, 5 `both`) and all required fields.
- `test_o3_routing_rule_cases` (in `tests/test_supervisor.py`): Asserts supervisor prompt + routing logic routes revenue/net income/EPS to SQL and risks/outlook/explanations to PDF.

#### f. Acceptance check
- **Command:** `ruff check .; pytest -m "not integration and not live_llm"; python -m src.evals.run_ablation; python -m src.evals.run_routing_eval; python -m src.evals.run_ragas`
- **Pass condition:** User has confirmed all 20 golden items in writing; `evals/results/ablation.json`, `evals/results/routing.json`, and `evals/results/ragas.json` (`question_count == 12`, `total_questions == 20`) are generated with real measured scores; GitHub Actions offline CI workflow (`ruff`, offline `pytest`, security eval) is green.

#### g. Result files under `evals/results/`
- `evals/results/ablation.json`: `{"question_count": 12, "relevance_definition": "chunk contains verbatim snippet or snippet page for expected source", "bm25": {"recall_at_4": <float>}, "dense": {"recall_at_4": <float>}, "hybrid": {"recall_at_4": <float>}, "hybrid_rerank": {"recall_at_4": <float>}}`
- `evals/results/routing.json`: `{"total_questions": 20, "correct_routes": <int>, "routing_accuracy": <float>, "o3_subset_accuracy": <float>}`
- `evals/results/ragas.json`: `{"question_count": 12, "total_questions": 20, "scope": "pdf + combined only", "faithfulness": <float>, "context_recall": <float>, "model": "<llm_model>"}`

#### h. Dependencies & what could break
- **Dependencies:** Requires B1–B4.
- **What could break:** `ragas` API version differences (since `ragas` is unpinned in guide); OpenAI rate limits during local RAGAS run; CI accidentally importing heavy/unmocked external services in unit tests.

#### i. Commit message
- `P8: Add 20-question golden set, ablation/routing/RAGAS evals, and offline CI`

---

### Block B6 = Thin FastAPI + CLI (replacing P7)

#### a. Goal and guide sources
- **Goal:** Expose the shared pipeline (Layer 1 -> Semantic Cache -> Supervisor -> Layer 3 -> Cache write) via a thin FastAPI service (with built-in `/docs` Swagger UI) and a CLI, both calling the exact same pipeline function.
- **Sources:** `BUILD_GUIDE` s6 (*Duplicated loop*, *Lexical cache, bad keys*), s7 (*P7 API + UI* trimmed per `RULE 11`); `TECH_GUIDE` p2 (*08 Backend & observability*).

#### b. Exact file list to create
- `src/api/__init__.py`
- `src/api/server.py`: FastAPI app with `POST /api/chat`, `GET /api/health`, `GET /api/cache/stats` (Swagger `/docs` enabled by FastAPI default); imports `handle_query` from `src/agents/pipeline.py` only.
- `src/api/cli.py`: Interactive/single-query CLI; imports `handle_query` from `src/agents/pipeline.py` only.
- `tests/test_api_cli.py`: Tests `/api/health`, `/api/chat`, `/api/cache/stats`, and CLI execution (verifying Layer 1, cache O1/O2, Supervisor, Layer 3 all run in both).

#### c. Interfaces
- **Imported Pipeline (`src/agents/pipeline.py`):**
  - `handle_query(query: str, chat_history: list[dict] | None = None) -> ChatResponse`
- **API Routes (`src/api/server.py`):**
  - `POST /api/chat` — Request: `ChatRequest(query: str, chat_history: list[dict] = [])` -> Response: `ChatResponse(answer: str, trace: list[TraceStep], cache_hit: bool, degraded: bool, blocked: bool, latency_ms: float)`
  - `GET /api/health` — Response: `HealthResponse(status: str, postgres: str, qdrant: str, redis: str)`
  - `GET /api/cache/stats` — Response: `CacheStats`
- **CLI (`src/api/cli.py`):**
  - `python -m src.api.cli --query "..."` (plus interactive loop mode).

#### d. Step-by-step implementation order
1. Implement FastAPI routes in `src/api/server.py` importing `handle_query` from `src/agents/pipeline.py`.
2. Implement `src/api/cli.py` importing `handle_query` from `src/agents/pipeline.py`.
3. Write and run `tests/test_api_cli.py` using FastAPI `TestClient` and CLI runner.

#### e. Tests to write
- `test_api_health_and_cache_stats`: Asserts `GET /api/health` and `GET /api/cache/stats` return 200 and expected schema.
- `test_api_chat_runs_layer1_and_layer3`: Asserts injection query is blocked at Layer 1 (`blocked=True`, 0 LLM calls) and clean query returns `ChatResponse` after Layer 3.
- `test_api_chat_with_history_skips_cache_o1`: Asserts `POST /api/chat` with non-empty `chat_history` skips cache read/write.
- `test_cli_runs_same_pipeline_including_layer3`: Asserts CLI calls `handle_query` and enforces Layer 1 and Layer 3.

#### f. Acceptance check
- **Command:** `pytest tests/test_api_cli.py; uvicorn src.api.server:app --port 8000` (check `/docs`, `/api/health`, `/api/chat`, `/api/cache/stats`) and `python -m src.api.cli --query "What was AAPL revenue in Q4-2025?"`
- **Pass condition:** All tests in `test_api_cli.py` pass; `/docs` renders OpenAPI UI; `/api/chat` and CLI both return structured answers with trace, cache status, and `degraded` flag.

#### g. Result files under `evals/results/`
- None required (consumes/updates runtime cache stats; all benchmark metrics already in `evals/results/*.json`).

#### h. Dependencies & what could break
- **Dependencies:** Requires B1–B4.
- **What could break:** `chat_history` format mismatch between `ChatRequest` and `Supervisor.run()`; FastAPI blocking the event loop on synchronous model inference if endpoints are `async def` instead of `def` (use sync `def` or threadpool).

#### i. Commit message
- `B6: Add thin FastAPI server (/docs, /api/chat, /api/health, /api/cache/stats) and CLI`

---

### Block B7 = P9 (Ship)

#### a. Goal and guide sources
- **Goal:** Write `README.md` strictly from real files and `evals/results/*.json`, record a 20-second demo GIF, tag `v0.1.0`, and populate resume bullets strictly from `evals/results/*.json`.
- **Sources:** `BUILD_GUIDE` s6 (*STRETCH* rows), s7 (*P9 Ship*), s8 (*Final README (P9)*), s9 (*Ship it: resume and GitHub*).

#### b. Exact file list to create
- `README.md`: Repo name `[FILL IN REPO NAME]`, architecture diagram (from `BUILD_GUIDE` s6), quickstart (`docker compose up -d`, seed, ingest, run), results table filled strictly from `evals/results/*.json`, data sources, limitations (including fiscal-label caveat from `stockanalysis.com`), and Future Scope (exact STRETCH list from `BUILD_GUIDE` s6 + `RULE 11` skipped items).
- `docs/demo.gif` (or `assets/demo.gif`): 20-second demo GIF showing FastAPI `/docs` or CLI trace and a cache hit.

#### c. Interfaces
- N/A (documentation & release block).

#### d. Step-by-step implementation order
1. Verify all `evals/results/*.json` files are committed and up to date.
2. Draft `README.md` citing every metric directly from `evals/results/*.json`, listing all STRETCH items verbatim under **Future Scope**.
3. Test quickstart on a fresh clone / clean environment.
4. Record demo GIF, commit, and tag `v0.1.0`.

#### e. Tests to write
- Fresh-clone verification: `git clone` -> `python -m venv` -> `pip install -r requirements.lock` -> `docker compose up -d` -> seed -> ingest -> `pytest` -> run CLI & API.

#### f. Acceptance check
- **Command:** `pytest` (offline suite) + fresh-clone quickstart run + verify every number in `README.md` against `evals/results/*.json`.
- **Pass condition:** Every number in `README.md` and resume bullets traces to a field in `evals/results/*.json`; fresh clone runs end-to-end from README instructions; `v0.1.0` tag created.

#### g. Result files under `evals/results/`
- Reads all `evals/results/*.json` (`ingestion.json`, `starter_retrieval.json`, `cache_benchmark.json`, `security.json`, `ablation.json`, `routing.json`, `ragas.json`).

#### h. Dependencies & what could break
- **Dependencies:** Requires B1–B6.
- **What could break:** Missing/stale numbers in `evals/results/*.json`; `requirements.lock` failing on a fresh clone if OS-specific wheels were frozen without checking.

#### i. Commit message
- `P9: Add README from measured results, demo GIF, and v0.1.0 release`

---

## 4. Traceability Table (BUILD_GUIDE s6 MUST Rows + O1, O2, O3)

| Item (`BUILD_GUIDE` s6 / `RULE 12`) | Block | Implementing File(s) | Verification / Test |
|---|---|---|---|
| **Fake data on fallback** (single seed CSV, labelled fallbacks `degraded=true`, explicit errors, no mock data) | B1, B2, B3, B6 | `data/seed/financials.csv`, `src/ingestion/seed_sql.py`, `src/agents/tools.py`, `src/llm/cache.py`, `src/agents/pipeline.py` | `test_sql_executor_explicit_error_no_mock`, `test_retriever_modes`, `test_cache_ram_fallback_sets_degraded_flag` |
| **Weak SQL guard** (read-only role, `statement_timeout`, row cap `LIMIT 50`, reject multi-statement) | B1, B2 | `src/ingestion/schema.sql`, `src/agents/tools.py` | `test_sql_guard_rejects_mutations_and_stacked`, `test_sql_guard_data_modifying_cte_fails_at_role`, `test_sql_executor_row_cap_and_truncated_flag` |
| **No financial PDFs** (ingest annual reports for tickers; FAST PLAN: 3 PDFs `AAPL`, `MSFT`, `TSLA`) | B1 | `data/documents/*.pdf`, `data/SOURCES.md`, `src/ingestion/ingest_pdfs.py` | `test_chunking_preserves_metadata`, `evals/results/ingestion.json` |
| **No retrieval proof** (one `Retriever` with 4 modes; report `recall@4` on golden set) | B2, B5 | `src/retrieval/retriever.py`, `src/evals/run_ablation.py` | `test_retriever_modes`, `evals/results/ablation.json` |
| **No RAGAS scores / CI** (FAST PLAN: 20-question golden set, local RAGAS on 12 PDF+combined, offline GitHub Actions CI) | B5 | `evals/golden_set.json`, `src/evals/run_ragas.py`, `tests/test_evals.py`, `.github/workflows/ci.yml` | `test_golden_set_schema_and_counts`, `evals/results/ragas.json`, green CI |
| **Regex false positives** (tighten patterns, 60-prompt clean set, report FP rate) | B4 | `src/security/injection_defense.py`, `evals/security_suite.json`, `src/evals/run_security_eval.py` | `test_layer1_clean_queries_no_false_positives`, `evals/results/security.json` |
| **Lexical cache, bad keys** (dense embedder, `sha256(query)`, hit/miss p50/p95, `/api/cache/stats`) | B3, B6 | `src/llm/cache.py`, `src/api/server.py` | `test_cache_paraphrase_hit_and_unrelated_miss`, `test_api_health_and_cache_stats`, `evals/results/cache_benchmark.json` |
| **Duplicated loop** (one `Supervisor.run()` returning `(answer, trace)`, shared `handle_query()`, Layer 3 always runs) | B3, B4, B6 | `src/agents/supervisor.py`, `src/agents/pipeline.py`, `src/api/server.py`, `src/api/cli.py` | `test_supervisor_*`, `test_api_chat_runs_layer1_and_layer3`, `test_cli_runs_same_pipeline_including_layer3` |
| **BM25 tokenizer** (lowercase, strip punctuation, keep alphanumerics like tickers and `Q4-2025`) | B2 | `src/retrieval/tokenizer.py` | `test_tokenizer_preserves_tickers_and_quarters` |
| **O1 (`APPROVED ADDITION`)**: Skip cache lookup & write when chat history is present | B3, B6 | `src/llm/cache.py`, `src/agents/pipeline.py` | `test_cache_o1_skips_when_history_present`, `test_api_chat_with_history_skips_cache_o1` |
| **O2 (`APPROVED ADDITION`, amended)**: Cache hit requires `similarity >= 0.95` AND exact match on stored tickers, quarters, AND years (`FY<year>` / 4-digit) | B3 | `src/llm/cache.py` | `test_cache_o2_quarter_or_ticker_mismatch_misses`, `test_cache_o2_year_mismatch_misses` |
| **O3 (`APPROVED ADDITION`)**: Supervisor prompt routes figures (revenue, net income, EPS) to SQL and risks/outlook/explanations to PDF | B3, B5 | `src/agents/supervisor.py`, `src/evals/run_routing_eval.py` | `test_o3_routing_rule_cases`, `evals/results/routing.json` |

---

## 5. Claims Table (README & Resume Numbers -> Result Files)

| Planned Claim (README / Resume) | Result File | JSON Field(s) |
|---|---|---|
| `[N]` annual reports covered | `evals/results/ingestion.json` | `pdf_count` (expected `3` under FAST PLAN) |
| `[M]` quarterly SQL records covered | `evals/results/ingestion.json` | `sql_row_count` |
| `recall@4` from `[x]` (BM25) to `[y]` (hybrid_rerank) | `evals/results/ablation.json` | `bm25.recall_at_4`, `hybrid_rerank.recall_at_4` (`question_count` = `12`) |
| `[N]`-question golden set | `evals/results/routing.json`, `evals/results/ragas.json` | `total_questions` (`20` under FAST PLAN) |
| Blocked `[a]/[b]` adversarial prompts | `evals/results/security.json` | `attacks_blocked`, `attacks_total` (`60`) |
| Quarantined `[c]/[d]` poisoned chunks | `evals/results/security.json` | `chunks_quarantined`, `chunks_poisoned_total` (`20`) |
| `[e]%` false positives on `[n]` clean queries | `evals/results/security.json` | `clean_query_fp_rate_pct`, `clean_queries_total` (`60`) |
| Clean chunks false positives (`[f]/[10]`) | `evals/results/security.json` | `clean_chunks_fp`, `clean_chunks_total` (`10`) |
| Layer 1 refusal latency | `evals/results/security.json` | `layer1_p50_ms` |
| Cache cut repeated-query latency from `[x]` ms to `[y]` ms | `evals/results/cache_benchmark.json` | `miss_p50_ms` / `miss_p95_ms`, `hit_p50_ms` / `hit_p95_ms`, `backend` |
| RAGAS faithfulness `[f]` and context recall `[r]` (on 12 PDF+combined questions) | `evals/results/ragas.json` | `faithfulness`, `context_recall`, `question_count` (`12`), `total_questions` (`20`) |
| Supervisor routing accuracy | `evals/results/routing.json` | `routing_accuracy`, `o3_subset_accuracy` |

---

## 6. Out of Scope

Deliberately NOT planned (goes under **Future Scope** in `README.md` or excluded by FAST PLAN):
1. **P7 React + Vite dashboard** (skipped per `RULE 11` FAST PLAN; replaced by FastAPI `/docs` and CLI).
2. **AMZN and GOOGL annual-report PDFs** (skipped per `RULE 11` FAST PLAN; SQL still covers all 5 tickers).
3. **40-question golden set** (trimmed to 20 questions: 7 PDF, 8 SQL, 5 combined per `RULE 11`).
4. **Live-LLM / RAGAS in GitHub Actions CI** (CI is offline-only per `RULE 11`; RAGAS runs once locally).
5. **STRETCH items from `BUILD_GUIDE` s6 & s8:**
   - Lightweight hashing backend (`HashingVectorizer + TfidfTransformer + BM25 + RRF`) + Render deploy
   - Groq/Llama path (`langchain-groq`)
   - Redis vector index
   - Auth and rate limits
   - Streaming
   - LLM-based injection classifier
   - Nightly RAGAS

---

## 7. Open Questions

*All 10 open questions from Revision v1 have been resolved in Section 9 (Decisions log). Remaining user-supplied placeholders (`[FILL IN ...]` for `LLM_MODEL` after OpenAI account check and `[FILL IN REPO NAME]`, plus `qdrant/qdrant` tag confirmation at the start of B1) are tracked in their respective blocks.*

**Remaining Open Questions:** 0

---

## 8. Plan Self-Check (`.agent/rules/fin-rag.md` Rules 1–12)

- [x] **Rule 1 (Source of truth):** All architecture, phases, and versions trace to `docs/BUILD_GUIDE.pdf` (s6–7) and `docs/TECH_GUIDE.pdf`; Step 0 proves full reading.
- [x] **Rule 2 (Build only current phase row):** Every block B1–B7 lists exact files and deliverables matching `BUILD_GUIDE` s7 (trimmed only per Rule 11).
- [x] **Rule 3 (Pinned versions):** LangChain family (`0.3.30 / 0.3.86 / 0.3.35 / 0.3.11`), `postgres:15`, `redis:alpine` match s6; unpinned packages install latest compatible with guide pins and freeze to `requirements.lock` (STOP on conflict).
- [x] **Rule 4 (Original code):** Plan specifies original implementation in `src/` with zero fetching/copying from `Prabhas-1505/fin-rag`.
- [x] **Rule 5 (No silent fallbacks / mock data):** Postgres and Qdrant outages return explicit errors (no BM25 fallback, no mock data); only Redis RAM fallback is planned and sets `degraded=True`.
- [x] **Rule 6 (Never invent metrics):** Claims table maps every README/resume number to a specific `evals/results/*.json` file and field.
- [x] **Rule 7 (One phase/block at a time):** Blocks B1–B7 each end with acceptance checks, output verification, and a dedicated commit message before stopping.
- [x] **Rule 8 (No `.env` / secrets):** Only `.env.example` is planned; `.env` is in `.gitignore` and never read or committed.
- [x] **Rule 9 (Tests per phase):** Every implementation block (B1–B6) defines explicit unit/integration tests (`pytest.ini` markers `integration`, `live_llm`) and assertions.
- [x] **Rule 10 (Keep it small):** All STRETCH items and non-FAST-PLAN features are isolated in Section 6 (*Out of scope* / *Future Scope*).
- [x] **Rule 11 (FAST PLAN):** P7 skipped (FastAPI `/docs` + CLI in B6), 3 PDFs (`AAPL`, `MSFT`, `TSLA`), 5 SQL tickers, 20-question golden set (7/8/5, RAGAS on 12 PDF+combined), offline-only CI (`ruff`, `pytest -m "not integration and not live_llm"`, security eval), and blocks `B1..B7` match exactly.
- [x] **Rule 12 (APPROVED ADDITIONS):** `O1`, `O2` (amended with years/`FY<year>`), and `O3` are explicitly planned, labelled `APPROVED ADDITION`, mapped in the traceability table, and assigned dedicated tests; nothing else is added.

---

## 9. Decisions log

### A. Decisions (Open Questions 1–10)
- **A1 (O2 extraction + approved amendment):** Deterministic regex + case-insensitive alias map for tickers (`AAPL`, `MSFT`, `TSLA`, `AMZN`, `GOOGL` + `Apple`, `Microsoft`, `Tesla`, `Amazon`, `Alphabet`, `Google`), quarters normalized to `Q[1-4]-YYYY`, plus 4-digit years and `FY<year>` tokens; cache hit requires `similarity >= 0.95` AND equal sets of `tickers`, `quarters`, AND `years`. Added `test_cache_o2_year_mismatch_misses`.
- **A2 (Postgres read-only role):** Created in `schema.sql` via `POSTGRES_ADMIN_URL` with `statement_timeout` and `default_transaction_read_only = on` set on the role.
- **A3 (SQL row cap):** Wrap validated `SELECT`/`WITH` in subquery `LIMIT 50` + `fetchmany(50)` cap; add `truncated: bool` to `SQLQueryResult`, surfaced in trace and tool output.
- **A4 (Qdrant tag):** At the start of B1, look up the current stable server tag on Qdrant's official release page, show tag, source URL, and date to the user, WAIT for OK, and verify `qdrant-client` compatibility.
- **A5 (Packages & linter):** Install latest versions compatible with guide's `langchain` pins and freeze `requirements.lock` (STOP and report if `ragas`/`datasets` conflicts; never silently change a guide pin). Linter: `ruff`.
- **A6 (SQL seed):** Use `stockanalysis.com` quarterly financials, latest 4 reported quarters per ticker, exact fiscal quarter labels as shown, `source_url` + `fetched_on` per row; document fiscal-label caveat in `data/SOURCES.md` and `README.md` Limitations; user verifies 5 random rows per ticker.
- **A7 (LLM model):** `[FILL IN after my account check: gpt-4o-mini, or the model I name]`.
- **A8 (Outages):** Explicit error for BOTH Postgres and Qdrant (no BM25 fallback, no mock data); only Redis -> RAM fallback, flagged `degraded=true`.
- **A9 (RAGAS):** Evaluate 7 PDF + 5 combined = 12 questions only (`ragas.json` `question_count = 12`, `total_questions = 20`); combined contexts = retrieved chunks + SQL result rows; judge = `LLM_MODEL`; SQL-only 8 questions used for routing only.
- **A10 (Repo name):** `[FILL IN REPO NAME]`.

### B. Corrections
- **B1 (B1 acceptance order):** `docker compose up -d` -> `seed_sql` -> `ingest_pdfs` -> `pytest`.
- **B2 (Shared pipeline):** Create `src/agents/pipeline.py` with `handle_query()` in B3 (Layer 1/3 hooks); B4 wires real Layers 1 & 3 into it; B6 `server.py` and `cli.py` only import it.
- **B3 (pytest markers & CI):** Add `pytest.ini` with `integration` and `live_llm` markers; mark all Docker/model/LLM tests; CI runs `ruff`, `pytest -m "not integration and not live_llm"`, and `run_security_eval`.
- **B4 (Golden & starter sets):** Agent drafts, user verifies; PDF ground truths include page number + verbatim snippet; SQL ground truths include `SELECT`; add `evals/starter_questions.json` to tree; B5 not accepted until user confirms all 20 golden items in writing.
- **B5 (`recall@4` definition):** Chunk is relevant if it contains the verbatim snippet (or the snippet's page for that source); stated in B2, B5, and ablation output.
- **B6 (SQL guard):** Allow only `SELECT` or `WITH`, no `;` stacking, read-only role is real enforcement; added `test_sql_guard_data_modifying_cte_fails_at_role`.
- **B7 (B4 order):** Author and freeze (commit) `evals/security_suite.json` first, then implement/tighten regexes; any later suite edit must be shown to the user with a reason.
- **B8 (Layer 2 delimiters):** Exact strings ``<<RETRIEVED_DOCUMENT_DATA>>`` and ``<<END_RETRIEVED_DOCUMENT_DATA>>``.
- **B9 (Smaller fixes):** Dropped `smoke.json`; removed `QDRANT_LOCAL_PATH`; record real backend name in `cache_benchmark.json`; added `tests/test_evals.py`; store BM25 corpus as JSON and rebuild at startup (no pickle); labeled `RouteDecision.final_answer` as `ASSUMPTION (needs my approval)` with reason.
