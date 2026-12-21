"""Tests for the provider-agnostic adapters (all HTTP calls are mocked)."""

from __future__ import annotations

import json
from types import SimpleNamespace

import httpx
import pytest

from app.commands.models import Drawing
from app.commands.validator import validate_drawing
from app.gemini.prompts import build_system_prompt
from app.core.errors import (
    CommandValidationError,
    ConfigurationError,
    GeminiConnectionError,
    InvalidApiKeyError,
    InvalidResponseError,
    ModelUnavailableError,
    QuotaExceededError,
)
from app.providers.anthropic import AnthropicGenerator
from app.providers.factory import get_generator
from app.providers.openai_compatible import OpenAICompatibleGenerator, _extract_response_text
from app.providers.parsing import parse_drawing_text


from app.providers.factory import get_generator, infer_provider_from_key, resolve_generator
from app.providers.gemini import GeminiDrawingGenerator
from app.providers.openai_compatible import OpenAICompatibleGenerator
from app.providers.parsing import parse_drawing_text, parse_patch_text
from app.gemini.prompts import build_patch_context
from tests.conftest import drawing_payload

DRAWING_JSON = json.dumps(drawing_payload())


def _openai_response(content: str, status: int = 200) -> httpx.Response:
    return httpx.Response(
        status,
        json={"choices": [{"message": {"content": content}}]},
    )


def _openai_generator(handler) -> OpenAICompatibleGenerator:
    return OpenAICompatibleGenerator(
        model="test-model",
        base_url="https://api.openai.com/v1",
        client=httpx.Client(transport=httpx.MockTransport(handler)),
    )


def test_openai_compatible_success_and_request_shape() -> None:
    captured: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["url"] = str(request.url)
        captured["authorization"] = request.headers.get("authorization")
        captured["body"] = json.loads(request.content)
        return _openai_response(DRAWING_JSON)

    result = _openai_generator(handler).generate("un gato", "clave-de-prueba")

    assert isinstance(result, Drawing)
    assert captured["url"] == "https://api.openai.com/v1/chat/completions"
    assert captured["authorization"] == "Bearer clave-de-prueba"
    body = captured["body"]
    assert body["model"] == "test-model"  # type: ignore[index]
    assert body["response_format"] == {"type": "json_object"}  # type: ignore[index]
    assert body["max_tokens"] == 8192  # type: ignore[index]
    assert body["temperature"] == 1.0  # type: ignore[index]
    assert body["messages"][0]["role"] == "system"  # type: ignore[index]
    assert body["messages"][0]["content"] == build_system_prompt(None)  # type: ignore[index]
    assert body["messages"][1] == {"role": "user", "content": "un gato"}  # type: ignore[index]


def test_openai_compatible_accepts_json_fence() -> None:
    generator = _openai_generator(lambda _request: _openai_response(f"```json\n{DRAWING_JSON}\n```"))
    assert generator.generate("un gato", "clave-de-prueba").width == 16


def test_openai_compatible_rejects_invalid_json() -> None:
    generator = _openai_generator(lambda _request: _openai_response("esto no es json"))
    with pytest.raises(InvalidResponseError):
        generator.generate("un gato", "clave-de-prueba")


@pytest.mark.parametrize(
    "status,expected",
    [
        (401, InvalidApiKeyError),
        (404, ModelUnavailableError),
        (429, QuotaExceededError),
        (503, GeminiConnectionError),
    ],
)
def test_openai_compatible_error_mapping(status: int, expected: type[Exception]) -> None:
    generator = _openai_generator(lambda _request: httpx.Response(status, text="error"))
    with pytest.raises(expected):
        generator.generate("un gato", "clave-de-prueba")


def test_response_text_from_reasoning_content_field() -> None:
    payload = {
        "choices": [
            {
                "message": {"content": "", "reasoning_content": DRAWING_JSON},
                "finish_reason": "stop",
            }
        ]
    }
    assert _extract_response_text(payload) == DRAWING_JSON


