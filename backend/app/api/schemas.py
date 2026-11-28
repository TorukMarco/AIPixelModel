"""Request and response schemas for the public API."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field, field_validator

from app.core.config import settings


class GenerateRequest(BaseModel):
    api_key: str = Field(min_length=1, max_length=settings.max_api_key_chars)
    prompt: str = Field(min_length=1, max_length=settings.max_prompt_chars)

    @field_validator("api_key", "prompt", mode="before")
    @classmethod
    def _strip(cls, value: object) -> object:
        # Strip before length validation so whitespace-only values are rejected.
        return value.strip() if isinstance(value, str) else value


class ErrorBody(BaseModel):
    code: str
    message: str


class ErrorResponse(BaseModel):
    error: ErrorBody


class GenerateResponse(BaseModel):
    width: int
    height: int
    commands: list[dict[str, Any]]
    image_base64: str
    mime_type: str = "image/png"
    filename: str


class HealthResponse(BaseModel):
    status: str
