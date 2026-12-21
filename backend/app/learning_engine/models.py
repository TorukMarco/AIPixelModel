"""Strict models for the Learning Engine.

This is local memory and pattern recovery, NOT model training: events record
what the user accepted, rejected or corrected so the library can improve
without any external service.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Annotated, Literal

from pydantic import Field, field_validator

from app.commands.models import StrictModel
from app.pattern_engine.models import PATTERN_ID_PATTERN, Pattern

LearningSource = Literal["manual_edit", "reference", "generated", "correction", "rating"]

# Sources allowed when feeding new material into the library (rating is only
# produced by the rating endpoint).
LearningInputSource = Literal["manual_edit", "reference", "generated", "correction"]

LearningStatus = Literal["accepted", "rejected", "pending"]


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class LearningEvent(StrictModel):
    """One append-only record of feedback about the pattern library."""

    id: Annotated[str, Field(min_length=8, max_length=64)] = Field(
        default_factory=lambda: uuid.uuid4().hex
    )
    source: LearningSource
    status: LearningStatus
    pattern_id: Annotated[str | None, Field(pattern=PATTERN_ID_PATTERN)] = None
    # Full copy kept on rating events so a rejected pattern stays reimportable.
    pattern: Pattern | None = None
    notes: Annotated[str | None, Field(max_length=500)] = None
    created_at: str = Field(default_factory=_utc_now)

    @field_validator("notes", mode="before")
    @classmethod
    def _strip_notes(cls, value: object) -> object:
        if isinstance(value, str):
            stripped = value.strip()
            return stripped or None
        return value
