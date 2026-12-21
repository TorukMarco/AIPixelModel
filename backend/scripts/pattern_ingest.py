"""Núcleo de ingesta de recursos gráficos a patrones (FASE 7E).

Una sola implementación para todos los adaptadores de importación:

- decodificación y validación de PNG (RGBA, cuadrado o celda, alfa binario,
  colores forge40 con modo estricto o por aproximación);
- conversión a comandos DSL (RLE horizontal + fusión vertical en rectángulos);
- parsing de *grid specs* (formato `legend`/paleta indexada, con espejo
  horizontal) — lógica adoptada del trabajo de la otra sesión
  (`import_grid_spec.py`, sin modificar su fichero original);
- separación de spritesheets por celda fija, por rejilla o autodetectada por
  separadores transparentes, con descarte de celdas vacías;
- construcción de payloads, verificación roundtrip/instanciación, guardado
  con política de colisiones sobre `PatternStore` y registro de procedencia
  en `import-log.jsonl`.

Sin CLI: los puntos de entrada son `import_asset_as_pattern.py` (PNG, FASE
7C) y `import_assets.py` (png | sheet | grid-spec, FASE 7E).
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from PIL import Image  # noqa: E402

from app.commands.models import Drawing  # noqa: E402
from app.commands.validator import validate_drawing  # noqa: E402
from app.core.config import settings  # noqa: E402
from app.core.errors import CommandValidationError  # noqa: E402
from app.pattern_engine.compose import instantiate_centered  # noqa: E402
from app.pattern_engine.models import Pattern  # noqa: E402
from app.pattern_engine.store import PatternStore  # noqa: E402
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

# Paleta PICO-8 de referencia (solo como puente para specs indexados).
PICO8 = [
    "#000000", "#1d2b53", "#7e2553", "#008751", "#ab5236", "#5f574f",
    "#c2c3c7", "#fff1e8", "#ff004d", "#ffa300", "#ffec27", "#00e436",
    "#29adff", "#83769c", "#ff77a8", "#ffccaa",
]

ALLOWED_SIZES = (16, 32, 64)
FORGE40_SET = set(FORGE40)
PALETTE_INDEX_CHARS = "0123456789abcdef"
_HEX_RE = re.compile(r"^#[0-9a-fA-F]{6}$")
# `  "k": "#1a1c2c"   # comment` o `  ".": transparent` (valor entrecomillado o no).
_LEGEND_RE = re.compile(r'^\s*"(.)"\s*:\s*"?([^"\s]+)')


class ImportFailure(ValueError):
    """Problema bloqueante con mensaje para el usuario."""


def _rgb(hex_colour: str) -> tuple[int, int, int]:
    return tuple(int(hex_colour[i:i + 2], 16) for i in (1, 3, 5))  # type: ignore[return-value]


_FORGE_RGB = {colour: _rgb(colour) for colour in FORGE40}


def snap_to_forge40(colour: str) -> str:
    """Mapea cualquier #rrggbb al miembro más cercano de forge40 (procedimiento B1)."""
    low = colour.lower()
    if low in _FORGE_RGB:
        return low
    r, g, b = _rgb(low)
    return min(
        FORGE40,
        key=lambda palette_colour: (
            (_FORGE_RGB[palette_colour][0] - r) ** 2
            + (_FORGE_RGB[palette_colour][1] - g) ** 2
            + (_FORGE_RGB[palette_colour][2] - b) ** 2
        ),
    )


def file_sha256(path: Path) -> str | None:
    """SHA-256 del fichero fuente para el registro de procedencia."""
    try:
        return hashlib.sha256(path.read_bytes()).hexdigest()
    except OSError:
        return None


# -- Entrada: PNG ------------------------------------------------------------


def quantize_alpha(image: Image.Image, threshold: int) -> None:
    """Cuantiza el alfa en lugar: alfa >= umbral -> 255, resto -> 0.

    Para hojas de terceros con semi-transparencia; debe llantearse antes de
    `check_binary_alpha`.
    """
    width, height = image.size
    pixels = image.load()
    for y in range(height):
        for x in range(width):
            pixels[x, y] = (
                *pixels[x, y][:3],
                255 if pixels[x, y][3] >= threshold else 0,
            )


