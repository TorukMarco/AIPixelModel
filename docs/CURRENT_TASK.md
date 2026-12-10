# Pixel Forge AI (AIPixelModel) — Estado de la tarea — versión 0.2

## Tarea activa (2026-12-09)

**Preparar la documentación para Google Antigravity.** Sin funcionalidades
nuevas, sin tocar código fuente ni dependencias.

- Contexto permanente para agentes: `AGENTS.md` en la raíz.
- Reglas modulares de Antigravity: `.agents/rules/` (`development.md`,
  `art-quality.md`, `architecture.md`, `git-safety.md`).
- Documentación técnica revisada en `docs/` (README y los diez documentos).

## Punto exacto de continuidad

- Rama de trabajo: `recovery/0.2`, HEAD = `dc02f6e9548d4b79604c0b4cf61d03e22eac0d19`
  (cierre de la 0.2, tag `v0.2.0`), árbol limpio.
- Estado verificado el 2026-12-09 sobre ese commit:
  - `python -m pytest backend/tests -q` → **122 passed**.
  - `npm test` (Vitest) → **6 passed**.
  - `npm run typecheck` → sin errores.
  - `npm run build` → correcto (verificado también el 2026-12-07 tras la
    recuperación; el build de producción no se repitió el 09-12).
- **Pendiente principal:** evaluación artística con proveedor real
  (cinco instrucciones de referencia en 16/32/64); ver `docs/ART_EVALUATION.md`.
- Siguiente paso cuando el usuario lo indique: continuar la estabilización de
  0.2 sin incorporar cambios de 0.3/0.4/0.5 sin autorización.

## Base recuperada 0.2 — lo que ya está implementado y verificado

- Motor DSL ampliado a 11 comandos, paletas y dirección artística; resolución
  16/32/64 seleccionable y obligatoria en la respuesta.
- `POST /api/modify` aplica patches sobre la imagen actual y preserva
  ediciones manuales; «Recuperar estado anterior» revierte el patch.
- Editor frontend con lápiz, borrador, cuentagotas, zoom, cuadrícula,
  undo/redo, modificación por IA y recuperación del estado anterior.
- 122 pruebas backend + 6 frontend; typecheck y build correctos.
- Verificación visual end-to-end con proveedor simulado (sin clave real):
  resoluciones, edición, undo/redo, patch, recuperación, zoom/grid y PNG RGBA.
- **Pendiente:** evaluación artística con una clave real; ver
  `docs/ART_EVALUATION.md`.

## Verificación del usuario (registrada en 0.2)

- **Generación real verificada por el usuario con OpenRouter** (clave propia,
  modelo gratuito): el pipeline completo funciona de extremo a extremo.
- El modelo configurado (`AI_MODEL` o `GEMINI_MODEL`) debe estar disponible en
  la cuenta del usuario; si no, cambiar la variable y reiniciar el backend.
- Una clave de prueba fue publicada en el chat por el usuario: se considera
  comprometida y fue sustituida. No conservar claves en el repositorio.
- **Pendiente del usuario:** repetir una generación real con una clave
  **nueva** y realizar la evaluación artística de las cinco instrucciones de
  referencia (no verificada; no marcarla como completada).

## Historial MVP 0.1 (conservado)

- Estructura `frontend/`, `backend/`, `docs/` creada desde cero.
- Backend FastAPI con `POST /api/generate` y `GET /api/health`.
- Cliente `google-genai` con salida JSON estructurada y `GEMINI_MODEL`
  centralizado.
- Esquema Pydantic estricto y validación de límites; motor Pillow RGBA y
  exportación PNG en Base64.
- Frontend Next.js/React/TypeScript; CORS local, errores en español y
  protección de la API key.
- 96 pruebas automáticas; normalización interna previa a la validación;
  soporte de tres proveedores (`AI_PROVIDER`).

## Incidencia resuelta (0.1 → 0.2)

- El mensaje «No se pudo conectar con Gemini» aparecía incluso con una clave
  válida porque el SDK no convertía la unión discriminada de Pydantic en
  `response_schema` y fallaba antes de la petición HTTP. Se sustituyó por un
  JSON Schema plano enviado con `response_json_schema`, manteniendo la
  validación Pydantic posterior. Hay prueba de regresión.

## Problemas conocidos

- Advertencias no bloqueantes: `DeprecationWarning` de typing en `google-genai`
  y aviso de Starlette sobre `httpx` en `TestClient` (Python 3.14). No afectan
  al funcionamiento. Detalle en `docs/KNOWN_ISSUES.md`.

## No incluido por diseño

Base de datos, cuentas, galerías, historial persistente, capas, configuración
avanzada ni despliegue público.
