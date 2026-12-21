"""Importador unificado de recursos a la biblioteca de patrones (FASE 7E).

Un solo punto de entrada con tres adaptadores de entrada y las etapas del
flujo definitivo (ver `docs/IMPORTERS_AUDIT.md`, sección 4):

1. definir/detectar la cuadrícula (hojas: `--cell` / `--grid` / `--atlas`
   o autodetección por separadores transparentes);
2. separar celdas y descartar las vacías;
3. normalizar a forge40 (estricto por defecto, `--snap` con informe);
4. revisar (roundtrip píxel a píxel, resoluciones y advisory);
5. incorporar con `PatternStore` y política de colisiones (`--dry-run`
   disponible): todos los ids se reservan ANTES del primer guardado;
6. registrar procedencia en `import-log.jsonl` (JSONL, junto a la raíz
   del almacén; `backend/data/` está gitignored).

Ejemplos:

    python scripts/import_assets.py --source png --input assets/espada.png \
        --id espada-hierro-1 --category weapon_tool --tags importado,7e

    python scripts/import_assets.py --source sheet --input sheets/hero.png \
        --id hero --category character --cell 32x32 --snap

    python scripts/import_assets.py --source grid-spec --input specs/ \
        --category character --mirror-x --on-collision skip

Por defecto escribe en la biblioteca real; usa `--root` para apuntar a
otra raíz (las pruebas siempre lo hacen) y `--dry-run` para no escribir.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import get_args

BACKEND_ROOT = Path(__file__).resolve().parents[1]
for _path in (str(BACKEND_ROOT), str(Path(__file__).resolve().parent)):
    if _path not in sys.path:
        sys.path.insert(0, _path)

from PIL import Image  # noqa: E402

import pattern_ingest as ingest  # noqa: E402
from app.pattern_engine.models import (  # noqa: E402
    PATTERN_ID_PATTERN,
    Pattern,
    PatternCategory,
)
from app.pattern_engine.quality import analyze_pattern  # noqa: E402
from app.pattern_engine.store import PatternStore, PatternStoreError  # noqa: E402

ImportFailure = ingest.ImportFailure  # alias local para los mensajes de error


# -- Definiciones ---------------------------------------------------------------


@dataclass
class SourceUnit:
    """Un fichero fuente y los patrones que produce (1 PNG, 1 hoja o 1 spec)."""

    path: Path
    patterns: list[Pattern]
    report: dict[str, str] = field(default_factory=dict)  # informe de snap
    notes: list[str] = field(default_factory=list)  # avisos de proceso


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="import_assets",
        description=(
            "Importa PNG, hojas de sprites o grid specs a la biblioteca de "
            "patrones con las garantías del almacén."
        ),
    )
    parser.add_argument(
        "--source", required=True, choices=("png", "sheet", "grid-spec"),
        help="adaptador de entrada",
    )
    parser.add_argument(
        "--input", required=True, type=Path,
        help="PNG (png/sheet) o fichero .txt / directorio (grid-spec)",
    )
    parser.add_argument(
        "--category", required=True, choices=sorted(get_args(PatternCategory)),
        help="categoría del patrón",
    )
    parser.add_argument(
        "--tags", default="importado",
        help="etiquetas separadas por coma (mínimo una)",
    )
    parser.add_argument(
        "--id", default=None,
        help="id único (png) o prefijo (sheet/grid-spec de un solo fichero)",
    )
    parser.add_argument(
        "--resolutions", default=None,
        help="p. ej. 16,32 (por defecto: nativa y superiores)",
    )
    parser.add_argument(
        "--root", type=Path, default=None,
        help="raíz del almacén (por defecto: la biblioteca real)",
    )
    parser.add_argument(
        "--on-collision", choices=("fail", "skip", "suffix"), default="fail",
        help="qué hacer si un id ya existe (por defecto: fail, nada se sobrescribe)",
    )
    parser.add_argument("--quality", type=int, default=80, help="calidad estimada 0-100")
    parser.add_argument(
        "--snap", action="store_true",
        help="aproximar colores a forge40 en vez de rechazarlos",
    )
    parser.add_argument(
        "--alpha-threshold", type=int, default=None,
        help="umbral 1-255 para cuantizar alfa de hojas de terceros",
    )
    parser.add_argument("--dry-run", action="store_true", help="no escribe nada")
    parser.add_argument(
        "--log", type=Path, default=None,
        help="registro de procedencia (por defecto: junto a la raíz del almacén)",
    )
    sheet = parser.add_mutually_exclusive_group()
    sheet.add_argument("--cell", help="celda fija WxH, p. ej. 32x32 (solo sheet)")
    sheet.add_argument("--grid", help="rejilla COLSxROWS, p. ej. 8x4 (solo sheet)")
    sheet.add_argument(
        "--atlas", type=Path,
        help="atlas JSON de `pixel_art_forge sheet` (solo sheet)",
    )
    parser.add_argument(
        "--mirror-x", action="store_true",
        help="espejo horizontal para specs de media figura (solo grid-spec)",
    )
    return parser


# -- Validación de argumentos ---------------------------------------------------


def parse_tags(raw: str) -> list[str]:
    tags = [tag.strip().lower() for tag in raw.split(",") if tag.strip()]
    if not tags:
        raise ImportFailure("Debe indicarse al menos una etiqueta (--tags).")
    if len(tags) > 16:
        raise ImportFailure(f"Máximo 16 etiquetas, hay {len(tags)}.")
    return tags


def parse_resolutions(raw: str | None) -> list[int] | None:
    if raw is None:
        return None
    try:
        values = [int(part.strip()) for part in raw.split(",") if part.strip()]
    except ValueError:
        raise ImportFailure(
            f"Resoluciones inválidas: {raw!r} (formato 16,32)."
        ) from None
    if not values:
        raise ImportFailure("La lista de resoluciones está vacía.")
    bad = [value for value in values if value not in ingest.ALLOWED_SIZES]
    if bad:
        raise ImportFailure(f"Resoluciones no admitidas: {bad} (16, 32 o 64).")
    return list(dict.fromkeys(values))


def validate_args(args: argparse.Namespace) -> None:
    if args.id is not None and not re.fullmatch(PATTERN_ID_PATTERN, args.id):
        raise ImportFailure(
            f"--id inválido: {args.id!r} (minúsculas, dígitos, '-' o '_'; "
            "empieza por alfanumérico; máx. 64)."
        )
    if not 0 <= args.quality <= 100:
        raise ImportFailure(f"--quality fuera de rango: {args.quality} (0-100).")
    if args.alpha_threshold is not None and not 1 <= args.alpha_threshold <= 255:
        raise ImportFailure(
            f"--alpha-threshold fuera de rango: {args.alpha_threshold} (1-255)."
        )
    if args.source != "sheet" and (args.cell or args.grid or args.atlas):
        raise ImportFailure("--cell/--grid/--atlas solo aplican a --source sheet.")
    if args.source != "grid-spec" and args.mirror_x:
        raise ImportFailure("--mirror-x solo aplica a --source grid-spec.")
    if args.source == "grid-spec" and args.id and args.input.is_dir():
        raise ImportFailure(
            "--id solo puede usarse con un único spec (con varios, cada uno "
            "usa su campo name:)."
        )
    if args.source == "sheet" and not args.input.is_file():
        raise ImportFailure(f"No existe la hoja: {args.input}")


# -- Adaptador: PNG ------------------------------------------------------------


def convert(image: Image.Image, snap: bool) -> tuple[list[dict], dict[str, str]]:
    if snap:
        return ingest.image_to_commands_snap(image)
    return ingest.image_to_commands(image), {}


def make_pattern(
    args: argparse.Namespace, pattern_id: str, commands: list[dict], size: int
) -> Pattern:
    resolutions = parse_resolutions(args.resolutions) or ingest.default_resolutions(size)
    payload = ingest.build_payload(
        pattern_id,
        args.category,
        parse_tags(args.tags),
        resolutions,
        size,
        commands,
        args.quality,
    )
    pattern = Pattern.model_validate(payload)
    ingest.validate_pattern_dsl(pattern)  # pre-validación: lote atómico
    return pattern


def build_png_unit(args: argparse.Namespace) -> SourceUnit:
    if not args.input.is_file():
        raise ImportFailure(f"No existe el PNG: {args.input}")
    image = ingest.load_source(args.input, args.alpha_threshold)
    commands, report = convert(image, args.snap)
    pattern_id = args.id or ingest.slugify(args.input.stem)
    pattern = make_pattern(args, pattern_id, commands, image.size[0])
    ingest.verify_roundtrip(pattern, ingest.normalized_reference(image))
    ingest.verify_resolutions(pattern)
    return SourceUnit(args.input, [pattern], report)


# -- Adaptador: hojas de sprites ------------------------------------------------


def open_sheet(path: Path, alpha_threshold: int | None) -> Image.Image:
    try:
        image = Image.open(path)
        image.load()
    except OSError as exc:
        raise ImportFailure(f"No se pudo abrir la hoja: {exc}") from None
    if image.mode != "RGBA":
        raise ImportFailure(f"La hoja debe ser RGBA, es {image.mode}.")
    if alpha_threshold is not None:
        ingest.quantize_alpha(image, alpha_threshold)
    return image


def split_atlas(image: Image.Image, atlas_path: Path) -> list[tuple[int, int, Image.Image]]:
    """Celdas desde un atlas JSON: con `frames` recorta cada entrada (en
    orden); si no, usa `cell` [w, h] y divide por mosaico."""
    try:
        data = json.loads(atlas_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ImportFailure(f"No se pudo leer el atlas: {exc}") from None
    frames = data.get("frames") if isinstance(data, dict) else None
    if isinstance(frames, list) and frames:
        cells: list[tuple[int, int, Image.Image]] = []
        for index, frame in enumerate(frames):
            try:
                x, y = int(frame["x"]), int(frame["y"])
                width, height = int(frame["w"]), int(frame["h"])
            except (KeyError, TypeError, ValueError):
                raise ImportFailure(
                    f"Frame {index} del atlas sin x/y/w/h válidos."
                ) from None
            if x < 0 or y < 0 or width < 1 or height < 1:
                raise ImportFailure(f"Frame {index} del atlas con valores inválidos.")
            if x + width > image.size[0] or y + height > image.size[1]:
                raise ImportFailure(
                    f"Frame {index} del atlas fuera de los límites de la hoja."
                )
            cells.append((index, 0, image.crop((x, y, x + width, y + height))))
        return cells
    cell = data.get("cell") if isinstance(data, dict) else None
    if not (isinstance(cell, list) and len(cell) == 2):
        raise ImportFailure("El atlas no declara 'frames' ni 'cell' usables.")
    try:
        cell_w, cell_h = int(cell[0]), int(cell[1])
    except (TypeError, ValueError):
        raise ImportFailure(f"cell del atlas inválida: {cell!r}") from None
    return ingest.split_sheet(image, cell_w, cell_h)


def split_cells(args: argparse.Namespace, image: Image.Image) -> list[tuple[int, int, Image.Image]]:
    if args.cell:
        cell_w, cell_h = ingest.parse_cell(args.cell)
        return ingest.split_sheet(image, cell_w, cell_h)
    if args.grid:
        cols, rows = ingest.parse_grid(args.grid)
        width, height = image.size
        if width % cols or height % rows:
            raise ImportFailure(
                f"La hoja {width}x{height} no es divisible en {cols}x{rows}."
            )
        return ingest.split_sheet(image, width // cols, height // rows)
    if args.atlas:
        return split_atlas(image, args.atlas)
    return ingest.split_detected(image)


def build_sheet_unit(args: argparse.Namespace) -> SourceUnit:
    image = open_sheet(args.input, args.alpha_threshold)
    cells = split_cells(args, image)
    base = args.id or ingest.slugify(args.input.stem)
    patterns: list[Pattern] = []
    notes: list[str] = []
    report: dict[str, str] = {}
    for col, row, cell in cells:
        if ingest.is_empty_cell(cell):
            notes.append(f"celda col={col} fila={row} vacía: omitida")
            continue
        canvas = ingest.pad_to_canvas(cell)
        ingest.validate_image(canvas)
        commands, cell_report = convert(canvas, args.snap)
        report.update(cell_report)
        suffix = f"-{row:02d}{col:02d}"
        pattern_id = f"{base[: 64 - len(suffix)]}{suffix}"
        pattern = make_pattern(args, pattern_id, commands, canvas.size[0])
        ingest.verify_roundtrip(pattern, ingest.normalized_reference(canvas))
        ingest.verify_resolutions(pattern)
        patterns.append(pattern)
    if not patterns:
        raise ImportFailure("La hoja no contiene ninguna celda con contenido.")
    return SourceUnit(args.input, patterns, report, notes)


# -- Adaptador: grid specs ------------------------------------------------------


def build_spec_units(args: argparse.Namespace) -> list[SourceUnit]:
    if args.input.is_dir():
        files = sorted(path for path in args.input.glob("*.txt") if path.is_file())
        if not files:
            raise ImportFailure(f"No hay ficheros .txt en {args.input}")
    elif args.input.is_file():
        files = [args.input]
    else:
        raise ImportFailure(f"No existe: {args.input}")
    single = len(files) == 1
    units: list[SourceUnit] = []
    for path in files:
        legend, rows = ingest.parse_spec(path, args.mirror_x)
        commands, report = ingest.spec_to_commands(legend, rows)
        size = ingest.canvas_size(len(rows[0]), len(rows))
        if args.id and single:
            pattern_id = args.id
        else:
            pattern_id = ingest.slugify(ingest.spec_name(path))
        pattern = make_pattern(args, pattern_id, commands, size)
        reference = ingest._reference_image(legend, rows)
        ingest.verify_roundtrip(pattern, reference)
        ingest.verify_resolutions(pattern)
        units.append(SourceUnit(path, [pattern], report))
    return units


def collect_units(args: argparse.Namespace) -> list[SourceUnit]:
    if args.source == "png":
        return [build_png_unit(args)]
    if args.source == "sheet":
        return [build_sheet_unit(args)]
    return build_spec_units(args)


# -- Etapas 5-6: incorporar y registrar ----------------------------------------


def review(units: list[SourceUnit]) -> None:
    """Etapa 4: imprime el informe de revisión (advisory, sin bloquear)."""
    print("== revisión ==")
    for unit in units:
        for pattern in unit.patterns:
            warnings = analyze_pattern(pattern)
            print(
                f"  {pattern.id} [{pattern.category}] "
                f"{pattern.structure.size}x{pattern.structure.size} "
                f"res={','.join(str(r) for r in pattern.resolutions)} "
                f"colores={len(pattern.palette or [])} "
                f"comandos={len(pattern.structure.commands)}"
            )
            print(f"    avisos: {'; '.join(warnings) if warnings else 'ninguno'}")
            if unit.report:
                for source_colour, mapped in sorted(unit.report.items()):
                    print(f"    snap: {source_colour} -> {mapped}")
        for note in unit.notes:
            print(f"    nota: {note}")


def run(args: argparse.Namespace) -> int:
    validate_args(args)
    units = collect_units(args)
    patterns = [pattern for unit in units for pattern in unit.patterns]
    store = PatternStore(args.root)
    assigned = ingest.allocate_ids(store, patterns, args.on_collision)
    review(units)

    if args.dry_run:
        for original, pattern in zip(patterns, assigned):
            if pattern is None:
                print(f"nota: {original.id} se omitiría (--on-collision skip)")
            elif pattern.id != original.id:
                print(f"nota: {original.id} -> {pattern.id} (--on-collision suffix)")
        ready = sum(1 for pattern in assigned if pattern is not None)
        print(f"== dry-run: {ready} patrones listos; no se escribe nada ==")
        return 0

    log_path = args.log or (store.root.parent / "import-log.jsonl")
    total = 0
    cursor = 0
    for unit in units:
        kept: list[str] = []
        for original in unit.patterns:
            pattern = assigned[cursor]
            cursor += 1
            if pattern is None:
                note = f"{original.id} omitido por --on-collision skip"
                unit.notes.append(note)
                print(f"nota: {note}")
                continue
            store.save(pattern)
            kept.append(pattern.id)
            total += 1
        if kept:
            ingest.append_import_log(
                {
                    "phase": "fase-7e",
                    "source": args.source,
                    "input": str(unit.path),
                    "sha256": ingest.file_sha256(unit.path),
                    "category": args.category,
                    "ids": kept,
                    "snap": unit.report or None,
                    "notes": unit.notes,
                },
                path=log_path,
            )
            for pattern_id in kept:
                print(f"guardado: {pattern_id}")
    print(f"{total} patrones importados en {store.root}")
    print(f"procedencia: {log_path}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return run(args)
    except (ingest.ImportFailure, PatternStoreError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
