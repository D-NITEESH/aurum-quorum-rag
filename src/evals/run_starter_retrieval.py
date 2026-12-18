"""Run recall@4 across 4 retrieval modes on evals/starter_questions.json."""

import json
from pathlib import Path

from src.agents.schemas import RetrievedChunk
from src.config import get_settings
from src.retrieval.retriever import RetrievalMode, Retriever

RELEVANCE_DEFINITION = (
    "chunk contains verbatim snippet or snippet page for expected source"
)


def is_chunk_relevant(chunk: RetrievedChunk, item: dict) -> bool:
    """Return True if chunk matches expected_source and contains snippet or snippet's page."""
    if chunk.source_id != item["expected_source"]:
        return False
    snippet = item.get("verbatim_snippet", "")
    if snippet and snippet.lower() in chunk.text.lower():
        return True
    return chunk.page == int(item["page"])


def run_starter_retrieval(
    questions_path: Path = Path("evals/starter_questions.json"),
    output_path: Path = Path("evals/results/starter_retrieval.json"),
) -> dict:
    """Evaluate recall@4 for bm25, dense, hybrid, and hybrid_rerank on starter questions."""
    items = json.loads(questions_path.read_text(encoding="utf-8"))
    retriever = Retriever(settings=get_settings())
    modes: list[RetrievalMode] = ["bm25", "dense", "hybrid", "hybrid_rerank"]

    mode_scores: dict[str, float] = {}
    for mode in modes:
        hits = 0
        for item in items:
            resp = retriever.retrieve(item["question"], mode=mode, top_k=4)
            if any(is_chunk_relevant(c, item) for c in resp.chunks):
                hits += 1
        mode_scores[mode] = round(hits / len(items), 4) if items else 0.0

    result = {
        "question_count": len(items),
        "relevance_definition": RELEVANCE_DEFINITION,
        "modes": mode_scores,
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(result, indent=2), encoding="utf-8")
    return result


if __name__ == "__main__":
    summary = run_starter_retrieval()
    print(json.dumps(summary, indent=2))
