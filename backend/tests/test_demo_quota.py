"""Demo security: independent secrets, atomic reservations and rate limits."""

from __future__ import annotations

import sqlite3
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.api.dependencies import demo_generation_slots, demo_store
from app.api.routes import generate as generate_route
from app.api.schemas import GenerateRequest
from app.core.errors import DemoLimitReachedError, QuotaExceededError, ReservationError
from app.demo.store import DemoStore
from app.demo.visitor import client_ip, hash_client_ip, sign_visitor, verify_visitor
from app.main import app
from app.providers.factory import get_generator
from tests.conftest import FakeGenerator

SECRET = "clave-privada-demo"
COOKIE_SECRET = "cookie-secret-muy-largo-y-aleatorio-1234567890"
IP_SALT = "ip-salt-tambien-independiente-y-largo-9876543210"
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
        "demo_cookie_samesite": "lax",
        "demo_cookie_secret": COOKIE_SECRET,
        "demo_ip_salt": IP_SALT,
        "demo_trusted_proxy_ips": (),
        "demo_max_concurrent_generations": 0,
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
        "app.core.config",
    ):
        monkeypatch.setattr(module + ".settings", values, raising=False)


def _store(values: SimpleNamespace, path: str | None = None) -> DemoStore:
    store = DemoStore(
        path or values.demo_db_path,
        guest_limit=values.demo_guest_limit,
        ip_rate_limit=values.demo_ip_rate_limit,
        ip_window_seconds=values.demo_ip_window_seconds,
        provider_cooldown_seconds=values.demo_provider_cooldown_seconds,
    )
    app.dependency_overrides[demo_store] = lambda: store
    app.dependency_overrides[demo_generation_slots] = lambda: None
    return store


def _client(*, raise_server_exceptions: bool = True) -> TestClient:
    return TestClient(app, raise_server_exceptions=raise_server_exceptions)


def test_reservation_is_confirmed_or_released(tmp_path: Any) -> None:
    path = str(tmp_path / "demo.sqlite3")
    store = DemoStore(path, guest_limit=1)
    reservation = store.reserve("v1")
    assert store.remaining("v1") == 0  # reserved uses are not available
    assert store.confirm(reservation, "v1") == 0
    with pytest.raises(DemoLimitReachedError):
        store.reserve("v1")

    release_store = DemoStore(str(tmp_path / "release.sqlite3"), guest_limit=2)
    pending = release_store.reserve("v2")
    assert release_store.remaining("v2") == 1
    release_store.release(pending)
    assert release_store.remaining("v2") == 2
    release_store.release(pending)  # idempotent


def test_reservation_cannot_be_confirmed_twice(tmp_path: Any) -> None:
    store = DemoStore(str(tmp_path / "demo.sqlite3"), guest_limit=2)
    reservation = store.reserve("v1")
    assert store.confirm(reservation, "v1") == 1
    with pytest.raises(ReservationError):
        store.confirm(reservation, "v1")


def test_expired_reservation_stops_counting(tmp_path: Any) -> None:
    path = str(tmp_path / "demo.sqlite3")
    store = DemoStore(path, guest_limit=1)
    store.reserve("v1")
    with sqlite3.connect(path) as connection:
        connection.execute("UPDATE reservations SET expires_at = 0")
        connection.commit()
    assert store.can_generate("v1") is True


def test_rate_limit_is_atomic(tmp_path: Any) -> None:
    store = DemoStore(
        str(tmp_path / "demo.sqlite3"), ip_rate_limit=2, ip_window_seconds=60
    )
    results = [store.check_and_register_ip("hash") for _ in range(4)]
    assert results == [True, True, False, False]


def test_provider_failure_is_separate_from_visitor_quota(tmp_path: Any) -> None:
    store = DemoStore(str(tmp_path / "demo.sqlite3"), provider_cooldown_seconds=60)
    assert store.provider_available()
    store.record_provider_failure()
    assert not store.provider_available()
    assert store.remaining("v1") == 10


