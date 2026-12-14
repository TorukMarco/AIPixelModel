"""HTTP endpoints: health check, real generation and the pattern library."""

from __future__ import annotations

from collections.abc import Callable

from fastapi import APIRouter, Depends, Query
from PIL import Image, UnidentifiedImageError

from app.api.schemas import (
    ComposeRequest,
    ExtractRequest,
    ExtractResponse,
    FromTextRequest,
    GenerateRequest,
    GenerateResponse,
    HealthResponse,
    ModifyRequest,
    ModifyResponse,
    PatternSaved,
    RateRequest,
    VerifyKeyRequest,
)
from app.commands.models import Drawing
from app.commands.validator import validate_drawing, validate_drawing_context
from app.core.errors import (
    AppError,
    CommandValidationError,
    InvalidApiKeyError,
    InvalidRequestError,
    PatternNotFoundError,
    RenderError,
)
from app.learning_engine import (
    LearningEvent,
    LearningLog,
    LearningSource,
    LearningStatus,
    LearningStoreError,
    default_learning_root,
    extract_pattern,
)
from app.pattern_engine import (
    CompositionError,
    Pattern,
    PatternCategory,
    PatternStore,
    PatternStoreError,
    Placement,
    compose,
    instantiate_centered,
    pack_patterns,
)
from app.pattern_engine.quality import analyze_pattern
from app.pattern_engine.store import default_patterns_root
from app.providers.base import DrawingGenerator
from app.providers.factory import get_generator, resolve_generator
from app.providers.verification import KeyVerification, verify_api_key
from app.renderer.encoder import decode_png_base64, encode_png_base64, png_filename
from app.renderer.engine import render, render_over

router = APIRouter(prefix="/api")


def get_pattern_store() -> PatternStore:
    """Pattern library rooted at backend/data/patterns (overridable in tests)."""
    return PatternStore(default_patterns_root())


def get_learning_log() -> LearningLog:
    """Append-only learning log rooted at backend/data/learning (overridable in tests)."""
    return LearningLog(default_learning_root())


def get_key_verifier() -> Callable[..., KeyVerification]:
    """Text-only key verification, injectable so tests never hit the network."""
    return verify_api_key


def _drawing_response(drawing: Drawing, image: Image.Image) -> GenerateResponse:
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


def _render_or_raise(drawing: Drawing) -> Image.Image:
    try:
        return render(drawing)
    except (UnidentifiedImageError, ValueError, TypeError, OSError):
        raise RenderError() from None


def _local_compose_response(
    prompt: str, size: int, store: PatternStore
) -> GenerateResponse | None:
    """Best-effort local output from the library. None if unusable.

    Tries a multi-pattern pack first (FASE 4), then the best single match
    centered (FASE 2). Deterministic: same prompt, same library, same PNG.
    """
    try:
        matches = store.search(query=prompt, resolution=size, limit=3)
    except PatternStoreError:
        return None
    if not matches:
        return None
    attempts = []
    if len(matches) > 1:
        attempts.append(lambda: pack_patterns(matches, size))
    attempts.append(lambda: instantiate_centered(matches[0], size))
    for attempt in attempts:
        try:
            drawing = attempt()
            image = _render_or_raise(drawing)
        except CompositionError:
            continue
        return _drawing_response(drawing, image)
    return None


@router.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(status="ok")


@router.post("/keys/verify", response_model=KeyVerification)
def verify_key(
    request: VerifyKeyRequest,
    verifier: Callable[..., KeyVerification] = Depends(get_key_verifier),
) -> KeyVerification:
    """Check the key with a minimal text request — never generates an image."""
    return verifier(request.api_key, request.provider, request.model)


