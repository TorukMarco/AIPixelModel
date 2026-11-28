"""Execute validated drawing commands on a real RGBA Pillow image."""

from __future__ import annotations

from collections import deque

from PIL import Image, ImageDraw

from app.commands.models import (
    CircleCommand,
    Drawing,
    FillCommand,
    LineCommand,
    PixelCommand,
    PolygonCommand,
    RectCommand,
)


def parse_color(value: str) -> tuple[int, int, int, int]:
    """Convert #RRGGBB into a fully opaque RGBA tuple."""
    return (
        int(value[1:3], 16),
        int(value[3:5], 16),
        int(value[5:7], 16),
        255,
    )


def _flood_fill(image: Image.Image, x: int, y: int, color: str) -> None:
    """Replace the 4-connected region of `image` containing (x, y)."""
    pixels = image.load()
    width, height = image.size
    target = image.getpixel((x, y))
    replacement = parse_color(color)
    if target == replacement:
        return

    queue: deque[tuple[int, int]] = deque([(x, y)])
    visited: set[tuple[int, int]] = {(x, y)}
    while queue:
        cx, cy = queue.popleft()
        if pixels[cx, cy] != target:
            continue
        pixels[cx, cy] = replacement
        for nx, ny in ((cx + 1, cy), (cx - 1, cy), (cx, cy + 1), (cx, cy - 1)):
            if 0 <= nx < width and 0 <= ny < height and (nx, ny) not in visited:
                visited.add((nx, ny))
                if pixels[nx, ny] == target:
                    queue.append((nx, ny))


def render(drawing: Drawing) -> Image.Image:
    """Render a validated Drawing into an RGBA image at its logical resolution."""
    background = parse_color(drawing.background) if drawing.background else (0, 0, 0, 0)
    image = Image.new("RGBA", (drawing.width, drawing.height), background)
    brush = ImageDraw.Draw(image)

    for command in drawing.commands:
        if isinstance(command, PixelCommand):
            image.putpixel((command.x, command.y), parse_color(command.color))
        elif isinstance(command, LineCommand):
            brush.line(
                [(command.x1, command.y1), (command.x2, command.y2)],
                fill=parse_color(command.color),
                width=1,
            )
        elif isinstance(command, RectCommand):
            brush.rectangle(
                [
                    command.x,
                    command.y,
                    command.x + command.width - 1,
                    command.y + command.height - 1,
                ],
                fill=parse_color(command.color),
            )
        elif isinstance(command, CircleCommand):
            brush.ellipse(
                [
                    command.x - command.radius,
                    command.y - command.radius,
                    command.x + command.radius,
                    command.y + command.radius,
                ],
                fill=parse_color(command.color),
            )
        elif isinstance(command, PolygonCommand):
            brush.polygon(command.points, fill=parse_color(command.color))
        elif isinstance(command, FillCommand):
            _flood_fill(image, command.x, command.y, command.color)

    return image.convert("RGBA")
