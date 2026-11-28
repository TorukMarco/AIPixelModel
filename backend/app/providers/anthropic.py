"""Adapter for Anthropic's Messages API."""

from __future__ import annotations

import httpx

from app.commands.models import Drawing
from app.core.config import settings
from app.core.errors import ConfigurationError, GeminiConnectionError, InvalidResponseError
from app.gemini.prompts import build_system_prompt
from app.providers.base import DrawingGenerator
from app.providers.errors import map_http_error
from app.providers.parsing import parse_drawing_text


class AnthropicGenerator(DrawingGenerator):
    def __init__(
        self,
        model: str | None = None,
        base_url: str | None = None,
        client: httpx.Client | None = None,
    ) -> None:
        self.model = model if model is not None else settings.ai_model
        self.base_url = (base_url or settings.anthropic_base_url).rstrip("/")
        self._client = client or httpx.Client(timeout=settings.provider_timeout_seconds)

    def generate(self, prompt: str, api_key: str, size: int | None = None) -> Drawing:
        if not self.model:
            raise ConfigurationError(
                "Falta AI_MODEL. Configura el ID exacto del modelo de texto a utilizar."
            )

        try:
            response = self._client.post(
                f"{self.base_url}/messages",
                headers={
                    "x-api-key": api_key,
                    "anthropic-version": "2023-06-01",
                    "Content-Type": "application/json",
                },
                json={
                    "model": self.model,
                    "max_tokens": 8192,
                    "system": build_system_prompt(size),
                    "messages": [{"role": "user", "content": prompt}],
                },
            )
        except httpx.HTTPError:
            raise GeminiConnectionError() from None

        if response.status_code >= 400:
            raise map_http_error(response.status_code, response.text)

        try:
            blocks = response.json()["content"]
            text = "".join(
                block.get("text", "")
                for block in blocks
                if isinstance(block, dict) and block.get("type") == "text"
            )
        except (ValueError, TypeError, KeyError):
            raise InvalidResponseError() from None

        return parse_drawing_text(text, expected_size=size)
