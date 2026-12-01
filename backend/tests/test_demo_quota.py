"""Phase 2: demo visitor quota, rate limit and provider-quota separation."""

from __future__ import annotations

import sqlite3
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.api.dependencies import demo_store
from app.api.routes import generate as generate_route
from app.api.schemas import GenerateRequest
from app.core.errors import DemoLimitReachedError, ProviderQuotaError, QuotaExceededError
from app.demo.store import DemoStore
from app.demo.visitor import verify_visitor
from app.main import app
from app.providers.factory import get_generator
from tests.conftest import FakeGenerator

SECRET = "clave-privada-demo"
VISITOR_COOKIE = "pf_visitor"


@pytest.fixture(autouse=True)
def clear_overrides() -> None:
    app.dependency_overrides.clear()
    yield
    app.dependency_overrides.clear()


def _demo_settings(tmp_path: Any, **overrides: Any) -> SimpleNamespace:
    values: dict[str, Any] = {
        "demo_mode": True,
        "demo_api_key": SECRET,
        "demo_provider": "gemini",
        "demo_model": None,
        "demo_base_url": None,
        "demo_db_path": str(tmp_path / "demo.sqlite3"),
        "demo_guest_limit": 10,
        "demo_ip_rate_limit": 100,
        "demo_ip_window_seconds": 60,
        "demo_provider_cooldown_seconds": 300,
        "demo_cookie_secure": False,
        "ai_provider": "gemini",
        "ai_model": None,
        "gemini_model": "gemini-2.5-flash",
        "openai_base_url": "https://api.openai.com/v1",
        "anthropic_base_url": "https://api.anthropic.com/v1",
        "gemini_api_key": None,
        "openai_api_key": None,
        "openrouter_api_key": None,
        "anthropic_api_key": None,
    }
    values.update(overrides)
    return SimpleNamespace(**values)


def _patch_settings(monkeypatch: pytest.MonkeyPatch, values: SimpleNamespace) -> None:
    for module in (
        "app.api.routes",
        "app.api.dependencies",
        "app.providers.factory",
        "app.providers.credentials",
        "app.demo.visitor",
        "app.main",
    ):
        monkeypatch.setattr(module + ".settings", values, raising=False)


def _store(values: SimpleNamespace) -> DemoStore:
    store = DemoStore(
        values.demo_db_path,
        guest_limit=values.demo_guest_limit,
        ip_rate_limit=values.demo_ip_rate_limit,
        ip_window_seconds=values.demo_ip_window_seconds,
        provider_cooldown_seconds=values.demo_provider_cooldown_seconds,
    )
    app.dependency_overrides[demo_store] = lambda: store
    return store


def _client(*, raise_server_exceptions: bool = True) -> TestClient:
    return TestClient(app, raise_server_exceptions=raise_server_exceptions)


def test_store_debits_only_successful_generations(tmp_path: Any) -> None:
    store = DemoStore(str(tmp_path / "demo.sqlite3"), guest_limit=2)
    assert store.remaining("v1") == 2
    assert store.record_success("v1") == 1
    assert store.record_success("v1") == 0
    assert not store.can_generate("v1")
    with pytest.raises(DemoLimitReachedError):
        store.record_success("v1")


def test_store_rate_limits_by_hashed_ip(tmp_path: Any) -> None:
    store = DemoStore(
        str(tmp_path / "demo.sqlite3"), ip_rate_limit=2, ip_window_seconds=60
    )
    assert not store.rate_limited("hash")
    store.register_attempt("hash")
    store.register_attempt("hash")
    assert store.rate_limited("hash")


def test_store_tracks_provider_quota_separately(tmp_path: Any) -> None:
    store = DemoStore(str(tmp_path / "demo.sqlite3"), provider_cooldown_seconds=60)
    assert store.provider_available()
    store.record_provider_failure()
    assert not store.provider_available()
    assert store.remaining("v1") == 10  # provider failure costs no visitor use


