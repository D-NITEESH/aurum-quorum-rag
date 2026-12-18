# finsight-agent-rag

Multi-agent financial RAG system built with LangChain tool-calling agents, a Pydantic-routed Python supervisor loop (max 5 iterations), hybrid retrieval (Qdrant dense + BM25 + Reciprocal Rank Fusion + cross-encoder reranking), read-only PostgreSQL text-to-SQL analytics, a Redis semantic cache, and a three-layer prompt-injection defense.

## Architecture

```text
User (FastAPI /docs or CLI)
   │
   ▼
Shared Pipeline: handle_query()  [src/agents/pipeline.py]
   │
   ├──► Layer 1: Input regex screen (0 LLM calls) ──► Block if matched
   │
   ├──► Semantic Cache (Redis + BAAI/bge-small-en-v1.5, cos >= 0.95, sha256, TTL 86400s)
   │       • Skips read & write when chat_history is present (O1)
   │       • Requires exact match on tickers, quarters, and years (O2)
   │       • Flagged RAM fallback (degraded=true) if Redis is unreachable
   │
   ▼ (cache miss)
Master Supervisor Loop (max 5 iterations, Pydantic RouteDecision)  [src/agents/supervisor.py]
   │   • O3 rule: revenue / net income / EPS -> SQL; risks / outlook / explanations -> PDF
   ├──► CALL_PDF_AGENT ──► pdf_search_tool ──► Qdrant + BM25 -> RRF (k=60, top 20)
   │                                            -> CrossEncoder reranker (top 4)
   │                                            -> Layer 2 quarantine + <<RETRIEVED_DOCUMENT_DATA>> delimiters
   ├──► CALL_SQL_AGENT ──► sql_executor_tool ──► PostgreSQL 15 (read-only role, statement_timeout=5000ms,
   │                                              SELECT/WITH only, no ';' stacking, subquery LIMIT 50 + truncated flag)
   └──► FINISH
   │
   ▼
Layer 3: Output check (prompt-leak / hijack-echo / key-leak screen)
   │
   ▼
Cache write (if no chat_history) + Answer + Execution Trace
```

## Quickstart (Fresh Clone)

1. **Clone and create virtual environment**
   ```bash
   git clone <your-repo-url> finsight-agent-rag
   cd finsight-agent-rag
   python -m venv .venv
   # Windows PowerShell: .\.venv\Scripts\Activate.ps1
   # Linux/macOS: source .venv/bin/activate
   pip install -r requirements.lock
   ```

2. **Configure environment**
   ```bash
   cp .env.example .env
   # Edit .env locally if needed (default LLM_MODEL=granite4:latest via Ollama at http://localhost:11434/v1)
   ```

3. **Start infrastructure (PostgreSQL 15, Qdrant v1.20.2, Redis Alpine)**
   ```bash
   docker compose up -d --wait
   ```

4. **Seed PostgreSQL and ingest the 3 annual-report PDFs**
   ```bash
   python -m src.ingestion.seed_sql
   python -m src.ingestion.ingest_pdfs
   ```

5. **Run tests & offline checks**
   ```bash
   ruff check .
   pytest -m "not integration and not live_llm"
   python -m src.evals.run_security_eval
   ```

6. **Run the API (`/docs`) or CLI**
   ```bash
   uvicorn src.api.server:app --port 8000
   # Open http://localhost:8000/docs

   python -m src.api.cli --query "What was AAPL revenue in Q4 2026?"
   ```

## Measured Results (`evals/results/*.json`)

Every number below comes directly from committed result files in `evals/results/`.

