"""BM25 tokenizer: lowercase, strip punctuation, preserve alphanumerics and hyphenated tokens."""

import re

_TOKEN_RE = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")


def tokenize(text: str) -> list[str]:
    """Lowercase text, strip punctuation, and keep alphanumeric/hyphenated tokens (e.g. Q4-2025)."""
    return _TOKEN_RE.findall(text.lower())
