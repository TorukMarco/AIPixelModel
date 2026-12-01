"""Controlled retry policy for provider calls.

Goals (see docs v0.4, Fase A):

- Validate provider output *before* rendering; never render partial results.
- One *corrective* retry for recoverable contract failures (broken JSON or
  invalid drawing commands), passing a safe, specific hint back to the model.
- Limited transport retry (network / provider 5xx) with backoff.
- Respect provider ``Retry-After`` for rate limits (429) with a hard cap, and a
  single controlled wait before giving up.
- No retries for: authentication, quota exhaustion (402/provider quota),
  unknown/incompatible model, user-request validation, configuration.
- Bounded total attempts; no infinite loops; per-call timeout is unchanged.
- Retries happen *inside* one logical provider call: callers keep counting a
  single final result. Nothing here consumes demo quota; that is decided once
  by the caller after a successful result (or once on a final provider-quota
  failure). No secrets or raw provider bodies are surfaced.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from email.utils import parsedate_to_datetime
from typing import Callable, TypeVar

from app.core.errors import (
    CommandValidationError,
    GeminiConnectionError,
    InvalidResponseError,
    QuotaExceededError,
)

T = TypeVar("T")

# Errors that are never retried, even though they may occur after other retries.
# (kept explicit for readability / future-proofing)
NON_RETRYABLE_NOTE = (
    "invalid_api_key",
    "provider_quota_exhausted",
    "model_unavailable",
    "configuration_error",
    "invalid_request",
    "demo_limit_reached",
    "missing_api_key",
)


@dataclass(frozen=True)
class RetryPolicy:
    """Small, explicit bounds. Never unbounded."""

    max_corrective_retries: int = 1  # invalid JSON / invalid drawing commands
    max_transport_retries: int = 1  # network error or provider 5xx
    max_quota_retries: int = 1  # 429 rate limit (NOT 402 provider quota)
    base_backoff_seconds: float = 0.5
    max_wait_seconds: float = 8.0
    max_total_attempts: int = 4


DEFAULT_POLICY = RetryPolicy()


def parse_retry_after(value: str | None, *, default: float, cap: float) -> float:
    """Parse a Retry-After header (delta-seconds or HTTP-date); clamp to [0, cap]."""
    if not value:
        return default
    value = value.strip()
    try:
        seconds = float(value)
        return max(0.0, min(seconds, cap))
    except ValueError:
        pass
    try:
        when = parsedate_to_datetime(value)
    except (ValueError, TypeError, OverflowError):
        return default
    if when is None:
        return default
    import datetime

    now = datetime.datetime.now(datetime.timezone.utc)
    if when.tzinfo is None:
        when = when.replace(tzinfo=datetime.timezone.utc)
    seconds = (when - now).total_seconds()
    return max(0.0, min(seconds, cap))


def corrective_feedback(exc: Exception) -> str:
    """Safe, specific instruction to fix a contract violation. Never leaks keys."""
    if isinstance(exc, CommandValidationError):
        detail = exc.message
    else:
        detail = "La respuesta no era JSON válido con el contrato requerido."
    return (
        "Tu respuesta anterior no cumple el contrato y fue rechazada.\n"
        f"Motivo: {detail}\n"
        "Reescribe la respuesta COMPLETA y VÁLIDA:\n"
        "- Devuelve SOLO un objeto JSON, sin texto, markdown ni campos extra.\n"
        "- 'width' y 'height' enteros iguales (16, 32 o 64) y coordenadas 0..(tamaño-1).\n"
        "- 'palette', si existe, es una LISTA de 1..16 colores '#RRGGBB'.\n"
        "- 'commands' es una lista no vacía; cada comando usa uno de los 11 tipos\n"
        "  (pixel, line, rect, rect_outline, circle, ellipse, ellipse_outline,\n"
        "  polygon, polygon_outline, cluster, fill) con sus campos exactos y sin extras.\n"
        "- 'rect'/'rect_outline' usan 'width'/'height' (no 'size').\n"
        "- Todo color usado en un comando debe pertenecer a 'palette' si 'palette' existe.\n"
        "Corrige SOLO lo necesario; conserva el resto del dibujo."
    )


def run_with_retries(
    operation: Callable[[str | None], T],
    *,
    policy: RetryPolicy = DEFAULT_POLICY,
    sleep: Callable[[float], None] = time.sleep,
) -> T:
    """Run ``operation(corrective_hint)`` with bounded retries.

    ``operation`` performs the provider request AND strict validation, raising
    app errors. ``corrective_hint`` is None on the first attempt; on a
    corrective retry it carries a safe message describing the violation.
    """
    corrective_used = 0
    transport_used = 0
    quota_used = 0
    attempts = 0
    hint: str | None = None

    while True:
        attempts += 1
        try:
            return operation(hint)
        except (CommandValidationError, InvalidResponseError) as exc:
            if corrective_used >= policy.max_corrective_retries or attempts >= policy.max_total_attempts:
                raise
            corrective_used += 1
            hint = corrective_feedback(exc)
        except QuotaExceededError as exc:
            if quota_used >= policy.max_quota_retries or attempts >= policy.max_total_attempts:
                raise
            wait = getattr(exc, "retry_after", None)
            if wait is None:
                wait = policy.base_backoff_seconds
            wait = max(0.0, min(float(wait), policy.max_wait_seconds))
            quota_used += 1
            if wait > 0:
                sleep(wait)
        except GeminiConnectionError:
            if transport_used >= policy.max_transport_retries or attempts >= policy.max_total_attempts:
                raise
            transport_used += 1
            sleep(policy.base_backoff_seconds * (2 ** (transport_used - 1)))
