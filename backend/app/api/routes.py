"""HTTP endpoints: health check and real generation through the configured provider."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from PIL import UnidentifiedImageError

from app.api.schemas import (
    GenerateRequest,
    GenerateResponse,
    HealthResponse,
    ModifyRequest,
    ModifyResponse,
)
from app.commands.validator import validate_drawing_context
from app.core.errors import CommandValidationError, InvalidRequestError, RenderError
from app.providers.base import DrawingGenerator
from app.providers.factory import get_generator, resolve_generator
from app.renderer.encoder import decode_png_base64, encode_png_base64, png_filename
from app.renderer.engine import render, render_over

router = APIRouter(prefix="/api")


@router.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(status="ok")


@router.post("/generate", response_model=GenerateResponse)
def generate(
    request: GenerateRequest,
    generator: DrawingGenerator = Depends(get_generator),
) -> GenerateResponse:
    active_generator = resolve_generator(
        generator,
        request.api_key,
        provider=request.provider,
        model=request.model,
    )
    drawing = active_generator.generate(request.prompt, request.api_key, request.size)

    if request.size is not None and drawing.width != request.size:
        raise CommandValidationError(
            f"El proveedor devolvió un lienzo de {drawing.width}x{drawing.height} "
            f"en lugar de {request.size}x{request.size}."
        )

    try:
        image = render(drawing)
    except (UnidentifiedImageError, ValueError, TypeError, OSError):
        raise RenderError() from None

    return GenerateResponse(
        width=image.width,
        height=image.height,
        background=drawing.background,
        palette=drawing.palette,
        art_direction=(
            drawing.art_direction.model_dump(mode="json")
            if drawing.art_direction is not None
            else None
        ),
        commands=[command.model_dump(mode="json") for command in drawing.commands],
        image_base64=encode_png_base64(image),
        filename=png_filename(image.width, image.height),
    )


@router.post("/modify", response_model=ModifyResponse)
def modify(
    request: ModifyRequest,
    generator: DrawingGenerator = Depends(get_generator),
) -> ModifyResponse:
    base = validate_drawing_context(request.drawing, expected_size=request.size)
    current = decode_png_base64(request.image_base64)

    if current.size != (base.width, base.height):
        raise InvalidRequestError(
            "La imagen enviada no coincide con la resolución del dibujo."
        )

    active_generator = resolve_generator(
        generator,
        request.api_key,
        provider=request.provider,
        model=request.model,
    )
    patch = active_generator.generate_patch(
        request.prompt, request.api_key, base, request.manual_edits, request.size
    )

    try:
        result = render_over(current, patch.commands)
    except (ValueError, TypeError, OSError):
        raise RenderError() from None

    return ModifyResponse(
        width=result.width,
        height=result.height,
        palette=patch.palette,
        applied_commands=[command.model_dump(mode="json") for command in patch.commands],
        image_base64=encode_png_base64(result),
        filename=png_filename(result.width, result.height),
    )
