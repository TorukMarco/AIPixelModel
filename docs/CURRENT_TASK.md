# Pixel Forge AI (AIPixelModel) — Estado de la tarea — versión 0.2

## Tarea activa (2026-12-10): Prompt maestro de reconstrucción y evolución

Ejecución por fases del prompt maestro (Pattern Engine + Learning Engine).
Diseño y criterios de aceptación aprobados por el usuario antes de cada fase.

- **FASE 0 (auditoría): completada.** 0.2 íntegra; trabajo previo sin commit
  (proveedor por petición, clave de sesión, patches con paleta) preservado en
  `6322b46`.
- **FASE 1 (Pattern Engine): completada y commiteada** en
  `d2c300a` (rama `feature/pattern-engine`): `backend/app/pattern_engine/`
  (models, store, search, compose) + 33 pruebas.
- **FASE 2 (Composición): completada y commiteada** en `e174409`:
  endpoints `/api/patterns` (POST/GET/GET{id}/DELETE),
  `POST /api/patterns/compose`, fallback local opt-in en `/api/generate`
  (`fallback: "local"`), CORS + DELETE, `instantiate_centered`. 15 pruebas
  nuevas. Bugs reales encontrados y corregidos: `dy` ignorado en escalado y
  query `Literal` sin coerción (con prueba de regresión).
- **FASE 3 (Learning Engine): completada y commiteada** en `eeb9d1b`:
  módulo `backend/app/learning_engine/` (models, store JSONL append-only,
  extraction), endpoints `POST/GET /api/learning/events`,
  `POST /api/learning/extract`, `POST /api/learning/patterns/{id}/rate`
  (rechazo retira de la biblioteca conservando copia íntegra reimportable).
  25 pruebas nuevas.
- **FASE 4 (Integración con proveedores): completada y commiteada** en
  `cb2badb`: `app/providers/verification.py` (verificación de clave con
  petición de texto, separada de la generación), `POST /api/keys/verify`,
  `POST /api/patterns/from-text`, `pack_patterns()` (mosaico determinista),
  fallback local multi-patrón en `/api/generate` y modo local sin API key con
  `fallback: "local"` (sin `fallback` la clave sigue obligatoria).
  16 pruebas nuevas.
- **FASE 5 (UX + evaluación): completada y commiteada** en `3265dbb`: paneles
  `LibraryPanel` y `LearningPanel` en el frontend (buscar/previsualizar/
  guardar/borrar/aceptar/rechazar patrones, componer desde texto, verificar
  clave, extraer, historial filtrable, reimportar), lógica pura en
  `frontend/lib/library.ts` + 11 pruebas Vitest, y script
  `backend/scripts/eval_quality.py` (FASE 5b, requiere `--confirm`, sin
  ejecución en pruebas) documentado en `docs/ART_EVALUATION.md`.
- **Prueba manual en navegador: completada** (2026-12-10) sobre backend 8000 +
  frontend 3000: búsqueda, filtros, componer desde texto → canvas 32×32,
  guardar/borrar/aceptar/rechazar, extraer y reimportar, todo verificado de
  extremo a extremo. Bug real encontrado y corregido en `e5e0af7`: los
  mensajes de éxito se borraban porque `refresh()` hacía `setMessage(null)`
  después de cada handler (arreglado en ambos paneles, orden refresh →
  mensaje). Verificado: mensaje persiste tras la acción.
- **FASE 6B (protección y documentación): completada y commiteada** en
  `64480ec` (sin push): `.gitignore` con `backend/data/`, `docs/KNOWN_ISSUES.md`
  (rama/HEAD corregidos, mejoras futuras registradas) y `docs/TESTING.md`
  sincronizado (231 backend + 22 frontend = 253, desglose por archivo y
  comandos reales). `git diff --check` limpio; `backend/data/` ignorada y sin
  archivos trackeados.
