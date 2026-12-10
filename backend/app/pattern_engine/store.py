"""Local JSON storage for patterns: one open-format file per pattern plus an index."""

from __future__ import annotations

import json
import os
import re
import tempfile
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from app.commands.validator import validate_drawing
from app.core.errors import CommandValidationError
from app.pattern_engine.models import PATTERN_ID_PATTERN, Pattern, PatternCategory
from app.pattern_engine.search import score_entry, tokenize


class PatternStoreError(ValueError):
    """Storage, path or payload problem with a user-readable message."""


def default_patterns_root() -> Path:
    """backend/data/patterns — local, open format, no external services."""
    return Path(__file__).resolve().parents[2] / "data" / "patterns"


class PatternStore:
    """CRUD + deterministic search over a directory of pattern JSON files."""

    def __init__(self, root: Path | str | None = None) -> None:
        self.root = Path(root) if root is not None else default_patterns_root()

    # -- paths and raw IO ---------------------------------------------------

    def _path_for(self, pattern_id: str) -> Path:
        if not re.fullmatch(PATTERN_ID_PATTERN, pattern_id):
            raise PatternStoreError(f"Identificador de patrón inválido: {pattern_id!r}.")
        return self.root / f"{pattern_id}.json"

    def _write_json(self, path: Path, payload: Any) -> None:
        self.root.mkdir(parents=True, exist_ok=True)
        text = json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
        fd, tmp_name = tempfile.mkstemp(dir=self.root, suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                handle.write(text)
            os.replace(tmp_name, path)
        except BaseException:
            if os.path.exists(tmp_name):
                os.unlink(tmp_name)
            raise

    def _read_pattern(self, path: Path) -> Pattern:
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
            return Pattern.model_validate(raw)
        except (json.JSONDecodeError, ValidationError, OSError, UnicodeDecodeError):
            raise PatternStoreError(
                f"El archivo de patrón '{path.stem}' está corrupto o no es válido."
            ) from None

    # -- validation ---------------------------------------------------------

    @staticmethod
    def _validate_dsl(pattern: Pattern) -> None:
        """Reject any pattern that is not a legal DSL fragment on its own grid."""
        raw = {
            "width": pattern.structure.size,
            "height": pattern.structure.size,
            "background": None,
            "palette": pattern.palette,
            "commands": [
                command.model_dump(mode="json") for command in pattern.structure.commands
            ],
        }
        try:
            validate_drawing(raw)
        except CommandValidationError as exc:
            raise PatternStoreError(
                f"Patrón '{pattern.id}' inválido: {exc.message}"
            ) from None

    # -- index ---------------------------------------------------------------

    def _rebuild_index(self) -> list[dict[str, Any]]:
        entries: list[dict[str, Any]] = []
        if self.root.is_dir():
            for path in sorted(self.root.glob("*.json")):
                if path.name == "index.json" or path.name.endswith(".tmp"):
                    continue
                pattern = self._read_pattern(path)
                entries.append(
                    {
                        "id": pattern.id,
                        "category": pattern.category,
                        "resolutions": list(pattern.resolutions),
                        "tags": list(pattern.tags),
                        "version": pattern.version,
                    }
                )
        entries.sort(key=lambda entry: entry["id"])
        if self.root.exists():
            self._write_json(self.root / "index.json", {"patterns": entries})
        return entries

    def _entries(self) -> list[dict[str, Any]]:
        index_path = self.root / "index.json"
        if not index_path.is_file():
            return self._rebuild_index()
        try:
            raw = json.loads(index_path.read_text(encoding="utf-8"))
            entries = raw["patterns"]
            if not isinstance(entries, list):
                raise ValueError
            return entries
        except (json.JSONDecodeError, KeyError, ValueError, OSError, UnicodeDecodeError):
            return self._rebuild_index()

    # -- CRUD ----------------------------------------------------------------

    def save(self, pattern: Pattern) -> Path:
        """Validate the pattern as legal DSL and persist it (atomic write)."""
        self._validate_dsl(pattern)
        path = self._path_for(pattern.id)
        self._write_json(path, pattern.model_dump(mode="json"))
        self._rebuild_index()
        return path

    def get(self, pattern_id: str) -> Pattern | None:
        path = self._path_for(pattern_id)
        if not path.is_file():
            return None
        return self._read_pattern(path)

    def list_all(self) -> list[Pattern]:
        patterns: list[Pattern] = []
        for entry in self._entries():
            pattern = self.get(str(entry.get("id", "")))
            if pattern is not None:
                patterns.append(pattern)
        return patterns

    def delete(self, pattern_id: str) -> bool:
        path = self._path_for(pattern_id)
        if not path.is_file():
            return False
        path.unlink()
        self._rebuild_index()
        return True

    # -- search ---------------------------------------------------------------

    def search(
        self,
        query: str = "",
        category: PatternCategory | None = None,
        resolution: int | None = None,
        limit: int = 20,
    ) -> list[Pattern]:
        """Deterministic retrieval: filters first, then score, then id order."""
        tokens = tokenize(query)
        hits: list[tuple[float, str]] = []
        for entry in self._entries():
            if category is not None and entry.get("category") != category:
                continue
            resolutions = entry.get("resolutions") or []
            if resolution is not None and resolution not in resolutions:
                continue
            score = score_entry(entry, tokens)
            if tokens and score <= 0.0:
                continue
            hits.append((-score, str(entry.get("id", ""))))
        hits.sort()
        results: list[Pattern] = []
        for _neg_score, pattern_id in hits[: max(0, limit)]:
            pattern = self.get(pattern_id)
            if pattern is not None:
                results.append(pattern)
        return results
