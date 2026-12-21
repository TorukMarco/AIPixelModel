# Problemas conocidos y riesgos

## Estado del repositorio (2026-12-13; actualizado 2026-12-21)

- La rama de trabajo de las FASES 1–7E fue `feature/pattern-engine`, nacida
  de `recovery/0.2` sobre el commit de cierre `dc02f6e`.
- `recovery/0.2` quedó en `6322b46` y **ya no es la rama de trabajo**: solo
  conserva la base recuperada.
- **Unificación autorizada (2026-12-21):** el usuario autorizó push, README
  unificado y unificar `feature/pattern-engine` en `master`
  (ver `DECISIONS.md` D21), con la rama de seguridad
  `backup/pre-unificacion-7e-2026-12-21`. Siguen sin tocarse y no deben
  eliminarse ni reescribirse: `recovery/0.4-stable` / `v0.4-finalizacion` =
  `e1c7f93`, los respaldos `backup/beta-2026-12-07` y
  `backup/pre-0.2-recovery-2026-12-07`, y el stash
  `backup-beta-before-0.4-recovery`.
- `backend/data/` (biblioteca de patrones y registro de aprendizaje) está
  excluido del repositorio desde la FASE 6B: los datos locales se conservan
  en disco pero nunca se versionan.

## Resueltos en 0.4

- ~~`invalid_commands (palette: list_type)` sin reintento~~ → validación estricta
  + **un reintento correctivo acotado** con pista segura del campo (`app/providers/retry.py`).
- ~~429 sin `Retry-After`, sin reintento diferenciado~~ → reintento único con
  espera controlada respetando `Retry-After` (tope 8 s); 5xx/transporte 1× con backoff;
  **sin** reintento en `invalid_api_key`, `provider_quota_exhausted`, `model_unavailable`,
  configuración, validación de usuario; **no** bucles infinitos; **conteo de cuota una sola vez**.
- ~~`openrouter/free` rechazado por prefijo~~ → aceptado si está en catálogo;
  validación por **capacidad real**; prefijos ampliados; fallback offline.
- ~~`Coordinate` tope 63 "vs 64×64"~~ → **no es defecto**: 64×64 usa 0..63;
  `_check_bounds` valida contra `width/height`; `PositiveSize≤64` + `x+width<=W`.
  Añadidos tests de borde. **Mantener `Coordinate` y tamaños en sync si cambia resolución.**
- ~~`app.gemini.client.get_generator` legacy duplicado~~ → **eliminado** (0 referencias;
  usar `app.providers.factory.get_generator`).
- ~~docs `AIPixelModel` / ROADMAP 0.2~~ → **Pixel Forge AI**, 0.4.
- Nombre de salida `aipixelmodel-{w}x{h}.png` se **mantiene** por compatibilidad (MVP).

## Verificado técnicamente, pendiente humano

- **Calidad artística real NO validada automáticamente.** Arnés reproducible
  `backend/scripts/art_eval.py`; artefactos + plantilla de revisión humana. Ver `ART_EVALUATION.md`.
  No se marca mejora artística sin evidencia visual. *(Este modelo no puede inspeccionar imágenes.)*
- **Capturas reales adicionales:** existe `docs/screenshots/ui-local.jpeg`; más capturas pendientes de revisión humana.

## Limitaciones actuales

- Sin persistencia entre recargas; sin cuentas/galerías/historial; estado editable y clave pegada en memoria.
- Historial 50 snapshots; ediciones manuales 200.
- **Anthropic sin modo JSON nativo**; validación estricta + reintento correctivo; malformada puede rechazarse.
- **SQLite demo single-process.** No multi-réplica; para escalar, base compartida (no incluido).
- La demo sin cuentas no es autenticación: borrar cookie + cambiar IP = nuevo visitante.
- Rotar `DEMO_COOKIE_SECRET` invalida las cookies existentes; rotar `DEMO_IP_SALT`
  cambia los hashes de IP (puede reiniciar el contador de rate limit por IP).
  Ninguno se deriva ya de `DEMO_API_KEY`.
