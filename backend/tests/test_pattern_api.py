"""FASE 2: pattern library endpoints, compose pipeline and local fallback."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.api.routes import get_pattern_store
from app.commands.validator import validate_drawing
from app.core.errors import GeminiConnectionError
from app.main import app
from app.pattern_engine import Pattern, PatternStore, instantiate_centered
from app.providers.factory import get_generator
from app.renderer.encoder import decode_png_base64
from tests.conftest import FakeGenerator


def pattern_payload(**overrides: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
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
        "tags": ["árbol", "bosque"],
        "origin": "manual",
        "quality_estimated": 80,
    }
    payload.update(overrides)
    return payload


@pytest.fixture()
def store(tmp_path: Path) -> PatternStore:
    return PatternStore(tmp_path)


@pytest.fixture()
def client(store: PatternStore) -> TestClient:
    app.dependency_overrides[get_pattern_store] = lambda: store
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.pop(get_pattern_store, None)


# -- CRUD endpoints ----------------------------------------------------------


def test_save_pattern_returns_201_and_get_roundtrips(client: TestClient) -> None:
    created = client.post("/api/patterns", json=pattern_payload())
    assert created.status_code == 201
    assert created.json()["id"] == "vegetation-tree-oak"

    fetched = client.get("/api/patterns/vegetation-tree-oak")
    assert fetched.status_code == 200
    # The save response adds the advisory quality_warnings field (FASE 7B);
    # GET keeps the plain Pattern shape.
    created_body = {
        key: value
        for key, value in created.json().items()
        if key != "quality_warnings"
    }
    assert fetched.json() == created_body
    assert created.json()["quality_warnings"] == []


def test_save_invalid_pattern_returns_400_error_shape(client: TestClient) -> None:
    bad = pattern_payload(category="dragones")
    response = client.post("/api/patterns", json=bad)
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "invalid_request"


def test_save_illegal_dsl_pattern_returns_400(client: TestClient) -> None:
    bad = pattern_payload()
    bad["structure"]["commands"] = [
        {"type": "rect", "x": 15, "y": 15, "width": 4, "height": 4, "color": "#8B4513"}
    ]
    response = client.post("/api/patterns", json=bad)
    assert response.status_code == 400
    assert "inválido" in response.json()["error"]["message"]


def test_list_patterns_filters(client: TestClient) -> None:
    client.post("/api/patterns", json=pattern_payload())
    other = pattern_payload(
        id="character-eye-basic",
        category="eyes_expression",
        resolutions=[16],
        palette=None,
        structure={
            "size": 16,
            "commands": [{"type": "pixel", "x": 1, "y": 1, "color": "#000000"}],
        },
        tags=["ojo"],
    )
    client.post("/api/patterns", json=other)

    all_patterns = client.get("/api/patterns").json()
    assert len(all_patterns) == 2

    veget = client.get("/api/patterns", params={"category": "vegetation"}).json()
    assert [p["id"] for p in veget] == ["vegetation-tree-oak"]

    at_16 = client.get("/api/patterns", params={"resolution": 16}).json()
    assert {p["id"] for p in at_16} == {"vegetation-tree-oak", "character-eye-basic"}

    query = client.get("/api/patterns", params={"q": "ojo"}).json()
    assert [p["id"] for p in query] == ["character-eye-basic"]

    limited = client.get("/api/patterns", params={"limit": 1}).json()
    assert len(limited) == 1


def test_get_missing_pattern_returns_404(client: TestClient) -> None:
    response = client.get("/api/patterns/nope")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "pattern_not_found"


def test_delete_pattern_and_missing_delete(client: TestClient) -> None:
    client.post("/api/patterns", json=pattern_payload())
    deleted = client.delete("/api/patterns/vegetation-tree-oak")
    assert deleted.status_code == 200
    assert deleted.json() == {"deleted": True}
    assert client.get("/api/patterns/vegetation-tree-oak").status_code == 404
    again = client.delete("/api/patterns/vegetation-tree-oak")
    assert again.status_code == 404


# -- compose endpoint --------------------------------------------------------


def test_compose_returns_rendered_png_at_requested_size(client: TestClient) -> None:
    client.post("/api/patterns", json=pattern_payload())
    response = client.post(
        "/api/patterns/compose",
        json={"patterns": [{"id": "vegetation-tree-oak"}], "size": 32},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["width"] == 32
    assert body["height"] == 32
    assert body["filename"] == "aipixelmodel-32x32.png"
    assert body["art_direction"] is None
    assert len(body["commands"]) == 2

    image = decode_png_base64(body["image_base64"])
    assert image.size == (32, 32)
    assert image.mode == "RGBA"


def test_compose_with_placement_and_two_patterns(client: TestClient) -> None:
    client.post("/api/patterns", json=pattern_payload())
    eye = pattern_payload(
        id="character-eye-basic",
        category="eyes_expression",
        resolutions=[16],
        palette=None,
        structure={
            "size": 16,
            "commands": [{"type": "pixel", "x": 0, "y": 0, "color": "#000000"}],
        },
        tags=["ojo"],
    )
    client.post("/api/patterns", json=eye)
    response = client.post(
        "/api/patterns/compose",
        json={
            "patterns": [
                {"id": "vegetation-tree-oak"},
                {"id": "character-eye-basic", "x": 1, "y": 2},
            ],
            "size": 16,
        },
    )
    assert response.status_code == 200
    body = response.json()
    # eye pixel scaled 1:1 and offset by the placement
    assert body["commands"][-1] == {"type": "pixel", "x": 1, "y": 2, "color": "#000000"}


def test_compose_missing_pattern_returns_404(client: TestClient) -> None:
    response = client.post(
        "/api/patterns/compose",
        json={"patterns": [{"id": "ghost"}], "size": 16},
    )
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "pattern_not_found"


def test_compose_bad_placement_returns_422(client: TestClient) -> None:
    client.post("/api/patterns", json=pattern_payload())
    response = client.post(
        "/api/patterns/compose",
        json={"patterns": [{"id": "vegetation-tree-oak", "x": 8, "y": 0}], "size": 16},
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "invalid_commands"


def test_compose_empty_patterns_returns_400(client: TestClient) -> None:
    response = client.post("/api/patterns/compose", json={"patterns": [], "size": 16})
    assert response.status_code == 400


# -- local fallback on /api/generate ----------------------------------------


def test_generate_falls_back_to_library_when_provider_fails(
    client: TestClient, store: PatternStore
) -> None:
    store.save(Pattern.model_validate(pattern_payload()))
    failing = FakeGenerator(error=GeminiConnectionError())
    app.dependency_overrides[get_generator] = lambda: failing
    try:
        response = client.post(
            "/api/generate",
            json={
                "api_key": "test-key",
                "prompt": "un árbol del bosque",
                "size": 32,
                "fallback": "local",
            },
        )
    finally:
        app.dependency_overrides.pop(get_generator, None)

    assert response.status_code == 200
    body = response.json()
    assert body["width"] == 32
    assert body["art_direction"] is None
    assert [c["type"] for c in body["commands"]] == ["rect", "circle"]
    image = decode_png_base64(body["image_base64"])
    assert image.size == (32, 32)
    # The provider was actually attempted before falling back.
    assert len(failing.calls) == 1


def test_generate_keeps_provider_error_without_fallback(client: TestClient) -> None:
    failing = FakeGenerator(error=GeminiConnectionError())
    app.dependency_overrides[get_generator] = lambda: failing
    try:
        response = client.post(
            "/api/generate",
            json={"api_key": "test-key", "prompt": "un árbol", "size": 32},
        )
    finally:
        app.dependency_overrides.pop(get_generator, None)
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "gemini_connection_error"


def test_generate_fallback_without_matching_pattern_keeps_provider_error(
    client: TestClient,
) -> None:
    failing = FakeGenerator(error=GeminiConnectionError())
    app.dependency_overrides[get_generator] = lambda: failing
    try:
        response = client.post(
            "/api/generate",
            json={
                "api_key": "test-key",
                "prompt": "dragón espacial imposible",
                "size": 64,
                "fallback": "local",
            },
        )
    finally:
        app.dependency_overrides.pop(get_generator, None)
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "gemini_connection_error"


# -- helpers -----------------------------------------------------------------


def test_instantiate_centered_places_content_inside_canvas() -> None:
    pattern = Pattern.model_validate(pattern_payload())
    drawing = instantiate_centered(pattern, 32)
    validate_drawing(drawing.model_dump(mode="json"))
    xs = [c.x for c in drawing.commands if hasattr(c, "x")]
    assert all(0 <= x < 32 for x in xs)
