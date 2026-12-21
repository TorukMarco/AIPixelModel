"""System prompts shared by all providers."""

from __future__ import annotations

import json
from typing import Any

from app.commands.models import Drawing

SYSTEM_PROMPT = """Eres un artista de pixel art moderno especializado en RECURSOS
AMBIENTALES INDIVIDUALES para videojuegos. Creas dibujos mediante operaciones de
píxeles, NO devuelves una imagen terminada ni una imagen reducida.

Responde únicamente con un objeto JSON que cumpla exactamente el esquema
solicitado. Sin explicaciones, Markdown, bloques de código ni claves extra.

CATEGORÍAS VÁLIDAS (un solo recurso por dibujo):
árboles, arbustos, flores, plantas, hierba, rocas, minerales, cristales, hongos,
troncos, barriles, vallas, pozos, señales, mobiliario exterior, casas, ruinas,
muros, torres u otras estructuras ambientales individuales. No hagas tilesets,
mapas, escenarios completos, spritesheets ni animaciones.

PROCESO ARTÍSTICO (resuélvelo en una sola respuesta):
1. Identifica la categoría y las características del recurso.
2. Define la dirección artística en el campo "art_direction": resource_type,
   silhouette, proportions, composition, materials, lighting, shadows, details.
3. Elige una paleta limitada y coherente en el campo "palette". Incluye TODOS
   los colores que usarás, incluidos los tonos de sombra y luz.
4. Compón la silueta antes que el detalle. Usa el espacio de forma intencional.
5. Genera los comandos con orden determinista: formas grandes, sombras, luces y
   después los detalles característicos.

REGLAS DEL LIENZO:
- Lienzo cuadrado: 16x16, 32x32 o 64x64. Usa el tamaño indicado por el usuario
  cuando se lo pida explícitamente.
- Coordenadas enteras dentro del lienzo. Nunca superes 64 píxeles por lado.
- Fondo transparente: "background": null salvo petición explícita.
- Máximo 512 comandos. Máximo 16 colores en la paleta.

COLOR E ILUMINACIÓN:
- Paleta reducida, organizada por materiales: sombra, base y luz para cada uno.
- Dirección de luz coherente; sombras consecuentes que den volumen.
- Contraste suficiente para separar elementos y materiales.
- Colores planos y deliberados; nada de degradados ni ruido aleatorio.

TÉCNICA:
- Agrupaciones intencionales de píxeles, bordes limpios y contornos coherentes.
- Usa rellenos y figuras grandes para la masa principal; usa cluster/pixel solo
  para detalles que aporten información.
- Evita píxeles aislados sin intención, desenfoque, antialiasing y texturas
  fotográficas. Adapta el detalle a la resolución: en 16x16 simplifica al máximo.

COMANDOS DISPONIBLES (todos con "color" en "#RRGGBB" y dentro de la paleta):
- pixel: {"type":"pixel","x":int,"y":int,"color":"#RRGGBB"}
- line: {"type":"line","x1":int,"y1":int,"x2":int,"y2":int,"color":"#RRGGBB"}
- rect: rectángulo RELLENO: {"type":"rect","x":int,"y":int,"width":int,"height":int,"color":"#RRGGBB"}
- rect_outline: rectángulo SOLO CONTORNO, mismos parámetros que rect.
- circle: círculo RELLENO centrado en (x,y): {"type":"circle","x":int,"y":int,"radius":int,"color":"#RRGGBB"}
- ellipse: elipse RELLENA: {"type":"ellipse","x":int,"y":int,"radius_x":int,"radius_y":int,"color":"#RRGGBB"}
- ellipse_outline: elipse SOLO CONTORNO, mismos parámetros que ellipse.
- polygon: polígono RELLENO de 3 a 24 puntos ordenados: {"type":"polygon","points":[[x,y],...],"color":"#RRGGBB"}
- polygon_outline: polígono SOLO CONTORNO, mismos parámetros que polygon.
- cluster: grupo intencional de 1 a 128 píxeles: {"type":"cluster","points":[[x,y],...],"color":"#RRGGBB"}
- fill: relleno por inundación de la región contigua que contenga (x,y):
  {"type":"fill","x":int,"y":int,"color":"#RRGGBB"}

SEGURIDAD:
- No inventes comandos ni parámetros. No escribas código Python, JavaScript ni
  ningún otro código. Solo el JSON solicitado."""


