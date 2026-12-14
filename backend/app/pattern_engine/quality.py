"""Advisory quality analysis for patterns saved through the API (FASE 7B).

Diagnostic only: findings come back as warnings in the save response and
never block a save. Thresholds mirror the `pixel-art-forge audit` checks
adopted in the FASE 7A benchmark (2% isolated pixels, 16 colours).
"""

from __future__ import annotations

from PIL import Image

from app.commands.models import Command, Drawing
from app.pattern_engine.models import Pattern
from app.renderer.engine import render

ISOLATED_LIMIT = 0.02
MAX_COLOURS = 16


def used_colours(commands: list[Command]) -> set[str]:
    """Distinct colours referenced by the commands (normalised to lowercase)."""
    return {command.color.lower() for command in commands}


def isolated_pixels(image: Image.Image) -> tuple[int, int]:
    """(isolated, opaque): opaque pixels with fewer than two opaque neighbours."""
    pixels = image.load()
    width, height = image.size
    opaque = 0
    isolated = 0
    for y in range(height):
        for x in range(width):
            if pixels[x, y][3] == 0:
                continue
            opaque += 1
            neighbours = 0
            for nx, ny in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
                if 0 <= nx < width and 0 <= ny < height and pixels[nx, ny][3] != 0:
                    neighbours += 1
            if neighbours < 2:
                isolated += 1
    return isolated, opaque


def analyze_pattern(pattern: Pattern) -> list[str]:
    """Return Spanish advisory warnings for a pattern (empty when clean)."""
    warnings: list[str] = []
    commands = pattern.structure.commands
    colours = used_colours(commands)

    if pattern.palette is not None:
        declared = {colour.lower() for colour in pattern.palette}
        missing = sorted(colours - declared)
        if missing:
            warnings.append(
                "Deriva de paleta: colores usados sin declarar en la paleta: "
                + ", ".join(missing)
                + "."
            )

    if len(colours) > MAX_COLOURS:
        warnings.append(
            f"Demasiados colores: {len(colours)} (máximo recomendado: {MAX_COLOURS})."
        )

    try:
        drawing = Drawing(
            width=pattern.structure.size,
            height=pattern.structure.size,
            palette=pattern.palette,
            commands=commands,
        )
        image = render(drawing)
    except Exception:  # pragma: no cover - advisory check must never break a save
        image = None

    if image is not None:
        isolated, opaque = isolated_pixels(image)
        if opaque and isolated / opaque > ISOLATED_LIMIT:
            share = 100 * isolated / opaque
            warnings.append(
                f"Píxeles aislados: {isolated} de {opaque} ({share:.1f}%), "
                f"por encima del {int(ISOLATED_LIMIT * 100)}% recomendado."
            )

    return warnings
