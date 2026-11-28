"""Rendering and PNG output tests."""

from __future__ import annotations

import base64
import io

from PIL import Image

from app.commands.validator import validate_drawing
from app.renderer.encoder import encode_png_base64, png_filename
from app.renderer.engine import parse_color, render
from tests.conftest import drawing_payload


def test_render_pixel_rgba() -> None:
    drawing = validate_drawing(
        drawing_payload(commands=[{"type": "pixel", "x": 2, "y": 3, "color": "#FF8000"}])
    )
    image = render(drawing)
    assert image.mode == "RGBA"
    assert image.size == (16, 16)
    assert image.getpixel((2, 3)) == (255, 128, 0, 255)
    assert image.getpixel((0, 0)) == (0, 0, 0, 0)


def test_render_line() -> None:
    drawing = validate_drawing(
        drawing_payload(commands=[{"type": "line", "x1": 1, "y1": 1, "x2": 4, "y2": 1, "color": "#00FF00"}])
    )
    image = render(drawing)
    assert [image.getpixel((x, 1)) for x in range(1, 5)] == [(0, 255, 0, 255)] * 4
    assert image.getpixel((1, 2)) == (0, 0, 0, 0)


def test_render_rect() -> None:
    drawing = validate_drawing(
        drawing_payload(commands=[{"type": "rect", "x": 2, "y": 2, "width": 3, "height": 2, "color": "#0000FF"}])
    )
    image = render(drawing)
    assert image.getpixel((2, 2)) == (0, 0, 255, 255)
    assert image.getpixel((4, 3)) == (0, 0, 255, 255)
    assert image.getpixel((5, 3)) == (0, 0, 0, 0)


def test_render_circle() -> None:
    drawing = validate_drawing(
        drawing_payload(commands=[{"type": "circle", "x": 8, "y": 8, "radius": 2, "color": "#FFFFFF"}])
    )
    image = render(drawing)
    assert image.getpixel((8, 8)) == (255, 255, 255, 255)
    assert image.getpixel((8, 5)) == (0, 0, 0, 0)
    assert image.getpixel((8, 6)) == (255, 255, 255, 255)


def test_render_polygon() -> None:
    drawing = validate_drawing(
        drawing_payload(
            commands=[
                {
                    "type": "polygon",
                    "points": [[2, 2], [6, 2], [4, 6]],
                    "color": "#FF00FF",
                }
            ]
        )
    )
    image = render(drawing)
    assert image.getpixel((4, 3)) == (255, 0, 255, 255)
    assert image.getpixel((0, 0)) == (0, 0, 0, 0)


def test_render_fill_respects_boundaries() -> None:
    drawing = validate_drawing(
        drawing_payload(
            commands=[
                {"type": "rect", "x": 0, "y": 0, "width": 4, "height": 4, "color": "#FF0000"},
                {"type": "fill", "x": 0, "y": 0, "color": "#00FF00"},
            ]
        )
    )
    image = render(drawing)
    assert image.getpixel((3, 3)) == (0, 255, 0, 255)
    assert image.getpixel((4, 3)) == (0, 0, 0, 0)
    assert image.getpixel((8, 8)) == (0, 0, 0, 0)


def test_render_background() -> None:
    drawing = validate_drawing(drawing_payload(background="#101020"))
    image = render(drawing)
    assert image.getpixel((15, 15)) == (16, 16, 32, 255)


def test_render_keeps_logical_dimensions() -> None:
    for size in (16, 32, 64):
        drawing = validate_drawing(drawing_payload(width=size, height=size))
        assert render(drawing).size == (size, size)


def test_png_base64_preserves_transparency() -> None:
    drawing = validate_drawing(
        drawing_payload(commands=[{"type": "pixel", "x": 1, "y": 1, "color": "#AABBCC"}])
    )
    image = render(drawing)
    encoded = encode_png_base64(image)
    decoded = Image.open(io.BytesIO(base64.b64decode(encoded)))
    assert decoded.mode == "RGBA"
    assert decoded.size == (16, 16)
    assert decoded.getpixel((0, 0))[3] == 0
    assert decoded.getpixel((1, 1)) == (170, 187, 204, 255)


def test_filenames() -> None:
    assert png_filename(64, 64) == "aipixelmodel-64x64.png"
    assert png_filename(32, 32) == "aipixelmodel-32x32.png"


def test_parse_color() -> None:
    assert parse_color("#aBcDeF") == (171, 205, 239, 255)
