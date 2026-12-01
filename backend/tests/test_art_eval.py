"""Fase C harness structure (no real provider, no artistic-quality claim)."""

from __future__ import annotations

from pathlib import Path

from scripts.art_eval import CATEGORIES, SCORING_CRITERIA, main


def test_categories_and_criteria_present() -> None:
    assert len(CATEGORIES) == 10
    assert all(len(v) >= 1 for v in CATEGORIES.values())
    assert len(SCORING_CRITERIA) >= 8
    names = set(CATEGORIES)
    assert {
        "personajes", "criaturas", "objetos_rpg", "armas", "entornos_naturaleza",
        "iconos_pequenos", "transparencia", "paleta_pedida", "composicion", "complejidad",
    } <= names


def test_dry_run_generates_structure_without_claiming_quality(tmp_path: Path) -> None:
    out = tmp_path / "art"
    # invoke CLI-equivalent via sys.argv patching
    import sys

    argv = sys.argv
    sys.argv = ["art_eval", "--out", str(out), "--dry-run", "--sizes", "16", "--categories", "iconos_pequenos"]
    try:
        code = main()
    finally:
        sys.argv = argv

    assert code == 0
    assert (out / "manifest.json").exists()
    assert (out / "SCORING_TEMPLATE.md").exists()
    assert (out / "contact-sheet.png").exists()
    pngs = list(out.glob("iconos_pequenos/*.png"))
    assert len(pngs) == 2  # 2 prompts x 1 size
    import json

    manifest = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["artistic_quality_validated"] is False
    assert manifest["dry_run"] is True
    assert manifest["real_provider_used"] is False
    assert len(manifest["items"]) == 2
    assert not manifest["failures"]
