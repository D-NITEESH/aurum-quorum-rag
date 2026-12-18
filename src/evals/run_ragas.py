"""Run RAGAS faithfulness and context_recall once locally on the 12 PDF+combined golden items."""

import json
import math
from pathlib import Path

from datasets import Dataset
from langchain_community.embeddings import HuggingFaceEmbeddings
from ragas import evaluate
from ragas.metrics import context_recall, faithfulness

from src.agents.supervisor import Supervisor
from src.agents.tools import pdf_search_tool, sql_executor_tool
from src.config import get_settings
from src.llm.client import get_llm


def _safe_float(val: object) -> float:
    try:
        f = float(val)  # type: ignore[arg-type]
        return 0.0 if math.isnan(f) else round(f, 4)
    except (TypeError, ValueError):
        return 0.0


def run_ragas(
    golden_path: Path = Path("evals/golden_set.json"),
    output_path: Path = Path("evals/results/ragas.json"),
) -> dict:
    """Evaluate faithfulness and context_recall on 7 PDF + 5 combined = 12 questions."""
    settings = get_settings()
    items = json.loads(golden_path.read_text(encoding="utf-8"))
    eval_items = [it for it in items if it["expected_route"] in ("pdf", "both")]

    supervisor = Supervisor(settings=settings)
    questions: list[str] = []
    answers: list[str] = []
    contexts_list: list[list[str]] = []
    ground_truths: list[str] = []

    for item in eval_items:
        q = item["question"]
        sup_resp = supervisor.run(q)
        ctxs: list[str] = []

        pdf_out = pdf_search_tool(q, settings=settings)
        ctxs.extend(f"[{c.source_id} p.{c.page}] {c.text}" for c in pdf_out.chunks)

        if item["expected_route"] == "both" and item.get("reference_sql"):
            sql_out = sql_executor_tool(item["reference_sql"], settings=settings)
            if sql_out.rows:
                ctxs.append("SQL rows: " + json.dumps(sql_out.rows, default=str))

        questions.append(q)
        answers.append(sup_resp.answer)
        contexts_list.append(ctxs or ["No context retrieved."])
        ground_truths.append(item["ground_truth"])

    dataset = Dataset.from_dict(
        {
            "question": questions,
            "answer": answers,
            "contexts": contexts_list,
            "ground_truth": ground_truths,
        }
    )

    judge_llm = get_llm(settings)
    embeddings = HuggingFaceEmbeddings(model_name=settings.embedding_model)

    scores = evaluate(
        dataset=dataset,
        metrics=[faithfulness, context_recall],
        llm=judge_llm,
        embeddings=embeddings,
    )
    score_df = scores.to_pandas()

    result = {
        "question_count": len(eval_items),
        "total_questions": len(items),
        "scope": "pdf + combined only",
        "faithfulness": _safe_float(score_df["faithfulness"].mean()),
        "context_recall": _safe_float(score_df["context_recall"].mean()),
        "model": settings.llm_model,
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(result, indent=2), encoding="utf-8")
    return result


if __name__ == "__main__":
    summary = run_ragas()
    print(json.dumps(summary, indent=2))
