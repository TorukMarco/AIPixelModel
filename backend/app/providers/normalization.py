"""Deterministic normalization of model JSON before strict Pydantic validation.

Only well-known aliases are mapped and only when a real value exists in the
response. Unknown fields are left untouched so strict validation still rejects
them. No value is invented or guessed.
"""

from __future__ import annotations

from typing import Any


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _normalize_size(size: Any) -> tuple[Any, Any] | None:
    if _is_int(size):
        return size, size
    if isinstance(size, (list, tuple)) and len(size) == 2:
        return size[0], size[1]
    if isinstance(size, dict):
        width = size.get("width", size.get("w"))
        height = size.get("height", size.get("h"))
        return (width, height) if _is_int(width) and _is_int(height) else None
    return None


def normalize_payload(raw: Any) -> Any:
    """Repair known schema aliases in a parsed JSON payload."""
    if not isinstance(raw, dict):
        return raw

    data = dict(raw)

    # Canvas aliases such as {"size": 32} or {"dimensions": [32, 32]}.
    for alias in ("size", "canvas_size", "dimensions", "resolution", "canvas"):
        if alias not in data:
            continue
        normalized = _normalize_size(data[alias])
        if normalized is not None:
            width, height = normalized
            data.setdefault("width", width)
            data.setdefault("height", height)
        # Consume the alias even if width/height were already present: it is a
        # known synonym, not an arbitrary extra field.
        data.pop(alias, None)
        break

    # Command-level aliases: rect/circle sometimes use `size` for dimensions.
    commands = data.get("commands")
    if isinstance(commands, list):
        normalized_commands: list[Any] = []
        for command in commands:
            if not isinstance(command, dict) or "size" not in command:
                normalized_commands.append(command)
                continue

            command = dict(command)
            kind = command.get("type")
            size = command.pop("size")

            if (
                kind == "rect"
                and "width" not in command
                and "height" not in command
            ):
                normalized = _normalize_size(size)
                if normalized is not None:
                    command["width"], command["height"] = normalized
                else:
                    command["size"] = size
            elif kind == "circle" and "radius" not in command and _is_int(size):
                command["radius"] = size
            else:
                # Unsupported alias: restore it so strict validation rejects it.
                command["size"] = size

            normalized_commands.append(command)
        data["commands"] = normalized_commands

    return data
