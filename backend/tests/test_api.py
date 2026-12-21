"""Endpoint tests with a fake provider generator (no quota is consumed)."""

from __future__ import annotations

import base64
import io

import pytest
from fastapi.testclient import TestClient
from google.genai import errors as genai_errors
from PIL import Image

from app.api.schemas import GenerateResponse
from app.commands.validator import validate_drawing
from app.core.errors import (
    InvalidApiKeyError,
    InvalidResponseError,
    QuotaExceededError,
)
from app.gemini.client import GeminiDrawingGenerator, _translate_error
from app.providers.factory import get_generator
from app.gemini.prompts import SYSTEM_PROMPT
from app.main import app
from app.renderer.encoder import encode_png_base64
from app.renderer.engine import render
from tests.conftest import FakeGenerator, drawing_payload

SECRET = "super-secret-test-key"


@pytest.fixture(autouse=True)
def clear_overrides() -> None:
    app.dependency_overrides.clear()
    yield
    app.dependency_overrides.clear()


def client() -> TestClient:
    return TestClient(app)


def test_health_endpoint() -> None:
    with client() as http:
        response = http.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_generate_endpoint_with_fake_gemini() -> None:
    fake = FakeGenerator()
    app.dependency_overrides[get_generator] = lambda: fake

    with client() as http:
        response = http.post(
            "/api/generate", json={"api_key": SECRET, "prompt": "un gato pixelado"}
        )

    assert response.status_code == 200
    body = response.json()
    GenerateResponse.model_validate(body)
    assert body["width"] == 16 and body["height"] == 16
    assert body["filename"] == "aipixelmodel-16x16.png"
    assert body["mime_type"] == "image/png"
    assert body["commands"][0]["type"] == "pixel"
    assert SECRET not in response.text
    assert fake.calls == [("un gato pixelado", SECRET, None)]

    image = Image.open(io.BytesIO(base64.b64decode(body["image_base64"])))
    assert image.mode == "RGBA"
    assert image.size == (16, 16)


def test_requested_resolution_must_match_generated_drawing() -> None:
    fake = FakeGenerator()
    app.dependency_overrides[get_generator] = lambda: fake
    with client() as http:
        response = http.post(
            "/api/generate",
            json={"api_key": SECRET, "prompt": "un árbol", "size": 32},
        )
    assert response.status_code == 422
    assert fake.calls == [("un árbol", SECRET, 32)]


def test_requested_resolution_succeeds_when_provider_matches() -> None:
    from app.commands.validator import validate_drawing

    fake = FakeGenerator(result=validate_drawing(drawing_payload(width=32, height=32)))
    app.dependency_overrides[get_generator] = lambda: fake
    with client() as http:
        response = http.post(
            "/api/generate",
            json={"api_key": SECRET, "prompt": "un árbol", "size": 32},
        )
    assert response.status_code == 200
    assert response.json()["width"] == 32


def test_generation_uses_validated_commands_and_real_image() -> None:
    fake = FakeGenerator()
    app.dependency_overrides[get_generator] = lambda: fake
    with client() as http:
        body = http.post(
            "/api/generate", json={"api_key": SECRET, "prompt": "un cuadrado"}
        ).json()
    image = Image.open(io.BytesIO(base64.b64decode(body["image_base64"])))
    assert image.getpixel((2, 3)) == (255, 0, 0, 255)
    assert image.getpixel((0, 0))[3] == 0


@pytest.mark.parametrize(
    "error,expected_status,expected_code",
    [
        (InvalidApiKeyError(), 401, "invalid_api_key"),
        (QuotaExceededError(), 429, "quota_exceeded"),
        (InvalidResponseError(), 502, "invalid_gemini_response"),
    ],
)
def test_gemini_errors_are_reported_in_spanish(
    error: Exception, expected_status: int, expected_code: str
) -> None:
    app.dependency_overrides[get_generator] = lambda: FakeGenerator(error=error)
    with client() as http:
        response = http.post(
            "/api/generate", json={"api_key": SECRET, "prompt": "una estrella"}
        )
    assert response.status_code == expected_status
    body = response.json()
    assert body["error"]["code"] == expected_code
    assert body["error"]["message"]
    assert SECRET not in response.text


def test_empty_and_too_long_prompts_are_rejected() -> None:
    with client() as http:
        empty = http.post("/api/generate", json={"api_key": SECRET, "prompt": "   "})
        long_prompt = http.post(
            "/api/generate", json={"api_key": SECRET, "prompt": "a" * 1001}
        )
    assert empty.status_code == 400
    assert long_prompt.status_code == 400
    assert SECRET not in empty.text and SECRET not in long_prompt.text


