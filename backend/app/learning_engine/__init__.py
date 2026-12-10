"""Learning Engine: local memory of feedback and pattern extraction.

Explicitly not model training: events and extracted patterns are stored in
open local files and only influence the pattern library.
"""

from app.learning_engine.extraction import extract_pattern
from app.learning_engine.models import (
    LearningEvent,
    LearningSource,
    LearningStatus,
)
from app.learning_engine.store import (
    LearningLog,
    LearningStoreError,
    default_learning_root,
)

__all__ = [
    "LearningEvent",
    "LearningLog",
    "LearningSource",
    "LearningStatus",
    "LearningStoreError",
    "default_learning_root",
    "extract_pattern",
]
