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
    def coord(value: int, offset: int) -> int:
        # Floor keeps scaled shapes inside the target grid; the offset is added
        # afterwards without clamping so bad placements fail validation loudly.
        return min(target - 1, max(0, math.floor(value * factor))) + offset

    def size(value: int) -> int:
        return max(1, math.floor(value * factor))

    dumped = command.model_dump(mode="json")
    kind = command.type

    if kind in ("pixel", "fill"):
        dumped["x"], dumped["y"] = coord(dumped["x"], dx), coord(dumped["y"], dy)
    elif kind == "line":
        dumped["x1"], dumped["y1"] = coord(dumped["x1"], dx), coord(dumped["y1"], dy)
        dumped["x2"], dumped["y2"] = coord(dumped["x2"], dx), coord(dumped["y2"], dy)
    elif kind in ("rect", "rect_outline"):
        dumped["x"], dumped["y"] = coord(dumped["x"], dx), coord(dumped["y"], dy)
        dumped["width"] = size(dumped["width"])
        dumped["height"] = size(dumped["height"])
    elif kind == "circle":
        dumped["x"], dumped["y"] = coord(dumped["x"], dx), coord(dumped["y"], dy)
        dumped["radius"] = size(dumped["radius"])
    elif kind in ("ellipse", "ellipse_outline"):
        dumped["x"], dumped["y"] = coord(dumped["x"], dx), coord(dumped["y"], dy)
        dumped["radius_x"] = size(dumped["radius_x"])
        dumped["radius_y"] = size(dumped["radius_y"])
    elif kind in ("polygon", "polygon_outline", "cluster"):
        dumped["points"] = [[coord(x, dx), coord(y, dy)] for x, y in dumped["points"]]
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


def _commands_bbox(commands: list[dict[str, Any]]) -> tuple[int, int, int, int]:
    """Inclusive bounding box (left, top, right, bottom) of scaled commands."""
    left = top = 10**9
    right = bottom = -10**9

    def touch(x0: int, y0: int, x1: int, y1: int) -> None:
        nonlocal left, top, right, bottom
        left, top = min(left, x0), min(top, y0)
        right, bottom = max(right, x1), max(bottom, y1)

    for command in commands:
        kind = str(command["type"])
        if kind in ("pixel", "fill"):
            touch(command["x"], command["y"], command["x"], command["y"])
        elif kind == "line":
            touch(
                min(command["x1"], command["x2"]),
                min(command["y1"], command["y2"]),
                max(command["x1"], command["x2"]),
                max(command["y1"], command["y2"]),
            )
        elif kind in ("rect", "rect_outline"):
            touch(
                command["x"],
                command["y"],
                command["x"] + command["width"] - 1,
                command["y"] + command["height"] - 1,
            )
        elif kind == "circle":
            touch(
                command["x"] - command["radius"],
                command["y"] - command["radius"],
                command["x"] + command["radius"],
                command["y"] + command["radius"],
            )
        elif kind in ("ellipse", "ellipse_outline"):
            touch(
                command["x"] - command["radius_x"],
                command["y"] - command["radius_y"],
                command["x"] + command["radius_x"],
                command["y"] + command["radius_y"],
            )
        else:  # polygon, polygon_outline, cluster
            xs = [point[0] for point in command["points"]]
            ys = [point[1] for point in command["points"]]
            touch(min(xs), min(ys), max(xs), max(ys))
    return left, top, right, bottom


def instantiate_centered(pattern: Pattern, target_resolution: int) -> Drawing:
    """Instantiate a pattern centered on the target grid (best-effort local output)."""
    if target_resolution not in pattern.resolutions:
        raise CompositionError(
            f"El patrón '{pattern.id}' no soporta la resolución {target_resolution}."
        )
    factor = Fraction(target_resolution, pattern.structure.size)
    base = [
        _scale_command(command, factor, target_resolution, 0, 0)
        for command in pattern.structure.commands
    ]
    left, top, right, bottom = _commands_bbox(base)
    dx = (target_resolution - (right - left + 1)) // 2 - left
    dy = (target_resolution - (bottom - top + 1)) // 2 - top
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
        context=f"Patrón '{pattern.id}' centrado",
    )


def pack_patterns(patterns: Sequence[Pattern], target_resolution: int) -> Drawing:
    """Stamp patterns left-to-right, top-to-bottom with 1px gaps.

    Deterministic packing: unsupported patterns (wrong resolution), patterns
    that do not fit the canvas, patterns whose scaled fragment is illegal, or
    patterns that would push the palette past 16 colors are skipped. At least
    one pattern must be placed or CompositionError is raised.
    """
    if not patterns:
        raise CompositionError("No hay patrones que componer.")

    placed_commands: list[dict[str, Any]] = []
    placed_patterns: list[Pattern] = []
    colors: set[str] = set()
    cursor_x = 0
    cursor_y = 0
    row_height = 0

    for pattern in patterns:
        if target_resolution not in pattern.resolutions:
            continue
        factor = Fraction(target_resolution, pattern.structure.size)
        base = [
            _scale_command(command, factor, target_resolution, 0, 0)
            for command in pattern.structure.commands
        ]
        left, top, right, bottom = _commands_bbox(base)
        width = right - left + 1
        height = bottom - top + 1
        if width > target_resolution or height > target_resolution:
            continue
        if cursor_x + width > target_resolution:
            cursor_x = 0
            cursor_y += row_height + 1
            row_height = 0
        if cursor_y + height > target_resolution:
            continue
        dx = cursor_x - left
        dy = cursor_y - top
        commands = [
            _scale_command(command, factor, target_resolution, dx, dy)
            for command in pattern.structure.commands
        ]
        pattern_colors = {str(command["color"]).lower() for command in commands}
        if len(colors | pattern_colors) > 16:
            continue
        try:
            _validated(
                {
                    "width": target_resolution,
                    "height": target_resolution,
                    "background": None,
                    "palette": pattern.palette,
                    "commands": commands,
                },
                context=f"Patrón '{pattern.id}'",
            )
        except CompositionError:
            continue
        placed_commands.extend(commands)
        placed_patterns.append(pattern)
        colors |= pattern_colors
        cursor_x += width + 1
        row_height = max(row_height, height)

    if not placed_commands:
        raise CompositionError("Ningún patrón pudo componerse en el lienzo solicitado.")

    return _validated(
        {
            "width": target_resolution,
            "height": target_resolution,
            "background": None,
            "palette": _merge_palettes(placed_patterns, placed_commands),
            "commands": placed_commands,
        },
        context="Composición",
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