- **FASE 7A (benchmark artístico local, $0 COP): completada 2026-12-13.**
  Informe en `docs/LOCAL_ART_BENCHMARK.md`. Commit `64480ec` tras revisión
  previa; skill `pixel-art-forge` inspeccionado (26 comandos); código real
  inspeccionado (7 preguntas: generación vs composición vs edición vs
  reutilización); benchmark de 8 assets en `backend/data/benchmark-7a/`
  (`batch` 77 pasos, `audit` **64/64 PASS**, inspección visual correcta);
  salida real de la app en local diagnosticada: **FAIL `palette drift`**
  (patrones sin normalizar a paleta); compatibilidad Godot verificada al
  9/9 (RGBA, alfa binario, tamaños exactos, sin AA). Las 5 instrucciones de
  `docs/ART_EVALUATION.md` **no se tocaron**: se documentó su incompatibilidad
  con el modo local. Propuesta FASE 7B registrada en el informe (B1
  normalizar paleta, B2 audit al guardar, B3 puente skill→app, B4 evaluación
  real con clave). Commits `64480ec` y `bc2d0db` pushados tras autorización.
- **FASE 7B (B1 + B2): completada y commiteada** en `898ee4e` (código) +
  commit de documentación de esta misma actualización. **B1:** los3
  patrones de `backend/data/patterns/` normalizados a `forge40` con paleta
  declarada (respaldo en `patterns-backup-2026-12-13-b1/`; `index.json` no
  cambia porque no contiene colores); verificado en vivo: la salida local de
  `/api/generate` ahora da **7/7 PASS** en `audit` (antes6/7 con
  `palette drift` FAIL). **B2:** módulo
  `backend/app/pattern_engine/quality.py` + campo `quality_warnings` en la
  respuesta de `POST /api/patterns` (advisory, nunca bloquea; avisos de
  deriva, >16 colores y píxeles aislados >2%); la deriva con paleta
  declarada ya la rechazaba `validate_drawing` (400), documentado en los
  tests.9 pruebas nuevas: **240 backend +22 frontend =262**, typecheck y
  build exit 0. En vivo:201+aviso con píxel aislado,400 con deriva, `GET`
  sin el campo nuevo.

## Punto exacto de continuidad

- Rama: `feature/pattern-engine` (sobre `recovery/0.2` → `dc02f6e` →
  `a6f9cad` → `6322b46` → `d2c300a` → `e174409` → `eeb9d1b` → `cb2badb` →
  `3265dbb` → `e5e0af7` → `88f44b1` → `64480ec` → `bc2d0db` → `898ee4e`).
- **HEAD local: `898ee4e` + el commit de documentación de esta misma
  actualización** (2 por delante de `origin/feature/pattern-engine`, cuyo
  HEAD es `bc2d0db`: `64480ec` y `bc2d0db` se **pusharon con autorización
  explícita**). El push de la FASE 7B sigue **pendiente de autorización**.
  No se ha hecho ningún merge.
- Estado verificado 2026-12-13 (tras la FASE 7B): backend **240 passed**,
  frontend **22 passed**, typecheck y build **exit 0**. En la FASE 6B fue
 231 +22 con la misma verificación; la FASE 7A no tocó código.
- **FASE 6B,7A y7B completadas.** Siguiente paso cuando el usuario lo
  indique: B3 (puente skill→app, importar assets de `pixel-art-forge` como
  patrones), B4 (evaluación real con clave nueva, gasta cuota) o merge.
- **`backend/data/` está protegida** desde la FASE 6B (`.gitignore:17`); sus
  contenidos (patrones, `events.jsonl`, `benchmark-7a/` y el respaldo
  `patterns-backup-2026-12-13-b1/`) nunca se trackean.
- **Pendiente de autorización:** el push de la FASE 7B (`898ee4e` + commit
  de docs), cualquier merge (`master`/`recovery/0.2`) y el push de
  `recovery/0.2`, que sigue en `a6f9cad`.
- **Pendiente desde 0.2:** evaluación artística con proveedor real
  (`docs/ART_EVALUATION.md`).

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
