"""Request dependencies shared by generation endpoints and config."""

from __future__ import annotations

from functools import lru_cache

from fastapi import Depends, Request, Response

from app.core.config import settings
from app.core.errors import DemoUnavailableError, RateLimitError
from app.demo.store import DemoStore
from app.demo.visitor import (
    VISITOR_COOKIE,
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
    return DemoStore(
        settings.demo_db_path,
        guest_limit=settings.demo_guest_limit,
        ip_rate_limit=settings.demo_ip_rate_limit,
        ip_window_seconds=settings.demo_ip_window_seconds,
        provider_cooldown_seconds=settings.demo_provider_cooldown_seconds,
    )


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
            samesite="lax",
            secure=settings.demo_cookie_secure,
            max_age=60 * 60 * 24 * 30,
            path="/",
        )

    ip_hash = hash_client_ip(request.client.host if request.client else None)
    if store.rate_limited(ip_hash):
        raise RateLimitError()
    store.register_attempt(ip_hash)
    return visitor_id
