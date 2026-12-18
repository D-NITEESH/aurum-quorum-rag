"""Tests for SemanticCache: paraphrase hit, unrelated miss, RAM fallback, O1, and O2."""

import pytest

from src.agents.pipeline import handle_query
from src.agents.schemas import SupervisorResponse
from src.config import Settings
from src.llm.cache import SemanticCache


def _unit_embed(text: str) -> list[float]:
    """Deterministic unit-vector stub for offline unit tests."""
    t = text.lower()
    if "revenue" in t or "sales" in t:
        return [1.0, 0.0, 0.0]
    if "risk" in t:
        return [0.0, 1.0, 0.0]
    return [0.0, 0.0, 1.0]


@pytest.mark.integration
def test_cache_paraphrase_hit_and_unrelated_miss() -> None:
    """Paraphrase hits with real bge-small embeddings in Redis; unrelated query misses."""
    settings = Settings(_env_file=None)
    cache = SemanticCache(settings=settings)
    cache.store("What was Apple's revenue in Q4 2026?", "114,477 million")

    hit = cache.lookup("Apple Q4 2026 revenue figures?")
    assert hit is not None
    assert "114,477" in hit.answer

    miss = cache.lookup("What are Tesla's manufacturing states?")
    assert miss is None


def test_cache_ram_fallback_sets_degraded_flag() -> None:
    """Unreachable Redis falls back to RAM and sets degraded=True."""
    bad_settings = Settings(_env_file=None, redis_url="redis://localhost:59999/0")
    cache = SemanticCache(settings=bad_settings, embed_fn=_unit_embed)
    assert cache.stats().backend == "ram"
    assert cache.stats().degraded is True

    cache.store("AAPL revenue Q4-2025", "102,466 million")
    hit = cache.lookup("Apple sales Q4 2025")
    assert hit is not None
    assert hit.degraded is True


def test_cache_o1_skips_when_history_present() -> None:
    """APPROVED ADDITION O1: follow-up message with history never reads or writes cache."""
    bad_settings = Settings(_env_file=None, redis_url="redis://localhost:59999/0")
    cache = SemanticCache(settings=bad_settings, embed_fn=_unit_embed)
    cache.store("AAPL revenue Q4-2025", "cached answer")

    class _StubSup:
        def run(self, query: str, chat_history=None) -> SupervisorResponse:
            return SupervisorResponse(answer="fresh answer", trace=[], latency_ms=1.0)

    resp = handle_query(
        "AAPL revenue Q4-2025",
        chat_history=[{"role": "user", "content": "hi"}],
        settings=bad_settings,
        supervisor=_StubSup(),  # type: ignore[arg-type]
        cache=cache,
    )
    assert resp.cache_hit is False
    assert resp.answer == "fresh answer"
    assert cache.stats().hits == 0
    assert cache.stats().misses == 0
    assert cache.stats().entries == 1


def test_cache_o2_quarter_or_ticker_mismatch_misses() -> None:
    """APPROVED ADDITION O2: AAPL Q3-2025 vs Q4-2025 and AAPL vs MSFT must MISS."""
    bad_settings = Settings(_env_file=None, redis_url="redis://localhost:59999/0")
    cache = SemanticCache(settings=bad_settings, embed_fn=_unit_embed)
    cache.store("AAPL revenue Q3-2025", "Q3 answer")

    assert cache.lookup("AAPL revenue Q4-2025") is None
    assert cache.lookup("MSFT revenue Q3-2025") is None
    assert cache.lookup("Apple sales Q3 2025") is not None


def test_cache_o2_year_mismatch_misses() -> None:
    """APPROVED ADDITION O2 amended: 'AAPL revenue 2025' vs 'AAPL revenue 2024' must MISS."""
    bad_settings = Settings(_env_file=None, redis_url="redis://localhost:59999/0")
    cache = SemanticCache(settings=bad_settings, embed_fn=_unit_embed)
    cache.store("AAPL revenue 2025", "2025 answer")

    assert cache.lookup("AAPL revenue 2024") is None
    assert cache.lookup("AAPL revenue FY2024") is None
    assert cache.lookup("Apple sales FY2025") is not None
