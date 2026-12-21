"""Central configuration. The only place where defaults live."""

from __future__ import annotations

import os
from dataclasses import dataclass


def _int_env(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None or not raw.strip().isdigit():
        return default
    return int(raw)


def _float_env(name: str, default: float) -> float:
    raw = os.getenv(name)
    try:
        return float(raw) if raw else default
    except ValueError:
        return default


@dataclass(frozen=True)
class Settings:
    # Provider selection: gemini | openai-compatible | anthropic.
    ai_provider: str = (os.getenv("AI_PROVIDER", "gemini").strip().lower() or "gemini")
    # Model identifier for non-Gemini providers (required). Gemini uses gemini_model.
    ai_model: str | None = os.getenv("AI_MODEL", "").strip() or None

    openai_base_url: str = (
        os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1").strip().rstrip("/")
    )
    anthropic_base_url: str = (
        os.getenv("ANTHROPIC_BASE_URL", "https://api.anthropic.com/v1").strip().rstrip("/")
    )
    provider_timeout_seconds: float = _float_env("AI_TIMEOUT_SECONDS", 60.0)

    # Gemini model identifier. Change it with GEMINI_MODEL; verify that the
    # chosen model is available for your API key.
    gemini_model: str = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip() or "gemini-2.5-flash"

    # Only square logical resolutions of these sizes are allowed.
    allowed_sizes: tuple[int, ...] = (16, 32, 64)

    max_prompt_chars: int = _int_env("MAX_PROMPT_CHARS", 1000)
    max_api_key_chars: int = 256
    max_image_base64_chars: int = 65_536
    max_manual_edits: int = 200
    max_manual_edit_detail_chars: int = 200
    max_commands: int = _int_env("MAX_DRAW_COMMANDS", 512)
    max_polygon_points: int = 24
    max_cluster_points: int = 128

    cors_origins: tuple[str, ...] = tuple(
        origin.strip()
        for origin in os.getenv(
            "CORS_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000"
        ).split(",")
        if origin.strip()
    )
    # Only enable for a cross-origin deployment with an exact allow-list.
    # Never combine credentials with "*".
    cors_allow_credentials: bool = os.getenv(
        "CORS_ALLOW_CREDENTIALS", ""
    ).strip().lower() in {"1", "true", "yes"}

    # Server-side credentials. They are read only from the environment, never
    # from SQLite, logs, the repository or the frontend.
    gemini_api_key: str | None = os.getenv("GEMINI_API_KEY", "").strip() or None
    openai_api_key: str | None = os.getenv("OPENAI_API_KEY", "").strip() or None
    openrouter_api_key: str | None = os.getenv("OPENROUTER_API_KEY", "").strip() or None
    anthropic_api_key: str | None = os.getenv("ANTHROPIC_API_KEY", "").strip() or None

    # Public demo: the visitor never supplies a key. DEMO_API_KEY is private to
    # the server and may be different from the local/production provider key.
    demo_mode: bool = os.getenv("DEMO_MODE", "").strip().lower() in {"1", "true", "yes"}
    demo_api_key: str | None = os.getenv("DEMO_API_KEY", "").strip() or None
    demo_provider: str | None = os.getenv("DEMO_PROVIDER", "").strip().lower() or None
    demo_model: str | None = os.getenv("DEMO_MODEL", "").strip() or None
    demo_base_url: str | None = os.getenv("DEMO_BASE_URL", "").strip().rstrip("/") or None
    demo_db_path: str = os.getenv("DEMO_DB_PATH", "demo.sqlite3").strip() or "demo.sqlite3"
    demo_guest_limit: int = _int_env("DEMO_GUEST_LIMIT", 10)
    demo_ip_rate_limit: int = _int_env("DEMO_IP_RATE_LIMIT", 30)
    demo_ip_window_seconds: int = _int_env("DEMO_IP_WINDOW_SECONDS", 60)
    demo_provider_cooldown_seconds: int = _int_env("DEMO_PROVIDER_COOLDOWN_SECONDS", 300)
    demo_cookie_secure: bool = os.getenv("DEMO_COOKIE_SECURE", "").strip().lower() in {
        "1", "true", "yes"
    }
    demo_cookie_samesite: str = os.getenv("DEMO_COOKIE_SAMESITE", "lax").strip().lower()

    # Independent, high-entropy secrets. They must never be derived from an API
    # key or have an insecure fallback. Both are mandatory in demo mode.
    demo_cookie_secret: str = os.getenv("DEMO_COOKIE_SECRET", "").strip()
    demo_ip_salt: str = os.getenv("DEMO_IP_SALT", "").strip()

    # Maximum simultaneous paid provider calls in the public demo (0 = no cap).
    demo_max_concurrent_generations: int = _int_env("DEMO_MAX_CONCURRENT_GENERATIONS", 4)
    # Only trust X-Forwarded-For when the direct peer is an authorised proxy.
    # Comma-separated exact IPs; empty means never trust the header.
    demo_trusted_proxy_ips: tuple[str, ...] = tuple(
        value.strip()
        for value in os.getenv("DEMO_TRUSTED_PROXY_IPS", "").split(",")
        if value.strip()
    )
    # Bounds for provider responses and client-supplied images.
    max_provider_response_bytes: int = _int_env("MAX_PROVIDER_RESPONSE_BYTES", 2 * 1024 * 1024)
    max_image_base64_chars: int = _int_env("MAX_IMAGE_BASE64_CHARS", 2 * 1024 * 1024)


MIN_DEMO_SECRET_LENGTH = 32


def validate_demo_config(config: Settings | None = None) -> list[str]:
    """Fail-closed validation of the public demo secrets and limits.

    Returns a list of problems (empty means ready). It never returns or logs
    the secret values themselves.
    """
    current = config or settings
    if not current.demo_mode:
        return []

    problems: list[str] = []
    for name, value in (
        ("DEMO_COOKIE_SECRET", current.demo_cookie_secret),
        ("DEMO_IP_SALT", current.demo_ip_salt),
    ):
        if len(value) < MIN_DEMO_SECRET_LENGTH:
            problems.append(f"{name} debe tener al menos {MIN_DEMO_SECRET_LENGTH} caracteres")
        elif value in {"pixel-forge-demo", "changeme", "secret"} or value.lower().startswith("change"):
            problems.append(f"{name} no puede ser un valor de ejemplo")
        if value and value == (current.demo_api_key or ""):
            problems.append(f"{name} no puede ser igual a DEMO_API_KEY")
    if current.demo_cookie_secret and current.demo_cookie_secret == current.demo_ip_salt:
        problems.append("DEMO_COOKIE_SECRET y DEMO_IP_SALT deben ser distintos")
    if not current.demo_api_key:
        problems.append("DEMO_API_KEY falta o está vacía")
    return problems


settings = Settings()
