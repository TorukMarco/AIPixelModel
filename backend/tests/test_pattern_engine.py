"""Pattern Engine (FASE 1): models, store, search and composition."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.commands.validator import validate_drawing
from app.pattern_engine import (
    CompositionError,
    Pattern,
    PatternStore,
    PatternStoreError,
    PatternStructure,
    Placement,
    compose,
    instantiate,
)


def tree16() -> Pattern:
    return Pattern(
        id="vegetation-tree-oak",
        category="vegetation",
        resolutions=[16, 32, 64],
        palette=["#8B4513", "#3E6B45"],
        structure=PatternStructure(
            size=16,
            commands=[
                {"type": "rect", "x": 7, "y": 8, "width": 2, "height": 7, "color": "#8B4513"},
                {"type": "circle", "x": 8, "y": 5, "radius": 4, "color": "#3E6B45"},
            ],
        ),
        tags=["árbol", "bosque", "tronco"],
        origin="manual",
        quality_estimated=80,
    )


def rock32() -> Pattern:
    return Pattern(
        id="nature-rock-boulder",
        category="terrain",
        resolutions=[32, 64],
        palette=["#808080"],
        structure=PatternStructure(
            size=32,
            commands=[
                {"type": "circle", "x": 16, "y": 20, "radius": 8, "color": "#808080"},
            ],
        ),
        tags=["roca", "piedra"],
        origin="extracted",
        quality_estimated=60,
    )


def eye16() -> Pattern:
    return Pattern(
        id="character-eye-basic",
        category="eyes_expression",
        resolutions=[16],
        palette=["#FFFFFF", "#000000"],
        structure=PatternStructure(
            size=16,
            commands=[
                {"type": "rect", "x": 4, "y": 6, "width": 8, "height": 4, "color": "#FFFFFF"},
                {"type": "pixel", "x": 8, "y": 7, "color": "#000000"},
            ],
        ),
        tags=["ojo", "cara"],
        origin="manual",
        quality_estimated=70,
    )


@pytest.fixture()
def store(tmp_path: Path) -> PatternStore:
    return PatternStore(tmp_path)


# -- models ------------------------------------------------------------------


def test_valid_pattern_fields() -> None:
    pattern = tree16()
    assert pattern.id == "vegetation-tree-oak"
    assert pattern.category == "vegetation"
    assert pattern.resolutions == [16, 32, 64]
    assert pattern.tags == ["árbol", "bosque", "tronco"]
    assert pattern.version == 1
    assert pattern.origin == "manual"
    assert pattern.quality_estimated == 80


def test_tags_are_normalized_and_deduplicated() -> None:
    raw = tree16().model_dump(mode="json")
    raw["tags"] = ["  Árbol ", "ARBOL", "nuevo"]
    pattern = Pattern.model_validate(raw)
    assert pattern.tags == ["árbol", "nuevo"]


def test_rejects_unknown_field() -> None:
    raw = tree16().model_dump(mode="json")
    raw["mystery"] = 1
    with pytest.raises(ValidationError):
        Pattern.model_validate(raw)


def test_rejects_invalid_category() -> None:
    raw = tree16().model_dump(mode="json")
    raw["category"] = "dragones"
    with pytest.raises(ValidationError):
        Pattern.model_validate(raw)


def test_rejects_invalid_ids() -> None:
    for bad_id in ("../escape", "Upper", "-starts-with-dash", ""):
        raw = tree16().model_dump(mode="json")
        raw["id"] = bad_id
        with pytest.raises(ValidationError):
            Pattern.model_validate(raw)


def test_rejects_quality_out_of_range() -> None:
    for bad_quality in (-1, 101):
        raw = tree16().model_dump(mode="json")
        raw["quality_estimated"] = bad_quality
        with pytest.raises(ValidationError):
            Pattern.model_validate(raw)


def test_rejects_empty_commands_and_bad_structure_size() -> None:
    raw = tree16().model_dump(mode="json")
    raw["structure"]["commands"] = []
    with pytest.raises(ValidationError):
        Pattern.model_validate(raw)

    raw = tree16().model_dump(mode="json")
    raw["structure"]["size"] = 24
    with pytest.raises(ValidationError):
        Pattern.model_validate(raw)


def test_rejects_bad_resolutions_and_empty_tags() -> None:
    raw = tree16().model_dump(mode="json")
    raw["resolutions"] = "16"
    with pytest.raises(ValidationError):
        Pattern.model_validate(raw)

    raw = tree16().model_dump(mode="json")
    raw["tags"] = []
    with pytest.raises(ValidationError):
        Pattern.model_validate(raw)


def test_duplicate_resolutions_are_deduplicated() -> None:
    raw = tree16().model_dump(mode="json")
    raw["resolutions"] = [16, 16, 32]
    pattern = Pattern.model_validate(raw)
    assert pattern.resolutions == [16, 32]


# -- store -------------------------------------------------------------------


def test_save_get_roundtrip_preserves_metadata(store: PatternStore) -> None:
    saved = store.save(tree16())
    assert saved.is_file()
    loaded = store.get("vegetation-tree-oak")
    assert loaded is not None
    assert loaded == tree16()
    assert loaded.origin == "manual"
    assert loaded.quality_estimated == 80


def test_list_is_sorted_and_missing_get_returns_none(store: PatternStore) -> None:
    store.save(rock32())
    store.save(tree16())
    store.save(eye16())
    ids = [pattern.id for pattern in store.list_all()]
    assert ids == sorted(ids)
    assert store.get("does-not-exist") is None


def test_delete_removes_pattern_and_index_entry(store: PatternStore) -> None:
    store.save(tree16())
    assert store.delete("vegetation-tree-oak") is True
    assert store.get("vegetation-tree-oak") is None
    assert store.delete("vegetation-tree-oak") is False
    index = json.loads((store.root / "index.json").read_text(encoding="utf-8"))
    assert index["patterns"] == []


def test_save_rejects_illegal_dsl(store: PatternStore) -> None:
    raw = tree16().model_dump(mode="json")
    raw["id"] = "broken-out-of-bounds"
    raw["structure"]["commands"] = [
        {"type": "rect", "x": 15, "y": 15, "width": 4, "height": 4, "color": "#8B4513"}
    ]
    with pytest.raises(PatternStoreError, match="inválido"):
        store.save(Pattern.model_validate(raw))
    assert store.get("broken-out-of-bounds") is None


def test_corrupt_file_raises_clear_error(store: PatternStore) -> None:
    store.save(tree16())
    (store.root / "vegetation-tree-oak.json").write_text("{not json", encoding="utf-8")
    with pytest.raises(PatternStoreError, match="corrupto"):
        store.get("vegetation-tree-oak")


def test_traversal_ids_are_rejected(store: PatternStore) -> None:
    with pytest.raises(PatternStoreError, match="inválido"):
        store.get("../evil")
    with pytest.raises(PatternStoreError, match="inválido"):
        store.delete("..\\evil")


def test_index_is_created_and_updated(store: PatternStore) -> None:
    store.save(tree16())
    index = json.loads((store.root / "index.json").read_text(encoding="utf-8"))
    assert [entry["id"] for entry in index["patterns"]] == ["vegetation-tree-oak"]
    store.save(eye16())
    index = json.loads((store.root / "index.json").read_text(encoding="utf-8"))
    assert [entry["id"] for entry in index["patterns"]] == [
        "character-eye-basic",
        "vegetation-tree-oak",
    ]


def test_missing_index_is_rebuilt(store: PatternStore) -> None:
    store.save(tree16())
    (store.root / "index.json").unlink()
    ids = [pattern.id for pattern in store.list_all()]
    assert ids == ["vegetation-tree-oak"]
    assert (store.root / "index.json").is_file()


# -- search ------------------------------------------------------------------


def _seed(store: PatternStore) -> None:
    store.save(tree16())
    store.save(rock32())
    store.save(eye16())


def test_search_is_deterministic(store: PatternStore) -> None:
    _seed(store)
    first = [p.id for p in store.search("roca")]
    second = [p.id for p in store.search("roca")]
    assert first == second == ["nature-rock-boulder"]


def test_search_is_accent_insensitive(store: PatternStore) -> None:
    _seed(store)
    assert store.search("iluminacion") == []
    raw = tree16().model_dump(mode="json")
    raw["id"] = "shading-light-soft"
    raw["category"] = "shading_lighting"
    raw["tags"] = ["iluminación", "luz"]
    store.save(Pattern.model_validate(raw))
    assert [p.id for p in store.search("iluminacion")] == ["shading-light-soft"]


def test_search_with_no_match_returns_empty(store: PatternStore) -> None:
    _seed(store)
    assert store.search("dragón espacial") == []


def test_search_filters_by_category_and_resolution(store: PatternStore) -> None:
    _seed(store)
    veget = store.search(category="vegetation")
    assert [p.id for p in veget] == ["vegetation-tree-oak"]
    at_16 = store.search(resolution=16)
    assert {p.id for p in at_16} == {"vegetation-tree-oak", "character-eye-basic"}
    assert store.search(category="terrain", resolution=16) == []


def test_search_empty_query_returns_everything_sorted(store: PatternStore) -> None:
    _seed(store)
    ids = [p.id for p in store.search("")]
    assert ids == ["character-eye-basic", "nature-rock-boulder", "vegetation-tree-oak"]


def test_search_limit(store: PatternStore) -> None:
    _seed(store)
    assert len(store.search("", limit=2)) == 2


# -- compose -----------------------------------------------------------------


def test_instantiate_identity_preserves_commands_and_palette() -> None:
    pattern = tree16()
    drawing = instantiate(pattern, 16)
    assert drawing.commands == pattern.structure.commands
    assert drawing.palette == pattern.palette


def test_instantiate_upscale_doubles_geometry() -> None:
    drawing = instantiate(tree16(), 32)
    rect = drawing.commands[0]
    circle = drawing.commands[1]
    assert (rect.x, rect.y, rect.width, rect.height) == (14, 16, 4, 14)
    assert (circle.x, circle.y, circle.radius) == (16, 10, 8)


def test_instantiate_downscale_halves_geometry() -> None:
    raw = {
        "id": "object-block",
        "category": "object",
        "resolutions": [16, 32],
        "structure": {
            "size": 32,
            "commands": [
                {"type": "rect", "x": 8, "y": 8, "width": 16, "height": 16, "color": "#112233"}
            ],
        },
        "tags": ["bloque"],
        "origin": "manual",
        "quality_estimated": 50,
    }
    pattern = Pattern.model_validate(raw)
    drawing = instantiate(pattern, 16)
    rect = drawing.commands[0]
    assert (rect.x, rect.y, rect.width, rect.height) == (4, 4, 8, 8)


def test_instantiate_rejects_unsupported_resolution() -> None:
    with pytest.raises(CompositionError, match="no soporta"):
        instantiate(eye16(), 32)


def test_instantiate_applies_vertical_placement_offset() -> None:
    # Regression: dy was ignored and only dx applied (found in FASE 2).
    drawing = instantiate(eye16(), 16, Placement(x=0, y=3))
    rect = drawing.commands[0]
    assert (rect.x, rect.y) == (4, 9)


def test_instantiate_rejects_out_of_bounds_placement() -> None:
    with pytest.raises(CompositionError):
        instantiate(eye16(), 16, Placement(x=8, y=0))


def test_compose_preserves_paint_order() -> None:
    red_raw = tree16().model_dump(mode="json")
    red_raw["id"] = "misc-red-pixel"
    red_raw["category"] = "cluster"
    red_raw["palette"] = None
    red_raw["structure"] = {
        "size": 16,
        "commands": [{"type": "pixel", "x": 0, "y": 0, "color": "#FF0000"}],
    }
    red_raw["tags"] = ["rojo"]
    red = Pattern.model_validate(red_raw)

    blue_raw = red.model_dump(mode="json")
    blue_raw["id"] = "misc-blue-pixel"
    blue_raw["structure"]["commands"][0]["color"] = "#0000FF"
    blue_raw["tags"] = ["azul"]
    blue = Pattern.model_validate(blue_raw)

    drawing = compose([(red, Placement()), (blue, Placement())], 16)
    assert [c.color for c in drawing.commands] == ["#FF0000", "#0000FF"]


def test_compose_merges_disjoint_palettes() -> None:
    merged = compose([(tree16(), Placement()), (eye16(), Placement())], 16)
    assert merged.palette is not None
    assert len(merged.palette) == 4


def test_compose_rejects_palette_over_16_colors() -> None:
    wide_a_raw = tree16().model_dump(mode="json")
    wide_a_raw["id"] = "misc-wide-a"
    wide_a_raw["category"] = "palette"
    wide_a_raw["resolutions"] = [16]
    wide_a_raw["palette"] = [f"#{i:06X}" for i in range(1, 17)]
    wide_a_raw["structure"] = {
        "size": 16,
        "commands": [{"type": "pixel", "x": 0, "y": 0, "color": "#000001"}],
    }
    wide_a_raw["tags"] = ["a"]
    wide_a = Pattern.model_validate(wide_a_raw)

    wide_b_raw = wide_a.model_dump(mode="json")
    wide_b_raw["id"] = "misc-wide-b"
    wide_b_raw["palette"] = [f"#{i:06X}" for i in range(100, 116)]
    wide_b_raw["structure"]["commands"][0] = {
        "type": "pixel",
        "x": 1,
        "y": 0,
        "color": "#000064",
    }
    wide_b = Pattern.model_validate(wide_b_raw)

    with pytest.raises(CompositionError, match="16 colores"):
        compose([(wide_a, Placement()), (wide_b, Placement())], 16)


def test_compose_rejects_empty_items() -> None:
    with pytest.raises(CompositionError, match="No hay patrones"):
        compose([], 16)


def test_compose_result_passes_strict_dsl_validation() -> None:
    drawing = compose([(tree16(), Placement()), (eye16(), Placement())], 16)
    validate_drawing(drawing.model_dump(mode="json"))
