"""Strict, typed schema for the drawing command language.

The six MVP command types are preserved. Version 0.2 adds outlines, ellipses
and pixel clusters. Unknown fields and unknown command types are still rejected
by Pydantic before anything is drawn.
"""

from __future__ import annotations

from typing import Annotated, Literal, Union

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.core.config import settings

HexColor = Annotated[str, Field(pattern=r"^#[0-9A-Fa-f]{6}$")]
Coordinate = Annotated[int, Field(ge=0, le=63)]
PositiveSize = Annotated[int, Field(ge=1, le=64)]
Point = Annotated[list[Coordinate], Field(min_length=2, max_length=2)]
Palette = Annotated[list[HexColor], Field(min_length=1, max_length=16)]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class PixelCommand(StrictModel):
    """Draw one pixel."""

    type: Literal["pixel"]
    x: Coordinate
    y: Coordinate
    color: HexColor


class LineCommand(StrictModel):
    """Draw a one-pixel-wide straight line between two points."""

    type: Literal["line"]
    x1: Coordinate
    y1: Coordinate
    x2: Coordinate
    y2: Coordinate
    color: HexColor


class RectCommand(StrictModel):
    """Draw a filled rectangle from (x, y) with the given size."""

    type: Literal["rect"]
    x: Coordinate
    y: Coordinate
    width: PositiveSize
    height: PositiveSize
    color: HexColor


class RectOutlineCommand(StrictModel):
    """Draw a rectangle outline from (x, y) with the given size."""

    type: Literal["rect_outline"]
    x: Coordinate
    y: Coordinate
    width: PositiveSize
    height: PositiveSize
    color: HexColor


class CircleCommand(StrictModel):
    """Draw a filled circle centred at (x, y)."""

    type: Literal["circle"]
    x: Coordinate
    y: Coordinate
    radius: PositiveSize
    color: HexColor


class EllipseCommand(StrictModel):
    """Draw a filled ellipse centred at (x, y)."""

    type: Literal["ellipse"]
    x: Coordinate
    y: Coordinate
    radius_x: PositiveSize
    radius_y: PositiveSize
    color: HexColor


class EllipseOutlineCommand(StrictModel):
    """Draw an ellipse outline centred at (x, y)."""

    type: Literal["ellipse_outline"]
    x: Coordinate
    y: Coordinate
    radius_x: PositiveSize
    radius_y: PositiveSize
    color: HexColor


class PolygonCommand(StrictModel):
    """Draw a filled polygon from an ordered list of integer points."""

    type: Literal["polygon"]
    points: Annotated[
        list[Point], Field(min_length=3, max_length=settings.max_polygon_points)
    ]
    color: HexColor


class PolygonOutlineCommand(StrictModel):
    """Draw a polygon outline from an ordered list of integer points."""

    type: Literal["polygon_outline"]
    points: Annotated[
        list[Point], Field(min_length=3, max_length=settings.max_polygon_points)
    ]
    color: HexColor


class ClusterCommand(StrictModel):
    """Draw an intentional group of individual pixels with one color."""

    type: Literal["cluster"]
    points: Annotated[
        list[Point], Field(min_length=1, max_length=settings.max_cluster_points)
    ]
    color: HexColor


class FillCommand(StrictModel):
    """Flood-fill the 4-connected region containing (x, y)."""

    type: Literal["fill"]
    x: Coordinate
    y: Coordinate
    color: HexColor


Command = Annotated[
    Union[
        PixelCommand,
        LineCommand,
        RectCommand,
        RectOutlineCommand,
        CircleCommand,
        EllipseCommand,
        EllipseOutlineCommand,
        PolygonCommand,
        PolygonOutlineCommand,
        ClusterCommand,
        FillCommand,
    ],
    Field(discriminator="type"),
]


class ArtDirection(StrictModel):
    """Artistic intent chosen by the model before emitting commands."""

    resource_type: str | None = None
    silhouette: str | None = None
    proportions: str | None = None
    composition: str | None = None
    materials: str | None = None
    lighting: str | None = None
    shadows: str | None = None
    details: str | None = None


class PatchPayload(StrictModel):
    """A localized modification: only commands to apply over the current image."""

    palette: Palette | None = None
    commands: Annotated[list[Command], Field(min_length=1, max_length=settings.max_commands)]


class Drawing(StrictModel):
    """Complete drawing program returned by the provider."""

    width: Annotated[int, Field(ge=16, le=64)]
    height: Annotated[int, Field(ge=16, le=64)]
    background: HexColor | None = None
    palette: Palette | None = None
    art_direction: ArtDirection | None = None
    commands: Annotated[list[Command], Field(min_length=1, max_length=settings.max_commands)]

    @model_validator(mode="after")
    def _check_canvas(self) -> Drawing:
        if self.width != self.height or self.width not in settings.allowed_sizes:
            raise ValueError("El lienzo debe ser de 16x16, 32x32 o 64x64 píxeles.")
        return self
