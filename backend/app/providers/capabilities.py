"""Model capability checks for the text-to-pixel-art pipeline.

Pixel Forge AI asks a *text* model for drawing commands and renders them with
Pillow. Image-generation models are deliberately rejected: they cannot produce
the strict 16/32/64 pixel command contract nor preserve manual pixel edits.
"""

from __future__ import annotations

import time
from typing import Any

import httpx

from app.core.config import settings
from app.core.errors import AppError, ConfigurationError, ModelUnavailableError

# Names that identify raster image generators. They must never be offered as
# models for this application, even if a provider exposes them through chat.
IMAGE_MODEL_MARKERS = (
    "gpt-image",
    "dall-e",
    "image-1",
    "image-2",
    "nano-banana",
    "banana",
    "flash-image",
    "imagen",
    "seedream",
    "recraft",
    "stable-diffusion",
    "sdxl",
    "flux",
    "midjourney",
    "muse-image",
    "grok-imagine",
    "text-to-image",
)

_TEXT_MODEL_PREFIXES = {
    "gemini": ("gemini-",),
    "anthropic": ("claude-",),
    "openai-compatible": (
        "gpt-",
        "chatgpt-",
        "o1",
        "o3",
        "o4",
        "claude-",
        "gemini-",
        "llama",
        "mistral",
        "mixtral",
        "qwen",
        "deepseek",
        "baidu/",
        "moonshotai/",
        "tencent/",
        "amazon/",
        "meta/",
        "google/",
        "anthropic/",
        "openai/",
        "stepfun/",
        "minimax/",
        "xiaomi/",
        "upstage/",
        "inclusionai/",
        "thinkingmachines/",
        "radixark/",
        # Additional text-model providers seen in catalogs; catalog check
        # (below) is authoritative when the OpenRouter catalog is reachable.
        "nvidia/",
        "liquid/",
        "particle-ai/",
        "scaledown/",
        "recursive/",
        "openrouter/",  # e.g. openrouter/free
        "meta-llama/",
        "mistralai/",
        "cohere/",
        "perplexity/",
        "x-ai/",
        "microsoft/",
    ),
}

_CATALOG_TTL_SECONDS = 3600
_catalog_cache: dict[str, tuple[float, list[dict[str, Any]]]] = {}


def _is_image_model(model: str) -> bool:
    lowered = model.lower()
    return any(marker in lowered for marker in IMAGE_MODEL_MARKERS)


def _openrouter_catalog(base_url: str) -> list[dict[str, Any]] | None:
    """Public model catalog, cached for one hour. Never uses a secret."""
    if "openrouter.ai" not in base_url:
        return None

    cached = _catalog_cache.get("openrouter")
    now = time.monotonic()
    if cached is not None and now - cached[0] < _CATALOG_TTL_SECONDS:
        return cached[1]

    try:
        response = httpx.get(
            f"{base_url.rstrip('/')}/models",
            timeout=5.0,
            headers={"Accept": "application/json"},
        )
        response.raise_for_status()
        payload = response.json()
        models = payload["data"] if isinstance(payload, dict) else []
        if not isinstance(models, list):
            return None
    except (httpx.HTTPError, ValueError, TypeError, KeyError):
        # Offline or provider hiccup: fall back to the curated prefix rules.
        return None

    _catalog_cache["openrouter"] = (now, models)
    return models


def _catalog_entry(model: str, base_url: str) -> dict[str, Any] | None:
    models = _openrouter_catalog(base_url)
    if models is None:
        return None
    return next(
        (item for item in models if isinstance(item, dict) and item.get("id") == model),
        None,
    )


def model_supports_structured_outputs(model: str, base_url: str = "") -> bool:
    """Best-effort capability check against the live catalog; False if unknown.

    The app does not require structured outputs (it validates strictly and
    applies a corrective retry); this is informational and used to prefer
    stronger models. Unknown offline -> False (conservative).
    """
    entry = _catalog_entry(model, base_url)
    if not entry:
        return False
    supported = entry.get("supported_parameters") or []
    return "structured_outputs" in supported or "response_format" in supported


def _check_catalog(model: str, base_url: str) -> None:
    models = _openrouter_catalog(base_url)
    if models is None:
        return

    entry = _catalog_entry(model, base_url)
    if entry is None:
        raise ModelUnavailableError(
            f"El modelo «{model}» no aparece en el catálogo de OpenRouter. "
            "Copia el ID exacto de https://openrouter.ai/models y reinicia el backend."
        )

    architecture = entry.get("architecture") or {}
    outputs = architecture.get("output_modalities") or []
    if "image" in outputs or "text" not in outputs:
        raise ModelUnavailableError(
            f"El modelo «{model}» no genera texto, por lo que no puede crear "
            "comandos de dibujo. Elige un modelo de texto."
        )
    endpoints = entry.get("endpoints") or []
    if endpoints and "/api/v1/chat/completions" not in endpoints:
        raise ModelUnavailableError(
            f"El modelo «{model}» no admite chat/completions; esta aplicación "
            "necesita un modelo de texto compatible con ese endpoint."
        )


def validate_model_selection(
    provider: str,
    model: str | None,
    base_url: str = "",
    *,
    check_catalog: bool = True,
) -> str:
    """Validate that a configured model fits the text-to-commands pipeline."""
    if not model or not model.strip():
        raise ConfigurationError(
            "Falta el modelo. Configura AI_MODEL (o GEMINI_MODEL para Gemini) "
            "con el ID exacto de un modelo de texto."
        )

    model = model.strip()
    if _is_image_model(model):
        raise ModelUnavailableError(
            f"«{model}» es un modelo de generación de imágenes. Pixel Forge AI "
            "usa modelos de texto que devuelven comandos de dibujo para crear "
            "pixel art exacto y editable. Elige un modelo de texto."
        )

    prefixes = _TEXT_MODEL_PREFIXES.get(provider)
    if prefixes is None:
        raise ConfigurationError(
            "AI_PROVIDER no reconocido. Usa gemini, openai-compatible o anthropic."
        )

    # Prefer the live catalog when reachable: a text model is accepted on real
    # capability, not merely on a curated name/prefix. `openrouter/free` and
    # `*:free` are accepted when present; image models are always rejected.
    catalog_available = check_catalog and provider == "openai-compatible"
    in_catalog = bool(_catalog_entry(model, base_url)) if catalog_available else False
    if not in_catalog and not model.lower().startswith(prefixes):
        raise ModelUnavailableError(
            f"El modelo «{model}» no es un modelo de texto reconocido para "
            f"«{provider}». Revisa AI_MODEL y su disponibilidad en tu cuenta."
        )

    if catalog_available:
        _check_catalog(model, base_url)

    return model


def model_status(
    provider: str, model: str | None, base_url: str = ""
) -> tuple[bool, str]:
    """Non-throwing variant used by the public configuration endpoint."""
    try:
        validate_model_selection(provider, model, base_url)
    except AppError as exc:
        return False, exc.message
    return True, "Modelo compatible con la generación de comandos de dibujo."