@router.post("/generate", response_model=GenerateResponse)
def generate(
    request: GenerateRequest,
    generator: DrawingGenerator = Depends(get_generator),
    store: PatternStore = Depends(get_pattern_store),
) -> GenerateResponse:
    if not request.api_key:
        # Only reachable with fallback="local": the schema still rejects a
        # missing key for the default 0.2 behaviour. No provider call at all.
        local = _local_compose_response(request.prompt, request.size or 32, store)
        if local is not None:
            return local
        raise InvalidApiKeyError(
            "Falta la API key y no hay patrones locales que coincidan con la descripción."
        )

    active_generator = resolve_generator(
        generator,
        request.api_key,
        provider=request.provider,
        model=request.model,
    )
    try:
        drawing = active_generator.generate(request.prompt, request.api_key, request.size)
    except AppError:
        # Opt-in local fallback: only with fallback="local", and only when the
        # library can actually compose something; otherwise the original
        # provider error is preserved untouched (0.2 behaviour).
        if request.fallback != "local":
            raise
        local = _local_compose_response(
            request.prompt, request.size or 32, store
        )
        if local is None:
            raise
        return local

    if request.size is not None and drawing.width != request.size:
        raise CommandValidationError(
            f"El proveedor devolvió un lienzo de {drawing.width}x{drawing.height} "
            f"en lugar de {request.size}x{request.size}."
        )

    image = _render_or_raise(drawing)
    return _drawing_response(drawing, image)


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


# -- Pattern library (FASE 2) ------------------------------------------------


@router.post("/patterns", response_model=PatternSaved, status_code=201)
def save_pattern(
    pattern: Pattern,
    store: PatternStore = Depends(get_pattern_store),
) -> PatternSaved:
    try:
        store.save(pattern)
    except PatternStoreError as exc:
        raise InvalidRequestError(str(exc)) from None
    # Advisory only (FASE 7B): quality findings never block a save.
    return PatternSaved(
        **pattern.model_dump(), quality_warnings=analyze_pattern(pattern)
    )


@router.get("/patterns", response_model=list[Pattern])
def list_patterns(
    q: str = "",
    category: PatternCategory | None = None,
    resolution: str | None = None,
    limit: int = Query(default=20, ge=1, le=100),
    store: PatternStore = Depends(get_pattern_store),
) -> list[Pattern]:
    # Query params arrive as strings; Literal[16, 32, 64] does not coerce them.
    size_filter: int | None = None
    if resolution is not None:
        if resolution not in ("16", "32", "64"):
            raise InvalidRequestError("Resolución no válida. Usa 16, 32 o 64.")
        size_filter = int(resolution)
    try:
        return store.search(query=q, category=category, resolution=size_filter, limit=limit)
    except PatternStoreError as exc:
        raise InvalidRequestError(str(exc)) from None


@router.get("/patterns/{pattern_id}", response_model=Pattern)
def get_pattern(
    pattern_id: str,
    store: PatternStore = Depends(get_pattern_store),
) -> Pattern:
    try:
        pattern = store.get(pattern_id)
    except PatternStoreError as exc:
        raise InvalidRequestError(str(exc)) from None
    if pattern is None:
        raise PatternNotFoundError(f"No existe el patrón '{pattern_id}'.")
    return pattern


@router.delete("/patterns/{pattern_id}")
def delete_pattern(
    pattern_id: str,
    store: PatternStore = Depends(get_pattern_store),
) -> dict[str, bool]:
    try:
        deleted = store.delete(pattern_id)
    except PatternStoreError as exc:
        raise InvalidRequestError(str(exc)) from None
    if not deleted:
        raise PatternNotFoundError(f"No existe el patrón '{pattern_id}'.")
    return {"deleted": True}


@router.post("/patterns/compose", response_model=GenerateResponse)
def compose_patterns(
    request: ComposeRequest,
    store: PatternStore = Depends(get_pattern_store),
) -> GenerateResponse:
    items: list[tuple[Pattern, Placement]] = []
    for item in request.patterns:
        try:
            pattern = store.get(item.id)
        except PatternStoreError as exc:
            raise InvalidRequestError(str(exc)) from None
        if pattern is None:
            raise PatternNotFoundError(f"No existe el patrón '{item.id}'.")
        items.append((pattern, Placement(x=item.x or 0, y=item.y or 0)))

    try:
        drawing = compose(items, request.size)
    except CompositionError as exc:
        raise CommandValidationError(str(exc)) from None

    image = _render_or_raise(drawing)
    return _drawing_response(drawing, image)


