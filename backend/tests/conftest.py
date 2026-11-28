"""Shared fixtures and fakes (no real provider calls)."""

from __future__ import annotations

from typing import Any

import pytest

from app.commands.validator import validate_drawing


def drawing_payload(**overrides: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "width": 16,
        "height": 16,
        "background": None,
        "commands": [{"type": "pixel", "x": 2, "y": 3, "color": "#FF0000"}],
    }
    payload.update(overrides)
    return payload


class FakeGenerator:
    """Stand-in for the provider used by API tests."""

    def __init__(self, result: Any = None, error: Exception | None = None) -> None:
        self.result = result if result is not None else validate_drawing(drawing_payload())
        self.error = error
        self.calls: list[tuple[str, str]] = []

    def generate(self, prompt: str, api_key: str, size: int | None = None) -> Any:
        self.calls.append((prompt, api_key, size))
        if self.error is not None:
            raise self.error
        return self.result

    def generate_patch(
        self,
        prompt: str,
        api_key: str,
        base: Any,
        manual_edits: list[dict[str, Any]],
        size: int | None = None,
    ) -> Any:
        self.calls.append((prompt, api_key, size))
        if self.error is not None:
            raise self.error
        return validate_drawing(
            drawing_payload(
                width=base.width,
                height=base.height,
                commands=[
                    {"type": "pixel", "x": 10, "y": 10, "color": "#00FF00"}
                ],
            )
        )


@pytest.fixture
def drawing() -> Any:
    return validate_drawing(drawing_payload())
