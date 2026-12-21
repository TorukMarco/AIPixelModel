"""Evaluación artística con proveedor real — FASE 5b.

Genera las cinco instrucciones de referencia de docs/ART_EVALUATION.md en las
tres resoluciones (16/32/64) con una clave REAL y guarda PNG + comandos en
docs/evaluation/ para la comparación manual. La evaluación en sí sigue siendo
humana: este script solo produce los materiales, nunca dictamina calidad.

Este script NUNCA se ejecuta en las pruebas: consume cuota real. Requiere el
flag explícito --confirm y la clave vía --api-key o PIXEL_EVAL_API_KEY. La
clave no se escribe en ningún archivo ni se imprime por pantalla.

Uso (desde backend/):
    python scripts/eval_quality.py --confirm
    python scripts/eval_quality.py --confirm --provider openai-compatible \
        --model openai/gpt-4o-mini --sizes 32 --out ../docs/evaluation
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.core.errors import AppError  # noqa: E402
from app.providers.factory import get_generator, resolve_generator  # noqa: E402
from app.renderer.engine import render  # noqa: E402

REFERENCE_INSTRUCTIONS = [
    "Árbol antiguo de fantasía.",
    "Roca con cristales luminosos.",
    "Arbusto con flores.",
    "Pozo de piedra.",
    "Casa pequeña de fantasía.",
]

VALID_SIZES = (16, 32, 64)
DEFAULT_OUT = BACKEND_ROOT.parent / "docs" / "evaluation"


def slugify(text: str) -> str:
    """Filesystem-safe, accent-free, deterministic slug."""
    folded = unicodedata.normalize("NFD", text.lower())
    without_marks = "".join(ch for ch in folded if not unicodedata.combining(ch))
    slug = "".join(ch if ch.isalnum() else "-" for ch in without_marks)
    slug = "-".join(piece for piece in slug.split("-") if piece)
    return slug[:60] or "caso"


def parse_sizes(raw: str) -> tuple[int, ...]:
    sizes: list[int] = []
    for piece in raw.split(","):
        piece = piece.strip()
        if not piece:
            continue
        if piece not in {str(size) for size in VALID_SIZES}:
            raise ValueError(f"Resolución no válida: {piece}. Usa 16, 32 o 64.")
        size = int(piece)
        if size not in sizes:
            sizes.append(size)
    if not sizes:
        raise ValueError("Indica al menos una resolución válida.")
    return tuple(sizes)


def write_summary(out: Path, results: list[dict[str, Any]]) -> Path:
    """Write a status table + manual checklist. Never claims quality."""
    by_key = {(r["instruction"], r["size"]): r for r in results}
    lines = [
        "# Evaluación artística — materiales generados",
        "",
        f"Generado: {datetime.now(timezone.utc).isoformat(timespec='seconds')}",
        "",
        "> Esto solo genera PNG y comandos para revisión **manual**.",
        "> No valida la calidad artística por sí mismo. Registra tus",
        "> observaciones en `docs/ART_EVALUATION.md` sin afirmar nada sin",
        "> evidencia.",
        "",
        "| Instrucción | 16 × 16 | 32 × 32 | 64 × 64 |",
        "| --- | --- | --- | --- |",
    ]
    for instruction in REFERENCE_INSTRUCTIONS:
        cells = []
        for size in VALID_SIZES:
            result = by_key.get((instruction, size))
            if result is None:
                cells.append("—")
            elif result["status"] == "ok":
                cells.append(f"[png](./{result['png']})")
            else:
                cells.append(f"error: {result.get('code', '?')}")
        lines.append(f"| {instruction} | " + " | ".join(cells) + " |")

    lines += [
        "",
        "## Criterios a rellenar a mano",
        "",
        "| Criterio | Observación |",
        "| --- | --- |",
        "| Silueta | |",
        "| Paleta | |",
        "| Contraste | |",
        "| Iluminación | |",
        "| Agrupaciones | |",
        "| Limpieza | |",
        "| Resolución | |",
        "",
        "Compara con el mismo prompt en el tag `v0.1.0-mvp`.",
        "",
    ]
    path = out / "README.md"
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Genera los casos de la evaluación artística con una clave real.",
    )
    parser.add_argument(
        "--api-key",
        default=os.environ.get("PIXEL_EVAL_API_KEY"),
        help="Clave del proveedor (o variable PIXEL_EVAL_API_KEY).",
    )
    parser.add_argument("--provider", default=None, help="Proveedor (auto por defecto).")
    parser.add_argument("--model", default=None, help="Modelo de texto a utilizar.")
    parser.add_argument(
        "--out",
        default=None,
        help=f"Directorio de salida (por defecto: {DEFAULT_OUT}).",
    )
    parser.add_argument(
        "--sizes",
        default="16,32,64",
        help="Resoluciones separadas por comas (16,32,64).",
    )
    parser.add_argument(
        "--delay",
        type=float,
        default=1.0,
        help="Segundos de espera entre generaciones (evita 429).",
    )
    parser.add_argument(
        "--confirm",
        action="store_true",
        help="Autoriza explícitamente el consumo de cuota real.",
    )
    args = parser.parse_args(argv)

    if not args.api_key:
        print("Falta la API key: usa --api-key o la variable PIXEL_EVAL_API_KEY.")
        return 2
    if not args.confirm:
        print(
            "Aviso: este script genera imágenes reales y consume cuota del proveedor.\n"
            "Vuelve a ejecutarlo con --confirm para autorizarlo explícitamente."
        )
        return 2
    try:
        sizes = parse_sizes(args.sizes)
    except ValueError as exc:
        print(str(exc))
        return 2
    if args.delay < 0:
        print("--delay no puede ser negativo.")
        return 2

    out = Path(args.out) if args.out else DEFAULT_OUT
    out.mkdir(parents=True, exist_ok=True)

    try:
        base = get_generator()
        generator = resolve_generator(
            base, args.api_key, provider=args.provider, model=args.model
        )
    except AppError as exc:
        print(f"No se pudo configurar el proveedor: {exc.message}")
        return 2

    results: list[dict[str, Any]] = []
    total = len(REFERENCE_INSTRUCTIONS) * len(sizes)
    index = 0
    for instruction in REFERENCE_INSTRUCTIONS:
        slug = slugify(instruction)
        for size in sizes:
            index += 1
            name = f"{slug}-{size}"
            prefix = f"[{index}/{total}] {name}"
            try:
                drawing = generator.generate(instruction, args.api_key, size)
                image = render(drawing)
            except AppError as exc:
                results.append(
                    {
                        "instruction": instruction,
                        "size": size,
                        "status": "error",
                        "code": exc.code,
                    }
                )
                print(f"{prefix} -> error ({exc.code}): {exc.message}")
                continue
            except Exception as exc:  # noqa: BLE001 - CLI must survive anything
                results.append(
                    {
                        "instruction": instruction,
                        "size": size,
                        "status": "error",
                        "code": type(exc).__name__,
                    }
                )
                print(f"{prefix} -> error inesperado ({type(exc).__name__})")
                continue

            png_path = out / f"{name}.png"
            json_path = out / f"{name}.json"
            image.save(png_path)
            json_path.write_text(
                json.dumps(
                    {
                        "prompt": instruction,
                        "size": size,
                        "width": drawing.width,
                        "height": drawing.height,
                        "palette": drawing.palette,
                        "art_direction": (
                            drawing.art_direction.model_dump(mode="json")
                            if drawing.art_direction is not None
                            else None
                        ),
                        "commands": [
                            command.model_dump(mode="json")
                            for command in drawing.commands
                        ],
                    },
                    ensure_ascii=False,
                    indent=2,
                )
                + "\n",
                encoding="utf-8",
            )
            results.append(
                {
                    "instruction": instruction,
                    "size": size,
                    "status": "ok",
                    "png": png_path.name,
                }
            )
            print(f"{prefix} -> ok ({len(drawing.commands)} comandos)")
            if index < total and args.delay > 0:
                time.sleep(args.delay)

    summary = write_summary(out, results)
    ok = sum(1 for result in results if result["status"] == "ok")
    failed = len(results) - ok
    print()
    print(f"Resultados: {ok} generados, {failed} con error en {out}")
    print(f"Resumen: {summary}")
    print(
        "La calidad artística NO queda validada: revisa los PNG y registra las "
        "observaciones en docs/ART_EVALUATION.md."
    )
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
