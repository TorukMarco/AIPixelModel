"""Common interface implemented by every generative-AI provider."""

from __future__ import annotations

from typing import Protocol

from app.commands.models import Drawing


class DrawingGenerator(Protocol):
    def generate(
        self, prompt: str, api_key: str, size: int | None = None
    ) -> Drawing: ...
