"""Selects the configured provider adapter for the API dependency."""

from __future__ import annotations

from app.core.config import settings
from app.core.errors import ConfigurationError
from app.providers.anthropic import AnthropicGenerator
from app.providers.base import DrawingGenerator
from app.providers.capabilities import validate_model_selection
from app.providers.gemini import GeminiDrawingGenerator
from app.providers.openai_compatible import OpenAICompatibleGenerator


def effective_provider(demo: bool = False) -> tuple[str, str]:
    """Return the provider and base URL actually used for a request."""
    if demo:
        provider = getattr(settings, "demo_provider", None) or settings.ai_provider
    else:
        provider = settings.ai_provider

    if provider == "openai-compatible":
        base_url = (
            getattr(settings, "demo_base_url", None)
            if demo and getattr(settings, "demo_base_url", None)
            else settings.openai_base_url
        )
    elif provider == "anthropic":
        base_url = settings.anthropic_base_url
    else:
        base_url = ""
    return provider, base_url


def get_generator(
    provider: str | None = None,
    model: str | None = None,
    base_url: str | None = None,
) -> DrawingGenerator:
    """Build the configured adapter.

    ``provider``, ``model`` and ``base_url`` allow the public demo to use its
    own private configuration without changing the local/production settings.
    """
    demo = bool(getattr(settings, "demo_mode", False)) and provider is None
    if demo:
        provider, demo_url = effective_provider(demo=True)
        if base_url is None and demo_url:
            base_url = demo_url
        if model is None:
            model = getattr(settings, "demo_model", None)

    selected = provider or settings.ai_provider
    selected_model = model if model is not None else getattr(settings, "ai_model", None)

    if selected == "gemini":
        if model is None:
            selected_model = (
                getattr(settings, "demo_model", None)
                if demo
                else getattr(settings, "gemini_model", None)
            )
            selected_model = selected_model or getattr(settings, "gemini_model", None)
        if selected_model:
            validate_model_selection(selected, selected_model)
        return GeminiDrawingGenerator(model=selected_model)

    if selected == "openai-compatible":
        selected_url = base_url or getattr(settings, "openai_base_url", "")
        if selected_model:
            validate_model_selection(selected, selected_model, selected_url)
        return OpenAICompatibleGenerator(model=selected_model, base_url=selected_url)

    if selected == "anthropic":
        selected_url = base_url or getattr(settings, "anthropic_base_url", "")
        if selected_model:
            validate_model_selection(selected, selected_model, selected_url)
        return AnthropicGenerator(model=selected_model, base_url=selected_url)

    raise ConfigurationError(
        "AI_PROVIDER no reconocido. Usa gemini, openai-compatible o anthropic."
    )
