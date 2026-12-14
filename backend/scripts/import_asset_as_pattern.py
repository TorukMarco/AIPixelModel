"""Puente skill -> biblioteca: importa un asset PNG como patrón (FASE 7C / B3).

Convierte un PNG RGBA cuadrado (16/32/64, alfa binario, colores forge40)
generado con `pixel-art-forge` en un patrón de la biblioteca local, pasando por
la ruta real de guardado: validación de modelo + validación de DSL +
escritura atómica de `PatternStore`.

Garantías que verifica antes de escribir nada:

1. Nada se sobrescribe: si el id ya existe en la biblioteca, aborta.
2. Conversión sin pérdidas: el patrón, re-renderizado con el motor de la app,
   debe ser píxel a píxel idéntico al PNG de origen.
3. Cada resolución declarada instancia correctamente (`instantiate_centered`).
4. Límites del DSL: <=16 colores, <= MAX_DRAW_COMMANDS comandos, dentro de
   la rejilla, colores de la paleta declarada.
5. Diagnóstico de calidad advisory (`analyze_pattern`, FASE 7B) por pantalla.

Uso (desde backend/):
    python scripts/import_asset_as_pattern.py \
        --png ../data/assets-7c/espada-hierro-1.png \
        --id espada-hierro-1 --category weapon_tool \
        --tags espada,hierro,importado,pixel-art-forge,mit

El origen/licencia del recurso vive en los tags y en el informe de fase
(docs/LOCAL_ART_BENCHMARK.md): los assets de esta fase se generaron con la
skill `pixel-art-forge` (MIT, khalil852) y son de creación propia del
proyecto; no se importa ningún recurso de terceros.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_ROOT))

from PIL import Image  # noqa: E402

from app.commands.models import Drawing  # noqa: E402
from app.core.config import settings  # noqa: E402
from app.pattern_engine.compose import instantiate_centered  # noqa: E402
from app.pattern_engine.models import Pattern  # noqa: E402
from app.pattern_engine.quality import analyze_pattern  # noqa: E402
from app.pattern_engine.store import PatternStore, PatternStoreError  # noqa: E402
from app.renderer.engine import render  # noqa: E402

# forge40: paleta normalizada de la biblioteca (FASE 7B). Debe coincidir con
# `python scripts/pixel_forge.py palettes` (skill pixel-art-forge, MIT).
FORGE40 = [
    # skin
    "#2b1610", "#4a2a1c", "#6b3f28", "#8f5734",
    "#b47443", "#d49a63", "#ecc38f", "#ffe1bd",
    # red
    "#2b0a0d", "#4a1216", "#6e1c20", "#96282a",
    "#bf3a35", "#de5b45", "#f28767", "#ffb894",
    # cloth blue
    "#0d1626", "#16263f", "#203a5c", "#2d5180",
    "#3f6ea6", "#5a91c8", "#8bb8e4", "#c3e0f7",
    # neutral
    "#101216", "#1e2228", "#31363f", "#4a515c",
    "#6a7280", "#8f97a5", "#b8c0cc", "#e2e7ee",
    # foliage
    "#0e1a0c", "#17290f", "#244016", "#345a1f",
    "#4a7a2c", "#64a03c", "#8ac457", "#b8e58a",
]

ALLOWED_SIZES = (16, 32, 64)
FORGE40_SET = set(FORGE40)

Segment = tuple[int, int, str]  # (x, ancho, color)


class ImportFailure(ValueError):
    """Problema bloqueante con mensaje para el usuario."""


def load_source(path: Path) -> Image.Image:
    """Load and validate the source PNG (RGBA, square, allowed size, binary alpha)."""
    try:
        image = Image.open(path)
        image.load()
    except OSError as exc:
        raise ImportFailure(f"No se pudo abrir el PNG: {exc}") from None
    if image.mode != "RGBA":
        raise ImportFailure(f"El PNG debe ser RGBA, es {image.mode}.")
    width, height = image.size
    if width != height or width not in ALLOWED_SIZES:
        raise ImportFailure(
            f"El PNG debe ser cuadrado de {ALLOWED_SIZES}, es {width}x{height}."
        )
    pixels = image.load()
    for y in range(height):
        for x in range(width):
            alpha = pixels[x, y][3]
            if alpha not in (0, 255):
                raise ImportFailure(
                    f"Alfa no binario en ({x},{y}): {alpha}. "
                    "El arte del proyecto usa alfa binario (sin semi-transparencia)."
                )
    return image


def _row_segments(row: list[str | None]) -> list[Segment]:
    """Horizontal run-length encoding of one row (transparent gaps skipped)."""
    segments: list[Segment] = []
    x = 0
    width = len(row)
    while x < width:
        colour = row[x]
        if colour is None:
            x += 1
            continue
        run = 1
        while x + run < width and row[x + run] == colour:
            run += 1
        segments.append((x, run, colour))
        x += run
    return segments


def _emit(commands: list[dict], key: Segment, rect: list[int]) -> None:
    x, run, colour = key
    y0, height = rect
    if run == 1 and height == 1:
        commands.append({"type": "pixel", "x": x, "y": y0, "color": colour})
    else:
        commands.append(
            {
                "type": "rect",
                "x": x,
                "y": y0,
                "width": run,
                "height": height,
                "color": colour,
            }
        )


def image_to_commands(image: Image.Image) -> list[dict]:
    """PNG -> DSL: RLE horizontal + fusión vertical en rectángulos.

    Los rectángulos forman una partición exacta de los píxeles opacos (se emiten
    al terminar cada columna), así que el orden de pintura no altera el resultado.
    """
    width, height = image.size
    pixels = image.load()
    grid: list[list[str | None]] = []
    used: set[str] = set()
    for y in range(height):
        row: list[str | None] = []
        for x in range(width):
            r, g, b, alpha = pixels[x, y]
            if alpha == 0:
                row.append(None)
                continue
            colour = f"#{r:02x}{g:02x}{b:02x}"
            if colour not in FORGE40_SET:
                raise ImportFailure(
                    f"Color fuera de forge40 en ({x},{y}): {colour}. "
                    "Genera el asset con la paleta forge40 antes de importar."
                )
            used.add(colour)
            row.append(colour)
        grid.append(row)

    commands: list[dict] = []
    active: dict[Segment, list[int]] = {}
    for y, row in enumerate(grid):
        segments = _row_segments(row)
        keys_here = set(segments)
        new_active: dict[Segment, list[int]] = {}
        for segment in segments:
            rect = active.get(segment)
            if rect is not None and rect[0] + rect[1] == y:
                rect[1] += 1
                new_active[segment] = rect
            else:
                new_active[segment] = [y, 1]
        for segment, rect in active.items():
            if segment not in keys_here:
                _emit(commands, segment, rect)
        active = new_active
    for segment, rect in active.items():
        _emit(commands, segment, rect)

    commands.sort(key=lambda command: (command["y"], command["x"]))
    if not commands:
        raise ImportFailure("El PNG no contiene ningún píxel opaco.")
    return commands


def build_payload(
    pattern_id: str,
    category: str,
    tags: list[str],
    resolutions: list[int],
    size: int,
    commands: list[dict],
    quality: int,
) -> dict:
    palette = sorted({command["color"] for command in commands})
    if len(palette) > 16:
        raise ImportFailure(
            f"El asset usa {len(palette)} colores; el máximo del DSL es 16."
        )
    if len(commands) > settings.max_commands:
        raise ImportFailure(
            f"La conversión produce {len(commands)} comandos; el máximo es "
            f"{settings.max_commands}."
        )
    return {
        "id": pattern_id,
        "category": category,
        "resolutions": resolutions,
        "palette": palette,
        "structure": {"size": size, "commands": commands},
        "tags": tags,
        "version": 1,
        "origin": "imported",
        "quality_estimated": quality,
    }


def verify_roundtrip(pattern: Pattern, source: Image.Image) -> None:
    """The pattern rendered by the app must equal the source PNG pixel by pixel."""
    drawing = Drawing(
        width=pattern.structure.size,
        height=pattern.structure.size,
        palette=pattern.palette,
        commands=pattern.structure.commands,
    )
    rendered = render(drawing).convert("RGBA")
    if rendered.size != source.size:
        raise ImportFailure(
            f"Roundtrip: tamaños distintos {rendered.size} vs {source.size}."
        )
    rendered_pixels = rendered.load()
    source_pixels = source.load()
    for y in range(source.size[1]):
        for x in range(source.size[0]):
            if rendered_pixels[x, y] != source_pixels[x, y]:
                raise ImportFailure(
                    f"Roundtrip perdido en ({x},{y}): render "
                    f"{rendered_pixels[x, y]} vs origen {source_pixels[x, y]}."
                )


def verify_resolutions(pattern: Pattern) -> None:
    """Every declared resolution must instantiate into a valid drawing."""
    for resolution in pattern.resolutions:
        try:
            instantiate_centered(pattern, resolution)
        except Exception as exc:  # noqa: BLE001 - any failure blocks the import
            raise ImportFailure(
                f"No se pudo instanciar '{pattern.id}' en {resolution}: {exc}"
            ) from None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--png", required=True, type=Path)
    parser.add_argument("--id", required=True)
    parser.add_argument("--category", required=True)
    parser.add_argument("--tags", required=True, help="etiquetas separadas por coma")
    parser.add_argument(
        "--resolutions",
        default="32,64",
        help="resoluciones declaradas (por defecto: nativa y x2)",
    )
    parser.add_argument("--quality", type=int, default=80)
    parser.add_argument(
        "--root",
        type=Path,
        default=None,
        help="raíz alternativa del almacén (por defecto: biblioteca viva)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="valida y verifica sin escribir en la biblioteca",
    )
    args = parser.parse_args(argv)

    try:
        resolutions = sorted({int(value) for value in args.resolutions.split(",")})
        if not resolutions or any(r not in ALLOWED_SIZES for r in resolutions):
            raise ImportFailure(f"Resoluciones inválidas: {args.resolutions!r}")

        source = load_source(args.png)
        commands = image_to_commands(source)
        payload = build_payload(
            args.id,
            args.category,
            [tag.strip() for tag in args.tags.split(",") if tag.strip()],
            resolutions,
            source.size[0],
            commands,
            args.quality,
        )
        pattern = Pattern.model_validate(payload)

        store = PatternStore(args.root)
        if store.get(pattern.id) is not None:
            raise ImportFailure(
                f"El patrón '{pattern.id}' ya existe; nada se sobrescribe."
            )

        verify_roundtrip(pattern, source)
        verify_resolutions(pattern)
        warnings = analyze_pattern(pattern)
    except ImportFailure as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    print(f"{pattern.id}: {pattern.structure.size}x{pattern.structure.size}, "
          f"{len(pattern.structure.commands)} comandos, "
          f"{len(pattern.palette or [])} colores, "
          f"resoluciones {pattern.resolutions}")
    print("  roundtrip: identico al PNG de origen (0 diferencias)")
    print("  instanciacion: OK en todas las resoluciones declaradas")
    if warnings:
        print("  avisos de calidad (advisory):")
        for warning in warnings:
            print(f"    - {warning}")
    else:
        print("  avisos de calidad (advisory): ninguno")

    if args.dry_run:
        print("  dry-run: no se ha escrito nada.")
        return 0

    try:
        path = store.save(pattern)
    except PatternStoreError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    print(f"  guardado: {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