def test_quota_persists_after_store_restart(tmp_path: Any) -> None:
    path = str(tmp_path / "demo.sqlite3")
    first = DemoStore(path, guest_limit=2)
    reservation = first.reserve("visitante")
    first.confirm(reservation, "visitante")
    restarted = DemoStore(path, guest_limit=2)
    assert restarted.remaining("visitante") == 1


def test_two_stores_cannot_exceed_ten_reservations(tmp_path: Any) -> None:
    path = str(tmp_path / "demo.sqlite3")
    stores = [DemoStore(path, guest_limit=10) for _ in range(2)]

    def reserve(index: int) -> bool:
        try:
            stores[index % len(stores)].reserve("mismo-visitante")
            return True
        except DemoLimitReachedError:
            return False

    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(reserve, range(18)))
    assert sum(results) == 10
    assert DemoStore(path, guest_limit=10).remaining("mismo-visitante") == 0


def test_store_never_writes_secrets(tmp_path: Any) -> None:
    path = tmp_path / "demo.sqlite3"
    store = DemoStore(str(path))
    reservation = store.reserve("visitante-anonimo")
    store.confirm(reservation, "visitante-anonimo")
    store.check_and_register_ip("ip-hash")
    with sqlite3.connect(path) as connection:
        tables = {
            row[0]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            )
        }
    assert {"visitors", "ip_activity", "provider_failures", "reservations"}.issubset(tables)
    assert SECRET.encode() not in path.read_bytes()
    assert COOKIE_SECRET.encode() not in path.read_bytes()


def test_cookie_signature_uses_dedicated_secret(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Any
) -> None:
    values = _demo_settings(tmp_path)
    _patch_settings(monkeypatch, values)
    signed = sign_visitor("visitante")
    assert verify_visitor(signed) == "visitante"

    values.demo_cookie_secret = "otro-secreto-largo-y-diferente-1234567890"
    assert verify_visitor(signed) is None  # signature invalidated by rotation
    values.demo_cookie_secret = "short"
    with pytest.raises(Exception):
        sign_visitor("visitante")


def test_ip_hash_uses_dedicated_salt_and_trusted_proxy_only(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Any
) -> None:
    values = _demo_settings(tmp_path, demo_trusted_proxy_ips=("testclient",))
    _patch_settings(monkeypatch, values)

    class Request:
        client = SimpleNamespace(host="testclient")
        headers = {"x-forwarded-for": "203.0.113.7, 10.0.0.1"}

    assert client_ip(Request()) == "203.0.113.7"
    values.demo_trusted_proxy_ips = ()
    assert client_ip(Request()) == "testclient"
    assert hash_client_ip("203.0.113.7") != hash_client_ip("203.0.113.8")


def test_demo_generation_uses_private_key_and_counts_ten_uses(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Any
) -> None:
    values = _demo_settings(tmp_path)
    _patch_settings(monkeypatch, values)
    store = _store(values)
    fake = FakeGenerator()
    app.dependency_overrides[get_generator] = lambda: fake

    with _client() as http:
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

    assert len(fake.calls) == 10
    assert {call[1] for call in fake.calls} == {SECRET}
    assert cookie and store.remaining(verify_visitor(cookie) or "") == 0


def test_tampered_cookie_creates_a_new_visitor(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Any
) -> None:
    values = _demo_settings(tmp_path)
    _patch_settings(monkeypatch, values)
    _store(values)
    app.dependency_overrides[get_generator] = lambda: FakeGenerator()

    with _client() as http:
        first = http.post("/api/generate", json={"prompt": "un árbol"})
        set_cookie = first.headers.get("set-cookie", "").lower()
        assert "httponly" in set_cookie and "samesite=lax" in set_cookie
        assert SECRET not in set_cookie and COOKIE_SECRET not in set_cookie
        http.cookies.clear()
        http.cookies.set(VISITOR_COOKIE, "falsificado.firma")
        second = http.post("/api/generate", json={"prompt": "otro árbol"})
        assert second.json()["remaining"] == 9


