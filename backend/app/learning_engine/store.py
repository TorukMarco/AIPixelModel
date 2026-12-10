"""Append-only local log of learning events (JSONL, open format).

One JSON object per line. Appends never rewrite history; a corrupt line stops
the read with a clear Spanish error instead of silently losing events.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from app.learning_engine.models import LearningEvent, LearningSource, LearningStatus


class LearningStoreError(ValueError):
    """Storage or payload problem with a user-readable message."""


def default_learning_root() -> Path:
    """backend/data/learning — local, open format, no external services."""
    return Path(__file__).resolve().parents[2] / "data" / "learning"


class LearningLog:
    """CRUD-free append log with deterministic, filterable reads."""

    def __init__(self, root: Path | str | None = None) -> None:
        self.root = Path(root) if root is not None else default_learning_root()
        self.path = self.root / "events.jsonl"

    def append(self, event: LearningEvent) -> LearningEvent:
        self.root.mkdir(parents=True, exist_ok=True)
        line = json.dumps(event.model_dump(mode="json"), ensure_ascii=False) + "\n"
        with open(self.path, "a", encoding="utf-8") as handle:
            handle.write(line)
            handle.flush()
            os.fsync(handle.fileno())
        return event

    def _read_all(self) -> list[LearningEvent]:
        if not self.path.is_file():
            return []
        events: list[LearningEvent] = []
        try:
            text = self.path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            raise LearningStoreError("No se pudo leer el historial de aprendizaje.") from None
        for number, line in enumerate(text.splitlines(), start=1):
            if not line.strip():
                continue
            try:
                raw: Any = json.loads(line)
                events.append(LearningEvent.model_validate(raw))
            except (json.JSONDecodeError, ValidationError):
                raise LearningStoreError(
                    f"El historial de aprendizaje está corrupto (línea {number})."
                ) from None
        return events

    def list(
        self,
        source: LearningSource | None = None,
        status: LearningStatus | None = None,
        pattern_id: str | None = None,
        limit: int = 50,
    ) -> list[LearningEvent]:
        """Chronological, deterministic; `limit` keeps the most recent events."""
        matches = [
            event
            for event in self._read_all()
            if (source is None or event.source == source)
            and (status is None or event.status == status)
            and (pattern_id is None or event.pattern_id == pattern_id)
        ]
        if limit >= 0:
            matches = matches[-limit:] if limit else []
        return matches

    def latest_status(self, pattern_id: str) -> LearningStatus | None:
        """Status of the most recent event that mentions the pattern."""
        events = self.list(pattern_id=pattern_id, limit=-1)
        return events[-1].status if events else None
