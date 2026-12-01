"""HTTP endpoints: health, public config and generation through the configured provider."""

from __future__ import annotations

from typing import Callable

from fastapi import APIRouter, Depends, Request
from PIL import UnidentifiedImageError

from app.api.dependencies import demo_store, demo_visitor
from app.api.schemas import (
    ConfigResponse,
    GenerateRequest,
    GenerateResponse,
    HealthResponse,
    ModifyRequest,
    ModifyResponse,
)
from app.commands.models import Drawing
from app.commands.validator import validate_drawing
from app.core.config import settings
from app.core.errors import (
    CommandValidationError,
    DemoLimitReachedError,
    DemoUnavailableError,
    InvalidRequestError,
    ProviderQuotaError,
    QuotaExceededError,
    RenderError,
)
from app.demo.store import DemoStore
from app.demo.visitor import VISITOR_COOKIE, verify_visitor
from app.providers.capabilities import model_status
from app.providers.credentials import resolve_api_key, server_api_key
from app.providers.factory import effective_provider, get_generator
from app.renderer.encoder import decode_png_base64, encode_png_base64, png_filename
from app.renderer.engine import render, render_over

router = APIRouter(prefix="/api")


def _configured_key(request_key: str | None) -> str:
    """Resolve the private key for this request; never echo or store it."""
    provider, base_url = effective_provider(demo=settings.demo_mode)
    return resolve_api_key(
        provider, request_key, base_url=base_url, demo=settings.demo_mode
    )


def _call_provider(
    demo: bool, store: DemoStore | None, action: Callable[[], Drawing]
) -> Drawing:
    """Run one provider call, separating provider quota from visitor quota."""
    try:
        return action()
    except (ProviderQuotaError, QuotaExceededError):
        if demo and store is not None:
            store.record_provider_failure()
            raise ProviderQuotaError() from None
        raise


def _render_drawing(drawing: Drawing, expected_size: int | None):
    if expected_size is not None and drawing.width != expected_size:
        raise CommandValidationError(
            f"El proveedor devolvió un lienzo de {drawing.width}x{drawing.height} "
            f"en lugar de {expected_size}x{expected_size}."
        )
    try:
        return render(drawing)
    except (UnidentifiedImageError, ValueError, TypeError, OSError):
        raise RenderError() from None


@router.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(status="ok")


@router.get("/config", response_model=ConfigResponse)
def config(
    request: Request, store: DemoStore | None = Depends(demo_store)
) -> ConfigResponse:
    """Describe the public configuration without revealing any credential."""
    demo = settings.demo_mode
    provider, base_url = effective_provider(demo=demo)
    if demo:
        model = settings.demo_model or (
            settings.gemini_model if provider == "gemini" else settings.ai_model
        )
    else:
        model = settings.gemini_model if provider == "gemini" else settings.ai_model

    available, message = model_status(provider, model, base_url)
    configured = bool(settings.demo_api_key or server_api_key(provider, base_url))
    remaining: int | None = None
    if demo and store is not None:
        visitor_id = verify_visitor(request.cookies.get(VISITOR_COOKIE))
        if visitor_id:
            remaining = store.remaining(visitor_id)

    return ConfigResponse(
        mode="demo" if demo else "local",
        provider=provider,
        model=model,
        model_available=available,
        model_message=message,
        server_key_configured=configured,
        demo_available=configured,
        guest_limit=settings.demo_guest_limit,
        remaining=remaining,
        provider_available=store.provider_available() if demo and store else True,
    )


@router.post("/generate", response_model=GenerateResponse)
def generate(
    request: GenerateRequest,
    generator=Depends(get_generator),
    visitor_id: str | None = Depends(demo_visitor),
    store: DemoStore | None = Depends(demo_store),
) -> GenerateResponse:
    key = _configured_key(request.api_key)
    demo = settings.demo_mode

    def produce() -> GenerateResponse:
        drawing = _call_provider(
            demo,
            store if demo else None,
            lambda: generator.generate(request.prompt, key, request.size),
        )
        image = _render_drawing(drawing, request.size)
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

    if not demo:
        return produce()

    if visitor_id is None or store is None:
        raise DemoUnavailableError()
    # Per-visitor lock: a concurrent request cannot slip past the 10-use limit
    # while a previous generation for the same visitor is still running.
    with store.lock_for(visitor_id):
        if not store.can_generate(visitor_id):
            raise DemoLimitReachedError()
        response = produce()
        response.remaining = store.record_success(visitor_id)
        response.demo_mode = True
        return response


@router.post("/modify", response_model=ModifyResponse)
def modify(
    request: ModifyRequest,
    generator=Depends(get_generator),
    visitor_id: str | None = Depends(demo_visitor),
    store: DemoStore | None = Depends(demo_store),
) -> ModifyResponse:
    base = validate_drawing(request.drawing, expected_size=request.size)
    current = decode_png_base64(request.image_base64)

    if current.size != (base.width, base.height):
        raise InvalidRequestError(
            "La imagen enviada no coincide con la resolución del dibujo."
        )

    key = _configured_key(request.api_key)
    demo = settings.demo_mode

    def produce() -> ModifyResponse:
        patch = _call_provider(
            demo,
            store if demo else None,
            lambda: generator.generate_patch(
                request.prompt, key, base, request.manual_edits, request.size
            ),
        )
        try:
            result = render_over(current, patch.commands)
        except (ValueError, TypeError, OSError):
            raise RenderError() from None
        return ModifyResponse(
            width=result.width,
            height=result.height,
            applied_commands=[command.model_dump(mode="json") for command in patch.commands],
            image_base64=encode_png_base64(result),
            filename=png_filename(result.width, result.height),
        )

    if not demo:
        return produce()

    if visitor_id is None or store is None:
        raise DemoUnavailableError()
    # A modification also calls the paid provider, so it consumes one use.
    with store.lock_for(visitor_id):
        if not store.can_generate(visitor_id):
            raise DemoLimitReachedError()
        response = produce()
        response.remaining = store.record_success(visitor_id)
        response.demo_mode = True
        return response
