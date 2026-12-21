"""Validation tests for the drawing command language."""

from __future__ import annotations

import pytest

from app.commands.models import Drawing
from app.commands.validator import validate_drawing, validate_drawing_context, validate_patch
from app.core.errors import AppError, CommandValidationError
from tests.conftest import drawing_payload

VALID_COMMANDS = [
    {"type": "pixel", "x": 0, "y": 0, "color": "#FF0000"},
    {"type": "line", "x1": 0, "y1": 0, "x2": 5, "y2": 5, "color": "#00FF00"},
    {"type": "rect", "x": 1, "y": 1, "width": 4, "height": 3, "color": "#0000FF"},
    {"type": "circle", "x": 8, "y": 8, "radius": 3, "color": "#FFFFFF"},
    {
        "type": "polygon",
        "points": [[1, 1], [5, 1], [3, 5]],
        "color": "#123456",
    },
    {"type": "fill", "x": 0, "y": 15, "color": "#ABCDEF"},
    {"type": "rect_outline", "x": 1, "y": 1, "width": 4, "height": 3, "color": "#0000FF"},
    {"type": "ellipse", "x": 8, "y": 8, "radius_x": 4, "radius_y": 2, "color": "#FFFFFF"},
    {"type": "ellipse_outline", "x": 8, "y": 8, "radius_x": 4, "radius_y": 2, "color": "#FFFFFF"},
    {"type": "polygon_outline", "points": [[1, 1], [5, 1], [3, 5]], "color": "#123456"},
    {"type": "cluster", "points": [[1, 1], [2, 1], [2, 2]], "color": "#FF0000"},
]


@pytest.mark.parametrize("command", VALID_COMMANDS)
def test_each_command_type_is_valid(command: dict) -> None:
    drawing = validate_drawing(drawing_payload(commands=[command]))
    assert drawing.commands[0].type == command["type"]
    assert isinstance(drawing, Drawing)


@pytest.mark.parametrize("size", [16, 32, 64])
def test_allowed_logical_sizes(size: int) -> None:
    payload = drawing_payload(
        width=size,
        height=size,
        commands=[{"type": "pixel", "x": size - 1, "y": size - 1, "color": "#FFFFFF"}],
    )
    assert (validate_drawing(payload).width, validate_drawing(payload).height) == (size, size)


@pytest.mark.parametrize("color", ["red", "#fff", "#12345", "#GGGGGG", "#1234567", 123, None])
def test_invalid_colors_rejected(color: object) -> None:
    command = {"type": "pixel", "x": 1, "y": 1, "color": color}
    with pytest.raises(AppError):
        validate_drawing(drawing_payload(commands=[command]))


@pytest.mark.parametrize(
    "command",
    [
        {"type": "triangle", "x": 1, "y": 1, "color": "#FFFFFF"},
        {"type": "pixel", "x": 1, "y": 1, "color": "#FFFFFF", "size": 4},
        {"type": "pixel", "x": 1.5, "y": 1, "color": "#FFFFFF"},
        {"type": "pixel", "x": True, "y": 1, "color": "#FFFFFF"},
        {"type": "pixel", "x": "1", "y": 1, "color": "#FFFFFF"},
        {"type": "rect", "x": 1, "y": 1, "width": 0, "height": 2, "color": "#FFFFFF"},
        {"type": "circle", "x": 8, "y": 8, "radius": 0, "color": "#FFFFFF"},
        {
            "type": "polygon",
            "points": [[1, 1], [2, 2]],
            "color": "#FFFFFF",
        },
    ],
)
def test_malformed_commands_rejected(command: dict) -> None:
    with pytest.raises(AppError):
        validate_drawing(drawing_payload(commands=[command]))


@pytest.mark.parametrize(
    "command",
    [
        {"type": "pixel", "x": -1, "y": 0, "color": "#FFFFFF"},
        {"type": "pixel", "x": 64, "y": 0, "color": "#FFFFFF"},
        {"type": "line", "x1": 0, "y1": 0, "x2": 16, "y2": 0, "color": "#FFFFFF"},
        {"type": "rect", "x": 14, "y": 0, "width": 3, "height": 2, "color": "#FFFFFF"},
        {"type": "circle", "x": 0, "y": 0, "radius": 1, "color": "#FFFFFF"},
        {"type": "polygon", "points": [[1, 1], [2, 2], [20, 3]], "color": "#FFFFFF"},
        {"type": "fill", "x": 0, "y": 16, "color": "#FFFFFF"},
    ],
)
def test_out_of_bounds_commands_rejected(command: dict) -> None:
    with pytest.raises(AppError):
        validate_drawing(drawing_payload(commands=[command]))


