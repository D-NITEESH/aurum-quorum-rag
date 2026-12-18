# FIN-RAG project rules (strict)
1. Source of truth: docs/BUILD_GUIDE.pdf (sections 6-7) and docs/TECH_GUIDE.pdf. Read them first.
2. Build only what the current phase row in BUILD_GUIDE section 7 lists. No extra features,
   libraries, files, or refactors. If something seems missing, STOP and ask me.
3. Use the pinned versions in BUILD_GUIDE section 6. Do not upgrade or add dependencies silently.
4. Write original code. Never fetch or copy code from the Prabhas-1505/fin-rag repository.
5. No silent fallbacks, no hardcoded mock data. Failures must be explicit and visible in the trace.
6. Never invent metrics. Numbers in README/resume text must come from files in evals/results/.
7. Work one phase at a time: write a short plan first, implement, run the acceptance check,
   show the output, commit with message "P<n>: <title>", then STOP and wait for my approval.
8. Never read, print, or commit .env or API keys. Use .env.example only.
9. Every phase must include tests for what it adds. Do not weaken or delete tests to get green.
10. Keep it small: if a task needs more than the phase scope, list it under Future Scope in README
11. FAST PLAN: skip P7 (React); use FastAPI /docs plus the CLI. Use 3 PDFs (AAPL, MSFT, TSLA),
    SQL for all 5 tickers, a 20-question golden set, offline-only CI. Blocks: B1=P0+P1,
    B2=P2+P3, B3=P4+P6, B4=P5, B5=P8, B6=thin FastAPI+CLI, B7=P9.
12. APPROVED ADDITIONS (beyond the guide, approved by me): O1 skip cache when chat history exists;
    O2 cache hit needs similarity >= 0.95 AND identical tickers and quarters; O3 supervisor prompt
    routes figures (revenue, net income, EPS) to SQL and risks/outlook/explanations to PDF.
    Nothing else may be added.