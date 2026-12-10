"""JSON Schema sent to Gemini for structured output.

The SDK's `response_schema` cannot convert Pydantic discriminated unions, so we
send a plain JSON Schema through `response_json_schema` and validate the returned
payload with Pydantic afterwards (see app/commands/validator.py).

The schema is intentionally flat; the exact fields required by each command are
enforced by the Pydantic union in app/commands/models.py.
"""

from __future__ import annotations

from typing import Any

from app.core.config import settings

COLOR: dict[str, Any] = {"type": "string", "pattern": "^#[0-9A-Fa-f]{6}$"}
COORDINATE: dict[str, Any] = {"type": "integer", "minimum": 0, "maximum": 63}
SIZE: dict[str, Any] = {"type": "integer", "minimum": 16, "maximum": 64}
POSITIVE_SIZE: dict[str, Any] = {"type": "integer", "minimum": 1, "maximum": 64}
POINT: dict[str, Any] = {
    "type": "array",
    "minItems": 2,
    "maxItems": 2,
    "items": COORDINATE,
}
POINTS: dict[str, Any] = {
    "type": "array",
    "minItems": 1,
    "maxItems": max(settings.max_polygon_points, settings.max_cluster_points),
    "items": POINT,
}
PALETTE: dict[str, Any] = {"type": "array", "minItems": 1, "maxItems": 16, "items": COLOR}

COMMAND_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "type": {
            "type": "string",
            "enum": [
                "pixel",
                "line",
                "rect",
                "rect_outline",
                "circle",
                "ellipse",
                "ellipse_outline",
                "polygon",
                "polygon_outline",
                "cluster",
                "fill",
            ],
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
        "radius_x": POSITIVE_SIZE,
        "radius_y": POSITIVE_SIZE,
        "points": POINTS,
    },
    "required": ["type", "color"],
    "additionalProperties": False,
}

ART_DIRECTION_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        key: {"type": "string"} for key in (
            "resource_type",
            "silhouette",
            "proportions",
            "composition",
            "materials",
            "lighting",
            "shadows",
            "details",
        )
    },
    "additionalProperties": False,
}

PATCH_JSON_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "palette": PALETTE,
        "commands": {
            "type": "array",
            "minItems": 1,
            "maxItems": settings.max_commands,
            "items": COMMAND_SCHEMA,
        },
    },
    "required": ["commands"],
    "additionalProperties": False,
}

DRAWING_JSON_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "width": SIZE,
        "height": SIZE,
        "background": {"type": ["string", "null"], "pattern": "^#[0-9A-Fa-f]{6}$"},
        "palette": PALETTE,
        "art_direction": ART_DIRECTION_SCHEMA,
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