def test_missing_api_key_is_rejected_without_leaking_body_values() -> None:
    with client() as http:
        response = http.post("/api/generate", json={"api_key": {}, "prompt": "un árbol"})
    assert response.status_code == 400
    assert SECRET not in response.text
    assert "input" not in response.text


def test_invalid_commands_from_generator_are_rejected() -> None:
    from app.core.errors import CommandValidationError

    class BadGenerator:
        def generate(self, prompt: str, api_key: str, size: int | None = None):
            raise CommandValidationError()

    app.dependency_overrides[get_generator] = lambda: BadGenerator()
    with client() as http:
        response = http.post("/api/generate", json={"api_key": SECRET, "prompt": "x"})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "invalid_commands"


def test_cors_allows_only_local_frontend() -> None:
    with client() as http:
        response = http.options(
            "/api/generate",
            headers={
                "Origin": "http://localhost:3000",
                "Access-Control-Request-Method": "POST",
            },
        )
        denied = http.options(
            "/api/generate",
            headers={
                "Origin": "https://evil.example",
                "Access-Control-Request-Method": "POST",
            },
        )
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:3000"
    assert "access-control-allow-origin" not in denied.headers


def test_system_prompt_contains_scope_rules() -> None:
    for phrase in ("64", "transparente", "pixel", "JSON", "Markdown"):
        assert phrase in SYSTEM_PROMPT


def test_sdk_key_error_is_mapped() -> None:
    error = genai_errors.APIError(401, {"error": {"message": "API key not valid"}})
    assert isinstance(_translate_error(error), InvalidApiKeyError)


def test_sdk_quota_error_is_mapped() -> None:
    error = genai_errors.APIError(429, {"error": {"message": "Quota exceeded"}})
    assert isinstance(_translate_error(error), QuotaExceededError)


def test_sdk_400_errors_are_classified_by_cause() -> None:
    from app.core.errors import ModelUnavailableError

    bad_key = genai_errors.APIError(400, {"error": {"message": "API key not valid"}})
    bad_schema = genai_errors.APIError(400, {"error": {"message": "Invalid JSON schema"}})
    bad_model = genai_errors.APIError(400, {"error": {"message": "Unsupported model"}})

    assert isinstance(_translate_error(bad_key), InvalidApiKeyError)
    assert isinstance(_translate_error(bad_schema), InvalidResponseError)
    assert isinstance(_translate_error(bad_model), ModelUnavailableError)


def test_gemini_handles_non_dict_response_parsed(monkeypatch: pytest.MonkeyPatch) -> None:
    import json
    from pydantic import BaseModel

    class ParsedModel(BaseModel):
        width: int = 16
        height: int = 16
        commands: list[dict] = [{"type": "pixel", "x": 1, "y": 2, "color": "#FF0000"}]

    class PatchParsedModel(BaseModel):
        commands: list[dict] = [{"type": "pixel", "x": 3, "y": 4, "color": "#00FF00"}]

    responses: list[object] = []

    class FakeResponse:
        def __init__(self, parsed: object, text: str | None = None) -> None:
            self.parsed = parsed
            self.text = text

    class FakeModels:
        def generate_content(self, **_kwargs: object) -> object:
            return responses.pop(0)

    class FakeClient:
        def __init__(self) -> None:
            self.models = FakeModels()

    monkeypatch.setattr("app.gemini.client.genai.Client", lambda api_key: FakeClient())
    generator = GeminiDrawingGenerator()

    # 1. Pydantic BaseModel in response.parsed works for both generate and generate_patch
    responses.append(FakeResponse(ParsedModel()))
    generated = generator.generate("un punto", SECRET)
    assert generated.commands[0].x == 1  # type: ignore[union-attr]

    responses.append(FakeResponse(PatchParsedModel()))
    patched = generator.generate_patch("añade otro", SECRET, generated, [])
    assert patched.commands[0].x == 3  # type: ignore[union-attr]

    # 2. Unexpected list in parsed falls back to response.text when valid
    responses.append(FakeResponse(["unexpected"], text=json.dumps(drawing_payload())))
    fallback = generator.generate("un punto", SECRET)
    assert fallback.width == 16

    # 3. Unexpected non-dict without valid text raises InvalidResponseError cleanly
    # (the retry policy allows one corrective attempt, so the fake supplies both).
    responses.append(FakeResponse(["unexpected"], text=None))
    responses.append(FakeResponse(["unexpected"], text=None))
    with pytest.raises(InvalidResponseError):
        generator.generate_patch("añade otro", SECRET, generated, [])


