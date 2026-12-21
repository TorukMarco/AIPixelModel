"""HTTP endpoints: health, public config, generation, patterns and learning."""

from __future__ import annotations

from typing import Callable, TypeVar

from fastapi import APIRouter, Depends, Query, Request
from PIL import Image, UnidentifiedImageError

from app.api.dependencies import demo_generation_slots, demo_store, demo_visitor
from app.api.schemas import (
    ComposeRequest,
    ConfigResponse,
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
    ReadyResponse,
    VerifyKeyRequest,
)
from app.commands.models import Drawing
from app.commands.validator import validate_drawing, validate_drawing_context
from app.core.config import settings, validate_demo_config
from app.core.errors import (
    AppError,
    CommandValidationError,
    DemoUnavailableError,
    InvalidApiKeyError,
    InvalidRequestError,
    PatternNotFoundError,
    ProviderQuotaError,
    QuotaExceededError,
    RenderError,
)
from app.demo.store import DemoStore
from app.demo.visitor import VISITOR_COOKIE, verify_visitor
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
from app.providers.capabilities import model_status
from app.providers.credentials import resolve_api_key, server_api_key
from app.providers.factory import effective_provider, get_generator, resolve_generator
from app.providers.verification import KeyVerification, verify_api_key
from threading import Semaphore
from app.renderer.encoder import decode_png_base64, encode_png_base64, png_filename
from app.renderer.engine import render, render_over

router = APIRouter(prefix="/api")
T = TypeVar("T")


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


def _run_demo(
    store: DemoStore,
    visitor_id: str,
    slots: Semaphore | None,
    action: Callable[[], T],
) -> tuple[T, int]:
    """Reserve atomically, call the provider once, then confirm or release."""
    with store.lock_for(visitor_id):
        reservation = store.reserve(visitor_id)
        try:
            if slots is not None:
                slots.acquire()
            try:
                result = action()
            finally:
                if slots is not None:
                    slots.release()
            remaining = store.confirm(reservation, visitor_id)
        except BaseException:
            store.release(reservation)
            raise
        return result, remaining


def get_pattern_store() -> PatternStore:
    """Pattern library rooted at backend/data/patterns (overridable in tests)."""
    return PatternStore(default_patterns_root())


@router.get("/ready", response_model=ReadyResponse)
def ready(store: DemoStore | None = Depends(demo_store)) -> ReadyResponse:
    """Readiness for deployment: demo secrets and storage must be usable."""
    if not settings.demo_mode:
        return ReadyResponse(status="ready")
    if validate_demo_config() or store is None:
        return ReadyResponse(status="unavailable")
    try:
        store.provider_available()
    except Exception:  # noqa: BLE001 - storage failure must be reported, not leaked
        return ReadyResponse(status="unavailable")
    return ReadyResponse(status="ready")


