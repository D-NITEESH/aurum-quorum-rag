"""Evaluate Supervisor routing accuracy (including O3 cases) on golden_set.json."""

import json
from pathlib import Path

from src.agents.supervisor import Supervisor
from src.config import get_settings


def _route_from_trace(actions: list[str]) -> str:
    used_pdf = "CALL_PDF_AGENT" in actions
    used_sql = "CALL_SQL_AGENT" in actions
    if used_pdf and used_sql:
        return "both"
    if used_pdf:
        return "pdf"
    if used_sql:
        return "sql"
    return "none"


def run_routing_eval(
    golden_path: Path = Path("evals/golden_set.json"),
    output_path: Path = Path("evals/results/routing.json"),
) -> dict:
    """Run Supervisor.run() on all 20 golden questions and measure routing accuracy."""
    items = json.loads(golden_path.read_text(encoding="utf-8"))
    supervisor = Supervisor(settings=get_settings())

    correct = 0
    o3_total = 0
    o3_correct = 0

    for item in items:
        resp = supervisor.run(item["question"])
        predicted = _route_from_trace([step.action for step in resp.trace])
        expected = item["expected_route"]
        is_match = predicted == expected
        if is_match:
            correct += 1
        if expected in ("pdf", "sql"):
            o3_total += 1
            if is_match:
                o3_correct += 1

    result = {
        "total_questions": len(items),
        "correct_routes": correct,
        "routing_accuracy": round(correct / len(items), 4) if items else 0.0,
        "o3_subset_accuracy": round(o3_correct / o3_total, 4) if o3_total else 0.0,
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(result, indent=2), encoding="utf-8")
    return result


if __name__ == "__main__":
    summary = run_routing_eval()
    print(json.dumps(summary, indent=2))
