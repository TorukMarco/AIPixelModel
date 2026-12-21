"""FASE 7E: núcleo de ingesta (`scripts/pattern_ingest.py`).

Cubre las garantías del flujo unificado de importación: gates de entrada
(RGBA, tamaño permitido, alfa binario con umbral), conversión a comandos
DSL verificada píxel a píxel, los dos modos de normalización forge40
(strict / snap), el parser de grid specs (legend, pico8 indexado, espejo),
la división de spritesheets (mosaico y bandas con separadores, con
descarte de celdas vacías), los límites del payload y las garantías de
persistencia (política de colisiones de ids y registro de procedencia).

Ninguna prueba toca la biblioteca real: almacenes y registros viven en
`tmp_path`.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pytest
from PIL import Image

from app.core.config import settings
from app.pattern_engine.models import Pattern
from app.pattern_engine.store import PatternStore

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import pattern_ingest as ingest  # noqa: E402


def asset_image(size: int = 16) -> Image.Image:
    """A tiny legal asset: forge40 colours, binary alpha, transparent margin."""
    image = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    pixels = image.load()
    for y in range(2, 10):
        for x in range(2, 12):
            pixels[x, y] = (0x64, 0xA0, 0x3C, 255)  # #64a03c (forge40)
    pixels[13, 13] = (0x6B, 0x3F, 0x28, 255)  # #6b3f28 (forge40)
    return image


def save_png(image: Image.Image, path: Path) -> Path:
    image.save(path)
    return path


def payload_for(commands: list[dict], size: int = 16, pattern_id: str = "prueba-7e"):
    palette = sorted({command["color"] for command in commands})
    return ingest.build_payload(
        pattern_id, "terrain", ["prueba"], ingest.default_resolutions(size),
        size, commands, 80,
    )


# -- Gates de entrada (validate_image / load_source) ---------------------------


def test_non_rgba_image_is_rejected() -> None:
    with pytest.raises(ingest.ImportFailure, match="RGBA"):
        ingest.validate_image(Image.new("RGB", (16, 16), (0, 0, 0)))


@pytest.mark.parametrize("size", [(24, 16), (15, 16), (65, 65)])
def test_disallowed_dimensions_are_rejected(size: tuple[int, int]) -> None:
    with pytest.raises(ingest.ImportFailure, match="cuadrado"):
        ingest.validate_image(Image.new("RGBA", size, (0, 0, 0, 0)))


def test_non_binary_alpha_is_rejected(tmp_path: Path) -> None:
    image = asset_image()
    image.putpixel((4, 4), (0x64, 0xA0, 0x3C, 128))
    with pytest.raises(ingest.ImportFailure, match="Alfa no binario"):
        ingest.validate_image(image)
    png = save_png(image, tmp_path / "aa.png")
    with pytest.raises(ingest.ImportFailure, match="Alfa no binario"):
        ingest.load_source(png)


def test_alpha_threshold_quantizes_before_validating(tmp_path: Path) -> None:
    image = asset_image()
    image.putpixel((4, 4), (0x64, 0xA0, 0x3C, 128))
    image.putpixel((5, 5), (0x64, 0xA0, 0x3C, 40))
    png = save_png(image, tmp_path / "soft.png")
    fixed = ingest.load_source(png, alpha_threshold=128)
    assert fixed.getpixel((4, 4)) == (0x64, 0xA0, 0x3C, 255)
    assert fixed.getpixel((5, 5)) == (0x64, 0xA0, 0x3C, 0)


def test_load_source_rejects_missing_file(tmp_path: Path) -> None:
    with pytest.raises(ingest.ImportFailure, match="No se pudo abrir"):
        ingest.load_source(tmp_path / "no-existe.png")


def test_load_source_keeps_pixels_intact(tmp_path: Path) -> None:
    source = asset_image()
    loaded = ingest.load_source(save_png(source, tmp_path / "asset.png"))
    assert list(loaded.getdata()) == list(source.getdata())


# -- Conversión a comandos DSL --------------------------------------------------


def test_roundtrip_reproduces_source_pixel_by_pixel() -> None:
    source = asset_image()
    commands = ingest.image_to_commands(source)
    assert sorted({command["color"] for command in commands}) == [
        "#64a03c", "#6b3f28",
    ]
    pattern = Pattern.model_validate(payload_for(commands))
    ingest.verify_roundtrip(pattern, source)  # no raise = exacto


def test_rectangles_are_merged_vertically() -> None:
    """The 10x8 block must collapse into one rect, not 8 horizontal runs."""
    commands = ingest.image_to_commands(asset_image())
    rects = [
        command for command in commands
        if command["type"] == "rect"
        and command["color"] == "#64a03c"
        and command["width"] == 10
    ]
    assert len(rects) == 1
    assert rects[0]["height"] == 8
    assert len(commands) == 2  # the block + the lone pixel


def test_strict_mode_rejects_off_palette_colour() -> None:
    image = asset_image()
    image.putpixel((4, 4), (0x12, 0x34, 0x56, 255))
    with pytest.raises(ingest.ImportFailure, match="forge40"):
        ingest.image_to_commands(image)


def test_snap_mode_maps_and_reports_every_conversion() -> None:
    image = asset_image()
    image.putpixel((4, 4), (0x12, 0x34, 0x56, 255))
    image.putpixel((5, 5), (0xFF, 0x00, 0x00, 255))
    commands, report = ingest.image_to_commands_snap(image)
    assert report["#123456"] == ingest.snap_to_forge40("#123456")
    assert report["#ff0000"] == ingest.snap_to_forge40("#ff0000")
    used = {command["color"] for command in commands}
    assert used <= set(ingest.FORGE40)


def test_fully_transparent_image_is_rejected() -> None:
    with pytest.raises(ingest.ImportFailure, match="píxel opaco"):
        ingest.image_to_commands(Image.new("RGBA", (16, 16), (0, 0, 0, 0)))


def test_snap_to_forge40_is_identity_inside_palette() -> None:
    for colour in ingest.FORGE40:
        assert ingest.snap_to_forge40(colour) == colour
    assert ingest.snap_to_forge40("#4A7A2C") == "#4a7a2c"  # case-insensitive


# -- Payload y verificación -----------------------------------------------------


def test_payload_carries_import_metadata_and_sorted_palette() -> None:
    payload = payload_for(ingest.image_to_commands(asset_image()))
    assert payload["origin"] == "imported"
    assert payload["version"] == 1
    assert payload["quality_estimated"] == 80
    assert payload["palette"] == sorted(payload["palette"])
    pattern = Pattern.model_validate(payload)
    assert pattern.category == "terrain"
    assert pattern.resolutions == [16, 32, 64]


def test_payload_rejects_more_than_sixteen_colours() -> None:
    commands = [
        {"type": "pixel", "x": index, "y": 0, "color": colour}
        for index, colour in enumerate(ingest.FORGE40[:17])
    ]
    with pytest.raises(ingest.ImportFailure, match="16"):
        ingest.build_payload("x", "terrain", [], [16], 16, commands, 80)


def test_payload_rejects_too_many_commands() -> None:
    commands = [
        {"type": "pixel", "x": index % 16, "y": index // 16,
         "color": ingest.FORGE40[index % 4]}
        for index in range(settings.max_commands + 1)
    ]
    with pytest.raises(ingest.ImportFailure, match=str(settings.max_commands)):
        ingest.build_payload("x", "terrain", [], [16], 16, commands, 80)


def test_default_resolutions_only_grow() -> None:
    assert ingest.default_resolutions(16) == [16, 32, 64]
    assert ingest.default_resolutions(32) == [32, 64]
    assert ingest.default_resolutions(64) == [64]


def test_canvas_size_picks_smallest_allowed_square() -> None:
    assert ingest.canvas_size(15, 16) == 16
    assert ingest.canvas_size(16, 16) == 16
    assert ingest.canvas_size(17, 16) == 32
    assert ingest.canvas_size(64, 8) == 64
    with pytest.raises(ingest.ImportFailure, match="64"):
        ingest.canvas_size(65, 65)


def test_pad_to_canvas_anchors_top_left() -> None:
    frame = Image.new("RGBA", (15, 16), (0, 0, 0, 0))
    frame.putpixel((0, 0), (0x64, 0xA0, 0x3C, 255))
    canvas = ingest.pad_to_canvas(frame)
    assert canvas.size == (16, 16)
    assert canvas.getpixel((0, 0)) == (0x64, 0xA0, 0x3C, 255)
    assert canvas.getpixel((15, 15)) == (0, 0, 0, 0)  # columna de relleno
    already = asset_image()
    assert ingest.pad_to_canvas(already) is already  # sin copia inútil
    with pytest.raises(ingest.ImportFailure, match="64"):
        ingest.pad_to_canvas(Image.new("RGBA", (80, 80)))


def test_validate_pattern_dsl_matches_the_store_gate() -> None:
    pattern = Pattern.model_validate(payload_for(ingest.image_to_commands(asset_image())))
    ingest.validate_pattern_dsl(pattern)  # no raise
    broken = Pattern.model_validate(
        payload_for([{"type": "pixel", "x": 20, "y": 0, "color": "#64a03c"}])
    )
    with pytest.raises(ingest.ImportFailure, match="inválido"):
        ingest.validate_pattern_dsl(broken)


def test_normalized_reference_applies_the_snap() -> None:
    """La referencia de roundtrip en modo snap son los colores aproximados."""
    image = asset_image()
    image.putpixel((4, 4), (0x12, 0x34, 0x56, 255))
    normalized = ingest.normalized_reference(image)
    red, green, blue, alpha = normalized.getpixel((4, 4))
    assert f"#{red:02x}{green:02x}{blue:02x}" == ingest.snap_to_forge40("#123456")
    assert alpha == 255
    # el roundtrip pasa contra la referencia normalizada, no contra el original
    commands, _ = ingest.image_to_commands_snap(image)
    pattern = Pattern.model_validate(payload_for(commands))
    ingest.verify_roundtrip(pattern, normalized)
    # en modo estricto sobre una imagen ya en forge40 es identidad
    clean = asset_image()
    assert list(ingest.normalized_reference(clean).getdata()) == list(clean.getdata())


def test_verify_roundtrip_detects_mismatch() -> None:
    source = asset_image()
    other = asset_image()
    other.putpixel((0, 0), (0x64, 0xA0, 0x3C, 255))  # origin lacks this pixel
    pattern = Pattern.model_validate(payload_for(ingest.image_to_commands(other)))
    with pytest.raises(ingest.ImportFailure, match="Roundtrip"):
        ingest.verify_roundtrip(pattern, source)


def test_verify_resolutions_instantiates_every_declared_size() -> None:
    pattern = Pattern.model_validate(
        payload_for(ingest.image_to_commands(asset_image()))
    )
    ingest.verify_resolutions(pattern)  # no raise


# -- Adaptador: grid specs ------------------------------------------------------


def spec_file(tmp_path: Path, body: str, name: str = "spec.txt") -> Path:
    path = tmp_path / name
    path.write_text(body, encoding="utf-8")
    return path


LEGEND_SPEC = (
    "# un comentario\n"
    "name: hero-mitad\n"
    "legend:\n"
    '  ".": transparent\n'
    '  "k": "#1a1c2c"   # outline\n'
    '  "s": "#ef7d57"\n'
    '  "w": "#f4f4f4"   # eye\n'
    "grid:\n"
    "....kkkk\n"
    "..kksssk\n"
    "..kssssk\n"
    "..kswwsk\n"
    "........\n"
)


def test_parse_spec_reads_legend_comments_and_rows(tmp_path: Path) -> None:
    legend, rows = ingest.parse_spec(spec_file(tmp_path, LEGEND_SPEC), mirror_x=False)
    assert legend["."] == ""  # transparente
    assert legend["k"] == "#1a1c2c"
    assert rows[0] == "....kkkk"
    assert len(rows) == 5 and all(len(row) == 8 for row in rows)


def test_parse_spec_mirror_x_shares_the_centre_column(tmp_path: Path) -> None:
    _, plain = ingest.parse_spec(spec_file(tmp_path, LEGEND_SPEC), mirror_x=False)
    _, mirrored = ingest.parse_spec(spec_file(tmp_path, LEGEND_SPEC), mirror_x=True)
    assert len(mirrored[0]) == 2 * len(plain[0]) - 1  # 8 -> 15 columnas
    # cada fila es la original más su reflejo sin repetir la columna central
    assert mirrored == [row + row[-2::-1] for row in plain]


def test_parse_spec_falls_back_to_file_stem_without_name(tmp_path: Path) -> None:
    body = LEGEND_SPEC.replace("name: hero-mitad\n", "")
    assert ingest.spec_name(spec_file(tmp_path, body)) == "spec"
    assert ingest.spec_name(spec_file(tmp_path, LEGEND_SPEC)) == "hero-mitad"


def test_parse_spec_pico8_indexed_palette_with_dot_transparent(tmp_path: Path) -> None:
    legend, rows = ingest.parse_spec(
        spec_file(tmp_path, "palette: pico8\ngrid:\n0.\n12\n"), mirror_x=False
    )
    assert rows == ["0.", "12"]
    assert legend["0"] == ingest.PICO8[0]
    assert legend["1"] == ingest.PICO8[1]
    assert legend["."] == ""  # el '.' es el transparente (bug latente corregido)
    commands, _ = ingest.spec_to_commands(legend, rows)
    assert commands


def test_parse_spec_pico8_rejects_unknown_characters(tmp_path: Path) -> None:
    with pytest.raises(ingest.ImportFailure, match="pico8"):
        ingest.parse_spec(
            spec_file(tmp_path, "palette: pico8\ngrid:\n0z\n"), mirror_x=False
        )


def test_parse_spec_rejects_ragged_rows(tmp_path: Path) -> None:
    body = "legend:\n  'k': '#1a1c2c'\ngrid:\nkk\nkkk\n".replace("'", '"')
    with pytest.raises(ingest.ImportFailure, match="misma anchura"):
        ingest.parse_spec(spec_file(tmp_path, body), mirror_x=False)


def test_parse_spec_rejects_missing_grid_and_bad_colour(tmp_path: Path) -> None:
    with pytest.raises(ingest.ImportFailure, match="filas de grid"):
        ingest.parse_spec(spec_file(tmp_path, "legend:\n"), mirror_x=False)
    bad = 'legend:\n  "k": "rojo"\ngrid:\nkk\n'
    with pytest.raises(ingest.ImportFailure, match="Color de legend"):
        ingest.parse_spec(spec_file(tmp_path, bad), mirror_x=False)


def test_spec_to_commands_roundtrips_against_reference_image(tmp_path: Path) -> None:
    legend, rows = ingest.parse_spec(spec_file(tmp_path, LEGEND_SPEC), mirror_x=True)
    commands, report = ingest.spec_to_commands(legend, rows)
    assert report, "los colores del spec no son forge40: debe reportar el snap"
    width, height = len(rows[0]), len(rows)
    pattern = Pattern.model_validate(
        ingest.build_payload(
            "spec-e2e", "character", ["spec"],
            ingest.default_resolutions(ingest.canvas_size(width, height)),
            ingest.canvas_size(width, height), commands, 70,
        )
    )
    reference = ingest._reference_image(legend, rows)
    ingest.verify_roundtrip(pattern, reference)
    ingest.verify_resolutions(pattern)


def test_spec_to_commands_rejects_unknown_character(tmp_path: Path) -> None:
    legend, _ = ingest.parse_spec(spec_file(tmp_path, LEGEND_SPEC), mirror_x=False)
    with pytest.raises(ingest.ImportFailure, match="sin legend"):
        ingest.spec_to_commands(legend, ["zzzzzzzz"])


def test_slugify_produces_valid_pattern_ids() -> None:
    assert ingest.slugify("Hero Idle!") == "hero-idle"
    assert ingest.slugify("  Árbol compuesto  ") == "rbol-compuesto"
    assert ingest.slugify("_empieza") == "s_empieza"
    assert ingest.slugify("") == "sprite"
    assert len(ingest.slugify("x" * 100)) <= 64


# -- Adaptador: spritesheets ----------------------------------------------------


def sheet_with_separators() -> Image.Image:
    """3x2 celdas de 16 px con separador transparente de 1 px; (1,0) vacía."""
    image = Image.new("RGBA", (50, 33), (0, 0, 0, 0))
    pixels = image.load()
    for row, col in ((0, 0), (0, 2), (1, 0), (1, 1), (1, 2)):
        for y in range(row * 17, row * 17 + 16):
            for x in range(col * 17, col * 17 + 16):
                pixels[x, y] = (0x4A, 0x7A, 0x2C, 255)
    return image


def test_detect_grid_reads_separator_bands() -> None:
    assert ingest.detect_grid(sheet_with_separators()) == (16, 16)


def test_split_detected_crops_uniform_cells_and_finds_empties() -> None:
    cells = ingest.split_detected(sheet_with_separators())
    assert len(cells) == 6
    assert all(image.size == (16, 16) for _, _, image in cells)
    flags = [ingest.is_empty_cell(image) for _, _, image in cells]
    assert flags == [False, True, False, False, False, False]


def test_is_empty_cell_uses_max_alpha_not_min() -> None:
    """Regresión: una celda con margen transparente NO es vacía."""
    with_margin = asset_image()  # tiene transparente alrededor y píxeles opacos
    assert not ingest.is_empty_cell(with_margin)
    assert ingest.is_empty_cell(Image.new("RGBA", (16, 16), (0, 0, 0, 0)))


def test_detect_grid_requires_separators_on_packed_sheets() -> None:
    packed = Image.new("RGBA", (48, 32), (0x4A, 0x7A, 0x2C, 255))  # sin huecos
    with pytest.raises(ingest.ImportFailure, match="separadores"):
        ingest.detect_grid(packed)


def test_detect_grid_rejects_irregular_bands() -> None:
    image = Image.new("RGBA", (50, 16), (0, 0, 0, 0))
    pixels = image.load()
    for y in range(16):
        for x in range(16):
            pixels[x, y] = (0x4A, 0x7A, 0x2C, 255)
        for x in range(18, 42):  # banda de 24 px frente a la de 16 px
            pixels[x, y] = (0x4A, 0x7A, 0x2C, 255)
    with pytest.raises(ingest.ImportFailure, match="irregular"):
        ingest.detect_grid(image)


def test_split_sheet_tiles_and_requires_divisibility() -> None:
    tight = Image.new("RGBA", (48, 32), (0, 0, 0, 0))
    cells = ingest.split_sheet(tight, 16, 16)
    assert len(cells) == 6
    assert [(col, row) for col, row, _ in cells][0] == (0, 0)
    assert [(col, row) for col, row, _ in cells][-1] == (2, 1)
    with pytest.raises(ingest.ImportFailure, match="múltiplo"):
        ingest.split_sheet(Image.new("RGBA", (50, 33)), 16, 16)


def test_parse_cell_and_parse_grid() -> None:
    assert ingest.parse_cell("32x32") == (32, 32)
    assert ingest.parse_grid("8x4") == (8, 4)
    with pytest.raises(ingest.ImportFailure, match="Celda inválida"):
        ingest.parse_cell("32")
    with pytest.raises(ingest.ImportFailure, match="Rejilla inválida"):
        ingest.parse_grid("0x4")


def test_sheet_cell_flow_produces_a_storable_pattern() -> None:
    """Celda detectada -> gates -> comandos -> payload -> Pattern válido."""
    cells = ingest.split_detected(sheet_with_separators())
    image = ingest.validate_image(
        next(img for _, _, img in cells if not ingest.is_empty_cell(img))
    )
    commands = ingest.image_to_commands(image)
    pattern = Pattern.model_validate(payload_for(commands, pattern_id="celda-7e"))
    ingest.verify_roundtrip(pattern, image)


# -- Persistencia: colisiones y procedencia --------------------------------------


def stored_pattern(pattern_id: str = "existe-7e") -> Pattern:
    return Pattern.model_validate(
        payload_for(
            [{"type": "pixel", "x": 0, "y": 0, "color": "#64a03c"}],
            pattern_id=pattern_id,
        )
    )


def test_allocate_id_policies(tmp_path: Path) -> None:
    store = PatternStore(tmp_path / "store")
    store.save(stored_pattern())
    fresh = stored_pattern("nuevo-7e")
    # fail: bloquea sin tocar nada
    with pytest.raises(ingest.ImportFailure, match="ya existe"):
        ingest.allocate_id(store, stored_pattern("existe-7e"), "fail")
    assert store.get("nuevo-7e") is None
    # skip: lo omite
    assert ingest.allocate_id(store, stored_pattern("existe-7e"), "skip") is None
    # suffix: renombra a un id libre
    suffixed = ingest.allocate_id(store, stored_pattern("existe-7e"), "suffix")
    assert suffixed is not None and suffixed.id == "existe-7e-2"
    assert store.get("existe-7e-2") is None  # aún no escrito: solo reserva
    # ids libres pasan intactos
    assert ingest.allocate_id(store, fresh, "fail") is fresh


def test_allocate_ids_handles_batch_duplicates(tmp_path: Path) -> None:
    """Un lote no puede escribir dos veces el mismo id (ni contra la biblioteca)."""
    store = PatternStore(tmp_path / "store")
    first = stored_pattern("lote-a")
    duplicate = stored_pattern("lote-a")  # repetido dentro del propio lote
    # fail: el segundo id repetido aborta el lote entero
    with pytest.raises(ingest.ImportFailure, match="ya existe"):
        ingest.allocate_ids(store, [first, duplicate], "fail")
    # skip: se conserva solo el primero
    skipped = ingest.allocate_ids(store, [first, duplicate], "skip")
    assert [p.id if p else None for p in skipped] == ["lote-a", None]
    # suffix: el segundo recibe un id libre
    suffixed = ingest.allocate_ids(store, [first, duplicate], "suffix")
    assert [p.id if p else None for p in suffixed] == ["lote-a", "lote-a-2"]
    # además, un id ya presente en la biblioteca sigue bloqueando con fail
    store.save(first)
    with pytest.raises(ingest.ImportFailure, match="ya existe"):
        ingest.allocate_ids(store, [stored_pattern("lote-a")], "fail")


def test_append_import_log_writes_jsonl_with_timestamp(tmp_path: Path) -> None:
    log = tmp_path / "import-log.jsonl"
    ingest.append_import_log({"phase": "7e", "ids": ["a", "b"]}, path=log)
    ingest.append_import_log({"phase": "7e", "ids": ["c"]}, path=log)
    lines = log.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 2
    first = json.loads(lines[0])
    assert first["phase"] == "7e" and first["ids"] == ["a", "b"]
    assert "ts" in first and first["ts"].endswith("+00:00")
    assert log.read_bytes().endswith(b"\n")


def test_file_sha256_matches_known_content(tmp_path: Path) -> None:
    path = tmp_path / "asset.png"
    path.write_bytes(b"pixel-forge")
    assert ingest.file_sha256(path) == hashlib.sha256(b"pixel-forge").hexdigest()
    assert ingest.file_sha256(tmp_path / "no-existe.png") is None
