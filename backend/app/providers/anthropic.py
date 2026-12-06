"""Adapter for Anthropic's Messages API."""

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
from app.providers.retry import run_with_retries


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

        def operation(corrective_hint: str | None) -> Drawing:
            return self._generate_once(prompt, api_key, size, corrective_hint)

        return run_with_retries(operation)

    def _generate_once(
        self, prompt: str, api_key: str, size: int | None, corrective_hint: str | None
    ) -> Drawing:
        user_content = prompt if not corrective_hint else f"{prompt}\n\n{corrective_hint}"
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
                    "messages": [{"role": "user", "content": user_content}],
                },
            )
        except httpx.HTTPError:
            raise GeminiConnectionError() from None

        if response.status_code >= 400:
            raise map_http_error(response.status_code, response.text, response.headers)

        if len(response.content) > settings.max_provider_response_bytes:
            raise InvalidResponseError()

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

        def operation(corrective_hint: str | None) -> Drawing:
            return self._patch_once(instruction, api_key, base, size, corrective_hint)

        return run_with_retries(operation)

    def _patch_once(
        self,
        instruction: str,
        api_key: str,
        base: Drawing,
        size: int | None,
        corrective_hint: str | None,
    ) -> Drawing:
        user_content = instruction if not corrective_hint else f"{instruction}\n\n{corrective_hint}"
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
                    "system": PATCH_SYSTEM_PROMPT,
                    "messages": [{"role": "user", "content": user_content}],
                },
            )
        except httpx.HTTPError:
            raise GeminiConnectionError() from None

        if response.status_code >= 400:
            raise map_http_error(response.status_code, response.text, response.headers)

        if len(response.content) > settings.max_provider_response_bytes:
            raise InvalidResponseError()

        try:
            blocks = response.json()["content"]
            text = "".join(
                block.get("text", "")
                for block in blocks
                if isinstance(block, dict) and block.get("type") == "text"
            )
        except (ValueError, TypeError, KeyError):
            raise InvalidResponseError() from None

        return parse_patch_text(text, base=base, expected_size=size)
