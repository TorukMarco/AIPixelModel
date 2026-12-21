# Pixel Forge AI (AIPixelModel) — Estado de la tarea

## 0.3 — F1 completada: configuración y credenciales

- Auditoría inicial y plan presentados; el usuario confirma conservar el
  pipeline texto → comandos → Pillow y los tres proveedores existentes.
- Investigación de capacidades verificada en documentación oficial: OpenRouter,
  OpenAI, Google AI Studio, Hugging Face y Stability; Anthropic no genera imágenes.
- Claves por proveedor resueltas solo en servidor, con `DEMO_API_KEY` separada.
- Validación de modelos: se rechazan IDs de modelos de imagen y se comprueba el
  catálogo público de OpenRouter cuando está disponible.
- Errores de facturación del proveedor (402/403 con límite) separados de la
  cuota del visitante.
- Pruebas: 142 backend + 9 frontend pasan; `typecheck` correcto.

## 0.3 — F2 completada: demo de 10 generaciones

- SQLite con tres tablas: visitantes (ID aleatorio + usos), actividad por IP
  (solo hash) y fallos del proveedor (sin claves ni prompts).
- Cookie anónima firmada, HttpOnly y SameSite; se conserva también en respuestas
  de error mediante middleware.
- Límite de 10 usos exitosos por visitante; bloqueo por visitante durante toda
  la generación; límite adicional por IP; cuota del proveedor registrada por
  separado y sin descontar usos.
- `/api/config` expone modo, proveedor, modelo y disponibilidad, nunca secretos.
- Pruebas: 153 backend + 9 frontend pasan; `typecheck` correcto.

## 0.3 — F3 completada: frontend adaptable al modo demo

- `GET /api/config` determina si se pide clave; en demo jamás se muestra el
  campo ni se envía una clave del visitante.
- Contador de usos restantes en pantalla, actualizado con cada respuesta.
- Avisos claros de modelo incompatible, proveedor temporalmente indisponible
  y cuota agotada.
- Pruebas: 153 backend + 13 frontend pasan; `typecheck` y `build` correctos.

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
- **FASE 7C (expansión de biblioteca, $0): completada y commiteada** en
  `2d3f754` (código) + commit de documentación de esta misma actualización.
  Informe en `docs/LOCAL_LIBRARY_EXPANSION.md`. Auditoría de skills: **0
  imágenes** en las 4 skills instaladas y en el repo; `pixel-art-forge` es
  una herramienta (MIT, khalil852), no una biblioteca gráfica; el repositorio
  de origen no pudo localizarse → **no se importó ningún recurso de terceros**
  (fuentes no verificables descartados). Recursos nuevos por **creación
  propia** con la skill (forge40, luz `tl`): `espada-hierro-1`
  (weapon_tool), `roca-musgo-1` (terrain) y `moneda-plata-1` (object);
  guía reproducible byte a byte en `backend/data/assets-7c/build-7c.txt`,
  `audit` **8/8** cada uno (24/24) y **24/24** también sobre los renders del
  motor de la app. Puente nuevo `backend/scripts/import_asset_as_pattern.py`
  (no sobrescribe ids, roundtrip píxel a píxel, instanciación por
  resolución, límites DSL, `--dry-run`) con 9 pruebas nuevas: biblioteca
  **3 → 6 patrones**, verificado en vivo (lista=6, búsqueda, filtro,
  `compose` 200; los 3 a la vez → 422 por el límite de 16 colores, esperado).
  Originales y respaldo B1 con hashes SHA-256 idénticos. **249 backend +
  22 frontend = 271**, typecheck y build exit 0. **Sin push.**
  *Trabajo concurrente detectado (otra sesión: `import_grid_spec.py` +
  `backend/data/staging-7c/`): no tocado ni integrado; el usuario optó por
  que cada sesión siga su propia línea.*

- **FASE 7D (consolidación de importadores, auditoría $0): completada y
  commiteada** en `0a6988e`. Informe en `docs/IMPORTERS_AUDIT.md`:
  comparativa de los dos enfoques (A PNG vs B grid-spec) en 13 dimensiones,
  registro con tamaño y SHA-256 del trabajo ajeno protegido
  (`import_grid_spec.py` + `staging-7c/`, 13 ficheros), flujo definitivo de
  6 etapas propuesto, evaluación de utilidad para Godot (tilesets y
  animaciones pendientes) y 10 problemas de compatibilidad. Fase **solo
  lectura**: sin cambios de código, sin tocar datos, sin importaciones
  reales, sin push.