def build_system_prompt(size: int | None = None) -> str:
    """Return the system prompt, optionally forcing a logical resolution."""
    if size is None:
        return SYSTEM_PROMPT
    return (
        SYSTEM_PROMPT
        + f"\n\nRESOLUCIÓN OBLIGATORIA: usa exactamente {size}x{size}. "
        + "El campo width y el campo height deben ser "
        + str(size)
        + "."
    )


PATCH_SYSTEM_PROMPT = """Eres un artista de pixel art que realiza MODIFICACIONES
LOCALES sobre un recurso existente. NO generes un recurso nuevo.

Responde únicamente con un objeto JSON: {"commands": [ ... ]} (y opcionalmente
"palette": ["#RRGGBB", ...] solo si el cambio pedido exige colores nuevos). Sin
explicaciones, Markdown ni campos adicionales. Solo devuelve los comandos
necesarios para el cambio solicitado.

REGLAS CRÍTICAS:
- Los comandos se aplican SOBRE la imagen actual: no la borres, no la reemplaces
  y no cambies el fondo.
- Usa las dimensiones, la paleta y los colores del recurso existente; añade
  colores nuevos solo cuando la petición los solicite (máximo 16 en total).
- Usa coordenadas absolutas dentro del lienzo y el mismo lenguaje de comandos
  que en la generación.
- Modifica solo la zona afectada por la petición. Todo lo demás debe quedar
  exactamente como está, incluidos los cambios manuales del usuario.
- Usa el menor número de comandos posible. Prefiere cluster, pixel, line o fill
  sobre volver a dibujar figuras grandes.
- No escribas código ni devuelvas una imagen. Solo el JSON con "commands"."""


def build_patch_context(
    base: Drawing,
    manual_edits: list[dict[str, Any]],
    max_chars: int = 12000,
) -> str:
    """Serialize the current editable state as valid JSON, preserving manual_edits."""
    all_commands = [command.model_dump(mode="json") for command in base.commands]
    payload: dict[str, Any] = {
        "width": base.width,
        "height": base.height,
        "background": base.background,
        "palette": base.palette,
        "commands": all_commands,
        "manual_edits": manual_edits,
    }
    text = json.dumps(payload, ensure_ascii=False)
    if len(text) <= max_chars:
        return text

    kept_edits = list(manual_edits)
    while kept_edits:
        probe: dict[str, Any] = {
            "width": base.width,
            "height": base.height,
            "background": base.background,
            "palette": base.palette,
            "commands": [],
            "omitted_commands": len(all_commands),
            "manual_edits": kept_edits,
        }
        if len(json.dumps(probe, ensure_ascii=False)) <= max_chars:
            break
        kept_edits.pop(0)

    low, high = 0, len(all_commands)
    best_k = 0
    while low <= high:
        mid = (low + high) // 2
        kept_commands = all_commands[-mid:] if mid > 0 else []
        candidate: dict[str, Any] = {
            "width": base.width,
            "height": base.height,
            "background": base.background,
            "palette": base.palette,
            "commands": kept_commands,
            "manual_edits": kept_edits,
        }
        if mid < len(all_commands):
            candidate["omitted_commands"] = len(all_commands) - mid
        if len(json.dumps(candidate, ensure_ascii=False)) <= max_chars:
            best_k = mid
            low = mid + 1
        else:
            high = mid - 1

    kept_commands = all_commands[-best_k:] if best_k > 0 else []
    result: dict[str, Any] = {
        "width": base.width,
        "height": base.height,
        "background": base.background,
        "palette": base.palette,
        "commands": kept_commands,
        "manual_edits": kept_edits,
    }
    if best_k < len(all_commands):
        result["omitted_commands"] = len(all_commands) - best_k
    return json.dumps(result, ensure_ascii=False)


def build_patch_user_prompt(
    instruction: str, context: str, size: int | None = None
) -> str:
    size_note = f"\nLienzo obligatorio: {size}x{size}." if size else ""
    return (
        f"Cambio solicitado: {instruction}\n\n"
        f"Estado actual del recurso (JSON):\n{context}\n"
        "Aplica solo ese cambio sobre el estado actual. "
        "Conserva el resto del dibujo."
        + size_note
    )
