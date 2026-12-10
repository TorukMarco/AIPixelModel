# Pixel Forge AI — Hoja de ruta

## Estado actual (2026-12-09)

- **Versión de referencia: 0.2**, commit de cierre
  `dc02f6e9548d4b79604c0b4cf61d03e22eac0d19` (tag `v0.2.0`), rama
  `recovery/0.2` con árbol limpio.
- **FASES 1–5 de la 0.2 completadas técnicamente** (ver abajo). Pendiente la
  evaluación artística con proveedor real (`docs/ART_EVALUATION.md`).
- Objetivo inmediato: **recuperar y estabilizar la experiencia de 0.2** como
  base de desarrollo con Google Antigravity, sin incorporar cambios de
  versiones posteriores (0.3/0.4/0.5) sin autorización.
- Trabajo posterior existente sin tocar: `master` (0.5, 9 commits sin subir),
  `recovery/0.4-stable` y respaldos — ver `docs/KNOWN_ISSUES.md`.

## FASE 1 — Auditoría (completada)

- Repositorio inspeccionado: 56 archivos versionados, un commit base
  `47d1ce2`, árbol limpio.
- Pruebas entonces: **96/96 pasan**.
- Respaldo Git local: tag `v0.1.0-mvp` (sin push).
- Arquitectura encontrada:
  - Backend FastAPI + Pydantic + Pillow; 6 comandos; proveedores Gemini /
    OpenAI-compatible / Anthropic; normalización previa a la validación.
  - Frontend Next.js + React + TypeScript; canvas repintado desde PNG Base64;
    sin editor ni estado serializable.
- Riesgos en `docs/KNOWN_ISSUES.md`, decisiones en `docs/DECISIONS.md`.

## FASE 2 — Motor artístico (backend completado)

- DSL ampliado: `rect_outline`, `ellipse`, `ellipse_outline`,
  `polygon_outline`, `cluster` (11 comandos en total).
- `palette` y `art_direction` opcionales en el contrato `Drawing`.
- Resolución 16/32/64 seleccionable de extremo a extremo.
- Pruebas de cada comando, límites, resoluciones y transparencia.

## FASE 3 — Dirección artística y generación (backend completado)

- Prompt de sistema orientado a recursos ambientales individuales.
- Dirección artística estructurada en una sola llamada.
- Modificaciones por IA como patches sobre la imagen actual, sin regenerar
  el recurso completo.
- Pruebas con proveedor simulado; sin gasto de cuota.

## FASE 4 — Editor (completada)

- Herramientas: lápiz, borrador, selector de color, zoom, cuadrícula,
  deshacer, rehacer.
- Estado editable: buffer RGBA real + historial + comandos originales +
  ediciones manuales.
- Descarga desde el buffer editado, con resolución lógica y transparencia.
- Pruebas unitarias del estado del editor.

## FASE 5 — Integración y validación (completada técnicamente)

- Pruebas completas backend + frontend; typecheck y build.
- Documentación 0.2 actualizada: README, ARCHITECTURE, REQUIREMENTS, ROADMAP,
  CURRENT_TASK, DECISIONS, KNOWN_ISSUES, PIXEL_COMMANDS, TESTING.
- **Evaluación artística de las cinco instrucciones de referencia en 16/32/64:
  pendiente** (requiere clave real; ver `docs/ART_EVALUATION.md`).
- Commits pequeños y descriptivos. **Sin push sin autorización explícita.**

## Próximos objetivos (requieren orden del usuario)

1. Estabilizar la base 0.2 con Antigravity (documentación y reglas: hecho
   2026-12-09; validar el flujo con un agente nuevo).
2. Evaluación artística real con clave del usuario (bloqueante para hablar de
   calidad artística).
3. Solo después, y con autorización, valorar nuevas funcionalidades.

## Compatibilidad

El MVP 0.1 debe seguir funcionando: `POST /api/generate` con
`{api_key, prompt}`, `GET /api/health`, errores, PNG RGBA y nombre
`aipixelmodel-{w}x{h}.png`. Las ampliaciones son aditivas; ningún campo
existente se elimina.
