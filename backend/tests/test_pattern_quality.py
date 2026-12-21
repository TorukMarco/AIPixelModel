"""FASE 7B/B2: advisory quality control when saving patterns via the API."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.api.routes import get_pattern_store
from app.commands.models import Drawing
from app.main import app
from app.pattern_engine import Pattern, PatternStore
from app.pattern_engine.quality import analyze_pattern, isolated_pixels, used_colours
from app.renderer.engine import render
from tests.test_pattern_api import pattern_payload


@pytest.fixture()
def store(tmp_path: Path) -> PatternStore:
    return PatternStore(tmp_path)


@pytest.fixture()
def client(store: PatternStore) -> TestClient:
    app.dependency_overrides[get_pattern_store] = lambda: store
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.pop(get_pattern_store, None)


def build_pattern(**overrides: Any) -> Pattern:
    return Pattern.model_validate(pattern_payload(**overrides))


# -- Unit: quality analysis ---------------------------------------------------


def test_clean_pattern_has_no_warnings() -> None:
    assert analyze_pattern(build_pattern()) == []


def test_palette_drift_is_reported() -> None:
    warnings = analyze_pattern(build_pattern(palette=["#8B4513"]))
    assert len(warnings) == 1
    assert "Deriva de paleta" in warnings[0]
    assert "#3e6b45" in warnings[0]


def test_missing_palette_skips_drift_check() -> None:
    warnings = analyze_pattern(build_pattern(palette=None))
    assert all("Deriva de paleta" not in w for w in warnings)


def test_isolated_pixels_are_reported() -> None:
    pattern = build_pattern(
        palette=None,
        structure={
            "size": 16,
            "commands": [
                {"type": "rect", "x": 0, "y": 0, "width": 4, "height": 4,
                 "color": "#111111"},
                {"type": "pixel", "x": 14, "y": 14, "color": "#222222"},
            ],
        },
    )
    warnings = analyze_pattern(pattern)
    assert any("Píxeles aislados" in w for w in warnings)


def test_too_many_colours_are_reported() -> None:
    commands = [
        {"type": "pixel", "x": 8, "y": 8, "color": f"#{index:06x}"}
        for index in range(1, 18)
    ]
    warnings = analyze_pattern(build_pattern(palette=None, structure={
        "size": 16,
        "commands": commands,
    }))
    assert any("Demasiados colores" in w for w in warnings)


def test_helpers_used_colours_and_isolated_pixels() -> None:
    pattern = build_pattern()
    assert used_colours(pattern.structure.commands) == {"#8b4513", "#3e6b45"}
    drawing = Drawing(
        width=16, height=16, commands=pattern.structure.commands
    )
    isolated, opaque = isolated_pixels(render(drawing))
    assert opaque > 0
    assert isolated == 0


# -- API: save response carries the warnings ----------------------------------


def test_save_clean_pattern_returns_empty_warnings(client: TestClient) -> None:
    created = client.post("/api/patterns", json=pattern_payload())
    assert created.status_code == 201
    assert created.json()["quality_warnings"] == []

    fetched = client.get("/api/patterns/vegetation-tree-oak")
    assert fetched.status_code == 200
    assert "quality_warnings" not in fetched.json()


def test_save_pattern_with_drift_is_rejected_by_existing_dsl_gate(
    client: TestClient,
) -> None:
    # Existing behaviour (FASE 1): validate_drawing rejects commands whose
    # colour is missing from a declared palette. The advisory warning layer
    # therefore only applies where the DSL gate does not reach (no palette,
    # isolated pixels, colour count).
    created = client.post("/api/patterns", json=pattern_payload(palette=["#8B4513"]))
    assert created.status_code == 400
    error = created.json()["error"]
    assert error["code"] == "invalid_request"
    assert "paleta" in error["message"]


def test_save_pattern_with_isolated_pixels_returns_warning(
    client: TestClient,
) -> None:
    payload = pattern_payload(
        palette=None,
        structure={
            "size": 16,
            "commands": [
                {"type": "rect", "x": 0, "y": 0, "width": 4, "height": 4,
                 "color": "#111111"},
                {"type": "pixel", "x": 14, "y": 14, "color": "#222222"},
            ],
        },
    )
    created = client.post("/api/patterns", json=payload)
    assert created.status_code == 201
    assert any("Píxeles aislados" in w for w in created.json()["quality_warnings"])
