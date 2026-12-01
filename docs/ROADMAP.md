# AIPixelModel — Hoja de ruta 0.2

Estado: **FASES 1–5 completadas técnicamente**. Pendiente la evaluación artística con clave real.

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

## FASE 4 — Editor (completada)

- Herramientas: lápiz, borrador, selector de color, zoom, cuadrícula, deshacer, rehacer.
- Estado editable: buffer RGBA real + historial + comandos originales + ediciones manuales.
- Descarga desde el buffer editado, conservando resolución lógica y transparencia.
- Pruebas unitarias del estado del editor.

## FASE 5 — Integración y validación (completada técnicamente)

- Pruebas completas backend + frontend; typecheck y build.
- Evaluación artística de las cinco instrucciones de referencia en 16/32/64.
- Documentación actualizada: README, ARCHITECTURE, REQUIREMENTS, ROADMAP, CURRENT_TASK, DECISIONS, KNOWN_ISSUES, PIXEL_COMMANDS, TESTING.
- Commits pequeños y descriptivos. **Sin push sin autorización explícita.**

## 0.3 — Multi-proveedor, credenciales y demo (completada)

- F1: claves por proveedor en entorno, clave `DEMO_API_KEY` separada, validación
  de capacidades del modelo (los modelos de imagen se rechazan) y errores de
  facturación del proveedor distintos de la cuota del visitante.
- F2: SQLite con ID anónimo firmado, 10 usos exitosos, límite por IP, bloqueo por
  visitante, seguimiento separado de la cuota del proveedor y `/api/config`.
- F3: frontend sin campo de clave en demo, contador de usos y avisos claros.
- F4: README completo con guía "How to Get Your Own AI API Key", arquitectura,
  capturas, costes y solución de problemas; documentación actualizada.
- F5: verificación final con 153 pruebas backend + 13 frontend, typecheck y build.

## Compatibilidad

El MVP 0.1 debe seguir funcionando: `POST /api/generate` con `{api_key, prompt}`, `GET /api/health`, errores, PNG RGBA y nombre `aipixelmodel-{w}x{h}.png`. Las ampliaciones son aditivas; ningún campo existente se elimina.
