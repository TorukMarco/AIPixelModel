"""JSON Schema sent to Gemini for structured output.

The SDK's `response_schema` cannot convert Pydantic discriminated unions, so we
send a plain JSON Schema through `response_json_schema` and validate the returned
payload with Pydantic afterwards (see app/commands/validator.py).
"""

from __future__ import annotations

from typing import Any

from app.core.config import settings

COLOR: dict[str, Any] = {"type": "string", "pattern": "^#[0-9A-Fa-f]{6}$"}
COORDINATE: dict[str, Any] = {"type": "integer", "minimum": 0, "maximum": 63}
SIZE: dict[str, Any] = {"type": "integer", "minimum": 16, "maximum": 64}
POSITIVE_SIZE: dict[str, Any] = {"type": "integer", "minimum": 1, "maximum": 64}

COMMAND_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "type": {
            "type": "string",
            "enum": ["pixel", "line", "rect", "circle", "polygon", "fill"],
        },
        "color": COLOR,
        "x": COORDINATE,
        "y": COORDINATE,
        "x1": COORDINATE,
        "y1": COORDINATE,
        "x2": COORDINATE,
        "y2": COORDINATE,
        "width": POSITIVE_SIZE,
        "height": POSITIVE_SIZE,
        "radius": POSITIVE_SIZE,
        "points": {
            "type": "array",
            "minItems": 3,
            "maxItems": settings.max_polygon_points,
            "items": {
                "type": "array",
                "minItems": 2,
                "maxItems": 2,
                "items": COORDINATE,
            },
        },
    },
    # Pydantic enforces the exact fields required by each command type.
    "required": ["type", "color"],
    "additionalProperties": False,
}

DRAWING_JSON_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "width": SIZE,
        "height": SIZE,
        "background": {"type": ["string", "null"], "pattern": "^#[0-9A-Fa-f]{6}$"},
        "commands": {
            "type": "array",
            "minItems": 1,
            "maxItems": settings.max_commands,
            "items": COMMAND_SCHEMA,
        },
    },
    "required": ["width", "height", "commands"],
    "additionalProperties": False,
}