def check_binary_alpha(image: Image.Image) -> None:
    """Rechaza el alfa semitransparente (el arte del proyecto es binario)."""
    width, height = image.size
    pixels = image.load()
    for y in range(height):
        for x in range(width):
            alpha = pixels[x, y][3]
            if alpha not in (0, 255):
                raise ImportFailure(
                    f"Alfa no binario en ({x},{y}): {alpha}. "
                    "El arte del proyecto usa alfa binario (sin semi-transparencia)."
                )


def validate_image(
    image: Image.Image, alpha_threshold: int | None = None
) -> Image.Image:
    """Valida una imagen en memoria (RGBA, tamaño permitido, alfa binario).

    Con `alpha_threshold` los semitransparentes se cuantizan antes de
    validar (para hojas de terceros).
    """
    if image.mode != "RGBA":
        raise ImportFailure(f"El PNG debe ser RGBA, es {image.mode}.")
    width, height = image.size
    if width != height or width not in ALLOWED_SIZES:
        raise ImportFailure(
            f"El PNG debe ser cuadrado de {ALLOWED_SIZES}, es {width}x{height}."
        )
    if alpha_threshold is not None:
        quantize_alpha(image, alpha_threshold)
    check_binary_alpha(image)
    return image


def load_source(path: Path, alpha_threshold: int | None = None) -> Image.Image:
    """Abre y valida el PNG de origen (RGBA, tamaño permitido, alfa binario)."""
    try:
        image = Image.open(path)
        image.load()
    except OSError as exc:
        raise ImportFailure(f"No se pudo abrir el PNG: {exc}") from None
    return validate_image(image, alpha_threshold)


# -- Núcleo: rejilla -> comandos DSL ----------------------------------------

Segment = tuple[int, int, str]  # (x, ancho, color)


def _row_segments(row: list[str | None]) -> list[Segment]:
    """Codificación por longitudes de run de una fila (huecos transparentes fuera)."""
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


def _commands_from_grid(
    grid: list[list[str | None]],
    *,
    snap: bool = False,
    report: dict[str, str] | None = None,
) -> list[dict]:
    """RLE horizontal + fusión vertical. Los rectángulos particionan los opacos."""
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
        raise ImportFailure("La imagen no contiene ningún píxel opaco.")
    return commands


def _grid_of(image: Image.Image, *, snap: bool, report: dict[str, str] | None) -> list[list[str | None]]:
    width, height = image.size
    pixels = image.load()
    grid: list[list[str | None]] = []
    for y in range(height):
        row: list[str | None] = []
        for x in range(width):
            r, g, b, alpha = pixels[x, y]
            if alpha == 0:
                row.append(None)
                continue
            colour = f"#{r:02x}{g:02x}{b:02x}"
            if colour not in FORGE40_SET:
                if not snap:
                    raise ImportFailure(
                        f"Color fuera de forge40 en ({x},{y}): {colour}. "
                        "Usa --snap para aproximar o genera el asset con forge40."
                    )
                mapped = snap_to_forge40(colour)
                if report is not None and mapped != colour:
                    report[colour] = mapped
                colour = mapped
            row.append(colour)
        grid.append(row)
    return grid


def image_to_commands(image: Image.Image) -> list[dict]:
    """Conversión estricta (FASE 7C): rechaza cualquier color fuera de forge40."""
    return _commands_from_grid(_grid_of(image, snap=False, report=None))


def image_to_commands_snap(
    image: Image.Image,
) -> tuple[list[dict], dict[str, str]]:
    """Conversión con aproximación a forge40; devuelve también el informe."""
    report: dict[str, str] = {}
    commands = _commands_from_grid(_grid_of(image, snap=True, report=report))
    return commands, report