def test_generator_is_injectable() -> None:
    assert hasattr(FakeGenerator, "generate")
    assert callable(get_generator)


def test_generator_sends_plain_json_schema_and_maps_bad_key(monkeypatch: pytest.MonkeyPatch) -> None:
    """Regression: Pydantic discriminated unions break `response_schema`."""
    captured: dict[str, object] = {}

    class FakeModels:
        def generate_content(self, **kwargs: object) -> None:
            captured.update(kwargs)
            raise genai_errors.APIError(401, {"error": {"message": "API key not valid"}})

    class FakeClient:
        def __init__(self) -> None:
            self.models = FakeModels()

    monkeypatch.setattr("app.gemini.client.genai.Client", lambda api_key: FakeClient())

    with pytest.raises(InvalidApiKeyError):
        GeminiDrawingGenerator().generate("un gato", "clave-invalida")

    config = captured["config"]
    assert config.response_schema is None  # type: ignore[union-attr]
    assert config.response_json_schema["type"] == "object"  # type: ignore[index]
    assert "additionalProperties" in config.response_json_schema["properties"]["commands"]["items"]  # type: ignore[index]


def _modify_body(edited: Image.Image, drawing: object, prompt: str = "añade raíces") -> dict:
    return {
        "api_key": SECRET,
        "prompt": prompt,
        "drawing": drawing.model_dump(mode="json"),
        "image_base64": encode_png_base64(edited),
        "manual_edits": [{"tool": "pencil", "x": 5, "y": 5, "color": "#0000FF"}],
    }


def test_modify_endpoint_preserves_manual_edits() -> None:
    drawing = validate_drawing(
        drawing_payload(
            commands=[{"type": "pixel", "x": 2, "y": 3, "color": "#FF0000"}]
        )
    )
    edited = render(drawing)
    edited.putpixel((5, 5), (0, 0, 255, 255))  # edición manual del usuario
    app.dependency_overrides[get_generator] = lambda: FakeGenerator()

    with client() as http:
        response = http.post("/api/modify", json=_modify_body(edited, drawing))

    assert response.status_code == 200
    body = response.json()
    assert body["filename"] == "aipixelmodel-16x16.png"
    assert body["applied_commands"][0]["type"] == "pixel"
    result = Image.open(io.BytesIO(base64.b64decode(body["image_base64"])))
    assert result.mode == "RGBA"
    assert result.getpixel((2, 3)) == (255, 0, 0, 255)  # comando original
    assert result.getpixel((5, 5)) == (0, 0, 255, 255)  # edición manual conservada
    assert result.getpixel((10, 10)) == (0, 255, 0, 255)  # patch de IA aplicado
    assert result.getpixel((0, 0))[3] == 0  # transparencia conservada
    assert SECRET not in response.text


def test_modify_rejects_malformed_base64() -> None:
    drawing = validate_drawing(drawing_payload())
    body = _modify_body(render(drawing), drawing)
    body["image_base64"] = "no-es-base64"
    with client() as http:
        response = http.post("/api/modify", json=body)
    assert response.status_code == 400


def test_modify_rejects_image_with_wrong_resolution() -> None:
    drawing = validate_drawing(drawing_payload())
    other = validate_drawing(drawing_payload(width=32, height=32))
    app.dependency_overrides[get_generator] = lambda: FakeGenerator()
    with client() as http:
        response = http.post("/api/modify", json=_modify_body(render(other), drawing))
    assert response.status_code == 400


# --- Fase E v0.4: /api/modify contract + preservation + provider errors ---


def test_modify_drawing_requires_width_height_not_size() -> None:
    """Regression: `size` inside drawing is NOT a contract alias on this endpoint."""
    drawing = validate_drawing(drawing_payload())
    edited = render(drawing)
    body = _modify_body(edited, drawing)
    raw = drawing.model_dump(mode="json")
    raw.pop("width")
    raw.pop("height")
    raw["size"] = 16
    body["drawing"] = raw
    app.dependency_overrides[get_generator] = lambda: FakeGenerator()
    with client() as http:
        response = http.post("/api/modify", json=body)
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "invalid_commands"


