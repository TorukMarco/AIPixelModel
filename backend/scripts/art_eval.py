"""Reproducible visual-quality harness for Pixel Forge AI (Fase C v0.4).

Generates a real-PNG battery across 10 categories x 16/32/64 with the SAME
validated pipeline (strict 11-command contract -> Pillow RGBA). It does NOT
claim artistic validation: it produces organized artifacts + a scoring template
for HUMAN visual review. Statistical metrics are reported but are NOT a
substitute for looking at the images.

Real mode needs a valid provider key in the environment (same variables as the
app: AI_PROVIDER, AI_MODEL, OPENROUTER_API_KEY / GEMINI_API_KEY / ...). No key
is read from or written to disk; nothing is committed; no quota is hidden.

Usage (PowerShell, from backend/):
    python -m scripts.art_eval --out ..\\artifacts\\art-eval
    python -m scripts.art_eval --out ..\\artifacts\\art-eval --categories personajes,armas --sizes 16,32

Without a valid key, real generation cannot run; --dry-run only validates the
harness structure with a clearly-labeled mocked provider (NOT artistic output).
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from PIL import Image

from app.commands.models import Drawing
from app.commands.validator import validate_drawing
from app.providers.credentials import resolve_api_key
from app.providers.factory import effective_provider, get_generator
from app.renderer.engine import render

SIZES = (16, 32, 64)

# 10 categories. Each: list of (slug, prompt). Prompts are explicit & varied.
CATEGORIES: dict[str, list[tuple[str, str]]] = {
    "personajes": [
        ("caballero", "un caballero de fantasia, armadura, casco, escudo"),
        ("maga", "una maga con toga, baston y sombrero puntiagudo"),
    ],
    "criaturas": [
        ("dragon", "un pequeno dragon verde con alas y cola"),
        ("slime", "un slime azul gelatinoso con ojos"),
    ],
    "objetos_rpg": [
        ("pocion", "una pocion en frasco de vidrio con tapon de corcho, liquido rojo"),
        ("cofre", "un cofre de tesoros de madera con bisagras y cerradura dorada"),
    ],
    "armas": [
        ("espada", "una espada larga de acero con guarda dorada y empunadura"),
        ("arco", "un arco de madera con cuerda tensa"),
    ],
    "entornos_naturaleza": [
        ("arbol", "un arbol antiguo de fantasia, tronco retorcido, copa frondosa"),
        ("roca_cristales", "una roca con cristales luminosos en las grietas"),
    ],
    "iconos_pequenos": [
        ("corazon", "un icono de corazon rojo"),
        ("moneda", "un icono de moneda dorada"),
    ],
    "transparencia": [
        ("hoja", "una sola hoja verde, fondo transparente, sin fondo"),
        ("estrella", "una estrella dorada, fondo transparente, sin fondo"),
    ],
    "paleta_pedida": [
        ("paleta_3", "un cactus en paleta de solo 3 colores verdes"),
        ("monocromo", "un gato en escala de grises, paleta monocroma"),
    ],
    "composicion": [
        ("centrado", "un escudo centrado, simetrico, con margen transparente"),
        ("lleno", "una calabaza que ocupa casi todo el lienzo"),
    ],
    "complejidad": [
        ("simple", "un cuadrado rojo simple"),
        ("complejo", "un mercado medieval con puestos, personas y lamparas, detalle rico"),
    ],
}

SCORING_CRITERIA = [
    "Legibilidad a tamano real (16/32/64 sin ampliar)",
    "Silueta reconocible",
    "Coherencia de paleta",
    "Uso adecuado de la resolucion",
    "Ausencia de pixeles innecesarios / ruido",
    "Coherencia instruccion -> resultado",
    "Transparencia correcta",
    "Diferenciacion entre objetos",
    "Apariencia de pixel art autentico",
]

SCORING_TEMPLATE = """# Plantilla de revision visual humana — Pixel Forge AI art eval

NO se considera calidad artistica validada sin rellenar esto a mano con los PNG.

Puntuacion 1-5 por criterio (o 'n/a'). Anotar observaciones.

Criterios:
""" + "\n".join(f"- {c}" for c in SCORING_CRITERIA) + """

| categoria | prompt | tamano | """ + " | ".join(c.split(" (")[0] for c in SCORING_CRITERIA) + """ | notas |
| --- | --- | --- | """ + " | ".join(["---"] * len(SCORING_CRITERIA)) + """ | --- |

