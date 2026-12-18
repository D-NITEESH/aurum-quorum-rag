"""Redis semantic cache with dense embeddings, sha256 keys, flagged RAM fallback, O1 & O2."""

import hashlib
import math
import re
import time
from collections.abc import Callable
from dataclasses import dataclass

import redis
from sentence_transformers import SentenceTransformer

from src.agents.schemas import CacheEntry, CacheStats
from src.config import Settings, get_settings

TICKER_ALIASES: dict[str, str] = {
    "aapl": "AAPL",
    "apple": "AAPL",
    "msft": "MSFT",
    "microsoft": "MSFT",
    "tsla": "TSLA",
    "tesla": "TSLA",
    "amzn": "AMZN",
    "amazon": "AMZN",
    "googl": "GOOGL",
    "alphabet": "GOOGL",
    "google": "GOOGL",
}

_TICKER_RE = re.compile(
    r"\b(" + "|".join(TICKER_ALIASES.keys()) + r")\b",
    re.IGNORECASE,
)
_QUARTER_RE = re.compile(r"\bQ([1-4])[-\s]+(20\d{2})\b", re.IGNORECASE)
_FY_YEAR_RE = re.compile(r"\bFY[-\s]*(20\d{2})\b", re.IGNORECASE)
_YEAR_RE = re.compile(r"\b(20\d{2})\b")


def extract_entities(query: str) -> tuple[list[str], list[str], list[str]]:
    """Extract sorted unique tickers, normalized quarters (Q[1-4]-YYYY), and 4-digit years."""
    tickers = sorted({TICKER_ALIASES[m.group(1).lower()] for m in _TICKER_RE.finditer(query)})
    quarters = sorted(
        {f"Q{m.group(1)}-{m.group(2)}" for m in _QUARTER_RE.finditer(query)}
    )
    years = sorted(
        {m.group(1) for m in _FY_YEAR_RE.finditer(query)}
        | {m.group(1) for m in _YEAR_RE.finditer(query)}
    )
    return tickers, quarters, years


def _cosine_similarity(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(y * y for y in b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return dot / (norm_a * norm_b)


def _percentile(values: list[float], pct: float) -> float | None:
    if not values:
        return None
    sorted_vals = sorted(values)
    idx = min(len(sorted_vals) - 1, max(0, math.ceil((pct / 100.0) * len(sorted_vals)) - 1))
    return round(sorted_vals[idx], 3)


@dataclass
class CacheLookupResult:
    """Result returned on a semantic cache hit."""

    answer: str
    similarity: float
    degraded: bool


class SemanticCache:
    """Redis semantic cache with sha256 keys, dense embeddings, O1 history bypass, O2 entity match."""

    KEY_PREFIX = "finrag:cache:"

    def __init__(
        self,
        settings: Settings | None = None,
        embed_fn: Callable[[str], list[float]] | None = None,
        redis_client: redis.Redis | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self._embed_fn = embed_fn
        self._embedder: SentenceTransformer | None = None
        self._ram_store: dict[str, CacheEntry] = {}
        self._degraded = False
        self._hits = 0
        self._misses = 0
        self._hit_latencies_ms: list[float] = []
        self._miss_latencies_ms: list[float] = []

        if redis_client is not None:
            self._redis: redis.Redis | None = redis_client
        else:
            self._redis = self._connect_redis()

    def _connect_redis(self) -> redis.Redis | None:
        try:
            client = redis.Redis.from_url(
                self.settings.redis_url,
                decode_responses=True,
                socket_connect_timeout=2,
                socket_timeout=2,
            )
            client.ping()
            return client
        except redis.RedisError:
            self._degraded = True
            return None

    def _embed(self, text: str) -> list[float]:
        if self._embed_fn is not None:
            return self._embed_fn(text)
        if self._embedder is None:
            self._embedder = SentenceTransformer(self.settings.embedding_model)
        vec = self._embedder.encode([text], normalize_embeddings=True, show_progress_bar=False)[0]
        return [float(x) for x in vec.tolist()]

    def _load_entries(self) -> list[CacheEntry]:
        if self._redis is not None:
            try:
                keys = list(self._redis.scan_iter(match=f"{self.KEY_PREFIX}*"))
                entries: list[CacheEntry] = []
                for key in keys:
                    raw = self._redis.get(key)
                    if raw:
                        entries.append(CacheEntry.model_validate_json(raw))
                return entries
            except redis.RedisError:
                self._degraded = True
                self._redis = None
        return list(self._ram_store.values())

    def lookup(self, query: str, has_history: bool = False) -> CacheLookupResult | None:
        """Look up query in cache. O1: skip entirely if has_history=True."""
        if has_history:
            return None

        t0 = time.perf_counter()
        q_vec = self._embed(query)
        q_tickers, q_quarters, q_years = extract_entities(query)

        best_entry: CacheEntry | None = None
        best_sim = -1.0

        for entry in self._load_entries():
            if (
                set(entry.tickers) != set(q_tickers)
                or set(entry.quarters) != set(q_quarters)
                or set(entry.years) != set(q_years)
            ):
                continue
            sim = _cosine_similarity(q_vec, entry.embedding)
            if sim > best_sim:
                best_sim = sim
                best_entry = entry

        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        if best_entry is not None and best_sim >= self.settings.cache_similarity_threshold:
            self._hits += 1
            self._hit_latencies_ms.append(elapsed_ms)
            return CacheLookupResult(
                answer=best_entry.answer,
                similarity=best_sim,
                degraded=self._degraded,
            )

        self._misses += 1
        self._miss_latencies_ms.append(elapsed_ms)
        return None

    def store(self, query: str, answer: str, has_history: bool = False) -> None:
        """Store query + answer + entities. O1: skip entirely if has_history=True."""
        if has_history:
            return

        query_hash = hashlib.sha256(query.encode("utf-8")).hexdigest()
        q_vec = self._embed(query)
        q_tickers, q_quarters, q_years = extract_entities(query)

        entry = CacheEntry(
            query_hash=query_hash,
            query=query,
            embedding=q_vec,
            answer=answer,
            tickers=q_tickers,
            quarters=q_quarters,
            years=q_years,
            created_at=time.time(),
        )

        if self._redis is not None:
            try:
                self._redis.setex(
                    f"{self.KEY_PREFIX}{query_hash}",
                    self.settings.cache_ttl_seconds,
                    entry.model_dump_json(),
                )
                return
            except redis.RedisError:
                self._degraded = True
                self._redis = None

        self._ram_store[query_hash] = entry

    def stats(self) -> CacheStats:
        """Return runtime cache metrics and backend status."""
        entries = self._load_entries()
        backend = "redis" if (self._redis is not None and not self._degraded) else "ram"
        return CacheStats(
            backend=backend,
            degraded=self._degraded,
            hits=self._hits,
            misses=self._misses,
            hit_p50_ms=_percentile(self._hit_latencies_ms, 50.0),
            hit_p95_ms=_percentile(self._hit_latencies_ms, 95.0),
            miss_p50_ms=_percentile(self._miss_latencies_ms, 50.0),
            miss_p95_ms=_percentile(self._miss_latencies_ms, 95.0),
            entries=len(entries),
        )
