"""Validate a raw provider response into a safe, in-bounds Drawing."""

from __future__ import annotations

from typing import Any

from pydantic import ValidationError

from app.commands.models import (
    CircleCommand,
    Drawing,
    FillCommand,
    LineCommand,
    PixelCommand,
    PolygonCommand,
    RectCommand,
)
from app.core.errors import CommandValidationError


def _describe(error: dict[str, Any]) -> str:
    """Build a short diagnostic without Pydantic's `input` value."""
    location = ".".join(str(part) for part in error.get("loc", ()) if part != "commands")
    kind = error.get("type", "invalid_value")
    return f"{location or 'estructura'}: {kind}"


def _inside(x: int, y: int, width: int, height: int) -> bool:
    return 0 <= x < width and 0 <= y < height


def _check_bounds(drawing: Drawing) -> None:
    width, height = drawing.width, drawing.height

    for index, command in enumerate(drawing.commands):
        if isinstance(command, (PixelCommand, FillCommand)):
            ok = _inside(command.x, command.y, width, height)
        elif isinstance(command, LineCommand):
            ok = _inside(command.x1, command.y1, width, height) and _inside(
                command.x2, command.y2, width, height
            )
        elif isinstance(command, RectCommand):
            ok = (
                command.x >= 0
                and command.y >= 0
                and command.x + command.width <= width
                and command.y + command.height <= height
            )
        elif isinstance(command, CircleCommand):
            ok = (
                command.x - command.radius >= 0
                and command.x + command.radius < width
                and command.y - command.radius >= 0
                and command.y + command.radius < height
            )
        elif isinstance(command, PolygonCommand):
            ok = all(_inside(x, y, width, height) for x, y in command.points)
        else:  # pragma: no cover - discriminated union makes this unreachable
            ok = False

        if not ok:
            raise CommandValidationError(
                f"El comando {index + 1} ({command.type}) tiene coordenadas fuera del lienzo "
                f"de {width}x{height}."
            )


def validate_drawing(raw: Any) -> Drawing:
    """Parse and validate a provider payload, raising a safe AppError on failure."""
    try:
        drawing = Drawing.model_validate(raw)
    except ValidationError as exc:
        details = "; ".join(_describe(error) for error in exc.errors()[:3])
        raise CommandValidationError(
            f"El proveedor devolvió comandos no válidos ({details})."
        ) from None

    _check_bounds(drawing)
    return drawing
