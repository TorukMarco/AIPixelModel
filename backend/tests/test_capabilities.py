"""Capability validation: text model, not merely name matching (Fase B v0.4)."""

from __future__ import annotations

import pytest

from app.core.errors import ModelUnavailableError
from app.providers import capabilities
from app.providers.capabilities import model_supports_structured_outputs, validate_model_selection

CHAT_ENDPOINTS = ["/api/v1/chat/completions", "/api/v1/completions"]


def _entry(model_id: str, **overrides):
    base = {
        "id": model_id,
        "architecture": {"output_modalities": ["text"]},
        "endpoints": CHAT_ENDPOINTS,
        "supported_parameters": ["response_format"],
    }
    base.update(overrides)
    return base


def _catalog(monkeypatch: pytest.MonkeyPatch, models: list[dict]) -> None:
    monkeypatch.setattr(capabilities, "_openrouter_catalog", lambda _base_url: models)


def test_openrouter_free_accepted_when_in_catalog(monkeypatch: pytest.MonkeyPatch) -> None:
    _catalog(monkeypatch, [_entry("openrouter/free", supported_parameters=["structured_outputs", "response_format"])])
    assert validate_model_selection("openai-compatible", "openrouter/free", "https://openrouter.ai/api/v1") == "openrouter/free"


def test_free_suffix_model_accepted_when_in_catalog(monkeypatch: pytest.MonkeyPatch) -> None:
    _catalog(monkeypatch, [_entry("nvidia/nemotron-3.5-lightning:free")])
    assert validate_model_selection("openai-compatible", "nvidia/nemotron-3.5-lightning:free", "https://openrouter.ai/api/v1")


def test_unknown_prefix_accepted_if_text_model_in_catalog(monkeypatch: pytest.MonkeyPatch) -> None:
    _catalog(monkeypatch, [_entry("liquid/lfm-3-1.7b:free")])
    assert validate_model_selection("openai-compatible", "liquid/lfm-3-1.7b:free", "https://openrouter.ai/api/v1")


def test_image_model_rejected_even_if_in_catalog(monkeypatch: pytest.MonkeyPatch) -> None:
    _catalog(monkeypatch, [_entry("google/gemini-image", architecture={"output_modalities": ["text", "image"]})])
    with pytest.raises(ModelUnavailableError):
        validate_model_selection("openai-compatible", "google/gemini-image", "https://openrouter.ai/api/v1")


def test_known_image_model_name_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    _catalog(monkeypatch, [])
    with pytest.raises(ModelUnavailableError):
        validate_model_selection("openai-compatible", "openai/dall-e-3", "https://openrouter.ai/api/v1")
    with pytest.raises(ModelUnavailableError):
        validate_model_selection("openai-compatible", "google/imagen-4", "https://openrouter.ai/api/v1")


def test_non_text_output_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    _catalog(monkeypatch, [_entry("x/img", architecture={"output_modalities": ["image"]})])
    with pytest.raises(ModelUnavailableError):
        validate_model_selection("openai-compatible", "x/img", "https://openrouter.ai/api/v1")


def test_no_chat_completions_endpoint_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    _catalog(monkeypatch, [_entry("x/embed", endpoints=["/api/v1/embeddings"])])
    with pytest.raises(ModelUnavailableError):
        validate_model_selection("openai-compatible", "x/embed", "https://openrouter.ai/api/v1")


def test_not_in_catalog_rejected_when_catalog_reachable(monkeypatch: pytest.MonkeyPatch) -> None:
    _catalog(monkeypatch, [_entry("other/model")])
    with pytest.raises(ModelUnavailableError):
        validate_model_selection("openai-compatible", "mystery/model", "https://openrouter.ai/api/v1")


def test_offline_fallback_to_curated_prefixes(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(capabilities, "_openrouter_catalog", lambda _base_url: None)
    assert validate_model_selection("openai-compatible", "gpt-4o-mini", "https://api.openai.com/v1")
    assert validate_model_selection("openai-compatible", "openrouter/free", "https://openrouter.ai/api/v1")
    assert validate_model_selection("openai-compatible", "meta-llama/llama-3.1-8b-instruct:free", "https://openrouter.ai/api/v1")
    with pytest.raises(ModelUnavailableError):
        validate_model_selection("openai-compatible", "mystery/model", "https://openrouter.ai/api/v1")


def test_structured_outputs_capability_detection(monkeypatch: pytest.MonkeyPatch) -> None:
    _catalog(monkeypatch, [
        _entry("a/structured", supported_parameters=["structured_outputs", "response_format"]),
        _entry("b/json", supported_parameters=["response_format"]),
        _entry("c/plain", supported_parameters=["temperature"]),
    ])
    assert model_supports_structured_outputs("a/structured", "https://openrouter.ai/api/v1")
    assert model_supports_structured_outputs("b/json", "https://openrouter.ai/api/v1")
    assert not model_supports_structured_outputs("c/plain", "https://openrouter.ai/api/v1")
    assert not model_supports_structured_outputs("zz/unknown", "https://openrouter.ai/api/v1")
