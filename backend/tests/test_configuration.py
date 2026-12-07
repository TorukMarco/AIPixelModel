"""Phase 1: per-provider credentials, model capability checks and quota errors."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest

from app.core.errors import (
    DemoUnavailableError,
    MissingApiKeyError,
    ModelUnavailableError,
    ProviderQuotaError,
    QuotaExceededError,
)
from app.providers import capabilities, credentials
from app.providers.errors import map_http_error
from app.providers.factory import get_generator

SECRET = "clave-privada-de-prueba"


def _settings(**overrides: Any) -> SimpleNamespace:
    values: dict[str, Any] = {
        "gemini_api_key": None,
        "openai_api_key": None,
        "openrouter_api_key": None,
        "anthropic_api_key": None,
        "demo_api_key": None,
        "demo_mode": False,
    }
    values.update(overrides)
    return SimpleNamespace(**values)


def test_typed_key_has_priority_over_server_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        credentials, "settings", _settings(openrouter_api_key="clave-del-servidor")
    )
    assert (
        credentials.resolve_api_key(
            "openai-compatible", "clave-del-usuario", base_url="https://openrouter.ai/api/v1"
        )
        == "clave-del-usuario"
    )


def test_server_key_allows_installing_without_pasting_a_key(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        credentials, "settings", _settings(openrouter_api_key=SECRET)
    )
    assert (
        credentials.resolve_api_key(
            "openai-compatible", base_url="https://openrouter.ai/api/v1"
        )
        == SECRET
    )


def test_missing_key_error_names_the_environment_variable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(credentials, "settings", _settings())
    with pytest.raises(MissingApiKeyError) as exc:
        credentials.resolve_api_key("gemini")
    assert "GEMINI_API_KEY" in str(exc.value)
    assert SECRET not in str(exc.value)


def test_demo_uses_private_server_key_and_ignores_visitor_key(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(credentials, "settings", _settings(demo_api_key=SECRET))
    assert (
        credentials.resolve_api_key(
            "openai-compatible", "clave-del-visitante", demo=True
        )
        == SECRET
    )


def test_demo_without_private_key_fails_clearly(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(credentials, "settings", _settings())
    with pytest.raises(DemoUnavailableError):
        credentials.resolve_api_key("gemini", demo=True)


def test_credential_env_name_is_provider_specific() -> None:
    assert credentials.credential_env_name("gemini") == "GEMINI_API_KEY"
    assert credentials.credential_env_name("anthropic") == "ANTHROPIC_API_KEY"
    assert (
        credentials.credential_env_name("openai-compatible", "https://openrouter.ai/api/v1")
        == "OPENROUTER_API_KEY"
    )
    assert credentials.credential_env_name("openai-compatible") == "OPENAI_API_KEY"


@pytest.mark.parametrize(
    "provider,model",
    [
        ("openai-compatible", "openai/gpt-image-1"),
        ("openai-compatible", "google/gemini-nano-banana-2.1"),
        ("gemini", "gemini-2.5-flash-image"),
    ],
)
def test_image_generation_models_are_rejected(provider: str, model: str) -> None:
    with pytest.raises(ModelUnavailableError) as exc:
        capabilities.validate_model_selection(provider, model, check_catalog=False)
    assert "modelos de texto" in str(exc.value)


@pytest.mark.parametrize(
    "provider,model",
    [
        ("gemini", "gemini-2.5-flash"),
        ("anthropic", "claude-sonnet-4-5"),
        ("openai-compatible", "baidu/ernie-5.5-flash-preview:free"),
        ("openai-compatible", "openai/gpt-4o-mini"),
    ],
)
def test_known_text_models_are_accepted(provider: str, model: str) -> None:
    assert capabilities.validate_model_selection(provider, model, check_catalog=False) == model


def test_missing_model_is_rejected() -> None:
    with pytest.raises(Exception) as exc:
        capabilities.validate_model_selection("openai-compatible", "  ", check_catalog=False)
    assert "AI_MODEL" in str(exc.value)


def test_openrouter_catalog_rejects_image_output_model(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        capabilities,
        "_openrouter_catalog",
        lambda _url: [
            {
                "id": "google/gemini-3.1-flash-image",
                "architecture": {"output_modalities": ["text", "image"]},
                "endpoints": ["/api/v1/chat/completions"],
            }
        ],
    )
    with pytest.raises(ModelUnavailableError) as exc:
        capabilities.validate_model_selection(
            "openai-compatible",
            "google/gemini-3.1-flash-image",
            "https://openrouter.ai/api/v1",
        )
    assert "nano-banana" in str(exc.value) or "texto" in str(exc.value)


def test_openrouter_catalog_rejects_unlisted_model(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(capabilities, "_openrouter_catalog", lambda _url: [])
    with pytest.raises(ModelUnavailableError) as exc:
        capabilities.validate_model_selection(
            "openai-compatible", "openai/gpt-4o", "https://openrouter.ai/api/v1"
        )
    assert "catálogo" in str(exc.value)


def test_openrouter_catalog_accepts_text_model(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        capabilities,
        "_openrouter_catalog",
        lambda _url: [
            {
                "id": "openai/gpt-4o-mini",
                "architecture": {"output_modalities": ["text"]},
                "endpoints": ["/api/v1/chat/completions"],
            }
        ],
    )
    ok, _message = capabilities.model_status(
        "openai-compatible", "openai/gpt-4o-mini", "https://openrouter.ai/api/v1"
    )
    assert ok is True


def test_factory_accepts_demo_provider_overrides(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "app.providers.factory.settings", SimpleNamespace(ai_provider="gemini")
    )
    monkeypatch.setattr(
        capabilities,
        "_openrouter_catalog",
        lambda _url: [
            {
                "id": "openai/gpt-4o",
                "architecture": {"output_modalities": ["text"]},
                "endpoints": ["/api/v1/chat/completions"],
            }
        ],
    )
    generator = get_generator(
        provider="openai-compatible",
        model="openai/gpt-4o",
        base_url="https://openrouter.ai/api/v1",
    )
    assert generator.model == "openai/gpt-4o"  # type: ignore[attr-defined]
    assert generator.base_url == "https://openrouter.ai/api/v1"  # type: ignore[attr-defined]


@pytest.mark.parametrize("status", [402, 403])
def test_provider_billing_errors_are_separate_from_visitor_quota(status: int) -> None:
    error = map_http_error(status, '{"error":{"metadata":{"limit_source":"openrouter_credits"}}}')
    assert isinstance(error, ProviderQuotaError)
    assert "No se ha consumido" in error.message


def test_429_rate_limit_shows_reset_without_leaking_key() -> None:
    headers = {
        "x-ratelimit-limit": "20",
        "x-ratelimit-remaining": "0",
        "x-ratelimit-reset": "43",
        "Retry-After": "43",
    }
    error = map_http_error(
        429,
        '{"error":{"metadata":{"limit_source":"openrouter_rate_limit"}}}',
        headers,
    )
    assert isinstance(error, QuotaExceededError)
    assert "rate_limit" in error.message
    assert "43" in error.message
    assert "coste sea cero" in error.message
    assert SECRET not in error.message


def test_429_credit_exhaustion_is_not_confused_with_free_rate_limit() -> None:
    error = map_http_error(
        429,
        '{"error":{"metadata":{"limit_source":"openrouter_credits"}}}',
        None,
    )
    assert isinstance(error, QuotaExceededError)
    assert "créditos" in error.message
    assert "facturación" in error.message
