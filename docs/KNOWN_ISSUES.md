# Problemas conocidos y riesgos — 0.2

## Estado del repositorio (2026-12-13)

- La rama de trabajo es `feature/pattern-engine` (HEAD `88f44b1`, árbol
  limpio salvo `backend/data/`, que está ignorado). Nace de `recovery/0.2`
  sobre el commit de cierre `dc02f6e`.
- `recovery/0.2` quedó en `6322b46` y **ya no es la rama de trabajo**: solo
  conserva la base recuperada. Todo el trabajo de las FASES 1–5 vive en
  `feature/pattern-engine`.
- Las cinco fases del prompt maestro están completas y pushadas a
  `origin/feature/pattern-engine`.
- Existe trabajo posterior vivo en otras ramas que **no debe mezclarse** sin
  autorización: `master` = `204bd96` (0.5, 9 commits por delante de
  `origin/master`), `recovery/0.4-stable` / `v0.4-finalizacion` = `e1c7f93`
  (0.4), y los respaldos `backup/beta-2026-12-07`,
  `backup/pre-0.2-recovery-2026-12-07` más el stash
  `backup-beta-before-0.4-recovery`. No eliminar ni reescribir ninguno.
- `backend/data/` (biblioteca de patrones y registro de aprendizaje) está
  excluido del repositorio desde la FASE 6B: los datos locales se conservan
  en disco pero nunca se versionan.

## Heredados del MVP

- El proveedor por defecto en código es Gemini; el usuario verificó OpenRouter con `AI_PROVIDER=openai-compatible`. No existe un `.env` versionado (solo ejemplos), así que la configuración efectiva depende del entorno del proceso.
- `app.gemini.client` conserva un `get_generator()` legacy con el mismo nombre que `app.providers.factory.get_generator`. Los tests usan el de la fábrica; no eliminar sin revisar importaciones.
- `DRAWING_JSON_SCHEMA` y `SYSTEM_PROMPT` son fuentes separadas de la definición de comandos. Todo comando nuevo debe sincronizarse en `models.py`, `validator.py`, `engine.py`, `schema.py` y `prompts.py`.
- `Coordinate` tiene tope 63 y `SIZE` del schema va de 16 a 64; cualquier cambio de resolución debe reflejarse en ambos sitios.
- `docs/TESTING.md` afirmaba que producción usaba siempre `GeminiDrawingGenerator`; se corrige en esta fase.
- Advertencias no bloqueantes: `DeprecationWarning` de `google-genai`, aviso de Starlette sobre `httpx` en `TestClient`.

## Pérdida de información detectada (resuelta en 0.2)

- `GenerateResponse` ahora devuelve `background`, `palette` y `art_direction`,
  además de `commands`. El frontend conserva esos datos y el buffer editable.
- El estado editable ya existe en cliente (`usePixelEditor`) y se envía como
  contexto a `/api/modify`.

## Limitaciones actuales

- La evaluación artística real (cinco instrucciones de referencia) requiere una clave del usuario; sin ella solo se ha validado técnicamente con un proveedor simulado. Ver `docs/ART_EVALUATION.md`.
- El historial de edición se limita a 50 instantáneas y el registro de ediciones manuales a 200 entradas para no consumir memoria excesiva.
- Deshacer/rehacer actúa sobre el buffer de píxeles; el registro enviado como contexto al proveedor incluye todas las ediciones manuales de la sesión, incluso las ya deshechas.
- No hay persistencia entre recargas de página: el estado editable vive en memoria.
- Anthropic no tiene modo JSON nativo; una respuesta mal formada se rechaza.
- No se hará push a GitHub sin autorización explícita.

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
