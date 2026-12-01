"""Server-side credential resolution.

Keys live only in environment variables. This module never logs, persists or
returns a secret; callers receive the key only for the duration of one request.
"""

from __future__ import annotations

from app.core.config import settings
from app.core.errors import DemoUnavailableError, MissingApiKeyError

_OPENROUTER_HOST = "openrouter.ai"


def credential_env_name(provider: str, base_url: str = "") -> str:
    """Name of the environment variable expected for the selected provider."""
    if provider == "gemini":
        return "GEMINI_API_KEY"
    if provider == "anthropic":
        return "ANTHROPIC_API_KEY"
    if provider == "openai-compatible" and _OPENROUTER_HOST in base_url:
        return "OPENROUTER_API_KEY"
    return "OPENAI_API_KEY"


def server_api_key(provider: str, base_url: str = "") -> str | None:
    """Return the private key configured for a provider, if any."""
    if provider == "gemini":
        return settings.gemini_api_key
    if provider == "anthropic":
        return settings.anthropic_api_key
    if provider == "openai-compatible":
        if _OPENROUTER_HOST in base_url:
            return settings.openrouter_api_key
        return settings.openai_api_key
    return None


def resolve_api_key(
    provider: str,
    request_key: str | None = None,
    *,
    base_url: str = "",
    demo: bool = False,
) -> str:
    """Choose the key used for one provider call.

    In demo mode the visitor's key is ignored: the private server key is used
    instead. In local mode a key typed in the UI has priority and the server
    key is used only as a convenience fallback.
    """
    if demo:
        key = settings.demo_api_key or server_api_key(provider, base_url)
        if not key:
            raise DemoUnavailableError()
        return key

    if request_key:
        return request_key

    key = server_api_key(provider, base_url)
    if key:
        return key

    raise MissingApiKeyError(
        "Falta la API key. Configura "
        f"{credential_env_name(provider, base_url)} en el backend o pégala en "
        "el campo «API key de tu IA»."
    )
