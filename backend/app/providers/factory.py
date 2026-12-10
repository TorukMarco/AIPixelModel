"""Selects the configured provider adapter or resolves one per request."""

from __future__ import annotations

from app.core.config import settings
from app.core.errors import ConfigurationError, InvalidApiKeyError
from app.providers.anthropic import AnthropicGenerator
from app.providers.base import DrawingGenerator
from app.providers.gemini import GeminiDrawingGenerator
from app.providers.openai_compatible import OpenAICompatibleGenerator

DEFAULT_OPENAI_MODEL = "gpt-4o-mini"
DEFAULT_OPENROUTER_MODEL = "openai/gpt-4o-mini"
DEFAULT_GROQ_MODEL = "llama-3.3-70b-versatile"
DEFAULT_ANTHROPIC_MODEL = "claude-3-5-haiku-latest"


def infer_provider_from_key(api_key: str) -> str | None:
    """Infer a well-known provider from an API key prefix without storing the key."""
    key = api_key.strip()
    if key.startswith("AIza"):
        return "gemini"
    if key.startswith("sk-ant-"):
        return "anthropic"
    if key.startswith("sk-or-"):
        return "openrouter"
    if key.startswith("gsk_"):
        return "groq"
    if key.startswith("sk-"):
        return "openai"
    return None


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


def resolve_generator(
    base: DrawingGenerator,
    api_key: str,
    provider: str | None = None,
    model: str | None = None,
) -> DrawingGenerator:
    """Resolve the generator for a single request while preserving injected fakes."""
    if not isinstance(
        base, (GeminiDrawingGenerator, OpenAICompatibleGenerator, AnthropicGenerator)
    ):
        return base

    requested_model = model.strip() if isinstance(model, str) and model.strip() else None
    requested_provider = (
        provider.strip().lower()
        if isinstance(provider, str) and provider.strip()
        else None
    )

    if requested_provider is None and requested_model is None:
        inferred = infer_provider_from_key(api_key)
        if inferred is None:
            if isinstance(base, OpenAICompatibleGenerator) and not base.model:
                raise InvalidApiKeyError(
                    "La API key no coincide con un proveedor reconocido (Gemini, OpenAI, OpenRouter, Groq o Anthropic)."
                )
            return base
        target = inferred
    elif requested_provider in (None, "auto"):
        inferred = infer_provider_from_key(api_key)
        if inferred is None and isinstance(base, OpenAICompatibleGenerator) and not base.model:
            raise InvalidApiKeyError(
                "La API key no coincide con un proveedor reconocido (Gemini, OpenAI, OpenRouter, Groq o Anthropic)."
            )
        target = inferred or settings.ai_provider
    else:
        target = requested_provider

    if target == "gemini":
        return GeminiDrawingGenerator(model=requested_model or settings.gemini_model)

    if target == "anthropic":
        return AnthropicGenerator(
            model=requested_model or settings.ai_model or DEFAULT_ANTHROPIC_MODEL,
            base_url=settings.anthropic_base_url,
        )

    if target == "openrouter":
        env_model = (
            settings.ai_model
            if "openrouter.ai" in settings.openai_base_url
            else None
        )
        return OpenAICompatibleGenerator(
            model=requested_model or env_model or settings.ai_model or DEFAULT_OPENROUTER_MODEL,
            base_url="https://openrouter.ai/api/v1",
        )

    if target == "openai":
        env_model = (
            settings.ai_model
            if "api.openai.com" in settings.openai_base_url
            else None
        )
        return OpenAICompatibleGenerator(
            model=requested_model or env_model or DEFAULT_OPENAI_MODEL,
            base_url="https://api.openai.com/v1",
        )

    if target == "groq":
        env_model = (
            settings.ai_model
            if "groq.com" in settings.openai_base_url
            else None
        )
        return OpenAICompatibleGenerator(
            model=requested_model or env_model or DEFAULT_GROQ_MODEL,
            base_url="https://api.groq.com/openai/v1",
        )

    if target == "openai-compatible":
        return OpenAICompatibleGenerator(
            model=requested_model or settings.ai_model,
            base_url=settings.openai_base_url,
        )

    raise ConfigurationError(
        "Proveedor no reconocido. Usa auto, gemini, openai, openrouter, groq, anthropic o openai-compatible."
    )
