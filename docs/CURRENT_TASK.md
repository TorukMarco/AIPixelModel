# Pixel Forge AI — Estado de la tarea — versión 0.4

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

## FASE 1 — Auditoría completada

- Repositorio inspeccionado, 96/96 pruebas pasan, tag de respaldo `v0.1.0-mvp`.
- Plan registrado en `docs/ROADMAP.md`, decisiones en `docs/DECISIONS.md` y riesgos en `docs/KNOWN_ISSUES.md`.

## FASES 2–5 — Implementadas y verificadas técnicamente

- Motor DSL ampliado a 11 comandos, paletas y dirección artística; resolución
  16/32/64 seleccionable y obligatoria en la respuesta.
- `POST /api/modify` aplica patches sobre la imagen actual y preserva ediciones manuales.
- Editor frontend con lápiz, borrador, cuentagotas, zoom, cuadrícula, undo/redo,
  modificación por IA y recuperación del estado anterior.
- 122 pruebas backend + 6 frontend; typecheck y build correctos.
- Verificación visual end-to-end con proveedor simulado (sin clave real):
  resoluciones, edición, undo/redo, patch, recuperación, zoom/grid y PNG RGBA.
- **Pendiente:** evaluación artística con una clave real; ver `docs/ART_EVALUATION.md`.

## MVP 0.1 completado (conservado)

- Estructura `frontend/`, `backend/`, `docs/` creada desde cero.
- Backend FastAPI con `POST /api/generate` y `GET /api/health`.
- Cliente `google-genai` con salida JSON estructurada y `GEMINI_MODEL` centralizado.
- Esquema Pydantic estricto de seis comandos y validación de límites.
- Motor Pillow RGBA y exportación PNG en Base64.
- Frontend Next.js/React/TypeScript con los cuatro elementos solicitados.
- CORS local, manejo de errores en español y protección de la API key.
- 96 pruebas automáticas superadas; `npm run typecheck` y `npm run build` correctos.
- Normalización interna previa a la validación: extrae el JSON de texto con ruido y
  convierte alias conocidos (`size`, `dimensions`, etc.) sin inventar valores.
- Soporte de tres proveedores: Gemini, OpenAI-compatible (OpenRouter incluido) y Anthropic, seleccionables con `AI_PROVIDER`.

## Verificación pendiente del usuario

- **Generación real verificada por el usuario con OpenRouter** (clave propia,
  modelo gratuito). El pipeline completo funciona de extremo a extremo.
- No se conserva ninguna clave en el repositorio; la clave de prueba publicada en
  el chat debe considerarse comprometida y fue sustituida por el usuario.
- Confirmar que el modelo configurado (`AI_MODEL` o `GEMINI_MODEL`) está
  disponible en la cuenta del usuario; si no, cambiar la variable y reiniciar.
- Probar una generación real con OpenRouter usando una clave **nueva**: una clave
  de prueba fue publicada en el chat por el usuario y debe considerarse comprometida.

## Incidencia resuelta

- El mensaje «No se pudo conectar con Gemini» aparecía incluso con una clave
  válida porque el SDK no podía convertir la unión discriminada de Pydantic en
  `response_schema` y fallaba antes de hacer la petición HTTP. Se sustituyó por
  un JSON Schema plano enviado con `response_json_schema`, manteniendo la
  validación Pydantic posterior. Ahora una clave inválida devuelve 401 con el
  mensaje correcto. Hay una prueba de regresión que lo garantiza.

## Problemas conocidos

- Advertencias no bloqueantes de dependencias: el SDK `google-genai` emite un
  `DeprecationWarning` de typing y Starlette avisa de que `httpx` es obsoleto en
  favor de `httpx2` en `TestClient`. No afectan al funcionamiento.

## No incluido por diseño

Base de datos, cuentas, galerías, historial, capas, herramientas manuales,
configuración avanzada ni despliegue público.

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
