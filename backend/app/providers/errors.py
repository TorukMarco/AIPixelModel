"""Map provider HTTP failures to stable Spanish application errors."""

from __future__ import annotations

from app.core.errors import (
    AppError,
    GeminiConnectionError,
    InvalidApiKeyError,
    InvalidResponseError,
    ModelUnavailableError,
    QuotaExceededError,
)


def map_http_error(status: int, body: str = "") -> AppError:
    text = body.lower()

    if status in (401, 403) or "api key" in text or "unauthorized" in text or "authentication" in text:
        return InvalidApiKeyError()
    if status == 429 or "quota" in text or "rate limit" in text or "rate_limit" in text:
        return QuotaExceededError()
    if status == 404 or "not found" in text or "does not exist" in text or "unknown model" in text:
        return ModelUnavailableError()
    if status >= 500 or "overloaded" in text or "unavailable" in text:
        return GeminiConnectionError()
    return InvalidResponseError()