Conclusion humana global: ______
Revisor: ______   Fecha: ______
"""


class MockedProvider:
    """Clearly-labeled stand-in for --dry-run. NOT artistic output."""

    def generate(self, prompt: str, api_key: str, size: int | None = None) -> Drawing:
        s = size or 16
        cmds = [{"type": "rect", "x": 1, "y": 1, "width": s - 2, "height": s - 2, "color": "#FF0000"}]
        return validate_drawing(
            {"width": s, "height": s, "background": None, "palette": ["#FF0000"], "commands": cmds},
            expected_size=s,
        )

    def generate_patch(self, *args: Any, **kwargs: Any) -> Drawing:  # pragma: no cover
        raise NotImplementedError


def _stats(img: Image.Image) -> dict[str, Any]:
    rgba = img.convert("RGBA")
    px = list(rgba.getdata())
    opaque = sum(1 for p in px if p[3] > 0)
    return {
        "width": rgba.size[0],
        "height": rgba.size[1],
        "opaque": opaque,
        "total": rgba.size[0] * rgba.size[1],
        "distinct_rgba": len(set(px)),
        "has_transparency": opaque < rgba.size[0] * rgba.size[1],
    }


def _contact_sheet(paths: list[Path], out: Path, cell: int = 16) -> None:
    if not paths:
        return
    cols = 6
    rows = (len(paths) + cols - 1) // cols
    sheet = Image.new("RGBA", (cols * (cell + 2), rows * (cell + 2)), (30, 30, 30, 255))
    for i, p in enumerate(paths):
        im = Image.open(p).convert("RGBA").resize((cell, cell), Image.NEAREST)
        sheet.paste(im, ((i % cols) * (cell + 2), (i // cols) * (cell + 2)), im)
    sheet.save(out)


def main() -> int:
    ap = argparse.ArgumentParser(description="Pixel Forge AI artistic evaluation harness")
    ap.add_argument("--out", default=str(Path("artifacts") / "art-eval"))
    ap.add_argument("--categories", default="", help="comma list; empty = all")
    ap.add_argument("--sizes", default="16,32,64")
    ap.add_argument("--dry-run", action="store_true", help="validate harness with mocked provider (NOT real art)")
    args = ap.parse_args()

    sizes = tuple(int(s) for s in args.sizes.split(",") if s.strip())
    wanted = {c.strip() for c in args.categories.split(",") if c.strip()}
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    if args.dry_run:
        generator: Any = MockedProvider()
        api_key = "dry-run"
    else:
        provider, base_url = effective_provider(demo=False)
        generator = get_generator(provider=provider, base_url=base_url)
        api_key = resolve_api_key(provider, None, base_url=base_url, demo=False)

    manifest: dict[str, Any] = {
        "tool": "pixel-forge-ai art_eval",
        "dry_run": args.dry_run,
        "real_provider_used": not args.dry_run,
        "artistic_quality_validated": False,  # never automatic; needs human review
        "sizes": list(sizes),
        "scoring_criteria": SCORING_CRITERIA,
        "items": [],
        "failures": [],
    }
    sheet_paths: list[Path] = []

    for category, prompts in CATEGORIES.items():
        if wanted and category not in wanted:
            continue
        for slug, prompt in prompts:
            for size in sizes:
                try:
                    drawing = generator.generate(prompt, api_key, size)
                    img = render(drawing)
                    cat_dir = out_dir / category
                    cat_dir.mkdir(parents=True, exist_ok=True)
                    png_path = cat_dir / f"{slug}-{size}.png"
                    img.save(png_path)
                    sheet_paths.append(png_path)
                    manifest["items"].append({
                        "category": category, "slug": slug, "prompt": prompt,
                        "size": size, "png": str(png_path.relative_to(out_dir)),
                        "commands": len(drawing.commands), **_stats(img),
                    })
                    print(f"OK  {category}/{slug}-{size}.png  cmds={len(drawing.commands)}")
                except Exception as exc:  # noqa: BLE001 - harness records, does not hide
                    manifest["failures"].append({
                        "category": category, "slug": slug, "size": size,
                        "error": type(exc).__name__, "message": str(exc)[:200],
                    })
                    print(f"FAIL {category}/{slug}-{size}: {type(exc).__name__}: {str(exc)[:120]}")

    _contact_sheet(sheet_paths, out_dir / "contact-sheet.png")
    (out_dir / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    (out_dir / "SCORING_TEMPLATE.md").write_text(SCORING_TEMPLATE, encoding="utf-8")

    print(f"\nitems={len(manifest['items'])} failures={len(manifest['failures'])} out={out_dir}")
    print("artistic_quality_validated=false  -> revision visual humana requerida (ver SCORING_TEMPLATE.md)")
    if args.dry_run:
        print("DRY-RUN: artefactos son de un proveedor simulado, NO son pixel art real.")
    return 0 if not manifest["failures"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