@pytest.mark.parametrize("width,height", [(65, 65), (128, 128), (8, 8), (17, 17), (32, 64)])
def test_invalid_dimensions_rejected(width: int, height: int) -> None:
    with pytest.raises(AppError):
        validate_drawing(drawing_payload(width=width, height=height))


@pytest.mark.parametrize(
    "raw",
    [
        "not json",
        [],
        None,
        {"width": 16, "height": 16},
        {"width": 16, "height": 16, "commands": "pixel"},
        {"width": 16, "height": 16, "commands": []},
        {"width": 16, "height": 16, "commands": None},
        {"width": 16, "height": 16, "commands": [{}]},
        {"width": 16, "height": 16, "commands": [None]},
        {"width": 16, "height": 16, "commands": [{"type": "pixel"}], "extra": 1},
        {"width": 16, "height": 16, "background": "#GGGGGG", "commands": VALID_COMMANDS[:1]},
    ],
)
def test_invalid_json_structures_rejected(raw: object) -> None:
    with pytest.raises(AppError):
        validate_drawing(raw)


def test_excessive_command_count_rejected() -> None:
    commands = [{"type": "pixel", "x": i % 16, "y": (i // 16) % 16, "color": "#FFFFFF"} for i in range(513)]
    with pytest.raises(AppError):
        validate_drawing(drawing_payload(commands=commands))


def test_error_message_does_not_contain_secrets() -> None:
    raw = {"width": 16, "height": 16, "commands": [{"type": "pixel", "x": -5, "y": 0, "color": "#FFFFFF"}]}
    with pytest.raises(AppError) as info:
        validate_drawing(raw)
    assert "super-secret" not in info.value.message


@pytest.mark.parametrize(
    "command",
    [
        {"type": "ellipse", "x": 0, "y": 8, "radius_x": 4, "radius_y": 2, "color": "#FFFFFF"},
        {"type": "ellipse_outline", "x": 8, "y": 8, "radius_x": 4, "radius_y": 9, "color": "#FFFFFF"},
        {"type": "rect_outline", "x": 14, "y": 2, "width": 4, "height": 2, "color": "#FFFFFF"},
        {"type": "polygon_outline", "points": [[1, 1], [2, 2], [20, 3]], "color": "#FFFFFF"},
        {"type": "cluster", "points": [[1, 1], [64, 1]], "color": "#FFFFFF"},
    ],
)
def test_new_commands_out_of_bounds_rejected(command: dict) -> None:
    with pytest.raises(AppError):
        validate_drawing(drawing_payload(commands=[command]))


def test_art_direction_and_palette_are_validated() -> None:
    payload = drawing_payload(
        palette=["#000000", "#FFFFFF", "#FF0000"],
        art_direction={
            "resource_type": "arbol",
            "silhouette": "copa ancha",
            "lighting": "izquierda",
        },
    )
    drawing = validate_drawing(payload)
    assert drawing.palette == ["#000000", "#FFFFFF", "#FF0000"]
    assert drawing.art_direction is not None
    assert drawing.art_direction.resource_type == "arbol"


def test_color_outside_palette_rejected() -> None:
    payload = drawing_payload(
        palette=["#000000"],
        commands=[{"type": "pixel", "x": 0, "y": 0, "color": "#FF0000"}],
    )
    with pytest.raises(AppError):
        validate_drawing(payload)


def test_expected_size_enforced() -> None:
    with pytest.raises(AppError):
        validate_drawing(drawing_payload(), expected_size=32)
    assert validate_drawing(drawing_payload(width=32, height=32), expected_size=32).width == 32


# --- Fase D v0.4: Coordinate cap 63 is correct for 64x64, not a defect ---


def test_pixel_at_last_coordinate_in_64_canvas_is_valid() -> None:
    drawing = validate_drawing(
        drawing_payload(
            width=64,
            height=64,
            commands=[{"type": "pixel", "x": 63, "y": 63, "color": "#FFFFFF"}],
        )
    )
    assert (drawing.width, drawing.height) == (64, 64)
    assert drawing.commands[0].x == 63  # type: ignore[attr-defined]


def test_coordinate_64_is_rejected() -> None:
    with pytest.raises(AppError):
        validate_drawing(
            drawing_payload(
                width=64,
                height=64,
                commands=[{"type": "pixel", "x": 64, "y": 0, "color": "#FFFFFF"}],
            )
        )


def test_rect_flush_to_bottom_right_edge_is_valid() -> None:
    drawing = validate_drawing(
        drawing_payload(
            width=64,
            height=64,
            commands=[{"type": "rect", "x": 60, "y": 60, "width": 4, "height": 4, "color": "#FFFFFF"}],
        )
    )
    assert drawing.commands[0].width == 4  # type: ignore[attr-defined]


def test_rect_overflowing_edge_is_rejected() -> None:
    with pytest.raises(AppError):
        validate_drawing(
            drawing_payload(
                width=64,
                height=64,
                commands=[{"type": "rect", "x": 61, "y": 60, "width": 4, "height": 4, "color": "#FFFFFF"}],
            )
        )


def test_validate_patch_allows_new_colors_within_palette_limit() -> None:
    base = validate_drawing(
        drawing_payload(
            palette=["#1B2A20", "#3E6B45"],
            commands=[{"type": "pixel", "x": 1, "y": 1, "color": "#3E6B45"}],
        )
    )
    patch = validate_patch(
        {"commands": [{"type": "pixel", "x": 2, "y": 2, "color": "#E05252"}]},
        base=base,
    )
    assert patch.palette == ["#1B2A20", "#3E6B45", "#E05252"]
    assert patch.commands[0].color == "#E05252"  # type: ignore[union-attr]


def test_validate_patch_supports_explicit_palette_and_rejects_undeclared_colors() -> None:
    base_palette = [f"#{i:02X}0000" for i in range(16)]
    base = validate_drawing(
        drawing_payload(
            palette=base_palette,
            commands=[{"type": "pixel", "x": 1, "y": 1, "color": base_palette[0]}],
        )
    )
    # Without explicit palette, adding a 17th color exceeds the controlled cap.
    with pytest.raises(CommandValidationError):
        validate_patch(
            {"commands": [{"type": "pixel", "x": 2, "y": 2, "color": "#00FF00"}]},
            base=base,
        )

    # With an explicit palette update (e.g. autumn tones), the new color is accepted.
    updated = validate_patch(
        {
            "palette": ["#D96B27", "#F2B138"],
            "commands": [{"type": "pixel", "x": 2, "y": 2, "color": "#D96B27"}],
        },
        base=base,
    )
    assert updated.palette is not None
    assert len(updated.palette) == 16
    assert "#D96B27" in updated.palette

    # Commands using a color outside both base and explicit patch palette are rejected.
    with pytest.raises(CommandValidationError):
        validate_patch(
            {
                "palette": ["#D96B27"],
                "commands": [{"type": "pixel", "x": 2, "y": 2, "color": "#00FFFF"}],
            },
            base=base,
        )


def test_validate_patch_still_enforces_canvas_bounds_and_extra_fields() -> None:
    base = validate_drawing(drawing_payload(palette=["#FF0000"]))
    with pytest.raises(CommandValidationError):
        validate_patch(
            {"commands": [{"type": "pixel", "x": 16, "y": 0, "color": "#FF0000"}]},
            base=base,
        )
    with pytest.raises(CommandValidationError):
        validate_patch(
            {
                "commands": [{"type": "pixel", "x": 1, "y": 1, "color": "#FF0000"}],
                "unknown": True,
            },
            base=base,
        )


def test_validate_drawing_context_handles_accumulated_commands_safely() -> None:
    many_commands = [
        {"type": "pixel", "x": i % 16, "y": (i // 16) % 16, "color": "#FF0000"}
        for i in range(600)
    ]
    drawing = validate_drawing_context(drawing_payload(commands=many_commands))
    assert len(drawing.commands) == 512
    assert drawing.commands[-1].x == 599 % 16  # type: ignore[union-attr]

    bad_commands = [{"type": "pixel", "x": 99, "y": 0, "color": "#FF0000"}] + many_commands[1:]
    with pytest.raises(CommandValidationError):
        validate_drawing_context(drawing_payload(commands=bad_commands))
