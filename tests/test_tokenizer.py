"""Unit tests for the BM25 tokenizer."""

from src.retrieval.tokenizer import tokenize


def test_tokenizer_preserves_tickers_and_quarters() -> None:
    """Lowercase, strip punctuation, and keep alphanumerics/quarters like Q4-2025."""
    assert tokenize("TSLA,") == ["tsla"]
    assert tokenize("tsla") == ["tsla"]
    assert tokenize("AAPL revenue Q4-2025?") == ["aapl", "revenue", "q4-2025"]
    assert tokenize("FY2025: $114,477M!") == ["fy2025", "114", "477m"]
