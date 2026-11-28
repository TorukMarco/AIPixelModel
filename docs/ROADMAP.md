# AIPixelModel — Hoja de ruta 0.2

Estado: **FASE 1 completada**, FASE 2 (motor backend) completada, FASE 3 (backend de patches) completada, fases 4–5 pendientes.

## FASE 1 — Auditoría (completada)

- Repositorio inspeccionado: 56 archivos versionados, un commit base `47d1ce2`, árbol limpio.
- Pruebas actuales: **96/96 pasan**.
- Respaldo Git local: tag `v0.1.0-mvp` (sin push).
- Arquitectura encontrada:
  - Backend FastAPI + Pydantic + Pillow; 6 comandos; proveedores Gemini / OpenAI-compatible / Anthropic; normalización previa a la validación.
  - Frontend Next.js + React + TypeScript; un único componente con estado; canvas repintado desde PNG Base64; sin editor ni estado serializable.
  - `GenerateResponse` devuelve `commands`, pero el frontend los ignora; no se devuelve `background`.
- Riesgos registrados en `docs/KNOWN_ISSUES.md` y decisiones en `docs/DECISIONS.md`.

## FASE 2 — Motor artístico (backend completado)

- Ampliar el DSL: `rect_outline`, `ellipse`, `ellipse_outline`, `polygon_outline`, `cluster`.
- Añadir `palette` y `art_direction` opcionales al contrato `Drawing`.
- Sincronizar `models.py`, `validator.py`, `engine.py`, `schema.py` y `prompts.py`.
- Resolución 16/32/64 seleccionable de extremo a extremo.
- Pruebas de cada comando, límites, resoluciones y transparencia.

## FASE 3 — Dirección artística y generación (backend completado)

- Prompt de sistema orientado a recursos ambientales individuales (categorías listadas en REQUIREMENTS).
- Dirección artística estructurada en una sola llamada: categoría, silueta, proporciones, composición, paleta, materiales, iluminación, sombras y detalles.
- Modificaciones mediante IA como patches sobre la imagen actual, sin regenerar el recurso completo.
- Pruebas con proveedor simulado; sin gasto de cuota.

## FASE 4 — Editor (pendiente)

- Herramientas: lápiz, borrador, selector de color, zoom, cuadrícula, deshacer, rehacer.
- Estado editable: buffer RGBA real + historial + comandos originales + ediciones manuales.
- Descarga desde el buffer editado, conservando resolución lógica y transparencia.
- Pruebas unitarias del estado del editor.

## FASE 5 — Integración y validación (pendiente)

- Pruebas completas backend + frontend; typecheck y build.
- Evaluación artística de las cinco instrucciones de referencia en 16/32/64.
- Documentación actualizada: README, ARCHITECTURE, REQUIREMENTS, ROADMAP, CURRENT_TASK, DECISIONS, KNOWN_ISSUES, PIXEL_COMMANDS, TESTING.
- Commits pequeños y descriptivos. **Sin push sin autorización explícita.**

## Compatibilidad

El MVP 0.1 debe seguir funcionando: `POST /api/generate` con `{api_key, prompt}`, `GET /api/health`, errores, PNG RGBA y nombre `aipixelmodel-{w}x{h}.png`. Las ampliaciones son aditivas; ningún campo existente se elimina.
