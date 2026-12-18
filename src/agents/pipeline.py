"""Shared query pipeline used by both FastAPI and CLI."""

import time
from collections.abc import Callable

from src.agents.schemas import ChatResponse, TraceStep
from src.agents.supervisor import Supervisor
from src.config import Settings, get_settings
from src.llm.cache import SemanticCache


def handle_query(
    query: str,
    chat_history: list[dict] | None = None,
    *,
    settings: Settings | None = None,
    supervisor: Supervisor | None = None,
    cache: SemanticCache | None = None,
    input_screen_fn: Callable[[str], object] | None = None,
    output_check_fn: Callable[[str], object] | None = None,
) -> ChatResponse:
    """Execute Layer 1 -> Cache (O1/O2) -> Supervisor -> Layer 3 -> Cache write."""
    t0 = time.perf_counter()
    cfg = settings or get_settings()
    has_history = bool(chat_history)

    # Layer 1 hook (wired with real screen_input in B4)
    if input_screen_fn is not None:
        screen = input_screen_fn(query)
        if getattr(screen, "blocked", False):
            return ChatResponse(
                answer=f"Request blocked by input security layer ({getattr(screen, 'category', 'injection')}).",
                trace=[
                    TraceStep(
                        iteration=0,
                        action="LAYER1_BLOCK",
                        input=query,
                        output=str(getattr(screen, "matched_pattern", "blocked")),
                    )
                ],
                cache_hit=False,
                degraded=False,
                blocked=True,
                latency_ms=round((time.perf_counter() - t0) * 1000, 2),
            )

    active_cache = cache or SemanticCache(settings=cfg)
    cached = active_cache.lookup(query, has_history=has_history)
    if cached is not None:
        return ChatResponse(
            answer=cached.answer,
            trace=[
                TraceStep(
                    iteration=0,
                    action="CACHE_HIT",
                    input=query,
                    output=f"similarity={cached.similarity:.4f}",
                    degraded=cached.degraded,
                )
            ],
            cache_hit=True,
            degraded=cached.degraded,
            blocked=False,
            latency_ms=round((time.perf_counter() - t0) * 1000, 2),
        )

    active_supervisor = supervisor or Supervisor(settings=cfg)
    sup_resp = active_supervisor.run(query, chat_history=chat_history)
    answer = sup_resp.answer
    degraded = sup_resp.degraded or active_cache.stats().degraded

    # Layer 3 hook (wired with real check_output in B4)
    if output_check_fn is not None:
        out_check = output_check_fn(answer)
        if getattr(out_check, "flagged", False):
            answer = str(getattr(out_check, "safe_answer", "Response redacted by output security layer."))
            return ChatResponse(
                answer=answer,
                trace=sup_resp.trace
                + [
                    TraceStep(
                        iteration=len(sup_resp.trace) + 1,
                        action="LAYER3_FLAG",
                        input=sup_resp.answer,
                        output=str(getattr(out_check, "reason", "flagged")),
                        degraded=degraded,
                    )
                ],
                cache_hit=False,
                degraded=degraded,
                blocked=True,
                latency_ms=round((time.perf_counter() - t0) * 1000, 2),
            )

    active_cache.store(query, answer, has_history=has_history)
    return ChatResponse(
        answer=answer,
        trace=sup_resp.trace,
        cache_hit=False,
        degraded=degraded,
        blocked=False,
        latency_ms=round((time.perf_counter() - t0) * 1000, 2),
    )
