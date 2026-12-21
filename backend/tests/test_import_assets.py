"""FASE 7E: CLI unificado de importación (`scripts/import_assets.py`).

Cubre el flujo completo de los tres adaptadores sobre almacenes temporales:
PNG individual, hoja de sprites (autodetección, mosaico, atlas) y grid
specs (archivo o directorio, espejo), junto con las garantías de proceso
(polidad de colisiones, `--dry-run` sin escrituras, registro de
procedencia y rechazo de opciones que no aplican).

Ninguna prueba toca la biblioteca real: todas pasan `--root` dentro de
`tmp_path`.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pytest
from PIL import Image

from app.pattern_engine.store import PatternStore

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import import_assets  # noqa: E402

GREEN = (0x4A, 0x7A, 0x2C, 255)  # #4a7a2c (forge40)


def write_asset_png(path: Path, colour: tuple[int, int, int, int] = GREEN) -> Path:
    """PNG cuadrado de 16x16 con un bloque opaco (alfa binario)."""
    image = Image.new("RGBA", (16, 16), (0, 0, 0, 0))
    pixels = image.load()
    for y in range(2, 10):
        for x in range(2, 12):
            pixels[x, y] = colour
    image.save(path)
    return path


def sheet_with_separators() -> Image.Image:
    """3x2 celdas de 16 px con separador de 1 px; la celda (1,0) está vacía."""
    image = Image.new("RGBA", (50, 33), (0, 0, 0, 0))
    pixels = image.load()
    for row, col in ((0, 0), (0, 2), (1, 0), (1, 1), (1, 2)):
        for y in range(row * 17, row * 17 + 16):
            for x in range(col * 17, col * 17 + 16):
                pixels[x, y] = GREEN
    return image


def write_spec(path: Path, name: str, grid: str = "kkk\nksk\nkkk\n") -> Path:
    path.write_text(
        f"name: {name}\n"
        'legend:\n'
        '  ".": transparent\n'
        '  "k": "#1a1c2c"\n'
        '  "s": "#ef7d57"\n'
        f"grid:\n{grid}",
        encoding="utf-8",
    )
    return path


def base_args(tmp_path: Path, source: str, input_path: Path, **extra) -> list[str]:
    argv = [
        "--source", source,
        "--input", str(input_path),
        "--category", "terrain",
        "--root", str(tmp_path / "store"),
    ]
    for key, value in extra.items():
        argv.extend([f"--{key.replace('_', '-')}", str(value)])
    return argv


# -- Adaptador: PNG --------------------------------------------------------------


def test_png_imports_into_store_and_logs_provenance(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    png = write_asset_png(tmp_path / "roca-musgo.png")
    code = import_assets.main(
        base_args(tmp_path, "png", png, id="roca-musgo-1", tags="importado,7e")
    )
    assert code == 0
    out = capsys.readouterr().out
    assert "guardado: roca-musgo-1" in out
    assert "ninguno" in out  # revisión advisory sin avisos

    store = PatternStore(tmp_path / "store")
    pattern = store.get("roca-musgo-1")
    assert pattern is not None
    assert pattern.origin == "imported"
    assert pattern.category == "terrain"
    assert pattern.tags == ["importado", "7e"]
    assert pattern.resolutions == [16, 32, 64]
    assert len(store.list_all()) == 1

    log = json.loads((tmp_path / "import-log.jsonl").read_text(encoding="utf-8"))
    assert log["ids"] == ["roca-musgo-1"]
    assert log["source"] == "png"
    assert log["sha256"] == hashlib.sha256(png.read_bytes()).hexdigest()


def test_png_collision_fails_without_touching_the_store(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    png = write_asset_png(tmp_path / "asset.png")
    argv = base_args(tmp_path, "png", png, id="colision-7e")
    assert import_assets.main(argv) == 0
    store_root = tmp_path / "store"
    before = sorted(p.name for p in store_root.glob("*.json"))
    assert import_assets.main(argv) == 1
    assert "ya existe" in capsys.readouterr().err
    assert sorted(p.name for p in store_root.glob("*.json")) == before


def test_png_on_collision_skip_and_suffix(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    png = write_asset_png(tmp_path / "asset.png")
    argv = base_args(tmp_path, "png", png, id="repetir-7e")
    assert import_assets.main(argv) == 0
    capsys.readouterr()
    # skip: no escribe nada nuevo
    assert import_assets.main([*argv, "--on-collision", "skip"]) == 0
    assert "se omitiría" not in capsys.readouterr().out  # es guardado real, no dry-run
    store = PatternStore(tmp_path / "store")
    assert len(store.list_all()) == 1
    # suffix: crea el segundo con id libre
    assert import_assets.main([*argv, "--on-collision", "suffix"]) == 0
    assert store.get("repetir-7e-2") is not None
    assert len(store.list_all()) == 2


def test_png_dry_run_writes_nothing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    png = write_asset_png(tmp_path / "asset.png")
    code = import_assets.main([*base_args(tmp_path, "png", png, id="dry-7e"), "--dry-run"])
    assert code == 0
    out = capsys.readouterr().out
    assert "dry-run" in out and "no se escribe nada" in out
    assert not (tmp_path / "store").exists()
    assert not (tmp_path / "import-log.jsonl").exists()


def test_png_strict_rejects_off_palette_and_snap_accepts_it(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    png = write_asset_png(tmp_path / "raro.png", colour=(0x12, 0x34, 0x56, 255))
    argv = base_args(tmp_path, "png", png, id="raro-7e")
    assert import_assets.main(argv) == 1
    assert "forge40" in capsys.readouterr().err
    assert not (tmp_path / "store").exists()  # nada se escribe si algo falla
    # con --snap se aproxima y el informe queda en la revisión y en el log
    assert import_assets.main([*argv, "--snap"]) == 0
    out = capsys.readouterr().out
    assert "snap: #123456 ->" in out
    log = json.loads((tmp_path / "import-log.jsonl").read_text(encoding="utf-8"))
    assert log["snap"] == {"#123456": import_assets.ingest.snap_to_forge40("#123456")}


def test_png_honours_resolutions_and_quality(tmp_path: Path) -> None:
    png = write_asset_png(tmp_path / "asset.png")
    code = import_assets.main(
        base_args(tmp_path, "png", png, id="mini-7e", resolutions="16", quality="65")
    )
    assert code == 0
    pattern = PatternStore(tmp_path / "store").get("mini-7e")
    assert pattern is not None
    assert pattern.resolutions == [16]
    assert pattern.quality_estimated == 65


# -- Adaptador: hojas de sprites --------------------------------------------------


def test_sheet_auto_detection_skips_empty_cells(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    sheet = tmp_path / "hero.png"
    sheet_with_separators().save(sheet)
    code = import_assets.main(
        base_args(tmp_path, "sheet", sheet, id="hero", category="character")
    )
    assert code == 0
    out = capsys.readouterr().out
    assert "celda col=1 fila=0 vacía: omitida" in out
    store = PatternStore(tmp_path / "store")
    ids = sorted(p.id for p in store.list_all())
    assert ids == ["hero-0000", "hero-0002", "hero-0100", "hero-0101", "hero-0102"]
    assert all(store.get(pid).category == "character" for pid in ids)


def test_sheet_cell_flag_tiles_without_separators(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    sheet = Image.new("RGBA", (48, 32), (0, 0, 0, 0))
    pixels = sheet.load()
    for row in range(2):
        for col in range(3):
            if (col + row) % 2 == 0:  # mitad de las celdas, contenido
                for y in range(row * 16, row * 16 + 16):
                    for x in range(col * 16, col * 16 + 16):
                        pixels[x, y] = GREEN
    path = tmp_path / "patron.png"
    sheet.save(path)
    code = import_assets.main(base_args(tmp_path, "sheet", path, id="patron", cell="16x16"))
    assert code == 0
    store = PatternStore(tmp_path / "store")
    ids = sorted(p.id for p in store.list_all())
    assert ids == ["patron-0000", "patron-0002", "patron-0101"]


def test_sheet_with_atlas_frames_crops_each_entry(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    sheet = Image.new("RGBA", (48, 16), (0, 0, 0, 0))
    pixels = sheet.load()
    for index in range(3):
        for y in range(16):
            for x in range(index * 16, index * 16 + 16):
                pixels[x, y] = GREEN
    path = tmp_path / "frames.png"
    sheet.save(path)
    atlas = tmp_path / "atlas.json"
    atlas.write_text(
        json.dumps(
            {
                "image": "frames.png",
                "cell": [16, 16],
                "frames": [
                    {"name": f"f{i}", "x": i * 16, "y": 0, "w": 16, "h": 16}
                    for i in range(3)
                ],
            }
        ),
        encoding="utf-8",
    )
    code = import_assets.main(base_args(tmp_path, "sheet", path, id="ciclo", atlas=str(atlas)))
    assert code == 0
    assert len(PatternStore(tmp_path / "store").list_all()) == 3


def test_sheet_empty_sheet_fails_cleanly(tmp_path: Path) -> None:
    path = tmp_path / "vacia.png"
    Image.new("RGBA", (16, 16), (0, 0, 0, 0)).save(path)
    assert import_assets.main(base_args(tmp_path, "sheet", path)) == 1
    assert not (tmp_path / "store").exists()


# -- Adaptador: grid specs --------------------------------------------------------


def test_grid_spec_single_file_uses_declared_name(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    spec = write_spec(tmp_path / "hero.txt", "hero-mitad")
    code = import_assets.main(
        base_args(tmp_path, "grid-spec", spec, category="character")
    )
    assert code == 0
    store = PatternStore(tmp_path / "store")
    pattern = store.get("hero-mitad")
    assert pattern is not None
    assert pattern.structure.size == 16  # rejilla 3x3 -> lienzo 16
    assert pattern.category == "character"
    out = capsys.readouterr().out
    assert "snap: #1a1c2c ->" in out  # los specs siempre normalizan con informe
    log = json.loads((tmp_path / "import-log.jsonl").read_text(encoding="utf-8"))
    assert log["ids"] == ["hero-mitad"]


def test_grid_spec_directory_imports_every_spec(tmp_path: Path) -> None:
    specs = tmp_path / "specs"
    specs.mkdir()
    write_spec(specs / "a.txt", "cesped-tile")
    write_spec(specs / "b.txt", "slime-idle")
    (specs / "ignorado.md").write_text("no soy un spec", encoding="utf-8")
    code = import_assets.main(
        base_args(tmp_path, "grid-spec", specs, category="terrain")
    )
    assert code == 0
    store = PatternStore(tmp_path / "store")
    ids = sorted(p.id for p in store.list_all())
    assert ids == ["cesped-tile", "slime-idle"]
    lines = (tmp_path / "import-log.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(lines) == 2  # una entrada por fichero fuente


def test_grid_spec_mirror_x_widens_the_canvas(tmp_path: Path) -> None:
    spec = write_spec(tmp_path / "media.txt", "media-figura")
    assert import_assets.main(base_args(tmp_path, "grid-spec", spec)) == 0
    plain = PatternStore(tmp_path / "store").get("media-figura")
    assert plain is not None and plain.structure.size == 16
    # con espejo la rejilla de 3 pasa a 5 columnas: sigue en lienzo 16 pero
    # el roundtrip verifica el ancho duplicado
    assert import_assets.main(
        [*base_args(tmp_path, "grid-spec", spec), "--mirror-x", "--on-collision", "suffix"]
    ) == 0
    mirrored = PatternStore(tmp_path / "store").get("media-figura-2")
    assert mirrored is not None
    assert len(mirrored.structure.commands) > len(plain.structure.commands)


def test_grid_spec_id_rejected_for_directories(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    specs = tmp_path / "specs"
    specs.mkdir()
    write_spec(specs / "a.txt", "uno")
    assert import_assets.main(base_args(tmp_path, "grid-spec", specs, id="fijo")) == 1
    assert "único spec" in capsys.readouterr().err
    assert not (tmp_path / "store").exists()


# -- Validación de argumentos ------------------------------------------------------


def test_options_for_other_sources_are_rejected(tmp_path: Path) -> None:
    png = write_asset_png(tmp_path / "asset.png")
    # --cell no aplica a png
    assert import_assets.main([*base_args(tmp_path, "png", png), "--cell", "16x16"]) == 1
    # --mirror-x no aplica a png
    assert import_assets.main([*base_args(tmp_path, "png", png), "--mirror-x"]) == 1
    # --id con mayúsculas es inválido
    assert import_assets.main(base_args(tmp_path, "png", png, id="Mal-Id")) == 1
    # --quality fuera de rango
    assert import_assets.main([*base_args(tmp_path, "png", png), "--quality", "120"]) == 1


def test_unknown_category_exits_with_argparse_code(tmp_path: Path) -> None:
    png = write_asset_png(tmp_path / "asset.png")
    with pytest.raises(SystemExit) as excinfo:
        import_assets.main(base_args(tmp_path, "png", png, category="nada"))
    assert excinfo.value.code == 2


def test_missing_input_fails_with_code_one(tmp_path: Path) -> None:
    assert import_assets.main(
        base_args(tmp_path, "png", tmp_path / "no-existe.png")
    ) == 1