def test_store_never_writes_secrets(tmp_path: Any) -> None:
    path = tmp_path / "demo.sqlite3"
    store = DemoStore(str(path))
    store.record_success("visitante-anonimo")
    store.register_attempt("ip-hash")
    with sqlite3.connect(path) as connection:
        tables = [
            row[0]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            )
        ]
    assert {"visitors", "ip_activity", "provider_failures"}.issubset(set(tables))
    assert SECRET.encode() not in path.read_bytes()


def test_demo_generation_uses_private_key_and_counts_ten_uses(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Any
) -> None:
    values = _demo_settings(tmp_path)
    _patch_settings(monkeypatch, values)
    store = _store(values)
    fake = FakeGenerator()
    app.dependency_overrides[get_generator] = lambda: fake

    with _client() as http:
        cookie = http.cookies.get(VISITOR_COOKIE)
        assert cookie is None
        for expected in range(9, -1, -1):
            response = http.post("/api/generate", json={"prompt": "un gato"})
            assert response.status_code == 200
            assert response.json()["remaining"] == expected
            assert response.json()["demo_mode"] is True
        cookie = http.cookies.get(VISITOR_COOKIE)
        assert cookie and cookie.count(".") == 1

        denied = http.post("/api/generate", json={"prompt": "otro gato"})
        assert denied.status_code == 429
        assert denied.json()["error"]["code"] == "demo_limit_reached"
        assert "10 generaciones" in denied.json()["error"]["message"]

    assert len(fake.calls) == 10
    assert {call[1] for call in fake.calls} == {SECRET}
    assert cookie and store.remaining(verify_visitor(cookie) or "") == 0


def test_visitor_cookie_is_http_only_and_tampering_creates_new_visitor(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Any
) -> None:
    values = _demo_settings(tmp_path)
    _patch_settings(monkeypatch, values)
    store = _store(values)
    app.dependency_overrides[get_generator] = lambda: FakeGenerator()

    with _client() as http:
        first = http.post("/api/generate", json={"prompt": "un árbol"})
        set_cookie = first.headers.get("set-cookie", "")
        assert "httponly" in set_cookie.lower()
        assert "samesite=lax" in set_cookie.lower()
        assert SECRET not in set_cookie
        remaining = first.json()["remaining"]
        assert remaining == 9

        http.cookies.clear()
        http.cookies.set(VISITOR_COOKIE, "falsificado.firma")
        second = http.post("/api/generate", json={"prompt": "otro árbol"})
        assert second.json()["remaining"] == 9  # new anonymous visitor


def test_failed_generation_does_not_consume_a_use(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Any
) -> None:
    values = _demo_settings(tmp_path)
    _patch_settings(monkeypatch, values)
    _store(values)
    app.dependency_overrides[get_generator] = lambda: FakeGenerator(
        error=ValueError("provider failed")
    )

    with _client(raise_server_exceptions=False) as http:
        failed = http.post("/api/generate", json={"prompt": "un gato"})
        assert failed.status_code == 500
        app.dependency_overrides[get_generator] = lambda: FakeGenerator()
        ok = http.post("/api/generate", json={"prompt": "un gato"})
        assert ok.json()["remaining"] == 9


def test_provider_quota_does_not_consume_a_use_and_is_reported_separately(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Any
) -> None:
    values = _demo_settings(tmp_path)
    _patch_settings(monkeypatch, values)
    store = _store(values)
    app.dependency_overrides[get_generator] = lambda: FakeGenerator(error=QuotaExceededError())

    with _client() as http:
        response = http.post("/api/generate", json={"prompt": "un gato"})
        assert response.status_code == 503
        assert response.json()["error"]["code"] == "provider_quota_exhausted"
        assert "No se ha consumido" in response.json()["error"]["message"]
        config_response = http.get("/api/config")
        assert SECRET not in config_response.text
        config = config_response.json()
    assert not store.provider_available()
    assert config["provider_available"] is False
    assert config["remaining"] == 10


def test_demo_rejects_visitor_supplied_key_and_never_echoes_it(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Any
) -> None:
    values = _demo_settings(tmp_path)
    _patch_settings(monkeypatch, values)
    _store(values)
    fake = FakeGenerator()
    app.dependency_overrides[get_generator] = lambda: fake

    with _client() as http:
        http.post(
            "/api/generate",
            json={"prompt": "un gato", "api_key": "clave-del-visitante"},
        )
    assert fake.calls[0][1] == SECRET


