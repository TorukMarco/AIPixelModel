# Pixel Forge AI — Hoja de ruta

## Estado actual (2026-12-09; actualizado 2026-12-21)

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
- **Unificación autorizada (2026-12-21):** el usuario ordenó push, README
  unificado y unificar `feature/pattern-engine` en `master`; la fusión se
  ejecutó con la rama de seguridad `backup/pre-unificacion-7e-2026-12-21`
  (decisión D21 de `DECISIONS.md`). `recovery/0.4-stable` y los respaldos
  siguen intactos.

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

---

## 0.4 — Finalización y pulido (candidata a publicación)

Estado: **implementado y verificado técnicamente**; artefactos de evaluación
artística listos para revisión humana; **calidad artística no auto-validada**.

- **A** robustez de generación: reintento correctivo acotado + reintentos
  diferenciados (`app/providers/retry.py`); `palette`/tipos; conteo de cuota único.
- **B** proveedores/modelos: capacidad real; `openrouter/free`/`:free`; no imagen;
  `model_supports_structured_outputs`; sin proveedor nuevo.
- **C** calidad artística: arnés `scripts/art_eval.py`; revisión humana obligatoria.
- **D** editor manual verificado; `Coordinate≤63` no es defecto; tests 64×64.
- **E** `/api/modify` verificado; `width`/`height`; patch preserva; errores.
- **F** demo auditada; no doble conteo con reintentos; **SQLite single-process**; sin migrar.
- **G** limpieza; `get_generator` legacy eliminado; `Pixel Forge AI`; sync; docs 0.4.
- **H** README en inglés; instalación; claves; env; proveedores; límites; roadmap; seguridad.
- **I** verificación final honesta; sin ocultar tests; **sin push**.

**No incluido:** persistencia/cuentas/galerías; multi-réplica; nuevos proveedores;
generación directa de imágenes; `json_schema` estricto forzado; `size` alias en
`/api/modify.drawing`; renombrar `app.gemini.*`; renombrar salida `aipixelmodel-`;
push/despliegue sin autorización.

---

## 0.5 — Preparación de beta privada (implementada, pendiente de revisión)

Trabajo sobre el estado real: rama `master`, HEAD `e1c7f93`, árbol limpio al
iniciar. **Sin commits, push ni despliegue** en esta fase.

- **E1** secretos independientes `DEMO_COOKIE_SECRET` / `DEMO_IP_SALT`, longitud
  mínima 32, sin fallback, validación fail-closed y pruebas de firma inválida.
- **E2** proxy de mismo origen (`next.config.ts` rewrites `/api/*`), `credentials:
  "include"`, CORS con lista exacta, `X-Forwarded-For` solo desde proxies de
  confianza y verificación en navegador de la cookie HttpOnly.
- **E3** reservas atómicas de cuota en SQLite (reservar/confirmar/liberar), rate
  limit por IP atómico, expiración de reservas y concurrencia entre dos stores.
- **E4** `extra="forbid"`, límites de tamaño de respuesta y de imagen,
  concurrencia global, `/api/ready` y redacción de `/api/config` en demo.
- **E5** separación real `LocalStudio` / `DemoStudio` con `usePixelForge`,
  `GenerationForm` y `EditorPanel` compartidos; pruebas de render SSR.
- **E6** documentación y verificación: **210 pruebas backend, 21 frontend**,
  `typecheck` y `build` correctos, comprobación real de cookie tras proxy.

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
