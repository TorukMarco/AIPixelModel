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


settings = Settings()