@router.get("/config", response_model=ConfigResponse)
def config(
    request: Request, store: DemoStore | None = Depends(demo_store)
) -> ConfigResponse:
    """Describe only what the UI needs; never reveal credentials or internals."""
    demo = settings.demo_mode
    if demo:
        problems = validate_demo_config()
        ready = not problems
        provider, base_url = effective_provider(demo=True)
        configured = ready and bool(settings.demo_api_key or server_api_key(provider, base_url))
        remaining: int | None = None
        if ready and store is not None:
            visitor_id = verify_visitor(request.cookies.get(VISITOR_COOKIE))
            if visitor_id:
                remaining = store.remaining(visitor_id)
        # The visitor does not need to know the demo's provider, model or
        # infrastructure details.
        return ConfigResponse(
            mode="demo",
            provider="demo",
            model=None,
            model_available=ready,
            model_message="",
            server_key_configured=configured,
            demo_available=configured,
            guest_limit=settings.demo_guest_limit,
            remaining=remaining,
            provider_available=ready and store.provider_available() if store else ready,
        )

    provider, base_url = effective_provider(demo=False)
    model = settings.gemini_model if provider == "gemini" else settings.ai_model
    available, message = model_status(provider, model, base_url)
    configured = bool(server_api_key(provider, base_url))
    return ConfigResponse(
        mode="local",
        provider=provider,
        model=model,
        model_available=available,
        model_message=message,
        server_key_configured=configured,
        demo_available=False,
        guest_limit=settings.demo_guest_limit,
        remaining=None,
        provider_available=True,
    )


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
    visitor_id: str | None = Depends(demo_visitor),
    store: DemoStore | None = Depends(demo_store),
    slots: Semaphore | None = Depends(demo_generation_slots),
    patterns: PatternStore = Depends(get_pattern_store),
) -> GenerateResponse:
    demo = settings.demo_mode
    if demo and (request.provider is not None or request.model is not None):
        # The visitor cannot steer the demo infrastructure (0.5 contract).
        raise InvalidRequestError("La demo no permite elegir proveedor ni modelo.")

    if not request.api_key and not demo:
        # Keyless request admitted by the schema (server key or fallback).
        if request.fallback == "local":
            # Local-first: never touch the provider without a key (FASE 2).
            local = _local_compose_response(
                request.prompt, request.size or 32, patterns
            )
            if local is not None:
                return local
            raise InvalidApiKeyError(
                "Falta la API key y no hay patrones locales que coincidan con la descripción."
            )
        # fallback="none" is reachable only when the server has its own key;
        # otherwise the 0.2 contract requires a key in the request (400).
        provider_name, base_url = effective_provider(demo=False)
        if not server_api_key(provider_name, base_url):
            raise InvalidRequestError("Falta la API key.")
        key = _configured_key(None)
    else:
        # Demo mode ignores the visitor's key and uses the private server key.
        key = _configured_key(request.api_key or None)

    def produce() -> GenerateResponse:
        active = generator
        if not demo:
            # Client-side provider/model selection per request (FASE 1); fakes
            # injected by tests are preserved as-is.
            active = resolve_generator(
                generator, key, provider=request.provider, model=request.model
            )
        try:
            drawing = _call_provider(
                demo,
                store if demo else None,
                lambda: active.generate(request.prompt, key, request.size),
            )
        except AppError as exc:
            # Opt-in local fallback (FASE 2): only with fallback="local", never
            # for quota errors (they must surface), and only when the library
            # can actually compose; otherwise the original provider error is
            # preserved untouched (0.2 behaviour).
            if request.fallback != "local" or isinstance(
                exc, (ProviderQuotaError, QuotaExceededError)
            ):
                raise
            local = _local_compose_response(
                request.prompt, request.size or 32, patterns
            )
            if local is None:
                raise
            return local
        image = _render_drawing(drawing, request.size)
        return _drawing_response(drawing, image)

    if not demo:
        return produce()

    if visitor_id is None or store is None:
        raise DemoUnavailableError()
    response, remaining = _run_demo(store, visitor_id, slots, produce)
    response.remaining = remaining
    response.demo_mode = True
    return response


@router.post("/modify", response_model=ModifyResponse)
def modify(
    request: ModifyRequest,
    generator=Depends(get_generator),
    visitor_id: str | None = Depends(demo_visitor),
    store: DemoStore | None = Depends(demo_store),
    slots: Semaphore | None = Depends(demo_generation_slots),
) -> ModifyResponse:
    base = validate_drawing_context(request.drawing, expected_size=request.size)
    current = decode_png_base64(request.image_base64)

    if current.size != (base.width, base.height):
        raise InvalidRequestError(
            "La imagen enviada no coincide con la resolución del dibujo."
        )

    if settings.demo_mode and (
        request.provider is not None or request.model is not None
    ):
        # The visitor cannot steer the demo infrastructure (0.5 contract).
        raise InvalidRequestError("La demo no permite elegir proveedor ni modelo.")
    key = _configured_key(request.api_key)
    demo = settings.demo_mode
    # Client-side provider/model selection is resolved per request (FASE 1);
    # in demo mode the injected generator already carries the demo settings.
    active_generator = generator
    if not demo:
        active_generator = resolve_generator(
            generator,
            key,
            provider=request.provider,
            model=request.model,
        )

    def produce() -> ModifyResponse:
        patch = _call_provider(
            demo,
            store if demo else None,
            lambda: active_generator.generate_patch(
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
            palette=patch.palette,
            applied_commands=[command.model_dump(mode="json") for command in patch.commands],
            image_base64=encode_png_base64(result),
            filename=png_filename(result.width, result.height),
        )

    if not demo:
        return produce()

    if visitor_id is None or store is None:
        raise DemoUnavailableError()
    # A modification also calls the paid provider, so it consumes one use.
    response, remaining = _run_demo(store, visitor_id, slots, produce)
    response.remaining = remaining
    response.demo_mode = True
    return response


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
