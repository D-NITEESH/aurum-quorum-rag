"""CLI entrypoint importing the shared handle_query pipeline."""

import argparse
import json

from src.agents.pipeline import handle_query
from src.config import get_settings


def run_cli(query: str | None = None) -> int:
    """Run a single query or interactive loop through handle_query()."""
    settings = get_settings()
    if query:
        resp = handle_query(query, settings=settings)
        print(json.dumps(resp.model_dump(), indent=2))
        return 0

    history: list[dict] = []
    print("finsight-agent-rag CLI (type 'exit' or 'quit' to stop)")
    while True:
        try:
            user_input = input("\n> ").strip()
        except EOFError:
            break
        if not user_input or user_input.lower() in {"exit", "quit"}:
            break
        resp = handle_query(user_input, chat_history=history or None, settings=settings)
        print(f"\nAnswer: {resp.answer}")
        print(
            f"[cache_hit={resp.cache_hit}, degraded={resp.degraded}, "
            f"blocked={resp.blocked}, latency_ms={resp.latency_ms}]"
        )
        if not resp.blocked:
            history.append({"role": "user", "content": user_input})
            history.append({"role": "assistant", "content": resp.answer})
    return 0


def main() -> None:
    """Parse CLI arguments and run."""
    parser = argparse.ArgumentParser(description="finsight-agent-rag CLI")
    parser.add_argument("--query", type=str, default=None, help="Single query to execute.")
    args = parser.parse_args()
    raise SystemExit(run_cli(query=args.query))


if __name__ == "__main__":
    main()
