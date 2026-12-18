"""Tests for the 4-mode Retriever."""

import pytest
from qdrant_client.http.exceptions import ResponseHandlingException, UnexpectedResponse

from src.config import Settings
from src.retrieval.retriever import Retriever


@pytest.mark.integration
def test_retriever_modes() -> None:
    """All 4 retrieval modes return <=4 chunks and dense/hybrid raise explicit errors if Qdrant fails."""
    settings = Settings(_env_file=None)
    retriever = Retriever(settings=settings)

    for mode in ("bm25", "dense", "hybrid", "hybrid_rerank"):
        resp = retriever.retrieve("Apple advertising services", mode=mode, top_k=4)
        assert resp.mode == mode
        assert 1 <= len(resp.chunks) <= 4

    bad_settings = Settings(_env_file=None, qdrant_url="http://localhost:59999")
    bad_retriever = Retriever(settings=bad_settings)
    with pytest.raises((OSError, RuntimeError, ResponseHandlingException, UnexpectedResponse)):
        bad_retriever.retrieve("Apple advertising services", mode="dense", top_k=4)
