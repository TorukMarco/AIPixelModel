"""Adapter for OpenAI-compatible chat APIs (OpenAI, OpenRouter, Groq, etc.)."""

from __future__ import annotations

from typing import Any

import httpx

from app.commands.models import Drawing
from app.core.config import settings
from app.core.errors import ConfigurationError, GeminiConnectionError, InvalidResponseError
from app.gemini.prompts import (
    PATCH_SYSTEM_PROMPT,
    build_patch_context,
    build_patch_user_prompt,
    build_system_prompt,
)
from app.providers.base import DrawingGenerator
from app.providers.errors import map_http_error
from app.providers.parsing import parse_drawing_text, parse_patch_text


class OpenAICompatibleGenerator(DrawingGenerator):
    def __init__(
        self,
        model: str | None = None,
        base_url: str | None = None,
        client: httpx.Client | None = None,
    ) -> None:
        self.model = model if model is not None else settings.ai_model
        self.base_url = (base_url or settings.openai_base_url).rstrip("/")
        self._client = client or httpx.Client(timeout=settings.provider_timeout_seconds)

    def generate(self, prompt: str, api_key: str, size: int | None = None) -> Drawing:
        if not self.model:
            raise ConfigurationError(
                "Falta AI_MODEL. Configura el ID exacto del modelo de texto a utilizar."
            )

        try:
            response = self._client.post(
                f"{self.base_url}/chat/completions",
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": self.model,
                    "messages": [
                        {"role": "system", "content": build_system_prompt(size)},
                        {"role": "user", "content": prompt},
                    ],
                    "response_format": {"type": "json_object"},
                    "temperature": 1.0,
                },
            )
        except httpx.HTTPError:
            raise GeminiConnectionError() from None

        if response.status_code >= 400:
            raise map_http_error(response.status_code, response.text)

        try:
            payload = response.json()
            text = payload["choices"][0]["message"]["content"]
        except (ValueError, TypeError, KeyError, IndexError):
            raise InvalidResponseError() from None

        return parse_drawing_text(text, expected_size=size)

    def generate_patch(
        self,
        prompt: str,
        api_key: str,
        base: Drawing,
        manual_edits: list[dict[str, Any]],
        size: int | None = None,
    ) -> Drawing:
        if not self.model:
            raise ConfigurationError(
                "Falta AI_MODEL. Configura el ID exacto del modelo de texto a utilizar."
            )

        instruction = build_patch_user_prompt(
            prompt, build_patch_context(base, manual_edits), size
        )
        try:
            response = self._client.post(
                f"{self.base_url}/chat/completions",
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": self.model,
                    "messages": [
                        {"role": "system", "content": PATCH_SYSTEM_PROMPT},
                        {"role": "user", "content": instruction},
                    ],
                    "response_format": {"type": "json_object"},
                    "temperature": 1.0,
                },
            )
        except httpx.HTTPError:
            raise GeminiConnectionError() from None

        if response.status_code >= 400:
            raise map_http_error(response.status_code, response.text)

        try:
            text = response.json()["choices"][0]["message"]["content"]
        except (ValueError, TypeError, KeyError, IndexError):
            raise InvalidResponseError() from None

        return parse_patch_text(text, base=base, expected_size=size)
