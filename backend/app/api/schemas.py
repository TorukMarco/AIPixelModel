"""Request and response schemas for the public API."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.config import settings


class GenerateRequest(BaseModel):
    # A client cannot inject a provider, model, URL or other internal setting.
    model_config = ConfigDict(extra="forbid")

    # Optional: in demo mode the server key is used; in local mode it may also
    # come from a provider-specific environment variable.
    api_key: str | None = Field(default=None, max_length=settings.max_api_key_chars)
    prompt: str = Field(min_length=1, max_length=settings.max_prompt_chars)
    # Optional in 0.2: when present, the generated drawing must match it exactly.
    size: Literal[16, 32, 64] | None = None

    @field_validator("api_key", "prompt", mode="before")
    @classmethod
    def _strip(cls, value: object) -> object:
        # Strip before length validation so whitespace-only values are rejected.
        return value.strip() if isinstance(value, str) else value


class ModifyRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    api_key: str | None = Field(default=None, max_length=settings.max_api_key_chars)
    prompt: str = Field(min_length=1, max_length=settings.max_prompt_chars)
    drawing: dict[str, Any]
    image_base64: str = Field(min_length=1, max_length=settings.max_image_base64_chars)
    manual_edits: list[dict[str, Any]] = Field(
        default_factory=list, max_length=200
    )
    size: Literal[16, 32, 64] | None = None

    @field_validator("api_key", "prompt", mode="before")
    @classmethod
    def _strip(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value


class ModifyResponse(BaseModel):
    width: int
    height: int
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
