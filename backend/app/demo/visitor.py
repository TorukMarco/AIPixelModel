"""Anonymous, signed visitor identifier for the public demo.

Cookie signing and IP hashing use **independent** high-entropy secrets. There is
no insecure fallback: if either secret is missing or too short, the demo fails
closed with a safe error instead of producing guessable signatures.
"""

from __future__ import annotations

import hashlib
import hmac
import secrets

from app.core.config import MIN_DEMO_SECRET_LENGTH, settings
from app.core.errors import DemoConfigurationError

VISITOR_COOKIE = "pf_visitor"
_FORBIDDEN_SECRETS = {"pixel-forge-demo", "changeme", "secret", "demo", "test"}


def _secret_bytes(value: str, name: str) -> bytes:
    if not value or len(value) < MIN_DEMO_SECRET_LENGTH:
        raise DemoConfigurationError(
            f"{name} no está configurado o es demasiado corto. "
            f"Usa un valor aleatorio de al menos {MIN_DEMO_SECRET_LENGTH} caracteres."
        )
    if value.strip().lower() in _FORBIDDEN_SECRETS or value.lower().startswith("change"):
        raise DemoConfigurationError(f"{name} no puede ser un valor de ejemplo.")
    return value.encode("utf-8")


def _cookie_secret() -> bytes:
    return _secret_bytes(settings.demo_cookie_secret, "DEMO_COOKIE_SECRET")


def _ip_salt() -> bytes:
    return _secret_bytes(settings.demo_ip_salt, "DEMO_IP_SALT")


def new_visitor_id() -> str:
    return secrets.token_urlsafe(18)


def sign_visitor(visitor_id: str) -> str:
    signature = hmac.new(
        _cookie_secret(), visitor_id.encode("ascii", errors="ignore"), hashlib.sha256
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
    """HMAC-hash the IP with a dedicated server salt; only the hash is stored."""
    digest = hmac.new(_ip_salt(), (ip or "unknown").encode("utf-8"), hashlib.sha256)
    return digest.hexdigest()


def client_ip(request) -> str | None:
    """Return the direct peer IP, or X-Forwarded-For only from trusted proxies."""
    direct = request.client.host if request.client else None
    trusted = getattr(settings, "demo_trusted_proxy_ips", ()) or ()
    if direct in trusted:
        forwarded = request.headers.get("x-forwarded-for", "")
        candidate = forwarded.split(",", 1)[0].strip()
        if candidate:
            return candidate
    return direct