def test_failed_generation_releases_the_reservation(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Any
) -> None:
    values = _demo_settings(tmp_path)
    _patch_settings(monkeypatch, values)
    _store(values)
    app.dependency_overrides[get_generator] = lambda: FakeGenerator(
        error=ValueError("provider failed")
    )

    with _client(raise_server_exceptions=False) as http:
        assert http.post("/api/generate", json={"prompt": "gato"}).status_code == 500
        app.dependency_overrides[get_generator] = lambda: FakeGenerator()
        ok = http.post("/api/generate", json={"prompt": "gato"})
        assert ok.json()["remaining"] == 9


def test_provider_quota_releases_reservation_and_reports_separately(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Any
) -> None:
    values = _demo_settings(tmp_path)
    _patch_settings(monkeypatch, values)
    store = _store(values)
    app.dependency_overrides[get_generator] = lambda: FakeGenerator(error=QuotaExceededError())

    with _client() as http:
        response = http.post("/api/generate", json={"prompt": "gato"})
        assert response.status_code == 503
        assert response.json()["error"]["code"] == "provider_quota_exhausted"
        assert "No se ha consumido" in response.json()["error"]["message"]
        config = http.get("/api/config")
        assert SECRET not in config.text and COOKIE_SECRET not in config.text
        body = config.json()
    assert not store.provider_available()
    assert body["provider_available"] is False
    assert body["remaining"] == 10


def test_demo_ignores_visitor_key_and_client_provider_selection(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Any
) -> None:
    values = _demo_settings(tmp_path)
    _patch_settings(monkeypatch, values)
    _store(values)
    fake = FakeGenerator()
    app.dependency_overrides[get_generator] = lambda: fake

    with _client() as http:
        allowed = http.post(
            "/api/generate", json={"prompt": "gato", "api_key": "clave-del-visitante"}
        )
        injected = http.post(
            "/api/generate",
            json={"prompt": "gato", "provider": "anthropic", "model": "gpt-image-1"},
        )
    assert allowed.status_code == 200
    assert injected.status_code == 400  # extra fields are forbidden
    assert fake.calls[0][1] == SECRET


def test_ip_rate_limit_applies_before_provider_call(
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


def test_demo_config_is_redacted(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Any
) -> None:
    values = _demo_settings(tmp_path)
    _patch_settings(monkeypatch, values)
    _store(values)
    with _client() as http:
        body = http.get("/api/config").json()
    assert body["mode"] == "demo"
    assert body["provider"] == "demo"
    assert body["model"] is None
    assert body["demo_available"] is True
    for forbidden in (SECRET, COOKIE_SECRET, IP_SALT, "gemini-2.5-flash"):
        assert forbidden not in str(body)


@pytest.mark.parametrize(
    "field,value",
    [
        ("demo_cookie_secret", ""),
        ("demo_cookie_secret", "short"),
        ("demo_cookie_secret", "pixel-forge-demo-1234567890"),
        ("demo_ip_salt", ""),
        ("demo_api_key", ""),
    ],
)
def test_demo_fails_closed_without_valid_secrets(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Any, field: str, value: str
) -> None:
    values = _demo_settings(tmp_path, **{field: value})
    _patch_settings(monkeypatch, values)
    # Bypass the dependency override so validation really runs.
    app.dependency_overrides.clear()
    with _client(raise_server_exceptions=False) as http:
        config = http.get("/api/config")
        generate = http.post("/api/generate", json={"prompt": "gato"})
    assert config.status_code == 200
    assert config.json()["demo_available"] is False
    assert generate.status_code in (503, 500)
    for forbidden in (COOKIE_SECRET, IP_SALT, SECRET):
        assert forbidden not in generate.text
    assert "set-cookie" not in generate.headers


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
    request = GenerateRequest(prompt="gato")

    def call() -> int:
        try:
            response = generate_route(
                request=request,
                generator=fake,
                visitor_id="visitante-concurrente",
                store=store,
                slots=None,
            )
        except DemoLimitReachedError:
            return -1
        return response.remaining if response.remaining is not None else -1

    with ThreadPoolExecutor(max_workers=12) as pool:
        results = list(pool.map(lambda _: call(), range(16)))
    assert sum(1 for value in results if value >= 0) == 10
    assert store.remaining("visitante-concurrente") == 0
