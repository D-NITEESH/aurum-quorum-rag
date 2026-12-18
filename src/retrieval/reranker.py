"""Cross-encoder reranker wrapper."""

from sentence_transformers import CrossEncoder

from src.agents.schemas import RetrievedChunk


class CrossEncoderReranker:
    """Reranks candidate chunks using a SentenceTransformers CrossEncoder."""

    def __init__(self, model_name: str) -> None:
        self.model_name = model_name
        self._model: CrossEncoder | None = None

    def _get_model(self) -> CrossEncoder:
        if self._model is None:
            self._model = CrossEncoder(self.model_name)
        return self._model

    def rerank(
        self, query: str, chunks: list[RetrievedChunk], top_n: int = 4
    ) -> list[RetrievedChunk]:
        """Score (query, chunk.text) pairs and return top_n chunks sorted descending."""
        if not chunks:
            return []
        model = self._get_model()
        pairs = [(query, chunk.text) for chunk in chunks]
        scores = model.predict(pairs)
        scored = [
            chunk.model_copy(update={"score": float(score)})
            for chunk, score in zip(chunks, scores, strict=True)
        ]
        scored.sort(key=lambda c: c.score, reverse=True)
        return scored[:top_n]
