"""FASE 4: provider integration — key verification, from-text and local mode."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient

from app.api.routes import get_generator, get_key_verifier, get_pattern_store
from app.core.errors import GeminiConnectionError
from app.main import app
from app.pattern_engine import Pattern, PatternStore
from app.providers import verification
from app.providers.verification import KeyVerification, verify_api_key
from app.renderer.encoder import decode_png_base64
from tests.conftest import FakeGenerator


def tree_payload() -> dict[str, Any]:
    return {
        "id": "vegetation-tree-oak",
        "category": "vegetation",
        "resolutions": [16, 32, 64],
        "palette": ["#8B4513", "#3E6B45"],
        "structure": {
            "size": 16,
            "commands": [
                {"type": "rect", "x": 7, "y": 8, "width": 2, "height": 7, "color": "#8B4513"},
                {"type": "circle", "x": 8, "y": 5, "radius": 4, "color": "#3E6B45"},
            ],
        },
        "tags": ["árbol", "bosque", "tronco"],
        "origin": "manual",
        "quality_estimated": 80,
    }


def bush_payload() -> dict[str, Any]:
    return {
        "id": "vegetation-bush-small",
        "category": "vegetation",
        "resolutions": [16],
        "palette": ["#2F7A3A"],
        "structure": {
            "size": 16,
            "commands": [
                {"type": "rect", "x": 10, "y": 10, "width": 4, "height": 4, "color": "#2F7A3A"}
            ],
        },
        "tags": ["bosque", "arbusto"],
        "origin": "manual",
        "quality_estimated": 60,
    }


@pytest.fixture()
def store(tmp_path: Path) -> PatternStore:
    return PatternStore(tmp_path)


@pytest.fixture()
def client(store: PatternStore) -> TestClient:
    app.dependency_overrides[get_pattern_store] = lambda: store
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.pop(get_pattern_store, None)


# -- POST /api/keys/verify (injected verifier, no network) -------------------


def test_verify_endpoint_returns_verifier_result() -> None:
    seen: dict[str, Any] = {}

    def fake_verifier(api_key: str, provider: str | None = None, model: str | None = None) -> KeyVerification:
        seen.update({"api_key": api_key, "provider": provider, "model": model})
        return KeyVerification(
            valid=True, provider="gemini", model="gemini-2.0-flash", message="ok"
        )

    app.dependency_overrides[get_key_verifier] = lambda: fake_verifier
    try:
        with TestClient(app) as test_client:
            response = test_client.post(
                "/api/keys/verify",
                json={"api_key": "AIza-test", "provider": "gemini", "model": "gemini-2.0-flash"},
            )
    finally:
        app.dependency_overrides.pop(get_key_verifier, None)

    assert response.status_code == 200
    body = response.json()
    assert body == {
        "valid": True,
        "provider": "gemini",
        "model": "gemini-2.0-flash",
        "message": "ok",
    }
    assert seen["api_key"] == "AIza-test"
    assert seen["provider"] == "gemini"


def test_verify_endpoint_reports_invalid_key_as_200() -> None:
    def fake_verifier(api_key: str, provider: str | None = None, model: str | None = None) -> KeyVerification:
        return KeyVerification(
            valid=False, provider="openai", model="gpt-4o-mini", message="Clave no válida."
        )

    app.dependency_overrides[get_key_verifier] = lambda: fake_verifier
    try:
        with TestClient(app) as test_client:
            response = test_client.post("/api/keys/verify", json={"api_key": "sk-test"})
    finally:
        app.dependency_overrides.pop(get_key_verifier, None)

    assert response.status_code == 200
    body = response.json()
    assert body["valid"] is False
    assert body["message"] == "Clave no válida."


def test_verify_endpoint_requires_key() -> None:
    with TestClient(app) as test_client:
        response = test_client.post("/api/keys/verify", json={"provider": "gemini"})
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "invalid_request"


# -- verify_api_key (mocked transports, no real network) ---------------------


def _transport(status: int, payload: dict[str, Any] | None = None) -> httpx.MockTransport:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(status, json=payload or {})

    return httpx.MockTransport(handler)


def test_verify_openai_success_with_mock_transport() -> None:
    client = httpx.Client(transport=_transport(200, {"choices": []}))
    result = verify_api_key(
        "sk-test", provider="openai", model="gpt-4o-mini", client=client
    )
    assert result.valid is True
    assert result.provider == "openai"
    assert result.model == "gpt-4o-mini"
    assert "verificada" in result.message


def test_verify_openai_401_returns_invalid() -> None:
    client = httpx.Client(transport=_transport(401, {"error": "unauthorized"}))
    result = verify_api_key(
        "sk-bad", provider="openai", model="gpt-4o-mini", client=client
    )
    assert result.valid is False
    assert result.message


def test_verify_openai_429_returns_valid_with_quota_message() -> None:
    client = httpx.Client(transport=_transport(429, {"error": "rate limit"}))
    result = verify_api_key(
        "sk-test", provider="openai", model="gpt-4o-mini", client=client
    )
    assert result.valid is True
    assert "cuota" in result.message


class _FakeGeminiModels:
    def generate_content(self, **kwargs: Any) -> SimpleNamespace:
        assert kwargs["model"]
        return SimpleNamespace(text="ok")


class _FakeGeminiClient:
    def __init__(self, api_key: str | None = None) -> None:
        self.api_key = api_key
        self.models = _FakeGeminiModels()


def test_verify_gemini_success_with_fake_sdk_client(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(verification.genai, "Client", _FakeGeminiClient)
    result = verify_api_key("AIza-test", provider="gemini", model="gemini-2.0-flash")
    assert result.valid is True
    assert result.provider == "gemini"
    assert "verificada" in result.message


def test_verify_gemini_connection_error_propagates(monkeypatch: pytest.MonkeyPatch) -> None:
    class _BrokenModels:
        def generate_content(self, **kwargs: Any) -> SimpleNamespace:
            raise RuntimeError("network down")

    class _BrokenClient:
        def __init__(self, api_key: str | None = None) -> None:
            self.models = _BrokenModels()

    monkeypatch.setattr(verification.genai, "Client", _BrokenClient)
    # We cannot honestly say anything about the key: the error propagates.
    with pytest.raises(GeminiConnectionError):
        verify_api_key("AIza-test", provider="gemini", model="gemini-2.0-flash")


# -- POST /api/patterns/from-text -------------------------------------------


def test_from_text_single_match_renders_png(client: TestClient, store: PatternStore) -> None:
    store.save(Pattern.model_validate(tree_payload()))
    response = client.post(
        "/api/patterns/from-text", json={"prompt": "árbol del bosque", "size": 16}
    )
    assert response.status_code == 200
    body = response.json()
    assert body["width"] == 16
    assert len(body["commands"]) == 2
    image = decode_png_base64(body["image_base64"])
    assert image.size == (16, 16)
    assert image.mode == "RGBA"


def test_from_text_no_match_returns_400(client: TestClient) -> None:
    response = client.post(
        "/api/patterns/from-text", json={"prompt": "dragón espacial imposible"}
    )
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "invalid_request"


def test_from_text_missing_prompt_returns_400(client: TestClient) -> None:
    response = client.post("/api/patterns/from-text", json={"size": 16})
    assert response.status_code == 400


def test_from_text_composes_multiple_patterns_deterministically(
    client: TestClient, store: PatternStore
) -> None:
    store.save(Pattern.model_validate(tree_payload()))
    store.save(Pattern.model_validate(bush_payload()))

    payload = {"prompt": "bosque", "size": 16, "max_patterns": 2}
    first = client.post("/api/patterns/from-text", json=payload)
    second = client.post("/api/patterns/from-text", json=payload)

    assert first.status_code == 200
    assert second.status_code == 200
    # tree (2 commands) + bush (1 command), packed without overlap.
    assert len(first.json()["commands"]) == 3
    assert first.json()["commands"] == second.json()["commands"]
    assert first.json()["image_base64"] == second.json()["image_base64"]


# -- /api/generate keyless local mode and multi-pattern fallback --------------


def test_generate_without_key_and_no_fallback_returns_400(client: TestClient) -> None:
    response = client.post("/api/generate", json={"prompt": "un árbol"})
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "invalid_request"


def test_generate_keyless_local_with_match_skips_provider(
    client: TestClient, store: PatternStore
) -> None:
    store.save(Pattern.model_validate(tree_payload()))
    fake = FakeGenerator()
    app.dependency_overrides[get_generator] = lambda: fake
    try:
        response = client.post(
            "/api/generate",
            json={"prompt": "árbol", "size": 16, "fallback": "local"},
        )
    finally:
        app.dependency_overrides.pop(get_generator, None)

    assert response.status_code == 200
    assert response.json()["width"] == 16
    assert fake.calls == []  # the provider was never touched


def test_generate_keyless_local_without_match_returns_401(
    client: TestClient, store: PatternStore
) -> None:
    fake = FakeGenerator()
    app.dependency_overrides[get_generator] = lambda: fake
    try:
        response = client.post(
            "/api/generate",
            json={"prompt": "dragón espacial imposible", "fallback": "local"},
        )
    finally:
        app.dependency_overrides.pop(get_generator, None)

    assert response.status_code == 401
    body = response.json()
    assert body["error"]["code"] == "invalid_api_key"
    assert "Falta la API key" in body["error"]["message"]
    assert fake.calls == []


def test_generate_provider_failure_falls_back_to_multi_pattern_pack(
    client: TestClient, store: PatternStore
) -> None:
    store.save(Pattern.model_validate(tree_payload()))
    store.save(Pattern.model_validate(bush_payload()))
    failing = FakeGenerator(error=GeminiConnectionError())
    app.dependency_overrides[get_generator] = lambda: failing
    try:
        response = client.post(
            "/api/generate",
            json={
                "api_key": "test-key",
                "prompt": "bosque",
                "size": 16,
                "fallback": "local",
            },
        )
    finally:
        app.dependency_overrides.pop(get_generator, None)

    assert response.status_code == 200
    body = response.json()
    assert len(body["commands"]) == 3  # packed: tree + bush
    assert len(failing.calls) == 1  # the provider was attempted first
    image = decode_png_base64(body["image_base64"])
    assert image.size == (16, 16)