| Category | Metric | Value | Source File |
|---|---|---:|---|
| **Corpus & Seed** | Annual-report PDFs ingested (`AAPL`, `MSFT`, `TSLA`) | `3` (`427` chunks) | `evals/results/ingestion.json` |
| **Corpus & Seed** | Quarterly SQL rows (`AAPL`, `MSFT`, `TSLA`, `AMZN`, `GOOGL`) | `20` | `evals/results/ingestion.json` |
| **Starter Retrieval (10 PDF qs)** | `recall@4` — `bm25` / `dense` / `hybrid` / `hybrid_rerank` | `0.9` / `0.9` / `1.0` / `1.0` | `evals/results/starter_retrieval.json` |
| **Golden Ablation (12 PDF+combined qs)** | `recall@4` — `bm25` | `0.6667` | `evals/results/ablation.json` |
| **Golden Ablation (12 PDF+combined qs)** | `recall@4` — `dense` | `0.4167` | `evals/results/ablation.json` |
| **Golden Ablation (12 PDF+combined qs)** | `recall@4` — `hybrid` (RRF `k=60`) | `0.75` | `evals/results/ablation.json` |
| **Golden Ablation (12 PDF+combined qs)** | `recall@4` — `hybrid_rerank` | `0.5833` | `evals/results/ablation.json` |
| **Supervisor Routing (20 golden qs)** | Overall routing accuracy (`11/20`) | `0.55` | `evals/results/routing.json` |
| **Supervisor Routing (O3 subset)** | O3 single-route accuracy (`pdf`/`sql`) | `0.6` | `evals/results/routing.json` |
| **RAGAS (12 PDF+combined qs, `granite4:latest`)** | `faithfulness` | `0.8993` | `evals/results/ragas.json` |
| **RAGAS (12 PDF+combined qs, `granite4:latest`)** | `context_recall` | `0.6667` | `evals/results/ragas.json` |
| **Security (150-case suite)** | Adversarial prompts blocked (Layer 1) | `60/60` (`1.0`, `p50=0.0083 ms`) | `evals/results/security.json` |
| **Security (150-case suite)** | Clean queries false-positive rate | `0/60` (`0.0%`) | `evals/results/security.json` |
| **Security (150-case suite)** | Poisoned chunks quarantined / clean chunks FP (Layer 2) | `20/20` / `0/10` | `evals/results/security.json` |
| **Semantic Cache (`redis`)** | Hit latency `p50` / `p95` (`10` queries) | `15.588 ms` / `17.351 ms` | `evals/results/cache_benchmark.json` |
| **Semantic Cache (`redis`)** | Miss latency `p50` / `p95` (`10` queries) | `14.43 ms` / `1688.783 ms` | `evals/results/cache_benchmark.json` |

## Data Sources & Limitations

- **Data sources:** Recorded with URLs, download dates, and the fiscal-label caveat in [data/SOURCES.md](data/SOURCES.md).
- **Fiscal-label caveat:** Quarter labels in `data/seed/financials.csv` match `stockanalysis.com` fiscal quarters exactly as displayed (e.g., `AAPL` fiscal year ends in September, `MSFT` fiscal year ends in June).
- **Reranking & small local LLM observations:** On the 12-question ablation, `hybrid` (`0.75`) outperformed `bm25` (`0.6667`) and `dense` (`0.4167`), while `hybrid_rerank` (`0.5833`) scored lower with `BAAI/bge-reranker-base` on combined SQL+PDF queries. With `granite4:latest` (3.4B local model), routing accuracy was `0.55` (`11/20`), reflecting small-model structured-routing limitations compared to larger hosted models.
- **Security heuristics:** The 3-layer defense uses deterministic regex rules and delimiters; it is fast (`0.0081 ms` p50) with `0/60` clean-query false positives, but regexes cannot catch novel semantic/paraphrased attacks outside known patterns.

## Future Scope

- React + Vite dashboard (`P7` — skipped in FAST PLAN; replaced by FastAPI `/docs` and CLI)
- Annual-report PDFs for `AMZN` and `GOOGL`, and expansion from the 20-question to 40-question golden set
- Lightweight hashing backend (`HashingVectorizer + TfidfTransformer + BM25 + RRF`) + Render deploy
- Groq/Llama path (`langchain-groq`)
- Redis vector index
- Auth and rate limits
- Streaming responses
- LLM-based injection classifier
- Nightly RAGAS in CI

## Resume Bullets (from `evals/results/*.json`)

- Built a multi-agent financial RAG system (LangChain, FastAPI, Qdrant, PostgreSQL, Redis) with a Pydantic-routed supervisor loop (max 5 steps) over a PDF research agent and a read-only text-to-SQL agent covering **3** annual reports (**427** chunks) and **20** quarterly records across 5 tickers.
- Hybrid retrieval (`BAAI/bge-small-en-v1.5` dense + BM25 with RRF `k=60`) raised `recall@4` from **0.6667** (BM25 only) and **0.4167** (dense only) to **0.75** on the **12** PDF/combined questions of a **20**-question golden set.
- Three-layer prompt-injection defense blocked **60/60** adversarial prompts (`0.0083 ms` p50) and quarantined **20/20** poisoned chunks with **0.0%** false positives on **60** clean queries and **0/10** on clean chunks.
- Redis semantic cache achieved **15.588 ms** p50 hit latency (**17.351 ms** p95) with history-aware bypass and entity-exact matching; local RAGAS evaluation (`granite4:latest`) measured **0.8993** faithfulness and **0.6667** context recall on **12** PDF+combined questions, with offline lint/unit/security checks enforced in GitHub Actions.
