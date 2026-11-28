"""HTTP endpoints: health check and real generation through the configured provider."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from PIL import UnidentifiedImageError

from app.api.schemas import GenerateRequest, GenerateResponse, HealthResponse
from app.core.errors import RenderError
from app.providers.base import DrawingGenerator
from app.providers.factory import get_generator
from app.renderer.encoder import encode_png_base64, png_filename
from app.renderer.engine import render

router = APIRouter(prefix="/api")


@router.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(status="ok")


@router.post("/generate", response_model=GenerateResponse)
def generate(
    request: GenerateRequest,
    generator: DrawingGenerator = Depends(get_generator),
) -> GenerateResponse:
    drawing = generator.generate(request.prompt, request.api_key)

    try:
        image = render(drawing)
    except (UnidentifiedImageError, ValueError, TypeError, OSError):
        raise RenderError() from None

    return GenerateResponse(
        width=image.width,
        height=image.height,
        commands=[command.model_dump(mode="json") for command in drawing.commands],
        image_base64=encode_png_base64(image),
        filename=png_filename(image.width, image.height),
    )