# -- Payload y garantías -----------------------------------------------------


def default_resolutions(size: int) -> list[int]:
    """Nativa y superiores (16 -> [16,32,64], 32 -> [32,64], 64 -> [64])."""
    return [candidate for candidate in ALLOWED_SIZES if candidate >= size]


def canvas_size(width: int, height: int) -> int:
    """Menor lienzo permitido (16/32/64) que contiene una rejilla `width x height`.

    El DSL solo trabaja en cuadrados de tamaño permitido; una rejilla de
    specs no cuadrada (p. ej. 15x16 tras el espejo) se ancla en la esquina
    superior izquierda de ese lienzo.
    """
    needed = max(width, height)
    for size in ALLOWED_SIZES:
        if size >= needed:
            return size
    raise ImportFailure(
        f"La rejilla {width}x{height} supera el máximo del DSL (64)."
    )


def pad_to_canvas(image: Image.Image) -> Image.Image:
    """Ancla una imagen en la esquina superior izquierda de un lienzo 16/32/64.

    Permite importar celdas no cuadradas (p. ej. un sprite de 15x16 de una
    hoja) sobre el lienzo cuadrado que exige el DSL. Si ya es un lienzo
    permitido, la devuelve tal cual.
    """
    width, height = image.size
    size = canvas_size(width, height)
    if (width, height) == (size, size):
        return image
    canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    canvas.paste(image, (0, 0))
    return canvas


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


def normalized_reference(image: Image.Image) -> Image.Image:
    """Copia de la imagen con cada color opaco ya mapeado a forge40.

    Es la referencia de roundtrip: en modo snap el patrón dibuja los
    colores aproximados, no los originales (en modo estricto la imagen ya
    está en forge40 y esta función es identidad).
    """
    width, height = image.size
    source = image.load()
    result = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    target = result.load()
    for y in range(height):
        for x in range(width):
            r, g, b, alpha = source[x, y]
            if alpha == 0:
                continue
            red, green, blue = _rgb(snap_to_forge40(f"#{r:02x}{g:02x}{b:02x}"))
            target[x, y] = (red, green, blue, 255)
    return result


def _reference_image(legend: dict[str, str], rows: list[str]) -> Image.Image:
    """Rasteriza un grid spec a PNG de referencia para el roundtrip.

    Los colores se mapean a forge40 igual que en la conversión: la
    referencia es lo que el patrón resultante va a dibujar de verdad.
    """
    height = len(rows)
    width = len(rows[0])
    image = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    pixels = image.load()
    for y, row in enumerate(rows):
        for x, char in enumerate(row):
            colour = legend.get(char, "")
            if colour:
                r, g, b = _rgb(snap_to_forge40(colour))
                pixels[x, y] = (r, g, b, 255)
    return image


def verify_roundtrip(pattern: Pattern, source: Image.Image) -> None:
    """El patrón re-renderizado debe reproducir el origen píxel a píxel.

    Compara la región (0,0)-(w,h) del render: admite orígenes no cuadrados
    embebidos en una rejilla cuadrada permitida por el DSL.
    """
    drawing = Drawing(
        width=pattern.structure.size,
        height=pattern.structure.size,
        palette=pattern.palette,
        commands=pattern.structure.commands,
    )
    rendered = render(drawing).convert("RGBA").crop((0, 0, *source.size))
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
    """Toda resolución declarada debe instanciar en un dibujo válido."""
    for resolution in pattern.resolutions:
        try:
            instantiate_centered(pattern, resolution)
        except Exception as exc:  # noqa: BLE001 - cualquier fallo bloquea
            raise ImportFailure(
                f"No se pudo instanciar '{pattern.id}' en {resolution}: {exc}"
            ) from None


