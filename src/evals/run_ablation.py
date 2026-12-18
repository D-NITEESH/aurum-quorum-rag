"""Run recall@4 ablation across bm25, dense, hybrid, and hybrid_rerank on golden_set.json."""

import json
from pathlib import Path

from src.agents.schemas import RetrievedChunk
from src.config import get_settings
from src.retrieval.retriever import RetrievalMode, Retriever

RELEVANCE_DEFINITION = (
    "chunk contains verbatim snippet or snippet page for expected source"
)


def _pdf_source_from_expected(expected_source: str) -> str:
    for part in expected_source.split("+"):
        part = part.strip()
        if part.endswith(".pdf"):
            return part
    return expected_source


def is_chunk_relevant(chunk: RetrievedChunk, item: dict) -> bool:
    """Return True if chunk matches the PDF source and contains snippet or snippet's page."""
    pdf_source = _pdf_source_from_expected(item["expected_source"])
    if chunk.source_id != pdf_source:
        return False
    snippet = item.get("verbatim_snippet", "")
    if snippet and snippet.lower() in chunk.text.lower():
        return True
    return chunk.page == int(item["page"])


def run_ablation(
    golden_path: Path = Path("evals/golden_set.json"),
    output_path: Path = Path("evals/results/ablation.json"),
) -> dict:
    """Evaluate recall@4 across 4 retrieval modes on the 12 PDF + combined golden questions."""
    items = json.loads(golden_path.read_text(encoding="utf-8"))
    eval_items = [it for it in items if it["expected_route"] in ("pdf", "both")]

    retriever = Retriever(settings=get_settings())
    modes: list[RetrievalMode] = ["bm25", "dense", "hybrid", "hybrid_rerank"]

    scores: dict[str, dict[str, float]] = {}
    for mode in modes:
        hits = 0
        for item in eval_items:
            resp = retriever.retrieve(item["question"], mode=mode, top_k=4)
            if any(is_chunk_relevant(c, item) for c in resp.chunks):
                hits += 1
        scores[mode] = {
            "recall_at_4": round(hits / len(eval_items), 4) if eval_items else 0.0
        }

    result = {
        "question_count": len(eval_items),
        "relevance_definition": RELEVANCE_DEFINITION,
        **scores,
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(result, indent=2), encoding="utf-8")
    return result


if __name__ == "__main__":
    summary = run_ablation()
    print(json.dumps(summary, indent=2))