@router.post("/patterns/from-text", response_model=GenerateResponse)
def patterns_from_text(
    request: FromTextRequest,
    store: PatternStore = Depends(get_pattern_store),
) -> GenerateResponse:
    """Compose locally from a description: search the library, stamp, render."""
    try:
        matches = store.search(
            query=request.prompt, resolution=request.size, limit=request.max_patterns
        )
    except PatternStoreError as exc:
        raise InvalidRequestError(str(exc)) from None
    if not matches:
        raise InvalidRequestError(
            "No hay patrones en la biblioteca que coincidan con la descripción."
        )
    try:
        if len(matches) == 1:
            drawing = instantiate_centered(matches[0], request.size)
        else:
            drawing = pack_patterns(matches, request.size)
    except CompositionError as exc:
        raise CommandValidationError(str(exc)) from None
    image = _render_or_raise(drawing)
    return _drawing_response(drawing, image)


# -- Learning Engine (FASE 3) ----------------------------------------------


@router.post("/learning/events", response_model=LearningEvent, status_code=201)
def create_learning_event(
    event: LearningEvent,
    log: LearningLog = Depends(get_learning_log),
) -> LearningEvent:
    try:
        return log.append(event)
    except OSError:
        raise AppError("No se pudo guardar el evento de aprendizaje.") from None


@router.get("/learning/events", response_model=list[LearningEvent])
def list_learning_events(
    source: LearningSource | None = None,
    status: LearningStatus | None = None,
    pattern_id: str | None = None,
    limit: int = Query(default=50, ge=1, le=500),
    log: LearningLog = Depends(get_learning_log),
) -> list[LearningEvent]:
    try:
        return log.list(source=source, status=status, pattern_id=pattern_id, limit=limit)
    except LearningStoreError as exc:
        raise AppError(str(exc)) from None


@router.post("/learning/extract", response_model=ExtractResponse, status_code=201)
def extract_pattern_endpoint(
    request: ExtractRequest,
    store: PatternStore = Depends(get_pattern_store),
    log: LearningLog = Depends(get_learning_log),
) -> ExtractResponse:
    try:
        drawing = validate_drawing(request.drawing.model_dump(mode="json"))
    except CommandValidationError:
        raise  # 422 invalid_commands: the drawing itself is illegal.

    if store.get(request.id) is not None:
        raise InvalidRequestError(
            f"Ya existe un patrón con el id '{request.id}'; usa otro id para extraer."
        )

    pattern = extract_pattern(drawing, request.id, request.category, request.tags)
    try:
        store.save(pattern)
    except PatternStoreError as exc:
        raise InvalidRequestError(str(exc)) from None

    event = LearningEvent(
        source=request.source,
        status="pending",
        pattern_id=pattern.id,
        notes=request.notes,
    )
    try:
        log.append(event)
    except OSError:
        raise AppError("No se pudo guardar el evento de aprendizaje.") from None
    return ExtractResponse(pattern=pattern, event=event)


@router.post(
    "/learning/patterns/{pattern_id}/rate",
    response_model=LearningEvent,
    status_code=201,
)
def rate_pattern(
    pattern_id: str,
    request: RateRequest,
    store: PatternStore = Depends(get_pattern_store),
    log: LearningLog = Depends(get_learning_log),
) -> LearningEvent:
    try:
        pattern = store.get(pattern_id)
    except PatternStoreError as exc:
        raise InvalidRequestError(str(exc)) from None
    if pattern is None:
        raise PatternNotFoundError(f"No existe el patrón '{pattern_id}'.")

    event = LearningEvent(
        source="rating",
        status=request.status,
        pattern_id=pattern_id,
        pattern=pattern,  # full copy: rejected patterns stay reimportable
        notes=request.notes,
    )
    try:
        log.append(event)
    except OSError:
        raise AppError("No se pudo guardar el evento de aprendizaje.") from None

    if request.status == "rejected":
        try:
            store.delete(pattern_id)
        except PatternStoreError as exc:
            raise AppError(str(exc)) from None
    return event
