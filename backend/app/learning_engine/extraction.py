"""Turn an existing drawing into a reusable Pattern (origin: extracted).

Extraction never assumes quality: the resulting pattern starts with
quality_estimated = 0 and a `pending` learning event, so it only becomes
first-class after an explicit accepted/rejected rating.
"""

from __future__ import annotations

from app.commands.models import Drawing, Palette
from app.pattern_engine.models import Pattern, PatternCategory, PatternStructure


def extract_pattern(
    drawing: Drawing,
    pattern_id: str,
    category: PatternCategory,
    tags: list[str],
    palette: Palette | None = None,
) -> Pattern:
    """Build an unvalidated Pattern from a drawing already accepted by 0.2."""
    return Pattern(
        id=pattern_id,
        category=category,
        resolutions=[drawing.width],
        palette=palette if palette is not None else drawing.palette,
        structure=PatternStructure(
            size=drawing.width,
            commands=list(drawing.commands),
        ),
        tags=tags,
        origin="extracted",
        quality_estimated=0,
    )
