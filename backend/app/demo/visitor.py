"""Anonymous, signed visitor identifier for the public demo."""

from __future__ import annotations

import hashlib
import hmac
import secrets

from app.core.config import settings

VISITOR_COOKIE = "pf_visitor"


def _cookie_secret() -> bytes:
    # Derived from the private server key: no secret is stored in SQLite or
    # shipped to the browser. The fallback only affects cookie continuity.
    source = settings.demo_api_key or "pixel-forge-demo"
    return hashlib.sha256(source.encode("utf-8")).digest()


def new_visitor_id() -> str:
    return secrets.token_urlsafe(18)


def sign_visitor(visitor_id: str) -> str:
    signature = hmac.new(
        _cookie_secret(), visitor_id.encode("ascii"), hashlib.sha256
    ).hexdigest()
    return f"{visitor_id}.{signature}"


def verify_visitor(cookie: str | None) -> str | None:
    if not cookie or "." not in cookie:
        return None
    visitor_id, signature = cookie.rsplit(".", 1)
    expected = hmac.new(
        _cookie_secret(), visitor_id.encode("ascii", errors="ignore"), hashlib.sha256
    ).hexdigest()
    if not hmac.compare_digest(signature, expected):
        return None
    return visitor_id or None


def hash_client_ip(ip: str | None) -> str:
    """Hash the IP with a server-side salt; only the hash is persisted."""
    source = f"{settings.demo_api_key or 'pixel-forge-demo'}|{ip or 'unknown'}"
    return hashlib.sha256(source.encode("utf-8")).hexdigest()
