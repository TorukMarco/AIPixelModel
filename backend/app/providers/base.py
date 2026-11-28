"""Common interface implemented by every generative-AI provider."""

from __future__ import annotations

from typing import Any, Protocol

from app.commands.models import Drawing


class DrawingGenerator(Protocol):
    def generate(
        self, prompt: str, api_key: str, size: int | None = None
    ) -> Drawing: ...

    def generate_patch(
        self,
        prompt: str,
        api_key: str,
        base: Drawing,
        manual_edits: list[dict[str, Any]],
        size: int | None = None,
    ) -> Drawing: ...