- Cuota del proveedor separada; `provider_available` por cooldown; sin reintento infinito.
- `DRAWING_JSON_SCHEMA` + `SYSTEM_PROMPT` fuentes separadas; sincronizar con los 11 comandos;
  `PATCH_JSON_SCHEMA`/`PATCH_SYSTEM_PROMPT` con `PatchPayload`; `Palette` 1..16 `#RRGGBB`.
- Paquete `app.gemini.*` (prompts/schema) compartido por proveedores; no renombrar en 0.4.
- Payload cliente `/api/modify.drawing` **no** se normaliza (estricto `width`/`height`, sin `size`).
- Con SQLite, las reservas atómicas coordinan dos procesos que comparten el
  archivo, pero el almacenamiento sigue siendo local: sin volumen persistente o
  con varias réplicas en discos distintos, las cuotas divergen. No se migra a
  PostgreSQL sin evidencia de despliegue multi-réplica.
- El proxy de mismo origen beneficia la cookie, pero el límite por IP ve al
  proxy salvo que se configure `DEMO_TRUSTED_PROXY_IPS` con su IP exacta.
- `GET /api/ready` comprueba secretos y acceso a SQLite; no sustituye monitorización.
- Algunos modelos gratuitos de OpenRouter son de razonamiento y devuelven el
  texto en `reasoning_content`/`reasoning` con `content` vacío; el adaptador
  OpenAI-compatible ya los acepta, pero el modelo por defecto de la verificación
  local se cambió a `google/gemma-4-31b-it:free` (texto, `response_format`).
  Los límites por minuto del proveedor pueden devolver 429.
- Warnings no bloqueantes: `google-genai` `DeprecationWarning`, Starlette `httpx2` en `TestClient`.
- `npm`/`pip` no fijados a un solo gestor extra; requisitos base Python 3.10+/Node 18+.
- Deshacer/rehacer actúa sobre el buffer de píxeles; el registro enviado como contexto al proveedor incluye todas las ediciones manuales de la sesión, incluso las ya deshechas.
- No se hará push a GitHub sin autorización explícita.

## Reintentos: interacción con cuota

- Reintentos **dentro** de una llamada lógica; **no** duplican descuento de usos.
- Visitante descuenta **una vez** al éxito final; fallo interno/proveedor no descuenta.
- Cuota del proveedor `record_provider_failure` **una vez** al fallo final; no duplicado por reintento.
- Reintento 429 no supera el límite por visitante (bajo el lock por visitante).

## Mejoras futuras (aplazadas en la FASE 6B)

Pendientes de autorización; ninguno bloquea el funcionamiento actual.

- **CI (GitHub Actions) — prioridad alta.** Ejecutaría las 253 pruebas, el
  `typecheck` y el `build` en cada push. Utilidad: hoy nada verifica el
  repositorio salvo que alguien lance los comandos a mano, así que una
  regresión puede entrar sin detectarse. Coste bajo, sin dependencias nuevas
  en el proyecto.
- **Linter y formatter (`ruff` en Python, `eslint` + `prettier` en el
  frontend) — prioridad media.** Detecta estilo, código muerto y errores
  comunes antes de ejecutar las pruebas. Utilidad: reduce ruido en revisiones
  y unifica formato. Coste: introduce dependencias de desarrollo y puede
  requerir un primer formato de todo el árbol.
- **Lockfile de dependencias — prioridad media.** Anclar las versiones
  efectivamente usadas (hoy `requirements.txt` solo declara rangos y el
  frontend usa rangos en `package.json`). Utilidad: evita que una publicación
  ajena rompa el build sin aviso. Coste: hay que regenerarlo y actualizarlo de
  forma deliberada; por eso se aplazó para no cambiar versiones sin
  autorización.
