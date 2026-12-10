---
trigger: model_decision
description: "Aplicar al modificar backend, frontend, el DSL de 11 comandos, endpoints, esquemas o contratos de datos de Pixel Forge AI."
---

# Contratos y arquitectura

1. **DSL de exactamente 11 comandos:** `pixel`, `line`, `rect`, `rect_outline`,
   `circle`, `ellipse`, `ellipse_outline`, `polygon`, `polygon_outline`,
   `cluster`, `fill`. No añadir, renombrar ni cambiar la semántica de ningún
   comando ni el contrato `Drawing` (`width`, `height`, `background`, `palette`,
   `art_direction`, `commands`) sin autorización. Especificación completa en
   `docs/PIXEL_COMMANDS.md`.
2. **Cinco archivos sincronizados:** todo cambio de un comando debe reflejarse
   en `backend/app/commands/models.py`, `commands/validator.py`,
   `renderer/engine.py`, `gemini/schema.py` y `gemini/prompts.py`. Si solo se
   toca uno, el cambio está incompleto.
3. **Resoluciones:** únicamente 16, 32 y 64; `Coordinate` tope 63 y `SIZE` del
   schema de 16 a 64 deben mantenerse coherentes.
4. **Endpoints:** mantener `POST /api/generate`, `POST /api/modify` y
   `GET /api/health` con sus esquemas; el MVP 0.1 (`{api_key, prompt}`,
   errores, PNG RGBA, nombre `aipixelmodel-{w}x{h}.png`) sigue siendo
   compatible (ver `docs/ROADMAP.md`).
5. **Tres proveedores** (`AI_PROVIDER`: `gemini`, `openai-compatible`,
   `anthropic`) vía `app.providers.factory.get_generator()`; no eliminar
   adaptadores ni el `get_generator()` legacy de `app.gemini.client` sin
   revisar importaciones.
6. **Validación estricta antes de renderizar:** `extra="forbid"`, tipos
   exactos, sin `eval`/`exec`; una validación fallida nunca produce una imagen
   parcial.
7. **Seguridad:** la API key viaja solo en la petición, no se guarda ni se
   registra; ningún error la incluye; CORS limitado a localhost.
