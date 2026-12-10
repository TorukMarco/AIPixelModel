"""PNG encoding helpers for the HTTP response."""

from __future__ import annotations

import base64
import binascii
import io

from PIL import Image

from app.core.config import settings
from app.core.errors import InvalidRequestError


def encode_png_base64(image: Image.Image) -> str:
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return base64.b64encode(buffer.getvalue()).decode("ascii")


def decode_png_base64(value: str) -> Image.Image:
    """Decode a client-provided PNG, rejecting malformed or oversized data safely."""
    try:
        raw = base64.b64decode(value, validate=True)
    except (ValueError, binascii.Error):
        raise InvalidRequestError("La imagen_base64 no es válida.") from None
    max_side = max(settings.allowed_sizes)
    try:
        image = Image.open(io.BytesIO(raw))
        if image.width > max_side or image.height > max_side:
            raise InvalidRequestError(
                "La imagen enviada supera la resolución máxima permitida."
            )
        image.load()
    except InvalidRequestError:
        raise
    except (OSError, ValueError):
        raise InvalidRequestError("La imagen enviada no es un PNG válido.") from None
    return image.convert("RGBA")


def png_filename(width: int, height: int) -> str:
    return f"aipixelmodel-{width}x{height}.png"
