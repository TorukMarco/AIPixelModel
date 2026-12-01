"""Map provider HTTP failures to stable Spanish application errors."""

from __future__ import annotations

from app.core.errors import (
    AppError,
    GeminiConnectionError,
    InvalidApiKeyError,
    InvalidResponseError,
    ModelUnavailableError,
    ProviderQuotaError,
    QuotaExceededError,
)


def map_http_error(status: int, body: str = "") -> AppError:
    text = body.lower()

    # 402/403 with a spending-limit marker means the provider is out of quota,
    # not that the key is invalid. The demo must not consume a visitor use.
    quota_markers = ("quota", "credit", "budget", "limit_source", "spending", "rate limit", "rate_limit")
    if status == 402 or (status == 403 and any(marker in text for marker in quota_markers)):
        return ProviderQuotaError()
    if status in (401, 403) or "api key" in text or "unauthorized" in text or "authentication" in text:
        return InvalidApiKeyError()
    if status == 429 or "quota" in text or "rate limit" in text or "rate_limit" in text:
        return QuotaExceededError()
    if status == 404 or "not found" in text or "does not exist" in text or "unknown model" in text:
        return ModelUnavailableError()
    if status >= 500 or "overloaded" in text or "unavailable" in text:
        return GeminiConnectionError()
    return InvalidResponseError()
