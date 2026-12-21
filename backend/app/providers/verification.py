"""Verify an API key with a minimal TEXT request (never an image).

Deliberately separate from generation: no drawing prompt, no DSL, no renderer
— just enough traffic to know whether the key authenticates. The key is used
for this single call and is never stored, logged, or echoed back.
"""

from __future__ import annotations

from typing import Any, Protocol

import httpx
from google import genai
from google.genai import types
from pydantic import BaseModel

from app.core.config import settings
from app.core.errors import (
    ConfigurationError,
    GeminiConnectionError,
    InvalidApiKeyError,
    ModelUnavailableError,
    QuotaExceededError,
)
from app.gemini.client import GeminiDrawingGenerator, _translate_error
from app.providers.anthropic import AnthropicGenerator
from app.providers.errors import map_http_error
from app.providers.factory import get_generator, resolve_generator
from app.providers.openai_compatible import OpenAICompatibleGenerator

VERIFY_TEXT = "Responde únicamente con: ok"


class KeyVerification(BaseModel):
    """Result of a key check: honest about what was (not) proven."""

    valid: bool
    provider: str
    model: str
    message: str


class KeyVerifier(Protocol):
    def __call__(
        self, api_key: str, provider: str | None = None, model: str | None = None
    ) -> KeyVerification: ...


def _provider_name(generator: object) -> str:
    if isinstance(generator, GeminiDrawingGenerator):
        return "gemini"
    if isinstance(generator, AnthropicGenerator):
        return "anthropic"
    if isinstance(generator, OpenAICompatibleGenerator):
        url = generator.base_url
        if "openrouter.ai" in url:
            return "openrouter"
        if "groq.com" in url:
            return "groq"
        if "api.openai.com" in url:
            return "openai"
        return "openai-compatible"
    return "desconocido"


def _post(url: str, headers: dict[str, str], body: dict[str, Any], client: httpx.Client | None) -> httpx.Response:
    try:
        if client is not None:
            return client.post(url, headers=headers, json=body)
        with httpx.Client(timeout=settings.provider_timeout_seconds) as fresh:
            return fresh.post(url, headers=headers, json=body)
    except httpx.HTTPError:
        raise GeminiConnectionError() from None


def _require_model(model: str | None) -> None:
    if not model:
        raise ConfigurationError(
            "Falta AI_MODEL. Configura el ID exacto del modelo de texto a utilizar."
        )


def _verify_gemini(generator: GeminiDrawingGenerator, api_key: str) -> None:
    """One tiny text completion: proves auth without generating an image."""
    try:
        client = genai.Client(api_key=api_key)
        client.models.generate_content(
            model=generator.model,
            contents=VERIFY_TEXT,
            config=types.GenerateContentConfig(
                max_output_tokens=8,
                temperature=0.0,
            ),
        )
    except Exception as exc:  # noqa: BLE001 - SDK errors vary by version
        raise _translate_error(exc) from None


def _verify_anthropic(
    generator: AnthropicGenerator, api_key: str, client: httpx.Client | None = None
) -> None:
    _require_model(generator.model)
    response = _post(
        f"{generator.base_url}/messages",
        headers={
            "x-api-key": api_key,
            "anthropic-version": "2023-06-01",
            "Content-Type": "application/json",
        },
        body={
            "model": generator.model,
            "max_tokens": 8,
            "messages": [{"role": "user", "content": VERIFY_TEXT}],
        },
        client=client,
    )
    if response.status_code >= 400:
        raise map_http_error(response.status_code, response.text)


def _verify_openai_compatible(
    generator: OpenAICompatibleGenerator,
    api_key: str,
    client: httpx.Client | None = None,
) -> None:
    _require_model(generator.model)
    response = _post(
        f"{generator.base_url}/chat/completions",
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        body={
            "model": generator.model,
            "messages": [{"role": "user", "content": VERIFY_TEXT}],
        },
        client=client,
    )
    if response.status_code >= 400:
        raise map_http_error(response.status_code, response.text)


def verify_api_key(
    api_key: str,
    provider: str | None = None,
    model: str | None = None,
    client: httpx.Client | None = None,
) -> KeyVerification:
    """Resolve the provider like /api/generate, then check auth with text.

    Mapping rules (honest by design):
    - 2xx -> valid: true.
    - 401/403 (or provider "invalid key" wording) -> valid: false.
    - 429 quota or unknown model -> valid: true (auth already passed).
    - connection/response/config errors propagate: we cannot claim anything.
    """
    display_provider = provider or "auto"
    try:
        generator = resolve_generator(get_generator(), api_key, provider=provider, model=model)
    except InvalidApiKeyError as exc:
        return KeyVerification(
            valid=False,
            provider=display_provider,
            model=model or "",
            message=exc.message,
        )

    name = _provider_name(generator)
    resolved_model = getattr(generator, "model", None) or ""
    try:
        if isinstance(generator, GeminiDrawingGenerator):
            _verify_gemini(generator, api_key)
        elif isinstance(generator, AnthropicGenerator):
            _verify_anthropic(generator, api_key, client=client)
        else:
            _verify_openai_compatible(generator, api_key, client=client)
    except InvalidApiKeyError as exc:
        return KeyVerification(
            valid=False, provider=name, model=resolved_model, message=exc.message
        )
    except QuotaExceededError:
        return KeyVerification(
            valid=True,
            provider=name,
            model=resolved_model,
            message="La clave es válida, pero la cuota está agotada.",
        )
    except ModelUnavailableError:
        return KeyVerification(
            valid=True,
            provider=name,
            model=resolved_model,
            message="La clave es válida, pero el modelo solicitado no está disponible.",
        )

    return KeyVerification(
        valid=True,
        provider=name,
        model=resolved_model,
        message="Clave verificada correctamente.",
    )