- **FASE 7E (importador unificado, $0): completada y commiteada** en
  `dc06497` (núcleo) + `3f592f0` (pruebas) + `c1d8c09` (CLI) + commit de
  documentación de esta actualización. Informe en
  `docs/UNIFIED_IMPORTER.md`. Núcleo único `backend/scripts/pattern_ingest.py`
  (gates PNG con umbral de alfa, conversión RLE + fusión vertical,
  strict/snap a forge40, parser de grid specs con el bug latente de `.` en
  pico8 corregido, spritesheets por mosaico/bandas/`--atlas` con descarte de
  vacías, `pad_to_canvas` para celdas no cuadradas, colisiones de id
  incluidas las del propio lote, pre-validación DSL del lote y
  `import-log.jsonl`) y CLI `backend/scripts/import_assets.py` con los tres
  adaptadores (`--source png|sheet|grid-spec`) y las seis etapas del flujo
  de la 7D. **63 pruebas nuevas** (46 núcleo + 17 CLI): **312 backend +
  22 frontend = 334**, typecheck y build exit 0. Biblioteca real sin tocar
  (6 patrones, hashes intactos); trabajo ajeno intacto y sin trackear;
  **sin push**. Seis bugs reales cazados por las pruebas (alfa mínimo vs
  máximo en `is_empty_cell`, `.` en pico8, separadores vs mosaico,
  detección ambigua sin separadores, roundtrip en `--snap` y colisión
  intra-lote).

## Punto exacto de continuidad

- Rama: **`master`**, con el merge de `feature/pattern-engine` (cierre
  `b704cc3`) autorizado por el usuario (DECISIONS D21). Commit de
  unificación: **`07a67c4`**. Cadena de la
  feature: `recovery/0.2` → `dc02f6e` → `a6f9cad` → `6322b46` → `d2c300a` →
  `e174409` → `eeb9d1b` → `cb2badb` → `3265dbb` → `e5e0af7` → `88f44b1` →
  `64480ec` → `bc2d0db` → `898ee4e` → `2fa0923` → `2d3f754` → `27ff103` →
  `0a6988e` → `dc06497` → `3f592f0` → `c1d8c09` → `b704cc3`. Pre-merge de
  `master`: `204bd96`, preservado en la rama de seguridad
  `backup/pre-unificacion-7e-2026-12-21` (no borrar).
- Merge resuelto conservando el comportamiento 0.5 de `master` (demo/BFF,
  `/ready`, `/config`, `DemoStudio`/`LocalStudio`) y las adiciones de la
  feature (biblioteca, aprendizaje, importadores unificados, `sessionKey`:
  ambas APIs conviven). Documentación en unión con D19–D21 renumeradas.
- Estado verificado 2026-12-21 tras el merge: backend **400 passed** (17
  ficheros), frontend **37 passed** (6 ficheros) = **437 pruebas**;
  `npm run typecheck` y `npm run build` exit 0. Ninguna prueba consume
  cuota real. Desglose en `docs/TESTING.md`.
- Push de `master` autorizado (D21) y ejecutado en esta operación tras el
  commit de unificación; `origin/feature/pattern-engine` sigue en `b704cc3`.
- **Trabajo de otra sesión protegido y sin trackear:** `backend/scripts/import_grid_spec.py`
  (SHA-256 `3EB30F7C…`) y `backend/data/staging-7c/` (13 ficheros): nunca
  se añaden, modifican ni eliminan.
- **Siguiente paso cuando el usuario lo indique**, según
  `docs/UNIFIED_IMPORTER.md` §9: importar recursos reales $0 con licencia
  verificable (`--source sheet`), integrar `staging-7c/` cuando su autor lo
  permita, ampliar categorías con más assets propios y B4 (evaluación real
  con clave, gasta cuota).
- **`backend/data/` está protegida** desde la FASE 6B (`.gitignore:17`); sus
  contenidos (patrones, `events.jsonl`, `benchmark-7a/`, `assets-7c/`,
  `staging-7c/` de la otra sesión y el respaldo
  `patterns-backup-2026-12-13-b1/`) nunca se trackean.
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

---

## 0.4 — Finalización y pulido (rama v0.4-finalizacion; sin push)

Implementado por fases verificables (commits pequeños, locales; **no push**):

- **A robustez:** `app/providers/retry.py`; reintento correctivo 1× (`invalid_commands`/JSON),
  incl. `palette: list_type`; transporte/5xx 1× backoff; 429 1× `Retry-After` (tope 8 s);
  no reintento auth/cuota/modelo/config; `map_http_error(headers)`; `QuotaExceededError.retry_after`;
  conteo de cuota una vez. 153→195.
- **B proveedores:** validación por capacidad; `openrouter/free`, `*:free`, prefijos; no imagen;
  `model_supports_structured_outputs`; sin proveedor nuevo; JSON estructurado + reintento (no `json_schema` estricto forzado).
- **C calidad artística:** `backend/scripts/art_eval.py`; 10×3; artefactos + revisión humana; NO validado.
- **D editor:** verificado; `Coordinate≤63` NO defecto; tests 64×64.
- **E `/api/modify`:** contrato `width`/`height`; patch estricto; preservación; errores; reintento reusado; tests.
- **F demo:** auditoría; retry no dobla cuota; **single-process SQLite**; no migración.
- **G limpieza:** `get_generator` legacy eliminado; `Pixel Forge AI`; sync contrato; `KNOWN_ISSUES` 0.4.
- **H docs:** README **en inglés** portafolio; instalación; claves; env; proveedores; límites; roadmap; no secretos; no métricas inventadas.
- **I verificación:** ver `TESTING.md`; backend ~195 + frontend 15; typecheck + build; honestos.

**Pendiente humano:** revisión artística visual; clave de proveedor válida para eval real; capturas extra; **push** (sin autorización).
