"""Shared JSON extraction, normalization and validation for text providers."""

from __future__ import annotations

import json
import re
from typing import Any

from app.commands.models import Drawing
from app.commands.validator import validate_drawing, validate_patch
from app.core.errors import InvalidResponseError
from app.providers.normalization import normalize_payload

_FENCE = re.compile(r"^\s*```(?:json)?\s*(.*?)\s*```\s*$", re.DOTALL | re.IGNORECASE)


def _load_json(text: str) -> Any:
    """Parse JSON directly, from a fence, or from a JSON object inside prose."""
    candidates: list[str] = [text.strip()]

    fenced = _FENCE.match(text.strip())
    if fenced:
        candidates.insert(0, fenced.group(1).strip())

    first = text.find("{")
    last = text.rfind("}")
    if first != -1 and last > first:
        candidates.append(text[first : last + 1])

    for candidate in candidates:
        try:
            return json.loads(candidate)
        except (ValueError, TypeError):
            continue

    raise InvalidResponseError()


def parse_patch_text(
    text: str | None, base: Drawing, expected_size: int | None = None
) -> Drawing:
    """Parse a patch response and validate it against the current drawing."""
    if not text or not text.strip():
        raise InvalidResponseError()

    raw = _load_json(text)
    return validate_patch(
        normalize_payload(raw), base=base, expected_size=expected_size
    )


def parse_drawing_text(text: str | None, expected_size: int | None = None) -> Drawing:
    """Convert a model response into a validated Drawing.

    The response is internally converted to JSON and normalized before Pydantic
    validation; unknown fields and unsupported values are still rejected.
    """
    if not text or not text.strip():
        raise InvalidResponseError()

    raw = _load_json(text)
    return validate_drawing(normalize_payload(raw), expected_size=expected_size)
