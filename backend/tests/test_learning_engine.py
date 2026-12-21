"""FASE 3: Learning Engine — event log, extraction and rating."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.api.routes import get_learning_log, get_pattern_store
from app.commands.validator import validate_drawing
from app.learning_engine import (
    LearningEvent,
    LearningLog,
    LearningStoreError,
    extract_pattern,
)
from app.main import app
from app.pattern_engine import Pattern, PatternStore
from tests.conftest import drawing_payload


@pytest.fixture()
def store(tmp_path: Path) -> PatternStore:
    return PatternStore(tmp_path / "patterns")


@pytest.fixture()
def log(tmp_path: Path) -> LearningLog:
    return LearningLog(tmp_path / "learning")


@pytest.fixture()
def client(store: PatternStore, log: LearningLog) -> TestClient:
    app.dependency_overrides[get_pattern_store] = lambda: store
    app.dependency_overrides[get_learning_log] = lambda: log
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.pop(get_pattern_store, None)
    app.dependency_overrides.pop(get_learning_log, None)


# -- models ------------------------------------------------------------------


def test_event_generates_id_and_timestamp() -> None:
    event = LearningEvent(source="manual_edit", status="pending")
    assert len(event.id) >= 8
    assert event.created_at.endswith("+00:00")
    assert event.pattern is None
    assert event.notes is None


def test_event_rejects_invalid_source_and_status() -> None:
    with pytest.raises(ValidationError):
        LearningEvent(source="telepatía", status="pending")
    with pytest.raises(ValidationError):
        LearningEvent(source="rating", status="quizás")


def test_event_rejects_unknown_field() -> None:
    with pytest.raises(ValidationError):
        LearningEvent(source="rating", status="accepted", extra_field=1)


def test_event_rejects_bad_pattern_id_and_long_notes() -> None:
    with pytest.raises(ValidationError):
        LearningEvent(source="rating", status="accepted", pattern_id="../evil")
    with pytest.raises(ValidationError):
        LearningEvent(source="rating", status="accepted", notes="x" * 501)


def test_event_notes_are_stripped_and_blank_becomes_none() -> None:
    event = LearningEvent(source="correction", status="pending", notes="  hola  ")
    assert event.notes == "hola"
    blank = LearningEvent(source="correction", status="pending", notes="   ")
    assert blank.notes is None


# -- store -------------------------------------------------------------------


def _event(source: str = "manual_edit", status: str = "pending", **extra: Any) -> LearningEvent:
    return LearningEvent.model_validate(
        {"source": source, "status": status, **extra}
    )


def test_append_and_list_is_chronological(log: LearningLog) -> None:
    log.append(_event(source="manual_edit"))
    log.append(_event(source="reference"))
    events = log.list()
    assert [e.source for e in events] == ["manual_edit", "reference"]


def test_list_filters_by_source_status_and_pattern(log: LearningLog) -> None:
    log.append(_event(source="reference", status="pending", pattern_id="vegetation-tree-oak"))
    log.append(_event(source="rating", status="accepted", pattern_id="vegetation-tree-oak"))
    log.append(_event(source="rating", status="rejected", pattern_id="character-eye-basic"))

    assert len(log.list(source="rating")) == 2
    assert len(log.list(status="pending")) == 1
    assert [e.status for e in log.list(pattern_id="vegetation-tree-oak")] == [
        "pending",
        "accepted",
    ]
    assert log.list(source="manual_edit") == []


def test_limit_keeps_most_recent_events(log: LearningLog) -> None:
    for index in range(5):
        log.append(_event(notes=str(index)))
    events = log.list(limit=2)
    assert [e.notes for e in events] == ["3", "4"]


def test_missing_log_returns_empty(log: LearningLog) -> None:
    assert log.list() == []
    assert log.latest_status("any-pattern") is None


def test_corrupt_line_raises_clear_error(log: LearningLog) -> None:
    log.append(_event())
    with open(log.path, "a", encoding="utf-8") as handle:
        handle.write("{corrupto\n")
    with pytest.raises(LearningStoreError, match="corrupto"):
        log.list()


def test_latest_status_returns_last_event(log: LearningLog) -> None:
    log.append(_event(status="pending", pattern_id="a-b"))
    log.append(_event(status="rejected", pattern_id="a-b"))
    assert log.latest_status("a-b") == "rejected"
    assert log.latest_status("other") is None


# -- extraction --------------------------------------------------------------


def test_extract_pattern_marks_origin_and_zero_quality() -> None:
    drawing = validate_drawing(drawing_payload())
    pattern = extract_pattern(drawing, "object-extracted-test", "object", ["objeto"])
    assert pattern.origin == "extracted"
    assert pattern.quality_estimated == 0
    assert pattern.resolutions == [16]
    assert pattern.structure.size == 16
    assert len(pattern.structure.commands) == 1


def test_extracted_pattern_is_savable(store: PatternStore) -> None:
    drawing = validate_drawing(drawing_payload())
    pattern = extract_pattern(drawing, "object-extracted-test", "object", ["objeto"])
    store.save(pattern)
    assert store.get("object-extracted-test") == pattern


# -- API: events -------------------------------------------------------------


def test_post_and_get_events(client: TestClient) -> None:
    created = client.post(
        "/api/learning/events",
        json={"source": "manual_edit", "status": "pending", "notes": " detalle "},
    )
    assert created.status_code == 201
    body = created.json()
    assert body["notes"] == "detalle"
    assert body["pattern"] is None

    fetched = client.get("/api/learning/events").json()
    assert len(fetched) == 1
    assert fetched[0]["id"] == body["id"]

    filtered = client.get("/api/learning/events", params={"status": "rejected"})
    assert filtered.json() == []


def test_invalid_event_source_returns_400_error_shape(client: TestClient) -> None:
    response = client.post(
        "/api/learning/events", json={"source": "inventado", "status": "pending"}
    )
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "invalid_request"


def test_events_filters_and_limit(client: TestClient) -> None:
    for index in range(3):
        client.post(
            "/api/learning/events",
            json={"source": "reference", "status": "pending", "notes": str(index)},
        )
    client.post("/api/learning/events", json={"source": "rating", "status": "accepted"})

    assert len(client.get("/api/learning/events", params={"source": "reference"}).json()) == 3
    assert len(client.get("/api/learning/events", params={"limit": 2}).json()) == 2
    assert len(
        client.get(
            "/api/learning/events", params={"source": "reference", "limit": 1}
        ).json()
    ) == 1


# -- API: extract ------------------------------------------------------------


def _extract_body(**overrides: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "drawing": drawing_payload(),
        "id": "object-extracted-test",
        "category": "object",
        "tags": ["objeto", "prueba"],
        "source": "reference",
    }
    payload.update(overrides)
    return payload


def test_extract_creates_pattern_with_pending_event(client: TestClient) -> None:
    response = client.post("/api/learning/extract", json=_extract_body())
    assert response.status_code == 201
    body = response.json()
    assert body["pattern"]["origin"] == "extracted"
    assert body["pattern"]["quality_estimated"] == 0
    assert body["event"]["status"] == "pending"
    assert body["event"]["source"] == "reference"
    assert body["event"]["pattern_id"] == "object-extracted-test"

    stored = client.get("/api/patterns/object-extracted-test")
    assert stored.status_code == 200


def test_extract_rejects_duplicate_id(client: TestClient) -> None:
    assert client.post("/api/learning/extract", json=_extract_body()).status_code == 201
    again = client.post("/api/learning/extract", json=_extract_body())
    assert again.status_code == 400
    assert "Ya existe" in again.json()["error"]["message"]


def test_extract_rejects_illegal_drawing(client: TestClient) -> None:
    bad = _extract_body()
    bad["drawing"] = drawing_payload(
        commands=[
            {"type": "rect", "x": 15, "y": 15, "width": 4, "height": 4, "color": "#FF0000"}
        ]
    )
    response = client.post("/api/learning/extract", json=bad)
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "invalid_commands"


def test_extract_with_invalid_id_returns_400(client: TestClient) -> None:
    response = client.post("/api/learning/extract", json=_extract_body(id="../evil"))
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "invalid_request"


# -- API: rating -------------------------------------------------------------


def test_rate_accept_keeps_pattern_and_logs_copy(client: TestClient) -> None:
    client.post("/api/learning/extract", json=_extract_body())
    response = client.post(
        "/api/learning/patterns/object-extracted-test/rate",
        json={"status": "accepted", "notes": "buen ojo"},
    )
    assert response.status_code == 201
    event = response.json()
    assert event["source"] == "rating"
    assert event["status"] == "accepted"
    assert event["pattern"]["id"] == "object-extracted-test"

    assert client.get("/api/patterns/object-extracted-test").status_code == 200
    history = client.get(
        "/api/learning/events", params={"pattern_id": "object-extracted-test"}
    ).json()
    assert [e["status"] for e in history] == ["pending", "accepted"]


def test_rate_reject_removes_pattern_but_keeps_reimportable_copy(
    client: TestClient,
) -> None:
    client.post("/api/learning/extract", json=_extract_body())
    response = client.post(
        "/api/learning/patterns/object-extracted-test/rate",
        json={"status": "rejected", "notes": "feo"},
    )
    assert response.status_code == 201
    assert response.json()["pattern"]["id"] == "object-extracted-test"

    # Out of the library: 404 and never returned by search.
    assert client.get("/api/patterns/object-extracted-test").status_code == 404
    search = client.get("/api/patterns", params={"q": "objeto prueba"}).json()
    assert all(p["id"] != "object-extracted-test" for p in search)

    # Full copy preserved in the log and reimportable through the normal API.
    history = client.get(
        "/api/learning/events", params={"status": "rejected"}
    ).json()
    assert len(history) == 1
    copy = history[0]["pattern"]
    assert copy["origin"] == "extracted"
    reimported = client.post("/api/patterns", json=copy)
    assert reimported.status_code == 201
    assert client.get("/api/patterns/object-extracted-test").status_code == 200


def test_rate_missing_pattern_returns_404(client: TestClient) -> None:
    response = client.post(
        "/api/learning/patterns/ghost-pattern/rate", json={"status": "accepted"}
    )
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "pattern_not_found"


def test_rate_invalid_status_returns_400(client: TestClient) -> None:
    client.post("/api/learning/extract", json=_extract_body())
    response = client.post(
        "/api/learning/patterns/object-extracted-test/rate",
        json={"status": "pending"},
    )
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "invalid_request"


# -- invariant ---------------------------------------------------------------


def test_log_file_is_plain_jsonl(client: TestClient, log: LearningLog) -> None:
    client.post("/api/learning/extract", json=_extract_body())
    client.post(
        "/api/learning/patterns/object-extracted-test/rate",
        json={"status": "rejected"},
    )
    lines = [line for line in log.path.read_text(encoding="utf-8").splitlines() if line]
    assert len(lines) == 2
    parsed = [json.loads(line) for line in lines]
    assert [event["status"] for event in parsed] == ["pending", "rejected"]
    # A rejected event carries the full pattern copy, still strictly valid.
    assert parsed[1]["pattern"]["structure"]["size"] == 16
    Pattern.model_validate(parsed[1]["pattern"])
