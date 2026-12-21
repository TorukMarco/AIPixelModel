"""Deterministic pattern retrieval: the same input always yields the same order."""

from __future__ import annotations

import re
import unicodedata
from typing import Any

_TOKEN_RE = re.compile(r"[a-z0-9]+")


def normalize(text: str) -> str:
    """Lowercase and strip accents so 'iluminación' == 'iluminacion'."""
    decomposed = unicodedata.normalize("NFKD", text.lower())
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch))


def tokenize(text: str) -> list[str]:
    """Split normalized text into alphanumeric tokens."""
    return _TOKEN_RE.findall(normalize(text))


def score_entry(entry: dict[str, Any], query_tokens: list[str]) -> float:
    """Score an index entry against query tokens.

    Tag hits weigh more than id hits, which weigh more than category hits.
    Entries with no token hit are scored 0 so the caller can drop them.
    """
    if not query_tokens:
        return 0.0

    tag_tokens: set[str] = set()
    for tag in entry.get("tags", []):
        tag_tokens.update(tokenize(str(tag)))
    id_tokens = set(tokenize(str(entry.get("id", "")).replace("-", " ")))
    category_tokens = set(tokenize(str(entry.get("category", "")).replace("_", " ")))

    score = 0.0
    for token in query_tokens:
        if token in tag_tokens:
            score += 2.0
        elif token in id_tokens:
            score += 1.0
        elif token in category_tokens:
            score += 0.5
    return score
