"""Tests for the controlled retry policy (Fase A v0.4)."""

from __future__ import annotations

import json

import httpx
import pytest

from app.commands.models import Drawing
from app.core.errors import (
    CommandValidationError,
    GeminiConnectionError,
    InvalidApiKeyError,
    InvalidResponseError,
    ModelUnavailableError,
    ProviderQuotaError,
    QuotaExceededError,
)
from app.providers.errors import map_http_error
from app.providers.openai_compatible import OpenAICompatibleGenerator
from app.providers.retry import (
    DEFAULT_POLICY,
    RetryPolicy,
    corrective_feedback,
    parse_retry_after,
    run_with_retries,
)
from tests.conftest import drawing_payload

DRAWING_JSON = json.dumps(drawing_payload())

# `palette` as a string (not a list) -> invalid_commands (palette: list_type)
BAD_PALETTE_JSON = json.dumps(
    {
        "width": 16,
        "height": 16,
        "background": None,
        "palette": "#FF0000,#00FF00",
        "commands": [{"type": "pixel", "x": 2, "y": 3, "color": "#FF0000"}],
    }
)


def _noop_sleep(_seconds: float) -> None:
    return None


# --- run_with_retries unit tests -------------------------------------------------


def test_corrective_retry_on_invalid_commands_then_success() -> None:
    calls: list[str | None] = []

    def operation(hint: str | None) -> str:
        calls.append(hint)
        if len(calls) == 1:
            raise CommandValidationError("El proveedor devolvió comandos no válidos (palette: list_type).")
        return "ok"

    result = run_with_retries(operation, sleep=_noop_sleep)
    assert result == "ok"
    assert len(calls) == 2
    assert calls[0] is None
    assert calls[1] is not None and "palette" in calls[1].lower()


def test_corrective_retry_is_bounded() -> None:
    calls = 0

    def operation(_hint: str | None) -> str:
        nonlocal calls
        calls += 1
        raise CommandValidationError("always invalid")

    with pytest.raises(CommandValidationError):
        run_with_retries(operation, sleep=_noop_sleep)
    assert calls == 1 + DEFAULT_POLICY.max_corrective_retries


def test_corrective_retry_on_invalid_response() -> None:
    calls = 0

    def operation(_hint: str | None) -> str:
        nonlocal calls
        calls += 1
        if calls == 1:
            raise InvalidResponseError()
        return "ok"

    assert run_with_retries(operation, sleep=_noop_sleep) == "ok"
    assert calls == 2


def test_transport_retry_on_connection_error() -> None:
    calls = 0

    def operation(_hint: str | None) -> str:
        nonlocal calls
        calls += 1
        if calls == 1:
            raise GeminiConnectionError()
        return "ok"

    assert run_with_retries(operation, sleep=_noop_sleep) == "ok"
    assert calls == 2


def test_transport_retry_is_bounded() -> None:
    calls = 0

    def operation(_hint: str | None) -> str:
        nonlocal calls
        calls += 1
        raise GeminiConnectionError()

    with pytest.raises(GeminiConnectionError):
        run_with_retries(operation, sleep=_noop_sleep)
    assert calls == 1 + DEFAULT_POLICY.max_transport_retries


def test_quota_retry_respects_retry_after_and_is_bounded() -> None:
    sleeps: list[float] = []
    calls = 0

    def operation(_hint: str | None) -> str:
        nonlocal calls
        calls += 1
        if calls == 1:
            raise QuotaExceededError(retry_after=2.0)
        return "ok"

    assert run_with_retries(operation, sleep=sleeps.append) == "ok"
    assert sleeps == [2.0]

    calls = 0

    def always_429(_hint: str | None) -> str:
        nonlocal calls
        calls += 1
        raise QuotaExceededError()

    with pytest.raises(QuotaExceededError):
        run_with_retries(always_429, sleep=_noop_sleep)
    assert calls == 1 + DEFAULT_POLICY.max_quota_retries


def test_quota_retry_wait_is_capped() -> None:
    sleeps: list[float] = []
    calls = 0

    def operation(_hint: str | None) -> str:
        nonlocal calls
        calls += 1
        if calls == 1:
            raise QuotaExceededError(retry_after=9999.0)
        return "ok"

    run_with_retries(operation, sleep=sleeps.append)
    assert sleeps == [DEFAULT_POLICY.max_wait_seconds]


@pytest.mark.parametrize(
    "error",
    [
        InvalidApiKeyError(),
        ProviderQuotaError(),
        ModelUnavailableError(),
    ],
)
def test_non_retryable_errors_propagate_immediately(error: Exception) -> None:
    calls = 0

    def operation(_hint: str | None) -> str:
        nonlocal calls
        calls += 1
        raise error

    with pytest.raises(type(error)):
        run_with_retries(operation, sleep=_noop_sleep)
    assert calls == 1


