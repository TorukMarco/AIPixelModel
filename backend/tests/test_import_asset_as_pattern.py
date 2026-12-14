"""FASE 7C/B3: puente PNG -> patrón (`scripts/import_asset_as_pattern.py`).

Cubre las garantías del puente: conversión sin pérdidas, rechazo de entradas
que violan las reglas del proyecto (alfa binario, paleta forge40, máximo de
16 colores), guardado en la ruta real del almacén y la prohibición de
sobrescribir patrones existentes.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from app.commands.models import Drawing
from app.pattern_engine.store import PatternStore
from app.renderer.engine import render

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import import_asset_as_pattern as bridge  # noqa: E402


def source_png(path: Path, size: int = 16) -> Path:
    """A tiny legal asset: forge40 colours, binary alpha, transparent margin."""
    image = bridge.Image.new("RGBA", (size, size), (0, 0, 0, 0))
    pixels = image.load()
    for y in range(2, 10):
        for x in range(2, 12):
            pixels[x, y] = (0x64, 0xA0, 0x3C, 255)  # #64a03c (forge40)
    pixels[13, 13] = (0x6B, 0x3F, 0x28, 255)  # #6b3f28 (forge40)
    image.save(path)
    return path


def render_commands(commands: list[dict], size: int, palette: list[str]):
    drawing = Drawing(width=size, height=size, palette=palette, commands=commands)
    return render(drawing)


# -- Unit: conversion guarantees ----------------------------------------------


def test_roundtrip_commands_reproduce_source_pixel_by_pixel(tmp_path: Path) -> None:
    png = source_png(tmp_path / "asset.png")
    source = bridge.load_source(png)
    commands = bridge.image_to_commands(source)
    palette = sorted({command["color"] for command in commands})
    assert palette == ["#64a03c", "#6b3f28"]

    rendered = render_commands(commands, 16, palette).convert("RGBA")
    assert list(rendered.getdata()) == list(source.getdata())


def test_rectangles_are_merged_vertically(tmp_path: Path) -> None:
    """The 10x8 block must collapse into one rect, not 8 horizontal runs."""
    png = source_png(tmp_path / "asset.png")
    source = bridge.load_source(png)
    commands = bridge.image_to_commands(source)
    rects = [
        command
        for command in commands
        if command["type"] == "rect"
        and command["color"] == "#64a03c"
        and command["width"] == 10
    ]
    assert len(rects) == 1
    assert rects[0]["height"] == 8
    assert len(commands) == 2  # the block + the lone pixel


def test_off_palette_colour_is_rejected(tmp_path: Path) -> None:
    png = tmp_path / "bad.png"
    image = bridge.Image.new("RGBA", (16, 16), (0, 0, 0, 0))
    image.putpixel((4, 4), (0x12, 0x34, 0x56, 255))
    image.save(png)
    with pytest.raises(bridge.ImportFailure, match="forge40"):
        bridge.image_to_commands(bridge.load_source(png))


def test_non_binary_alpha_is_rejected(tmp_path: Path) -> None:
    png = tmp_path / "aa.png"
    image = bridge.Image.new("RGBA", (16, 16), (0, 0, 0, 0))
    image.putpixel((4, 4), (0x64, 0xA0, 0x3C, 128))
    image.save(png)
    with pytest.raises(bridge.ImportFailure, match="Alfa no binario"):
        bridge.load_source(png)


def test_wrong_dimensions_are_rejected(tmp_path: Path) -> None:
    png = tmp_path / "wide.png"
    bridge.Image.new("RGBA", (24, 16), (0, 0, 0, 0)).save(png)
    with pytest.raises(bridge.ImportFailure, match="cuadrado"):
        bridge.load_source(png)


def test_payload_rejects_more_than_sixteen_colours() -> None:
    colours = bridge.FORGE40[:17]
    commands = [
        {"type": "pixel", "x": index, "y": 0, "color": colour}
        for index, colour in enumerate(colours)
    ]
    with pytest.raises(bridge.ImportFailure, match="16"):
        bridge.build_payload("prueba-7c", "terrain", ["x"], [16], 16, commands, 80)


# -- Integration: store route + overwrite guard --------------------------------


def test_main_imports_into_store_and_refuses_overwrite(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    png = source_png(tmp_path / "asset.png")
    store_root = tmp_path / "store"
    argv = [
        "--png", str(png),
        "--id", "prueba-puente-7c",
        "--category", "terrain",
        "--tags", "prueba,importado,7c",
        "--resolutions", "16,32",
        "--root", str(store_root),
    ]

    assert bridge.main(argv) == 0
    store = PatternStore(store_root)
    pattern = store.get("prueba-puente-7c")
    assert pattern is not None
    assert pattern.origin == "imported"
    assert pattern.resolutions == [16, 32]
    assert len(store.list_all()) == 1

    saved = (store_root / "prueba-puente-7c.json").read_bytes()
    assert bridge.main(argv) == 1  # second run must refuse
    assert "ya existe" in capsys.readouterr().err
    assert (store_root / "prueba-puente-7c.json").read_bytes() == saved


def test_dry_run_writes_nothing(tmp_path: Path) -> None:
    png = source_png(tmp_path / "asset.png")
    store_root = tmp_path / "store"
    code = bridge.main(
        [
            "--png", str(png),
            "--id", "prueba-dry-7c",
            "--category", "terrain",
            "--tags", "prueba",
            "--resolutions", "16",
            "--root", str(store_root),
            "--dry-run",
        ]
    )
    assert code == 0
    assert not store_root.exists()


def test_existing_pattern_blocks_import(tmp_path: Path) -> None:
    """The live-library guard: an id already present aborts before writing."""
    png = source_png(tmp_path / "asset.png")
    store_root = tmp_path / "store"
    store = PatternStore(store_root)
    existing = bridge.Pattern.model_validate(
        bridge.build_payload("prueba-puente-7c", "terrain", ["ya"], [16], 16, [
            {"type": "pixel", "x": 0, "y": 0, "color": "#64a03c"}
        ], 50)
    )
    store.save(existing)

    code = bridge.main(
        [
            "--png", str(png),
            "--id", "prueba-puente-7c",
            "--category", "terrain",
            "--tags", "prueba",
            "--resolutions", "16",
            "--root", str(store_root),
        ]
    )
    assert code == 1
    assert store.get("prueba-puente-7c").tags == ["ya"]  # untouched
