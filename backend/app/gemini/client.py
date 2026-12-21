"""Gemini adapter using the official google-genai SDK."""

from __future__ import annotations

from typing import Any

from google import genai
from google.genai import errors as genai_errors
from google.genai import types
from pydantic import BaseModel

from app.commands.models import Drawing
from app.commands.validator import validate_drawing, validate_patch
from app.core.config import settings
from app.core.errors import (
    GeminiConnectionError,
    InvalidApiKeyError,
    InvalidResponseError,
    ModelUnavailableError,
    ProviderQuotaError,
    QuotaExceededError,
)
from app.gemini.prompts import (
    PATCH_SYSTEM_PROMPT,
    build_patch_context,
    build_patch_user_prompt,
    build_system_prompt,
)
from app.gemini.schema import DRAWING_JSON_SCHEMA, PATCH_JSON_SCHEMA
from app.providers.base import DrawingGenerator
from app.providers.normalization import normalize_payload
from app.providers.parsing import parse_drawing_text, parse_patch_text
from app.providers.retry import run_with_retries

__all__ = [
    "DrawingGenerator",
    "GeminiDrawingGenerator",
    "_translate_error",
]


def _translate_error(exc: Exception) -> Exception:
    """Map SDK errors to safe, user-facing Spanish errors (never echo the key)."""
    if isinstance(exc, genai_errors.APIError):
        code = getattr(exc, "code", None)
        message = str(getattr(exc, "message", "")).lower()
        quota_markers = ("quota", "credit", "budget", "limit_source", "spending")
        if code == 402 or (code == 403 and any(marker in message for marker in quota_markers)):
            return ProviderQuotaError()
        if (
            code in (401, 403)
            or "api key" in message
            or "api_key" in message
            or "api-key" in message
            or "permission denied" in message
            or "unauthorized" in message
        ):
            return InvalidApiKeyError()
        if code == 429 or "quota" in message or "rate limit" in message or "rate_limit" in message:
            return QuotaExceededError()
        if code == 404 or "not found" in message or "does not exist" in message or "unknown model" in message:
            return ModelUnavailableError()
        if code == 400:
            if "model" in message:
                return ModelUnavailableError()
            return InvalidResponseError(
                "El proveedor rechazó la petición por formato o parámetros no soportados."
            )
    return GeminiConnectionError()


def _coerce_parsed_dict(parsed: Any) -> dict[str, Any] | None:
    if isinstance(parsed, dict):
        return parsed
    if isinstance(parsed, BaseModel):
        return parsed.model_dump(mode="json")
    return None


class GeminiDrawingGenerator:
    """Requests structured drawing commands from Gemini for a single call."""

    def __init__(self, model: str | None = None) -> None:
        self.model = model or settings.gemini_model

    def generate(self, prompt: str, api_key: str, size: int | None = None) -> Drawing:
        def operation(corrective_hint: str | None) -> Drawing:
            contents = prompt if not corrective_hint else f"{prompt}\n\n{corrective_hint}"
            try:
                # A fresh client per request: the key is used only for this call
                # and is never stored on disk, in a database, or in module state.
                client = genai.Client(api_key=api_key)
                response: Any = client.models.generate_content(
                    model=self.model,
                    contents=contents,
                    config=types.GenerateContentConfig(
                        system_instruction=build_system_prompt(size),
                        response_mime_type="application/json",
                        response_json_schema=DRAWING_JSON_SCHEMA,
                        temperature=1.0,
                        max_output_tokens=8192,
                    ),
                )
            except Exception as exc:  # noqa: BLE001 - SDK errors vary by version
                raise _translate_error(exc) from None

            parsed = getattr(response, "parsed", None)
            if parsed is not None:
                if isinstance(parsed, str):
                    return parse_drawing_text(parsed, expected_size=size)
                coerced = _coerce_parsed_dict(parsed)
                if coerced is not None:
                    return validate_drawing(
                        normalize_payload(coerced), expected_size=size
                    )
                text = getattr(response, "text", None)
                if isinstance(text, str) and text.strip():
                    return parse_drawing_text(text, expected_size=size)
                raise InvalidResponseError()
            return parse_drawing_text(getattr(response, "text", None), expected_size=size)

        return run_with_retries(operation)

    def generate_patch(
        self,
        prompt: str,
        api_key: str,
        base: Drawing,
        manual_edits: list[dict[str, Any]],
        size: int | None = None,
    ) -> Drawing:
        instruction = build_patch_user_prompt(
            prompt, build_patch_context(base, manual_edits), size
        )

        def operation(corrective_hint: str | None) -> Drawing:
            contents = (
                instruction if not corrective_hint else f"{instruction}\n\n{corrective_hint}"
            )
            try:
                client = genai.Client(api_key=api_key)
                response: Any = client.models.generate_content(
                    model=self.model,
                    contents=contents,
                    config=types.GenerateContentConfig(
                        system_instruction=PATCH_SYSTEM_PROMPT,
                        response_mime_type="application/json",
                        response_json_schema=PATCH_JSON_SCHEMA,
                        temperature=1.0,
                        max_output_tokens=8192,
                    ),
                )
            except Exception as exc:  # noqa: BLE001
                raise _translate_error(exc) from None

            parsed = getattr(response, "parsed", None)
            if parsed is not None:
                if isinstance(parsed, str):
                    return parse_patch_text(parsed, base=base, expected_size=size)
                coerced = _coerce_parsed_dict(parsed)
                if coerced is not None:
                    return validate_patch(
                        normalize_payload(coerced), base=base, expected_size=size
                    )
                text = getattr(response, "text", None)
                if isinstance(text, str) and text.strip():
                    return parse_patch_text(text, base=base, expected_size=size)
                raise InvalidResponseError()
            return parse_patch_text(
                getattr(response, "text", None), base=base, expected_size=size
            )

        return run_with_retries(operation)


# NOTE (0.4-G): removed legacy `get_generator`; use
# `app.providers.factory.get_generator`. `DrawingGenerator` remains re-exported.
