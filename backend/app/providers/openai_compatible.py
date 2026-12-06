"""Adapter for OpenAI-compatible chat APIs (OpenAI, OpenRouter, Groq, etc.)."""

from __future__ import annotations

import logging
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

logger = logging.getLogger(__name__)


def _extract_response_text(payload: Any) -> str:
    """Read the model answer, including reasoning-only providers.

    Some OpenRouter models (Ernie, DeepSeek-style reasoning) return an empty
    ``content`` and put the final answer in ``reasoning_content``/``reasoning``.
    Others return an array of text parts. No key or raw body is ever logged.
    """
    if not isinstance(payload, dict):
        raise InvalidResponseError()
    choices = payload.get("choices")
    if not isinstance(choices, list) or not choices:
        raise InvalidResponseError()
    choice = choices[0] if isinstance(choices[0], dict) else {}
    message = choice.get("message") if isinstance(choice.get("message"), dict) else {}

    for key in ("content", "reasoning_content", "reasoning"):
        value = message.get(key)
        if isinstance(value, str) and value.strip():
            return value

    parts = message.get("content")
    if isinstance(parts, list):
        texts = [
            part.get("text", "")
            for part in parts
            if isinstance(part, dict) and isinstance(part.get("text"), str)
        ]
        joined = "".join(texts).strip()
        if joined:
            return joined

    # Safe diagnostic: shape only, never the key or the response body.
    logger.warning(
        "proveedor sin texto util: finish_reason=%s, message_keys=%s, keys=%s",
        choice.get("finish_reason"),
        sorted(message.keys()),
        sorted(payload.keys()),
    )
    raise InvalidResponseError()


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

        def operation(corrective_hint: str | None) -> Drawing:
            return self._generate_once(prompt, api_key, size, corrective_hint)

        return run_with_retries(operation)

    def _generate_once(
        self, prompt: str, api_key: str, size: int | None, corrective_hint: str | None
    ) -> Drawing:
        messages: list[dict[str, str]] = [
            {"role": "system", "content": build_system_prompt(size)},
            {"role": "user", "content": prompt},
        ]
        if corrective_hint:
            messages.append({"role": "user", "content": corrective_hint})
        try:
            response = self._client.post(
                f"{self.base_url}/chat/completions",
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": self.model,
                    "messages": messages,
                    "response_format": {"type": "json_object"},
                    "temperature": 1.0,
                    "max_tokens": 8192,
                },
            )
        except httpx.HTTPError:
            raise GeminiConnectionError() from None

        if response.status_code >= 400:
            raise map_http_error(response.status_code, response.text, response.headers)

        if len(response.content) > settings.max_provider_response_bytes:
            raise InvalidResponseError()

        try:
            payload = response.json()
        except (ValueError, TypeError):
            raise InvalidResponseError() from None

        return parse_drawing_text(_extract_response_text(payload), expected_size=size)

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
        messages: list[dict[str, str]] = [
            {"role": "system", "content": PATCH_SYSTEM_PROMPT},
            {"role": "user", "content": instruction},
        ]
        if corrective_hint:
            messages.append({"role": "user", "content": corrective_hint})
        try:
            response = self._client.post(
                f"{self.base_url}/chat/completions",
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": self.model,
                    "messages": messages,
                    "response_format": {"type": "json_object"},
                    "temperature": 1.0,
                    "max_tokens": 8192,
                },
            )
        except httpx.HTTPError:
            raise GeminiConnectionError() from None

        if response.status_code >= 400:
            raise map_http_error(response.status_code, response.text, response.headers)

        if len(response.content) > settings.max_provider_response_bytes:
            raise InvalidResponseError()

        try:
            payload = response.json()
        except (ValueError, TypeError):
            raise InvalidResponseError() from None

        return parse_patch_text(
            _extract_response_text(payload), base=base, expected_size=size
        )
