# Problemas conocidos y riesgos — inicio de 0.2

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
- No hay persistencia entre recargas de página: el estado editable y la clave API viven en memoria; al recargar hay que pegar la clave de nuevo.
- Anthropic no tiene modo JSON nativo; una respuesta mal formada se rechaza.
- No se hará push a GitHub sin autorización explícita.

## Incorporado en 0.3

- La validación de modelos usa un catálogo local de prefijos y, cuando está
  disponible, el catálogo público de OpenRouter (caché de una hora). Un modelo
  nuevo válido podría no estar en la lista de prefijos: hay que añadirlo allí.
- La demo con SQLite de un único proceso no se comparte entre réplicas; para
  escalar horizontalmente hay que mover `visitors`, `ip_activity` y
  `provider_failures` a PostgreSQL con transacciones `SELECT … FOR UPDATE`.
- Una visita que borra la cookie y cambia de IP obtiene un nuevo visitante y
  10 usos nuevos: es una demo sin cuentas, no un sistema de autenticación.
- `DEMO_API_KEY` se usa también como sal para firmar la cookie y hashear IPs;
  rotarla invalida las cookies existentes.
- Los modelos de texto pueden devolver comandos inválidos; el error es legible
  pero no hay reintento automático.
