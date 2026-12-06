"""Request dependencies shared by generation endpoints and config."""

from __future__ import annotations

from functools import lru_cache
from threading import Semaphore

from fastapi import Depends, Request, Response

from app.core.config import settings, validate_demo_config
from app.core.errors import (
    DemoConfigurationError,
    DemoUnavailableError,
    RateLimitError,
)
from app.demo.store import DemoStore
from app.demo.visitor import (
    VISITOR_COOKIE,
    client_ip,
    hash_client_ip,
    new_visitor_id,
    sign_visitor,
    verify_visitor,
)


@lru_cache(maxsize=1)
def demo_store() -> DemoStore | None:
    """One SQLite store per process; no database is created outside demo mode."""
    if not settings.demo_mode:
        return None
    problems = validate_demo_config()
    if problems:
        # Never start a demo with a predictable signature or a missing key.
        raise DemoConfigurationError(
            "La demo pública no está configurada de forma segura. "
            + "; ".join(problems)
            + "."
        )
    return DemoStore(
        settings.demo_db_path,
        guest_limit=settings.demo_guest_limit,
        ip_rate_limit=settings.demo_ip_rate_limit,
        ip_window_seconds=settings.demo_ip_window_seconds,
        provider_cooldown_seconds=settings.demo_provider_cooldown_seconds,
    )


@lru_cache(maxsize=1)
def demo_generation_slots() -> Semaphore | None:
    """Bound simultaneous paid provider calls in the public demo."""
    if not settings.demo_mode:
        return None
    limit = getattr(settings, "demo_max_concurrent_generations", 0)
    return Semaphore(limit) if limit > 0 else None


def demo_visitor(
    request: Request,
    response: Response,
    store: DemoStore | None = Depends(demo_store),
) -> str | None:
    """Return the anonymous visitor id in demo mode, otherwise ``None``."""
    if not settings.demo_mode:
        return None
    if store is None:
        raise DemoUnavailableError()

    visitor_id = verify_visitor(request.cookies.get(VISITOR_COOKIE))
    if visitor_id is None:
        visitor_id = new_visitor_id()
        signed = sign_visitor(visitor_id)
        # The middleware also applies this to error responses, so a visitor is
        # identified even when the very first generation fails.
        request.state.visitor_cookie = signed
        response.set_cookie(
            VISITOR_COOKIE,
            signed,
            httponly=True,
            samesite=getattr(settings, "demo_cookie_samesite", "lax"),
            secure=settings.demo_cookie_secure,
            max_age=60 * 60 * 24 * 30,
            path="/",
        )

    ip_hash = hash_client_ip(client_ip(request))
    if not store.check_and_register_ip(ip_hash):
        raise RateLimitError()
    return visitor_id