def test_response_text_from_content_parts() -> None:
    payload = {
        "choices": [
            {"message": {"content": [{"type": "text", "text": DRAWING_JSON}]}}
        ]
    }
    assert _extract_response_text(payload) == DRAWING_JSON


def test_openai_compatible_rejects_oversized_response(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake = SimpleNamespace(
        ai_model="test-model",
        openai_base_url="https://api.openai.com/v1",
        provider_timeout_seconds=5.0,
        max_provider_response_bytes=50,
    )
    monkeypatch.setattr("app.providers.openai_compatible.settings", fake)
    generator = OpenAICompatibleGenerator(
        model="test-model",
        base_url="https://api.openai.com/v1",
        client=httpx.Client(
            transport=httpx.MockTransport(
                lambda _r: httpx.Response(200, json={"choices": [{"message": {"content": "a" * 200}}]})
            )
        ),
    )
    with pytest.raises(InvalidResponseError):
        generator.generate("un gato", "clave-de-prueba")


def test_openai_compatible_patch_sends_context_and_preserves_base() -> None:
    captured: dict[str, object] = {}
    base = validate_drawing(drawing_payload())

    def handler(request: httpx.Request) -> httpx.Response:
        captured["body"] = json.loads(request.content)
        return _openai_response(
            json.dumps(
                {"commands": [{"type": "pixel", "x": 10, "y": 10, "color": "#00FF00"}]}
            )
        )

    generator = _openai_generator(handler)
    patch = generator.generate_patch(
        "añade raíces",
        "clave-de-prueba",
        base,
        [{"tool": "pencil", "x": 5, "y": 5, "color": "#0000FF"}],
    )

    assert (patch.width, patch.height) == (16, 16)
    assert patch.commands[0].type == "pixel"
    body = captured["body"]
    assert body["messages"][0]["content"].startswith("Eres un artista")  # type: ignore[index]
    user = body["messages"][1]["content"]  # type: ignore[index]
    assert "manual_edits" in user
    assert "añade raíces" in user


def test_anthropic_success_and_request_shape() -> None:
    captured: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["url"] = str(request.url)
        captured["api_key"] = request.headers.get("x-api-key")
        captured["version"] = request.headers.get("anthropic-version")
        captured["body"] = json.loads(request.content)
        return httpx.Response(
            200,
            json={"content": [{"type": "text", "text": DRAWING_JSON}]},
        )

    generator = AnthropicGenerator(
        model="test-model",
        base_url="https://api.anthropic.com/v1",
        client=httpx.Client(transport=httpx.MockTransport(handler)),
    )
    result = generator.generate("un gato", "clave-de-prueba")

    assert result.width == 16
    assert captured["url"] == "https://api.anthropic.com/v1/messages"
    assert captured["api_key"] == "clave-de-prueba"
    assert captured["version"] == "2023-06-01"
    assert captured["body"]["system"]  # type: ignore[index]


def test_anthropic_rejects_invalid_response() -> None:
    generator = AnthropicGenerator(
        model="test-model",
        client=httpx.Client(
            transport=httpx.MockTransport(lambda _r: httpx.Response(200, json={"content": []}))
        ),
    )
    with pytest.raises(InvalidResponseError):
        generator.generate("un gato", "clave-de-prueba")


def test_parse_drawing_text_extracts_json_from_prose() -> None:
    result = parse_drawing_text("Claro, aquí tienes: " + DRAWING_JSON + " ¡Espero que guste!")
    assert result.width == 16


def test_size_alias_is_normalized_to_width_and_height() -> None:
    payload = json.dumps(
        {"size": 32, "background": None, "commands": drawing_payload()["commands"]}
    )
    assert parse_drawing_text(payload).width == 32
    assert parse_drawing_text(payload).height == 32


def test_dimensions_alias_is_normalized() -> None:
    payload = json.dumps(
        {
            "dimensions": [16, 16],
            "background": None,
            "commands": drawing_payload()["commands"],
        }
    )
    result = parse_drawing_text(payload)
    assert (result.width, result.height) == (16, 16)


def test_rect_size_alias_is_normalized() -> None:
    payload = json.dumps(
        drawing_payload(
            commands=[
                {
                    "type": "rect",
                    "x": 0,
                    "y": 0,
                    "size": [4, 3],
                    "color": "#FFFFFF",
                }
            ]
        )
    )
    result = parse_drawing_text(payload)
    assert (result.commands[0].width, result.commands[0].height) == (4, 3)  # type: ignore[attr-defined]


def test_requested_size_is_sent_to_provider_and_enforced() -> None:
    captured: dict[str, object] = {}
    drawing_32 = json.dumps(drawing_payload(width=32, height=32))

    def handler(request: httpx.Request) -> httpx.Response:
        captured["body"] = json.loads(request.content)
        return _openai_response(drawing_32)

    generator = _openai_generator(handler)
    result = generator.generate("un árbol", "clave-de-prueba", size=32)
    assert (result.width, result.height) == (32, 32)
    system = captured["body"]["messages"][0]["content"]  # type: ignore[index]
    assert "32x32" in system


def test_wrong_expected_size_is_rejected() -> None:
    with pytest.raises(CommandValidationError):
        parse_drawing_text(DRAWING_JSON, expected_size=32)


def test_normalization_does_not_invent_dimensions() -> None:
    payload = json.dumps(
        {"background": None, "commands": drawing_payload()["commands"]}
    )
    with pytest.raises(CommandValidationError):
        parse_drawing_text(payload)


def test_normalization_does_not_hide_unknown_fields() -> None:
    payload = json.dumps(
        dict(drawing_payload(), color_mode="RGB")
    )
    with pytest.raises(CommandValidationError):
        parse_drawing_text(payload)


def test_normalized_size_still_respects_allowed_sizes() -> None:
    payload = json.dumps(
        {"size": 65, "background": None, "commands": drawing_payload()["commands"]}
    )
    with pytest.raises(CommandValidationError):
        parse_drawing_text(payload)


def test_missing_model_raises_configuration_error(monkeypatch: pytest.MonkeyPatch) -> None:
    fake_settings = SimpleNamespace(
        ai_model=None,
        openai_base_url="https://api.openai.com/v1",
        provider_timeout_seconds=5.0,
    )
    monkeypatch.setattr("app.providers.openai_compatible.settings", fake_settings)

    generator = OpenAICompatibleGenerator(model=None)
    with pytest.raises(ConfigurationError):
        generator.generate("un gato", "clave-de-prueba")


@pytest.mark.parametrize(
    "provider,expected_type",
    [
        ("gemini", "GeminiDrawingGenerator"),
        ("openai-compatible", "OpenAICompatibleGenerator"),
        ("anthropic", "AnthropicGenerator"),
    ],
)
def test_factory_selects_provider(
    monkeypatch: pytest.MonkeyPatch, provider: str, expected_type: str
) -> None:
    monkeypatch.setattr(
        "app.providers.factory.settings", SimpleNamespace(ai_provider=provider)
    )
    assert type(get_generator()).__name__ == expected_type


def test_factory_rejects_unknown_provider(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "app.providers.factory.settings", SimpleNamespace(ai_provider="otro")
    )
    with pytest.raises(ConfigurationError):
        get_generator()


def test_build_patch_context_always_produces_valid_json_and_keeps_manual_edits() -> None:
    dense_commands = [
        {"type": "pixel", "x": i % 64, "y": (i // 64) % 64, "color": "#112233"}
        for i in range(300)
    ]
    base = validate_drawing(
        drawing_payload(width=64, height=64, palette=["#112233"], commands=dense_commands)
    )
    manual_edits = [
        {"tool": "pencil", "x": 10, "y": 10, "color": "#FF0000", "detail": "Pintado (10,10) #FF0000"},
        {"tool": "ai_patch", "detail": "Modificación por IA con 3 comandos"},
    ]

    context = build_patch_context(base, manual_edits, max_chars=2500)
    parsed = json.loads(context)
    assert len(context) <= 2500
    assert parsed["manual_edits"] == manual_edits
    assert parsed["omitted_commands"] > 0
    assert len(parsed["commands"]) < 300


def test_parse_patch_text_allows_new_color_on_paletted_drawing() -> None:
    base = validate_drawing(drawing_payload(palette=["#FF0000"]))
    patch = parse_patch_text(
        json.dumps(
            {
                "palette": ["#FF0000", "#E05252"],
                "commands": [{"type": "pixel", "x": 4, "y": 4, "color": "#E05252"}],
            }
        ),
        base=base,
    )
    assert patch.palette == ["#FF0000", "#E05252"]


def test_http_providers_close_owned_client_after_request(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    events: list[str] = []

    class FakeManagedClient:
        def __init__(self, **_kwargs: object) -> None:
            events.append("open")

        def __enter__(self) -> "FakeManagedClient":
            return self

        def __exit__(self, *_args: object) -> None:
            events.append("close")

        def post(self, *_args: object, **_kwargs: object) -> httpx.Response:
            events.append("post")
            return _openai_response(DRAWING_JSON)

    monkeypatch.setattr("app.providers.openai_compatible.httpx.Client", FakeManagedClient)
    generator = OpenAICompatibleGenerator(model="test-model")
    result = generator.generate("un gato", "clave-de-prueba")
    assert result.width == 16
    assert events == ["open", "post", "close"]


@pytest.mark.parametrize(
    "api_key,expected",
    [
        ("AIzaSyDummyKey123", "gemini"),
        ("sk-ant-api03-dummy", "anthropic"),
        ("sk-or-v1-dummy", "openrouter"),
        ("gsk_dummykey", "groq"),
        ("sk-proj-dummy", "openai"),
        ("custom-key-without-prefix", None),
    ],
)
def test_infer_provider_from_key(api_key: str, expected: str | None) -> None:
    assert infer_provider_from_key(api_key) == expected


def test_resolve_generator_switches_by_key_prefix_and_explicit_provider() -> None:
    base = GeminiDrawingGenerator()

    openrouter_gen = resolve_generator(base, "sk-or-v1-dummy", provider="auto")
    assert isinstance(openrouter_gen, OpenAICompatibleGenerator)
    assert openrouter_gen.base_url == "https://openrouter.ai/api/v1"

    openai_gen = resolve_generator(base, "sk-proj-dummy", provider="auto")
    assert isinstance(openai_gen, OpenAICompatibleGenerator)
    assert openai_gen.base_url == "https://api.openai.com/v1"
    assert openai_gen.model == "gpt-4o-mini"

    groq_gen = resolve_generator(base, "gsk_dummy", provider="auto")
    assert isinstance(groq_gen, OpenAICompatibleGenerator)
    assert groq_gen.base_url == "https://api.groq.com/openai/v1"

    anthropic_gen = resolve_generator(base, "sk-ant-dummy", provider="auto")
    assert isinstance(anthropic_gen, AnthropicGenerator)

    explicit = resolve_generator(
        base, "custom-key", provider="openrouter", model="meta-llama/llama-3.3-70b-instruct:free"
    )
    assert isinstance(explicit, OpenAICompatibleGenerator)
    assert explicit.base_url == "https://openrouter.ai/api/v1"
    assert explicit.model == "meta-llama/llama-3.3-70b-instruct:free"

    # Unknown prefix keeps the configured base generator unchanged when usable.
    assert resolve_generator(base, "custom-key", provider=None, model=None) is base

    # Unknown prefix with an unconfigured openai-compatible base raises InvalidApiKeyError.
    unconfigured = OpenAICompatibleGenerator(model=None)
    unconfigured.model = None
    with pytest.raises(InvalidApiKeyError):
        resolve_generator(unconfigured, "custom-key", provider="auto")
