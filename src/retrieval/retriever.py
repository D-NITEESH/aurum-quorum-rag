"""Unified 4-mode Retriever: bm25, dense, hybrid (RRF k=60), and hybrid_rerank."""

import json
from pathlib import Path
from typing import Literal

from qdrant_client import QdrantClient
from rank_bm25 import BM25Okapi
from sentence_transformers import SentenceTransformer

from src.agents.schemas import RetrievalResponse, RetrievedChunk
from src.config import Settings, get_settings
from src.retrieval.reranker import CrossEncoderReranker
from src.retrieval.rrf import reciprocal_rank_fusion
from src.retrieval.tokenizer import tokenize

RetrievalMode = Literal["bm25", "dense", "hybrid", "hybrid_rerank"]


class Retriever:
    """Single retrieval interface supporting bm25, dense, hybrid, and hybrid_rerank."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self._chunks: list[RetrievedChunk] = []
        self._chunk_by_id: dict[str, RetrievedChunk] = {}
        self._bm25: BM25Okapi | None = None
        self._embedder: SentenceTransformer | None = None
        self._reranker: CrossEncoderReranker | None = None
        self._qdrant: QdrantClient | None = None
        self._load_bm25_corpus(self.settings.bm25_corpus_path)

    def _load_bm25_corpus(self, corpus_path: Path) -> None:
        if not corpus_path.exists():
            raise FileNotFoundError(
                f"BM25 corpus JSON not found at {corpus_path}. Run B1 ingestion first."
            )
        raw = json.loads(corpus_path.read_text(encoding="utf-8"))
        self._chunks = [RetrievedChunk(**item) for item in raw]
        self._chunk_by_id = {c.chunk_id: c for c in self._chunks}
        tokenized_docs = [tokenize(c.text) for c in self._chunks]
        self._bm25 = BM25Okapi(tokenized_docs)

    def _get_embedder(self) -> SentenceTransformer:
        if self._embedder is None:
            self._embedder = SentenceTransformer(self.settings.embedding_model)
        return self._embedder

    def _get_reranker(self) -> CrossEncoderReranker:
        if self._reranker is None:
            self._reranker = CrossEncoderReranker(self.settings.reranker_model)
        return self._reranker

    def _get_qdrant(self) -> QdrantClient:
        if self._qdrant is None:
            self._qdrant = QdrantClient(url=self.settings.qdrant_url, timeout=30)
        return self._qdrant

    def _bm25_search(self, query: str, limit: int) -> list[RetrievedChunk]:
        assert self._bm25 is not None
        q_tokens = tokenize(query)
        scores = self._bm25.get_scores(q_tokens)
        ranked_indices = sorted(
            range(len(scores)), key=lambda i: float(scores[i]), reverse=True
        )[:limit]
        return [
            self._chunks[i].model_copy(update={"score": float(scores[i])})
            for i in ranked_indices
        ]

    def _dense_search(self, query: str, limit: int) -> list[RetrievedChunk]:
        embedder = self._get_embedder()
        q_vec = embedder.encode([query], normalize_embeddings=True, show_progress_bar=False)[0]
        client = self._get_qdrant()
        response = client.query_points(
            collection_name=self.settings.qdrant_collection,
            query=q_vec.tolist(),
            limit=limit,
            with_payload=True,
        )
        results: list[RetrievedChunk] = []
        for point in response.points:
            payload = point.payload or {}
            results.append(
                RetrievedChunk(
                    chunk_id=str(payload.get("chunk_id", point.id)),
                    text=str(payload.get("text", "")),
                    source_id=str(payload.get("source_id", "")),
                    ticker=str(payload.get("ticker", "")),
                    page=int(payload.get("page", 0)),
                    score=float(point.score),
                )
            )
        return results

    def retrieve(
        self,
        query: str,
        mode: RetrievalMode = "hybrid_rerank",
        fetch_k: int | None = None,
        top_k: int | None = None,
    ) -> RetrievalResponse:
        """Retrieve chunks using the requested mode."""
        eff_fetch = fetch_k if fetch_k is not None else self.settings.fetch_k
        eff_top = top_k if top_k is not None else self.settings.top_k

        if mode == "bm25":
            chunks = self._bm25_search(query, eff_top)
            return RetrievalResponse(query=query, mode=mode, chunks=chunks)

        if mode == "dense":
            chunks = self._dense_search(query, eff_top)
            return RetrievalResponse(query=query, mode=mode, chunks=chunks)

        bm25_hits = self._bm25_search(query, eff_fetch)
        dense_hits = self._dense_search(query, eff_fetch)
        fused = reciprocal_rank_fusion(
            [[c.chunk_id for c in bm25_hits], [c.chunk_id for c in dense_hits]],
            k=self.settings.rrf_k,
        )

        hit_lookup: dict[str, RetrievedChunk] = {c.chunk_id: c for c in bm25_hits}
        for c in dense_hits:
            hit_lookup.setdefault(c.chunk_id, c)

        fused_chunks = [
            hit_lookup[cid].model_copy(update={"score": rrf_score})
            for cid, rrf_score in fused[:eff_fetch]
            if cid in hit_lookup
        ]

        if mode == "hybrid":
            return RetrievalResponse(query=query, mode=mode, chunks=fused_chunks[:eff_top])

        reranked = self._get_reranker().rerank(query, fused_chunks, top_n=eff_top)
        return RetrievalResponse(query=query, mode=mode, chunks=reranked)
