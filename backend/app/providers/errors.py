"""Map provider HTTP failures to stable Spanish application errors."""

from __future__ import annotations

import re

from app.core.errors import (
    AppError,
    GeminiConnectionError,
    InvalidApiKeyError,
    InvalidResponseError,
    ModelUnavailableError,
    ProviderQuotaError,
    QuotaExceededError,
)


def _retry_after_seconds(headers: object | None) -> float | None:
    """Read a Retry-After header if present; clamp; None when absent."""
    if headers is None:
        return None
    getter = getattr(headers, "get", None)
    if not callable(getter):
        return None
    try:
        value = getter("Retry-After")
    except Exception:  # noqa: BLE001 - header containers vary
        return None
    if not value:
        return None
    from app.providers.retry import parse_retry_after

    return parse_retry_after(str(value), default=0.5, cap=8.0)


def _header(headers: object | None, name: str) -> str | None:
    getter = getattr(headers, "get", None)
    if not callable(getter):
        return None
    try:
        value = getter(name)
    except Exception:  # noqa: BLE001 - header containers vary
        return None
    return str(value) if value else None


def _limit_source(body: str) -> str | None:
    """Read OpenRouter's limit_source without echoing the raw response body."""
    match = re.search(r'limit_source["\']?\s*:\s*["\']([^"\']+)', body, re.IGNORECASE)
    return match.group(1) if match else None


def _rate_limit_message(body: str, headers: object | None, retry_after: float | None) -> str:
    source = _limit_source(body) or ""
    if any(word in source for word in ("credit", "budget", "spending", "key_limit")):
        return (
            "El proveedor informa que se agotaron los créditos o el límite de gasto "
            "de la clave configurada en el servidor. Revisa el panel de facturación "
            "del proveedor; no es un límite de los usos de la demo."
        )

    parts: list[str] = []
    limit = _header(headers, "x-ratelimit-limit")
    remaining = _header(headers, "x-ratelimit-remaining")
    reset = _header(headers, "x-ratelimit-reset")
    if limit or remaining:
        parts.append(
            f"Límite de peticiones {'(' + source + ')' if source else ''}: "
            f"{remaining or '0'} disponibles de {limit or '?'}."
        )
    if reset:
        parts.append(f"El límite se reinicia en {reset} s.")
    elif retry_after is not None:
        parts.append(f"Reintenta en {retry_after:g} s.")
    if not parts:
        parts.append("Espera un momento antes de reintentar.")
    parts.append("Los modelos gratuitos tienen límite de peticiones aunque su coste sea cero.")
    return " ".join(parts)


def map_http_error(status: int, body: str = "", headers: object | None = None) -> AppError:
    text = body.lower()

    # 402/403 with a spending-limit marker means the provider is out of quota,
    # not that the key is invalid. The demo must not consume a visitor use.
    quota_markers = ("quota", "credit", "budget", "limit_source", "spending", "rate limit", "rate_limit")
    if status == 402 or (status == 403 and any(marker in text for marker in quota_markers)):
        return ProviderQuotaError()
    if status in (401, 403) or "api key" in text or "unauthorized" in text or "authentication" in text:
        return InvalidApiKeyError()
    if status == 429 or "quota" in text or "rate limit" in text or "rate_limit" in text:
        retry_after = _retry_after_seconds(headers)
        return QuotaExceededError(
            _rate_limit_message(body, headers, retry_after),
            retry_after=retry_after,
        )
    if status == 404 or "not found" in text or "does not exist" in text or "unknown model" in text:
        return ModelUnavailableError()
    if status >= 500 or "overloaded" in text or "unavailable" in text:
        return GeminiConnectionError()
    return InvalidResponseError()
