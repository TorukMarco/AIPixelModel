"""Pattern Engine: store, retrieve and compose reusable visual patterns."""

from app.pattern_engine.compose import (
    CompositionError,
    compose,
    instantiate,
    instantiate_centered,
    pack_patterns,
)
from app.pattern_engine.models import (
    PATTERN_ID_PATTERN,
    Pattern,
    PatternCategory,
    PatternOrigin,
    PatternStructure,
    Placement,
)
from app.pattern_engine.search import normalize, score_entry, tokenize
from app.pattern_engine.store import PatternStore, PatternStoreError, default_patterns_root

__all__ = [
    "PATTERN_ID_PATTERN",
    "CompositionError",
    "Pattern",
    "PatternCategory",
    "PatternOrigin",
    "PatternStore",
    "PatternStoreError",
    "PatternStructure",
    "Placement",
    "compose",
    "default_patterns_root",
    "instantiate",
    "instantiate_centered",
    "normalize",
    "pack_patterns",
    "score_entry",
    "tokenize",
]