def test_demo_ip_rate_limit_applies_before_generation(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Any
) -> None:
    values = _demo_settings(tmp_path, demo_ip_rate_limit=2)
    _patch_settings(monkeypatch, values)
    _store(values)
    fake = FakeGenerator()
    app.dependency_overrides[get_generator] = lambda: fake

    with _client() as http:
        for _ in range(2):
            assert http.post("/api/generate", json={"prompt": "gato"}).status_code == 200
        blocked = http.post("/api/generate", json={"prompt": "gato"})
    assert blocked.status_code == 429
    assert blocked.json()["error"]["code"] == "rate_limited"
    assert len(fake.calls) == 2


def test_concurrent_requests_cannot_exceed_ten_uses(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Any
) -> None:
    values = _demo_settings(tmp_path)
    _patch_settings(monkeypatch, values)
    store = _store(values)

    class SlowGenerator(FakeGenerator):
        def generate(self, prompt: str, api_key: str, size: int | None = None) -> Any:
            import time

            time.sleep(0.02)
            return super().generate(prompt, api_key, size)

    fake = SlowGenerator()
    app.dependency_overrides[get_generator] = lambda: fake
    request = GenerateRequest(prompt="un gato")

    def call() -> int:
        try:
            response = generate_route(
                request=request,
                generator=fake,
                visitor_id="visitante-concurrente",
                store=store,
            )
        except DemoLimitReachedError:
            return -1
        return response.remaining if response.remaining is not None else -1

    with ThreadPoolExecutor(max_workers=12) as pool:
        results = list(pool.map(lambda _: call(), range(16)))

    assert sum(1 for value in results if value >= 0) == 10
    assert store.remaining("visitante-concurrente") == 0


# --- Fase F v0.4: retry inside provider + counting + single-process SQLite ---

import httpx  # noqa: E402

from app.api.routes import _call_provider  # noqa: E402
from app.providers.openai_compatible import OpenAICompatibleGenerator  # noqa: E402


def test_retry_inside_provider_then_call_provider_counts_once(tmp_path: Any) -> None:
    store = DemoStore(str(tmp_path / "demo.sqlite3"))
    provider_calls = {"n": 0}
    provider_failures = {"n": 0}
    original = store.record_provider_failure

    def handler(_request: httpx.Request) -> httpx.Response:
        provider_calls["n"] += 1
        return httpx.Response(429, text="rate limited", headers={"Retry-After": "0"})

    def counting_record(kind: str = "quota") -> None:
        provider_failures["n"] += 1
        original(kind)

    store.record_provider_failure = counting_record  # type: ignore[assignment]

    generator = OpenAICompatibleGenerator(
        model="openrouter/free",
        base_url="https://openrouter.ai/api/v1",
        client=httpx.Client(transport=httpx.MockTransport(handler)),
    )

    with pytest.raises(ProviderQuotaError):
        _call_provider(True, store, lambda: generator.generate("x", "k"))

    assert provider_calls["n"] == 2  # one controlled retry inside the provider
    assert provider_failures["n"] == 1  # provider failure recorded exactly once
    assert store.remaining("v1") == store.guest_limit  # no visitor use consumed


def test_call_provider_success_records_no_provider_failure(tmp_path: Any) -> None:
    store = DemoStore(str(tmp_path / "demo.sqlite3"))
    provider_failures = {"n": 0}

    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": json.dumps({
                "width": 16, "height": 16, "background": None,
                "commands": [{"type": "pixel", "x": 1, "y": 1, "color": "#FFFFFF"}],
            })}}]},
        )

    def counting_record(kind: str = "quota") -> None:
        provider_failures["n"] += 1

    store.record_provider_failure = counting_record  # type: ignore[assignment]

    generator = OpenAICompatibleGenerator(
        model="openrouter/free",
        base_url="https://openrouter.ai/api/v1",
        client=httpx.Client(transport=httpx.MockTransport(handler)),
    )
    _call_provider(True, store, lambda: generator.generate("x", "k"))
    assert provider_failures["n"] == 0
import json  # noqa: E402  (appended for Fase F tests)