def test_no_infinite_loop_with_mixed_failures() -> None:
    calls = 0

    def operation(_hint: str | None) -> str:
        nonlocal calls
        calls += 1
        if calls % 2:
            raise CommandValidationError("bad")
        raise GeminiConnectionError()

    with pytest.raises(Exception):  # noqa: B017, PT011
        run_with_retries(operation, sleep=_noop_sleep, policy=RetryPolicy(max_total_attempts=3))
    assert calls <= 3


def test_corrective_feedback_is_safe_and_specific() -> None:
    msg = corrective_feedback(CommandValidationError("El proveedor devolvió comandos no válidos (palette: list_type)."))
    assert "palette" in msg.lower()
    assert "JSON" in msg
    assert "11" in msg or "once" in msg.lower()


# --- Retry-After parsing ---------------------------------------------------------


def test_parse_retry_after_seconds_and_cap() -> None:
    assert parse_retry_after("2", default=0.5, cap=8.0) == 2.0
    assert parse_retry_after("999", default=0.5, cap=8.0) == 8.0
    assert parse_retry_after("0", default=0.5, cap=8.0) == 0.0
    assert parse_retry_after(None, default=0.5, cap=8.0) == 0.5
    assert parse_retry_after("nope", default=0.5, cap=8.0) == 0.5


def test_map_http_error_429_carries_retry_after() -> None:
    err = map_http_error(429, "rate limited", {"Retry-After": "3"})
    assert isinstance(err, QuotaExceededError)
    assert err.retry_after == 3.0


def test_map_http_error_429_without_retry_after() -> None:
    err = map_http_error(429, "rate limited")
    assert isinstance(err, QuotaExceededError)
    assert err.retry_after is None


def test_map_http_error_402_provider_quota_not_retried() -> None:
    err = map_http_error(402, "insufficient credits")
    assert isinstance(err, ProviderQuotaError)


# --- Integration with a provider adapter (HTTP mocked) ---------------------------


def _openai_response(content: str, status: int = 200, headers: dict[str, str] | None = None) -> httpx.Response:
    return httpx.Response(status, json={"choices": [{"message": {"content": content}}]}, headers=headers or {})


def test_palette_list_type_triggers_corrective_retry_and_succeeds() -> None:
    seen: list[list[dict[str, str]]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        seen.append(body["messages"])
        if len(seen) == 1:
            return _openai_response(BAD_PALETTE_JSON)
        return _openai_response(DRAWING_JSON)

    generator = OpenAICompatibleGenerator(
        model="test-model",
        base_url="https://api.openai.com/v1",
        client=httpx.Client(transport=httpx.MockTransport(handler)),
    )
    result = generator.generate("un gato", "clave-de-prueba")
    assert isinstance(result, Drawing)
    assert len(seen) == 2
    # corrective hint appended on retry
    assert len(seen[1]) == len(seen[0]) + 1
    assert "palette" in seen[1][-1]["content"].lower()


def test_invalid_commands_after_corrective_retry_raises() -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        return _openai_response(BAD_PALETTE_JSON)

    generator = OpenAICompatibleGenerator(
        model="test-model",
        client=httpx.Client(transport=httpx.MockTransport(handler)),
    )
    with pytest.raises(CommandValidationError) as excinfo:
        generator.generate("un gato", "clave-de-prueba")
    assert "palette" in excinfo.value.message.lower()


def test_429_transport_retry_then_success() -> None:
    calls = 0

    def handler(_request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        if calls == 1:
            return _openai_response("", status=429, headers={"Retry-After": "0"})
        return _openai_response(DRAWING_JSON)

    generator = OpenAICompatibleGenerator(
        model="test-model",
        client=httpx.Client(transport=httpx.MockTransport(handler)),
    )
    # NOTE: retry sleeps use time.sleep; Retry-After=0 avoids delay.
    result = generator.generate("un gato", "clave-de-prueba")
    assert isinstance(result, Drawing)
    assert calls == 2


def test_auth_error_not_retried() -> None:
    calls = 0

    def handler(_request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return _openai_response("", status=401)

    generator = OpenAICompatibleGenerator(
        model="test-model",
        client=httpx.Client(transport=httpx.MockTransport(handler)),
    )
    with pytest.raises(InvalidApiKeyError):
        generator.generate("un gato", "clave-de-prueba")
    assert calls == 1


def test_provider_quota_402_not_retried() -> None:
    calls = 0

    def handler(_request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return _openai_response("", status=402)

    generator = OpenAICompatibleGenerator(
        model="test-model",
        client=httpx.Client(transport=httpx.MockTransport(handler)),
    )
    with pytest.raises(ProviderQuotaError):
        generator.generate("un gato", "clave-de-prueba")
    assert calls == 1