def validate_pattern_dsl(pattern: Pattern) -> None:
    """Valida el patrón como fragmento DSL legal (misma puerta que el almacén).

    Se ejecuta para TODO el lote antes del primer guardado: si algo no
    valida, no se escribe ni un patrón.
    """
    raw = {
        "width": pattern.structure.size,
        "height": pattern.structure.size,
        "background": None,
        "palette": pattern.palette,
        "commands": [
            command.model_dump(mode="json") for command in pattern.structure.commands
        ],
    }
    try:
        validate_drawing(raw)
    except CommandValidationError as exc:
        raise ImportFailure(f"Patrón '{pattern.id}' inválido: {exc.message}") from None


# -- Adaptador: grid specs (formato de la otra sesión, lógica adoptada) ------


def spec_name(path: Path) -> str:
    """Nombre declarado en el spec (`name:`) o el nombre del fichero."""
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("name:"):
            return line.split(":", 1)[1].strip() or path.stem
    return path.stem


def slugify(value: str) -> str:
    """Id apto para Pattern: minúsculas, [a-z0-9_-], empieza alfanumérico."""
    slug = re.sub(r"[^a-z0-9_-]+", "-", value.strip().lower()).strip("-")
    slug = re.sub(r"-{2,}", "-", slug)
    if not slug or not re.match(r"^[a-z0-9]", slug):
        slug = f"s{slug}" if slug else "sprite"
    return slug[:64]


def parse_spec(path: Path, mirror_x: bool) -> tuple[dict[str, str], list[str]]:
    """Lee un grid spec (legend con valores entrecomillados o no, o paleta
    indexada pico8) y devuelve (char -> color, filas)."""
    legend: dict[str, str] = {}
    palette_name: str | None = None
    rows: list[str] = []
    in_grid = False
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise ImportFailure(f"No se pudo leer el spec: {exc}") from None
    for raw in text.splitlines():
        line = raw.rstrip("\r")
        if in_grid:
            if not line or line.lstrip().startswith("#"):
                continue
            if re.match(r"^\S", line) and ":" in line and not rows:
                key = line.split(":", 1)[0].strip()
                if key != "grid":
                    raise ImportFailure(f"Clave inesperada tras grid: {key}")
                continue
            rows.append(line)
            continue
        if line.strip().startswith("legend:"):
            continue
        match = _LEGEND_RE.match(line)
        if match:
            char, value = match.groups()
            if value.lower() in ("transparent", "none", "clear"):
                legend[char] = ""
            elif _HEX_RE.match(value):
                legend[char] = value.lower()
            else:
                raise ImportFailure(f"Color de legend no válido: {value!r}")
            continue
        if line.startswith("palette:"):
            palette_name = line.split(":", 1)[1].strip().lower()
            continue
        if line.startswith("grid:"):
            in_grid = True
            continue
        # comentarios / name:
    if not rows:
        raise ImportFailure("El spec no contiene filas de grid.")
    width = len(rows[0])
    if any(len(row) != width for row in rows):
        raise ImportFailure("Las filas del grid no tienen todas la misma anchura.")
    if palette_name == "pico8":
        if width > len(PALETTE_INDEX_CHARS):
            raise ImportFailure("Grid más ancho que la paleta indexada.")
        for row in rows:
            for char in row:
                # `.` es el transparente por convención (como en legend); el
                # original lo rechazaba aquí y hacía inalcanzable su propia
                # línea `legend["."] = ""`.
                if char != "." and char not in PALETTE_INDEX_CHARS:
                    raise ImportFailure(f"Carácter fuera de la paleta pico8: {char!r}")
        legend = {
            char: PICO8[PALETTE_INDEX_CHARS.index(char)]
            for char in PALETTE_INDEX_CHARS
        }
        legend["."] = ""
    if not legend:
        raise ImportFailure("El spec no declara legend ni paleta conocida.")
    unknown = sorted({char for row in rows for char in row if char not in legend})
    if unknown:
        raise ImportFailure(f"Carácter sin legend en el grid: {unknown[0]!r}")
    if mirror_x:
        rows = [row + row[-2::-1] for row in rows]
    return legend, rows


