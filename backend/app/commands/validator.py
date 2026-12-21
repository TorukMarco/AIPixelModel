"""Validate a raw provider response into a safe, in-bounds Drawing."""

from __future__ import annotations

from typing import Any

from pydantic import ValidationError

from app.commands.models import (
    CircleCommand,
    ClusterCommand,
    Command,
    Drawing,
    EllipseCommand,
    EllipseOutlineCommand,
    FillCommand,
    LineCommand,
    PatchPayload,
    PixelCommand,
    PolygonCommand,
    PolygonOutlineCommand,
    RectCommand,
    RectOutlineCommand,
)
from app.core.config import settings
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
        elif isinstance(command, (RectCommand, RectOutlineCommand)):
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
        elif isinstance(command, (EllipseCommand, EllipseOutlineCommand)):
            ok = (
                command.x - command.radius_x >= 0
                and command.x + command.radius_x < width
                and command.y - command.radius_y >= 0
                and command.y + command.radius_y < height
            )
        elif isinstance(command, (PolygonCommand, PolygonOutlineCommand, ClusterCommand)):
            ok = all(_inside(x, y, width, height) for x, y in command.points)
        else:  # pragma: no cover - discriminated union makes this unreachable
            ok = False

        if not ok:
            raise CommandValidationError(
                f"El comando {index + 1} ({command.type}) tiene coordenadas fuera del lienzo "
                f"de {width}x{height}."
            )


def _check_palette(drawing: Drawing) -> None:
    if not drawing.palette:
        return
    allowed = set(drawing.palette)
    for index, command in enumerate(drawing.commands):
        if command.color.lower() not in {color.lower() for color in allowed}:
            raise CommandValidationError(
                f"El comando {index + 1} usa un color que no pertenece a la paleta."
            )


def _dedupe_colors(colors: list[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for color in colors:
        key = color.lower()
        if key not in seen:
            seen.add(key)
            result.append(color)
    return result


def _merge_patch_palette(
    base_palette: list[str] | None,
    patch_palette: list[str] | None,
    commands: list[Command],
) -> list[str] | None:
    if patch_palette is not None:
        allowed_lower = {c.lower() for c in patch_palette} | {
            c.lower() for c in (base_palette or [])
        }
        for index, command in enumerate(commands):
            if command.color.lower() not in allowed_lower:
                raise CommandValidationError(
                    f"El comando {index + 1} usa un color que no pertenece a la paleta."
                )
        combined = _dedupe_colors([*(base_palette or []), *patch_palette])
        if len(combined) <= 16:
            return combined
        used = _dedupe_colors([command.color for command in commands])
        prioritized = _dedupe_colors([*patch_palette, *used, *(base_palette or [])])
        if len(prioritized) > 16 and len(_dedupe_colors([*patch_palette, *used])) > 16:
            raise CommandValidationError(
                "La modificación supera el máximo de 16 colores en la paleta."
            )
        return prioritized[:16]

    if base_palette is None:
        return None

    extended = _dedupe_colors([*base_palette, *(command.color for command in commands)])
    if len(extended) > 16:
        raise CommandValidationError(
            "La modificación supera el máximo de 16 colores en la paleta."
        )
    return extended


def validate_patch(raw: Any, base: Drawing, expected_size: int | None = None) -> Drawing:
    """Validate a patch and return it as a Drawing based on the current canvas."""
    try:
        payload = PatchPayload.model_validate(raw)
    except ValidationError as exc:
        details = "; ".join(_describe(error) for error in exc.errors()[:3])
        raise CommandValidationError(
            f"El proveedor devolvió una modificación no válida ({details})."
        ) from None

    effective_palette = _merge_patch_palette(
        base.palette, payload.palette, payload.commands
    )

    full = {
        "width": base.width,
        "height": base.height,
        "background": base.background,
        "palette": effective_palette,
        "commands": [command.model_dump(mode="json") for command in payload.commands],
    }
    return validate_drawing(full, expected_size=expected_size)


def validate_drawing_context(raw: Any, expected_size: int | None = None) -> Drawing:
    """Validate a Drawing context sent to /api/modify, bounding oversized histories safely."""
    if (
        isinstance(raw, dict)
        and isinstance(raw.get("commands"), list)
        and len(raw["commands"]) > settings.max_commands
    ):
        commands = raw["commands"]
        max_context = settings.max_commands * 4
        if len(commands) > max_context:
            raise CommandValidationError(
                "El historial de comandos del dibujo excede el máximo permitido."
            )
        # Validate every command chunk strictly before compacting to max_commands.
        for start in range(0, len(commands), settings.max_commands):
            chunk = dict(raw)
            chunk["commands"] = commands[start : start + settings.max_commands]
            validate_drawing(chunk, expected_size=expected_size)
        compacted = dict(raw)
        compacted["commands"] = commands[-settings.max_commands :]
        return validate_drawing(compacted, expected_size=expected_size)

    return validate_drawing(raw, expected_size=expected_size)


def validate_drawing(raw: Any, expected_size: int | None = None) -> Drawing:
    """Parse and validate a provider payload, raising a safe AppError on failure."""
    try:
        drawing = Drawing.model_validate(raw)
    except ValidationError as exc:
        details = "; ".join(_describe(error) for error in exc.errors()[:3])
        raise CommandValidationError(
            f"El proveedor devolvió comandos no válidos ({details})."
        ) from None

    if expected_size is not None and drawing.width != expected_size:
        raise CommandValidationError(
            f"El proveedor devolvió un lienzo de {drawing.width}x{drawing.height} "
            f"en lugar de {expected_size}x{expected_size}."
        )

    _check_bounds(drawing)
    _check_palette(drawing)
    return drawing
