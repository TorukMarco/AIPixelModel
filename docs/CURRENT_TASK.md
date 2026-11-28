# AIPixelModel — Estado de la tarea — versión 0.2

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
