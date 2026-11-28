"""PNG encoding helpers for the HTTP response."""

from __future__ import annotations

import base64
import io

from PIL import Image


def encode_png_base64(image: Image.Image) -> str:
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return base64.b64encode(buffer.getvalue()).decode("ascii")


def png_filename(width: int, height: int) -> str:
    return f"aipixelmodel-{width}x{height}.png"
