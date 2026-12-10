"""Strict models for reusable visual patterns (Pattern Engine)."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import Field, field_validator

from app.commands.models import Command, Palette, StrictModel
from app.core.config import settings
from app.pattern_engine.search import normalize

PatternCategory = Literal[
    "silhouette",
    "character",
    "head_face",
    "eyes_expression",
    "limbs",
    "object",
    "weapon_tool",
    "vegetation",
    "terrain",
    "texture",
    "shading_lighting",
    "palette",
    "cluster",
]

PatternOrigin = Literal["manual", "imported", "extracted", "generated"]

PATTERN_ID_PATTERN = r"^[a-z0-9][a-z0-9_-]{0,63}$"


class PatternStructure(StrictModel):
    """A drawing fragment on its own logical grid (16, 32 or 64)."""

    size: Literal[16, 32, 64]
    commands: Annotated[list[Command], Field(min_length=1, max_length=settings.max_commands)]


class Pattern(StrictModel):
    """A reusable, classified visual pattern with provenance metadata."""

    id: Annotated[str, Field(min_length=1, max_length=64, pattern=PATTERN_ID_PATTERN)]
    category: PatternCategory
    resolutions: Annotated[list[Literal[16, 32, 64]], Field(min_length=1, max_length=3)]
    palette: Palette | None = None
    structure: PatternStructure
    tags: Annotated[list[str], Field(min_length=1, max_length=16)]
    version: Annotated[int, Field(ge=1, le=9999)] = 1
    origin: PatternOrigin
    quality_estimated: Annotated[int, Field(ge=0, le=100)]

    @field_validator("tags")
    @classmethod
    def _normalize_tags(cls, value: list[str]) -> list[str]:
        seen: set[str] = set()
        result: list[str] = []
        for raw in value:
            tag = raw.strip().lower()
            if not tag or len(tag) > 32:
                raise ValueError("Etiqueta inválida: vacía o con más de 32 caracteres.")
            key = normalize(tag)
            if key not in seen:
                seen.add(key)
                result.append(tag)
        return result

    @field_validator("resolutions")
    @classmethod
    def _unique_resolutions(cls, value: list[int]) -> list[int]:
        return list(dict.fromkeys(value))


class Placement(StrictModel):
    """Offset in target pixels where a pattern fragment is stamped."""

    x: Annotated[int, Field(ge=0, le=63)] = 0
    y: Annotated[int, Field(ge=0, le=63)] = 0
