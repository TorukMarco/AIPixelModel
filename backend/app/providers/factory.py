"""Selects the configured provider adapter for the API dependency."""

from __future__ import annotations

from app.core.config import settings
from app.core.errors import ConfigurationError
from app.providers.anthropic import AnthropicGenerator
from app.providers.base import DrawingGenerator
from app.providers.gemini import GeminiDrawingGenerator
from app.providers.openai_compatible import OpenAICompatibleGenerator


def get_generator() -> DrawingGenerator:
    provider = settings.ai_provider

    if provider == "gemini":
        return GeminiDrawingGenerator()
    if provider == "openai-compatible":
        return OpenAICompatibleGenerator()
    if provider == "anthropic":
        return AnthropicGenerator()

    raise ConfigurationError(
        "AI_PROVIDER no reconocido. Usa gemini, openai-compatible o anthropic."
    )
