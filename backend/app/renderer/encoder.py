"""PNG encoding helpers for the HTTP response."""

from __future__ import annotations

import base64
import binascii
import io

from PIL import Image

from app.core.errors import InvalidRequestError


def encode_png_base64(image: Image.Image) -> str:
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return base64.b64encode(buffer.getvalue()).decode("ascii")


def decode_png_base64(value: str) -> Image.Image:
    """Decode a client-provided PNG, rejecting malformed data safely."""
    try:
        raw = base64.b64decode(value, validate=True)
    except (ValueError, binascii.Error):
        raise InvalidRequestError("La imagen_base64 no es válida.") from None
    try:
        image = Image.open(io.BytesIO(raw))
        image.load()
    except (OSError, ValueError):
        raise InvalidRequestError("La imagen enviada no es un PNG válido.") from None
    return image.convert("RGBA")


def png_filename(width: int, height: int) -> str:
    return f"aipixelmodel-{width}x{height}.png"