def spec_to_commands(
    legend: dict[str, str], rows: list[str]
) -> tuple[list[dict], dict[str, str]]:
    """Grid spec -> comandos DSL aproximando cada color a forge40."""
    grid: list[list[str | None]] = []
    report: dict[str, str] = {}
    for row in rows:
        grid_row: list[str | None] = []
        for char in row:
            source = legend.get(char)
            if source is None:
                raise ImportFailure(f"Carácter sin legend en el grid: {char!r}")
            if not source:
                grid_row.append(None)
                continue
            mapped = snap_to_forge40(source)
            if mapped != source.lower():
                report[source.lower()] = mapped
            grid_row.append(mapped)
        grid.append(grid_row)
    return _commands_from_grid(grid), report


# -- Adaptador: spritesheets -------------------------------------------------


def _detected_bands(
    image: Image.Image,
) -> tuple[list[tuple[int, int]], list[tuple[int, int]]]:
    """Bandas de contenido (origen, tamaño) separadas por filas/columnas
    totalmente transparentes. Exige bandas uniformes (mismo tamaño)."""
    width, height = image.size
    pixels = image.load()

    def bands(length: int, is_separator) -> list[tuple[int, int]]:
        result: list[tuple[int, int]] = []
        start: int | None = None
        for index in range(length):
            if is_separator(index):
                if start is not None:
                    result.append((start, index - start))
                    start = None
            elif start is None:
                start = index
        if start is not None:
            result.append((start, length - start))
        return result

    col_bands = bands(
        width,
        lambda x: all(pixels[x, y][3] == 0 for y in range(height)),
    )
    row_bands = bands(
        height,
        lambda y: all(pixels[x, y][3] == 0 for x in range(width)),
    )
    if not col_bands or not row_bands:
        raise ImportFailure(
            "No se pudo detectar la cuadrícula: la hoja no tiene separadores "
            "totalmente transparentes. Usa --cell o --grid."
        )
    # Una banda que abarca todo el eje no aporta fronteras de celdas: solo es
    # interpretable si su tamaño es un tamaño permitido (p. ej. una hoja de
    # una sola columna de 16 px). Un eje de 48 px sin separadores, en cambio,
    # podría ser 3x16 y aquí no se puede adivinar.
    for length, axis_bands in ((width, col_bands), (height, row_bands)):
        if (
            len(axis_bands) == 1
            and axis_bands[0][1] == length
            and length not in ALLOWED_SIZES
        ):
            raise ImportFailure(
                "No se pudo detectar la cuadrícula: la hoja no tiene separadores "
                "totalmente transparentes. Usa --cell o --grid."
            )
    if len({size for _, size in col_bands}) != 1 or len(
        {size for _, size in row_bands}
    ) != 1:
        raise ImportFailure(
            "Cuadrícula irregular (celdas de distinto tamaño entre "
            "separadores). Usa --cell o --grid."
        )
    return col_bands, row_bands


def detect_grid(image: Image.Image) -> tuple[int, int]:
    """Detecta el tamaño de celda por separadores (filas/columnas totalmente
    transparentes). Si no hay separadores o las bandas son irregulares, falla."""
    col_bands, row_bands = _detected_bands(image)
    return col_bands[0][1], row_bands[0][1]


def split_detected(image: Image.Image) -> list[tuple[int, int, Image.Image]]:
    """Celdas cortadas en las bandas detectadas: admite separadores
    transparentes entre celdas (la hoja no hace falta que sea múltiplo)."""
    col_bands, row_bands = _detected_bands(image)
    cells: list[tuple[int, int, Image.Image]] = []
    for row, (y, height) in enumerate(row_bands):
        for col, (x, width) in enumerate(col_bands):
            cells.append((col, row, image.crop((x, y, x + width, y + height))))
    return cells


def parse_cell(value: str) -> tuple[int, int]:
    """`WxH` -> tupla."""
    match = re.fullmatch(r"(\d+)x(\d+)", value.strip().lower())
    if not match:
        raise ImportFailure(f"Celda inválida: {value!r} (formato WxH).")
    return int(match.group(1)), int(match.group(2))


