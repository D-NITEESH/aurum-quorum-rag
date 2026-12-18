"""Unit tests for Reciprocal Rank Fusion (RRF)."""

from src.retrieval.rrf import reciprocal_rank_fusion


def test_rrf_ordering() -> None:
    """Items ranked highly in both lists outrank single-list items with k=60."""
    bm25_list = ["c1", "c2", "c3"]
    dense_list = ["c2", "c4", "c1"]

    fused = reciprocal_rank_fusion([bm25_list, dense_list], k=60)
    ids = [cid for cid, _ in fused]

    # c2 is rank 2 + rank 1 -> 1/62 + 1/61
    # c1 is rank 1 + rank 3 -> 1/61 + 1/63
    # Both beat c3 (1/63) and c4 (1/62)
    assert ids[0] == "c2"
    assert ids[1] == "c1"
    assert set(ids[2:]) == {"c3", "c4"}
