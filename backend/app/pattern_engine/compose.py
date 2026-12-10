"""Compose pattern fragments into validated DSL drawings (deterministic).

Scaling uses exact rational arithmetic (Fraction) with floor rounding so
proportions survive 16 <-> 32 <-> 64 conversions without float drift, and the
result of every composition is re-validated with the strict 0.2 DSL validator.
"""

from __future__ import annotations

import math
from fractions import Fraction
from typing import Any, Sequence

from app.commands.models import Command, Drawing
from app.commands.validator import validate_drawing
from app.core.errors import CommandValidationError
from app.pattern_engine.models import Pattern, Placement


class CompositionError(ValueError):
    """A pattern cannot be instantiated or composed as requested."""


def _validated(raw: dict[str, Any], context: str) -> Drawing:
    try:
        return validate_drawing(raw)
    except CommandValidationError as exc:
        raise CompositionError(f"{context}: {exc.message}") from None


def _scale_command(
    command: Command, factor: Fraction, target: int, dx: int, dy: int
) -> dict[str, Any]:
    def coord(value: int) -> int:
        # Floor keeps scaled shapes inside the target grid; the offset is added
        # afterwards without clamping so bad placements fail validation loudly.
        return min(target - 1, max(0, math.floor(value * factor))) + dx

    def size(value: int) -> int:
        return max(1, math.floor(value * factor))

    dumped = command.model_dump(mode="json")
    kind = command.type

    if kind in ("pixel", "fill"):
        dumped["x"], dumped["y"] = coord(dumped["x"]), coord(dumped["y"])
    elif kind == "line":
        dumped["x1"], dumped["y1"] = coord(dumped["x1"]), coord(dumped["y1"])
        dumped["x2"], dumped["y2"] = coord(dumped["x2"]), coord(dumped["y2"])
    elif kind in ("rect", "rect_outline"):
        dumped["x"], dumped["y"] = coord(dumped["x"]), coord(dumped["y"])
        dumped["width"] = size(dumped["width"])
        dumped["height"] = size(dumped["height"])
    elif kind == "circle":
        dumped["x"], dumped["y"] = coord(dumped["x"]), coord(dumped["y"])
        dumped["radius"] = size(dumped["radius"])
    elif kind in ("ellipse", "ellipse_outline"):
        dumped["x"], dumped["y"] = coord(dumped["x"]), coord(dumped["y"])
        dumped["radius_x"] = size(dumped["radius_x"])
        dumped["radius_y"] = size(dumped["radius_y"])
    elif kind in ("polygon", "polygon_outline", "cluster"):
        dumped["points"] = [[coord(x), coord(y)] for x, y in dumped["points"]]
    return dumped


def _merge_palettes(patterns: Sequence[Pattern], commands: list[dict[str, Any]]) -> list[str] | None:
    declared = [color for pattern in patterns if pattern.palette for color in pattern.palette]
    if not declared:
        return None
    merged: list[str] = []
    seen: set[str] = set()

    def add(color: str) -> None:
        key = color.lower()
        if key not in seen:
            seen.add(key)
            merged.append(color)

    for color in declared:
        add(color)
    for command in commands:
        add(str(command["color"]))
    if len(merged) > 16:
        raise CompositionError(
            "La composición supera el máximo de 16 colores en la paleta."
        )
    return merged


def instantiate(
    pattern: Pattern,
    target_resolution: int,
    placement: Placement | None = None,
) -> Drawing:
    """Stamp a single pattern onto the target grid, preserving proportions."""
    if target_resolution not in pattern.resolutions:
        raise CompositionError(
            f"El patrón '{pattern.id}' no soporta la resolución {target_resolution}."
        )
    factor = Fraction(target_resolution, pattern.structure.size)
    dx = placement.x if placement else 0
    dy = placement.y if placement else 0
    commands = [
        _scale_command(command, factor, target_resolution, dx, dy)
        for command in pattern.structure.commands
    ]
    return _validated(
        {
            "width": target_resolution,
            "height": target_resolution,
            "background": None,
            "palette": pattern.palette,
            "commands": commands,
        },
        context=f"Patrón '{pattern.id}'",
    )


def compose(
    items: Sequence[tuple[Pattern, Placement]],
    target_resolution: int,
) -> Drawing:
    """Stamp several patterns in order (later ones paint over earlier ones)."""
    if not items:
        raise CompositionError("No hay patrones que componer.")

    commands: list[dict[str, Any]] = []
    patterns: list[Pattern] = []
    for pattern, placement in items:
        if target_resolution not in pattern.resolutions:
            raise CompositionError(
                f"El patrón '{pattern.id}' no soporta la resolución {target_resolution}."
            )
        factor = Fraction(target_resolution, pattern.structure.size)
        patterns.append(pattern)
        commands.extend(
            _scale_command(command, factor, target_resolution, placement.x, placement.y)
            for command in pattern.structure.commands
        )

    return _validated(
        {
            "width": target_resolution,
            "height": target_resolution,
            "background": None,
            "palette": _merge_palettes(patterns, commands),
            "commands": commands,
        },
        context="Composición",
    )