def parse_grid(value: str) -> tuple[int, int]:
    """`COLSxROWS` -> tupla."""
    match = re.fullmatch(r"(\d+)x(\d+)", value.strip().lower())
    if not match:
        raise ImportFailure(f"Rejilla inválida: {value!r} (formato COLSxROWS).")
    cols, rows = int(match.group(1)), int(match.group(2))
    if cols < 1 or rows < 1:
        raise ImportFailure(f"Rejilla inválida: {value!r} (mínimo 1x1).")
    return cols, rows


def split_sheet(
    image: Image.Image, cell_w: int, cell_h: int
) -> list[tuple[int, int, Image.Image]]:
    """Divide la hoja en celdas (col, row, imagen). Exige divisibilidad exacta."""
    width, height = image.size
    if cell_w < 1 or cell_h < 1:
        raise ImportFailure(f"Tamaño de celda inválido: {cell_w}x{cell_h}.")
    if width % cell_w or height % cell_h:
        raise ImportFailure(
            f"La hoja {width}x{height} no es múltiplo de la celda "
            f"{cell_w}x{cell_h}."
        )
    cells: list[tuple[int, int, Image.Image]] = []
    for row in range(height // cell_h):
        for col in range(width // cell_w):
            box = (
                col * cell_w,
                row * cell_h,
                (col + 1) * cell_w,
                (row + 1) * cell_h,
            )
            cells.append((col, row, image.crop(box)))
    return cells


def is_empty_cell(image: Image.Image) -> bool:
    """True si la celda no tiene ningún píxel opaco (alfa máximo == 0).

    Ojo: mirar el mínimo del alfa clasificaría como vacía cualquier celda
    con margen transparente; lo que importa es si hay algún píxel opaco.
    """
    return image.getextrema()[3][1] == 0


# -- Persistencia: colisiones, guardado y procedencia -----------------------


def allocate_id(
    store: PatternStore,
    pattern: Pattern,
    on_collision: str,
    taken: frozenset[str] | set[str] = frozenset(),
) -> Pattern | None:
    """Aplica la política de colisiones. `None` significa «omítelo».

    `taken` añade los ids ya reservados en el propio lote: una importación
    por lote no debe poder escribir dos veces el mismo id aunque ninguno
    exista aún en la biblioteca.
    """

    def free(candidate: str) -> bool:
        return candidate not in taken and store.get(candidate) is None

    if free(pattern.id):
        return pattern
    if on_collision == "fail":
        raise ImportFailure(
            f"El patrón '{pattern.id}' ya existe (biblioteca o propio lote); "
            "nada se sobrescribe (usa --on-collision skip|suffix para decidirlo)."
        )
    if on_collision == "skip":
        return None
    if on_collision == "suffix":
        for number in range(2, 1000):
            suffix = f"-{number}"
            candidate = f"{pattern.id[: 64 - len(suffix)]}{suffix}"
            if free(candidate):
                return pattern.model_copy(update={"id": candidate})
        raise ImportFailure(f"No se encontró un id libre para '{pattern.id}'.")
    raise ImportFailure(f"Política de colisión desconocida: {on_collision!r}.")


def allocate_ids(
    store: PatternStore, patterns: list[Pattern], on_collision: str
) -> list[Pattern | None]:
    """Reserva todos los ids ANTES de escribir nada (política fail = atómico)."""
    taken: set[str] = set()
    allocated: list[Pattern | None] = []
    for pattern in patterns:
        result = allocate_id(store, pattern, on_collision, taken)
        if result is not None:
            taken.add(result.id)
        allocated.append(result)
    return allocated


def append_import_log(entry: dict, path: Path | None = None) -> Path:
    """Registro de procedencia: JSONL append-only en backend/data/ (gitignored)."""
    target = path or (BACKEND_ROOT / "data" / "import-log.jsonl")
    target.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        **entry,
    }
    with target.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(payload, ensure_ascii=False, sort_keys=True) + "\n")
    return target
