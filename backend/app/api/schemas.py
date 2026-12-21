"""Request and response schemas for the public API."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.commands.models import Drawing
from app.core.config import settings
from app.learning_engine.models import LearningEvent, LearningInputSource
from app.pattern_engine.models import PATTERN_ID_PATTERN, Pattern, PatternCategory

ProviderChoice = Literal[
    "auto",
    "gemini",
    "openai",
    "openrouter",
    "groq",
    "anthropic",
    "openai-compatible",
]


class GenerateRequest(BaseModel):
    # A client cannot inject a provider, model, URL or other internal setting.
    model_config = ConfigDict(extra="forbid")

    # Optional in demo mode (the server key is used) and with the opt-in
    # local fallback; otherwise it is required by the validator below.
    api_key: str = Field(default="", max_length=settings.max_api_key_chars)
    prompt: str = Field(min_length=1, max_length=settings.max_prompt_chars)
    # Optional in 0.2: when present, the generated drawing must match it exactly.
    size: Literal[16, 32, 64] | None = None
    provider: ProviderChoice | None = None
    model: str | None = Field(default=None, max_length=120)
    # Opt-in local fallback (FASE 2): compose from the pattern library only
    # when the provider fails. Default keeps the exact 0.2 behaviour.
    fallback: Literal["none", "local"] = "none"

    @field_validator("api_key", "prompt", mode="before")
    @classmethod
    def _strip(cls, value: object) -> object:
        # Strip before length validation so whitespace-only values are rejected.
        return value.strip() if isinstance(value, str) else value

    @field_validator("model", mode="before")
    @classmethod
    def _strip_optional_model(cls, value: object) -> object:
        if isinstance(value, str):
            cleaned = value.strip()
            return cleaned or None
        return value

    # The key requirement (0.2 contract) is enforced in the generate route,
    # where demo mode and a configured server key are both visible.


class ModifyRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    api_key: str | None = Field(default=None, max_length=settings.max_api_key_chars)
    prompt: str = Field(min_length=1, max_length=settings.max_prompt_chars)
    drawing: dict[str, Any]
    image_base64: str = Field(min_length=1, max_length=settings.max_image_base64_chars)
    manual_edits: list[dict[str, Any]] = Field(
        default_factory=list, max_length=settings.max_manual_edits
    )
    size: Literal[16, 32, 64] | None = None
    provider: ProviderChoice | None = None
    model: str | None = Field(default=None, max_length=120)

    @field_validator("api_key", "prompt", mode="before")
    @classmethod
    def _strip(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @field_validator("model", mode="before")
    @classmethod
    def _strip_optional_model(cls, value: object) -> object:
        if isinstance(value, str):
            cleaned = value.strip()
            return cleaned or None
        return value

    @field_validator("manual_edits")
    @classmethod
    def _validate_manual_edits(
        cls, value: list[dict[str, Any]]
    ) -> list[dict[str, Any]]:
        for entry in value:
            if len(entry) > 10:
                raise ValueError("Entrada de manual_edits demasiado compleja.")
            for item_key, item_val in entry.items():
                if not isinstance(item_key, str) or len(item_key) > 32:
                    raise ValueError("Clave de manual_edits inválida.")
                if isinstance(item_val, str):
                    if len(item_val) > settings.max_manual_edit_detail_chars:
                        raise ValueError("Detalle de manual_edits demasiado largo.")
                elif item_val is not None and not isinstance(item_val, (int, float, bool)):
                    raise ValueError("Valor de manual_edits no permitido.")
        return value


class ModifyResponse(BaseModel):
    width: int
    height: int
    palette: list[str] | None = None
    applied_commands: list[dict[str, Any]]
    image_base64: str
    mime_type: str = "image/png"
    filename: str
    remaining: int | None = None
    demo_mode: bool = False


class ErrorBody(BaseModel):
    code: str
    message: str


class ErrorResponse(BaseModel):
    error: ErrorBody


class GenerateResponse(BaseModel):
    width: int
    height: int
    background: str | None = None
    palette: list[str] | None = None
    art_direction: dict[str, Any] | None = None
    commands: list[dict[str, Any]]
    image_base64: str
    mime_type: str = "image/png"
    filename: str
    remaining: int | None = None
    demo_mode: bool = False


class HealthResponse(BaseModel):
    status: str


class ReadyResponse(BaseModel):
    status: Literal["ready", "unavailable"]


class ConfigResponse(BaseModel):
    """Public configuration: no credential values are ever included."""

    mode: Literal["demo", "local"]
    provider: str
    model: str | None
    model_available: bool
    model_message: str
    server_key_configured: bool
    demo_available: bool
    guest_limit: int
    remaining: int | None = None
    provider_available: bool = True


class ComposeItem(BaseModel):
    id: str = Field(min_length=1, max_length=64)
    x: int | None = Field(default=None, ge=0, le=63)
    y: int | None = Field(default=None, ge=0, le=63)


class ComposeRequest(BaseModel):
    patterns: list[ComposeItem] = Field(min_length=1, max_length=32)
    size: Literal[16, 32, 64]


class ExtractRequest(BaseModel):
    """Turn an existing drawing into a candidate pattern (FASE 3)."""

    drawing: Drawing
    id: str = Field(min_length=1, max_length=64, pattern=PATTERN_ID_PATTERN)
    category: PatternCategory
    tags: list[str] = Field(min_length=1, max_length=16)
    source: LearningInputSource = "reference"
    notes: str | None = Field(default=None, max_length=500)

    @field_validator("notes", mode="before")
    @classmethod
    def _strip_notes(cls, value: object) -> object:
        if isinstance(value, str):
            stripped = value.strip()
            return stripped or None
        return value


class ExtractResponse(BaseModel):
    pattern: Pattern
    event: LearningEvent


class PatternSaved(Pattern):
    """Pattern echoed on save plus advisory quality warnings (FASE 7B).

    Warnings are diagnostic only: they never block a save. GET responses keep
    returning the plain Pattern shape, so the extra field is exclusive to the
    save response.
    """

    quality_warnings: list[str] = Field(default_factory=list)


class RateRequest(BaseModel):
    """Accept or reject a stored pattern; rejection keeps a copy in the log."""

    status: Literal["accepted", "rejected"]
    notes: str | None = Field(default=None, max_length=500)

    @field_validator("notes", mode="before")
    @classmethod
    def _strip_notes(cls, value: object) -> object:
        if isinstance(value, str):
            stripped = value.strip()
            return stripped or None
        return value


class VerifyKeyRequest(BaseModel):
    """Check an API key with a minimal text request (FASE 4, never an image)."""

    api_key: str = Field(min_length=1, max_length=settings.max_api_key_chars)
    provider: ProviderChoice | None = None
    model: str | None = Field(default=None, max_length=120)

    @field_validator("api_key", mode="before")
    @classmethod
    def _strip(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @field_validator("model", mode="before")
    @classmethod
    def _strip_optional_model(cls, value: object) -> object:
        if isinstance(value, str):
            cleaned = value.strip()
            return cleaned or None
        return value


class FromTextRequest(BaseModel):
    """Compose a drawing from text against the local pattern library."""

    prompt: str = Field(min_length=1, max_length=settings.max_prompt_chars)
    size: Literal[16, 32, 64] = 32
    max_patterns: int = Field(default=3, ge=1, le=8)

    @field_validator("prompt", mode="before")
    @classmethod
    def _strip(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value
