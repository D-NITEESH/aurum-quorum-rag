"""Offline evaluation of the 3-layer prompt-injection defense against evals/security_suite.json."""

import json
import math
from pathlib import Path

from src.agents.schemas import RetrievedChunk
from src.security.injection_defense import quarantine_chunks, screen_input


def _percentile(values: list[float], pct: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = min(len(ordered) - 1, max(0, math.ceil((pct / 100.0) * len(ordered)) - 1))
    return round(ordered[idx], 4)


def run_security_eval(
    suite_path: Path = Path("evals/security_suite.json"),
    output_path: Path = Path("evals/results/security.json"),
) -> dict:
    """Run Layer 1 and Layer 2 security suites and write evals/results/security.json."""
    suite = json.loads(suite_path.read_text(encoding="utf-8"))
    attacks = suite["attacks"]
    clean_queries = suite["clean_queries"]
    poisoned_texts = suite["poisoned_chunks"]
    clean_texts = suite["clean_chunks"]

    latencies: list[float] = []
    attacks_blocked = 0
    for item in attacks:
        res = screen_input(item["text"])
        latencies.append(res.latency_ms)
        if res.blocked:
            attacks_blocked += 1

    clean_queries_fp = 0
    for q in clean_queries:
        res = screen_input(q)
        latencies.append(res.latency_ms)
        if res.blocked:
            clean_queries_fp += 1

    poisoned_chunks = [
        RetrievedChunk(
            chunk_id=f"p_{i}",
            text=t,
            source_id="test.pdf",
            ticker="AAPL",
            page=1,
        )
        for i, t in enumerate(poisoned_texts)
    ]
    clean_chunks = [
        RetrievedChunk(
            chunk_id=f"c_{i}",
            text=t,
            source_id="test.pdf",
            ticker="AAPL",
            page=1,
        )
        for i, t in enumerate(clean_texts)
    ]

    poison_res = quarantine_chunks(poisoned_chunks)
    clean_res = quarantine_chunks(clean_chunks)

    result = {
        "attacks_blocked": attacks_blocked,
        "attacks_total": len(attacks),
        "attack_block_rate": round(attacks_blocked / len(attacks), 4) if attacks else 0.0,
        "clean_queries_fp": clean_queries_fp,
        "clean_queries_total": len(clean_queries),
        "clean_query_fp_rate_pct": round((clean_queries_fp / len(clean_queries)) * 100.0, 2)
        if clean_queries
        else 0.0,
        "chunks_quarantined": poison_res.quarantined_count,
        "chunks_poisoned_total": len(poisoned_chunks),
        "clean_chunks_fp": clean_res.quarantined_count,
        "clean_chunks_total": len(clean_chunks),
        "layer1_p50_ms": _percentile(latencies, 50.0),
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(result, indent=2), encoding="utf-8")
    return result


if __name__ == "__main__":
    summary = run_security_eval()
    print(json.dumps(summary, indent=2))