def test_modify_patch_must_not_replace_whole_canvas() -> None:
    drawing = validate_drawing(
        drawing_payload(commands=[{"type": "pixel", "x": 2, "y": 3, "color": "#FF0000"}])
    )
    edited = render(drawing)
    edited.putpixel((5, 5), (0, 0, 255, 255))
    app.dependency_overrides[get_generator] = lambda: FakeGenerator()
    with client() as http:
        response = http.post("/api/modify", json=_modify_body(edited, drawing))
    assert response.status_code == 200
    result = Image.open(io.BytesIO(base64.b64decode(response.json()["image_base64"])))
    assert result.getpixel((2, 3)) == (255, 0, 0, 255)
    assert result.getpixel((5, 5)) == (0, 0, 255, 255)
    assert result.getpixel((10, 10)) == (0, 255, 0, 255)


def test_modify_provider_error_returns_clean_error_no_partial_image() -> None:
    from app.core.errors import CommandValidationError

    class BadPatch:
        def generate_patch(self, *args, **kwargs):
            raise CommandValidationError("provider invalid commands (palette: list_type)")

    drawing = validate_drawing(drawing_payload())
    body = _modify_body(render(drawing), drawing)
    app.dependency_overrides[get_generator] = lambda: BadPatch()
    with client() as http:
        response = http.post("/api/modify", json=body)
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "invalid_commands"
    assert "image_base64" not in response.json()
    assert SECRET not in response.text


def test_modify_returns_extended_palette_and_handles_accumulated_commands() -> None:
    many_commands = [
        {"type": "pixel", "x": i % 16, "y": (i // 16) % 16, "color": "#FF0000"}
        for i in range(512)
    ]
    drawing = validate_drawing(
        drawing_payload(palette=["#FF0000"], commands=many_commands)
    )
    edited = render(drawing)

    class PalettePatchGenerator:
        def generate(self, prompt: str, api_key: str, size: int | None = None):
            raise AssertionError("not used")

        def generate_patch(self, prompt, api_key, base, manual_edits, size=None):
            from app.commands.validator import validate_patch

            return validate_patch(
                {"commands": [{"type": "pixel", "x": 10, "y": 10, "color": "#00FF00"}]},
                base=base,
                expected_size=size,
            )

    app.dependency_overrides[get_generator] = lambda: PalettePatchGenerator()
    body = _modify_body(edited, drawing, prompt="añade un punto verde")
    # Simulate a client sending > 512 accumulated commands from previous patches.
    body["drawing"]["commands"].append(
        {"type": "pixel", "x": 1, "y": 1, "color": "#FF0000"}
    )

    with client() as http:
        response = http.post("/api/modify", json=body)

    assert response.status_code == 200
    data = response.json()
    assert data["palette"] == ["#FF0000", "#00FF00"]
    assert data["applied_commands"][0]["color"] == "#00FF00"


def test_modify_rejects_oversized_inputs_and_png_without_leaking_secret() -> None:
    drawing = validate_drawing(drawing_payload())
    base_body = _modify_body(render(drawing), drawing)

    oversized_b64 = dict(base_body, image_base64="A" * 70_000)
    too_many_edits = dict(
        base_body,
        manual_edits=[{"tool": "pencil", "x": 0, "y": 0} for _ in range(201)],
    )
    nested_edit = dict(
        base_body,
        manual_edits=[{"tool": "pencil", "nested": {"evil": 1}}],
    )
    oversized_png = Image.new("RGBA", (128, 128), (0, 0, 0, 0))
    oversized_png_body = dict(base_body, image_base64=encode_png_base64(oversized_png))

    with client() as http:
        for bad_body in (oversized_b64, too_many_edits, nested_edit, oversized_png_body):
            res = http.post("/api/modify", json=bad_body)
            assert res.status_code == 400
            assert SECRET not in res.text
            assert "input" not in res.text


def test_generate_and_modify_accept_optional_provider_and_model() -> None:
    fake = FakeGenerator()
    app.dependency_overrides[get_generator] = lambda: fake

    with client() as http:
        gen = http.post(
            "/api/generate",
            json={
                "api_key": SECRET,
                "prompt": "una roca",
                "size": 16,
                "provider": "auto",
                "model": "  ",
            },
        )
        assert gen.status_code == 200

        drawing = validate_drawing(drawing_payload())
        mod_body = _modify_body(render(drawing), drawing)
        mod_body["provider"] = "openrouter"
        mod_body["model"] = "openai/gpt-4o-mini"
        mod = http.post("/api/modify", json=mod_body)
        assert mod.status_code == 200
