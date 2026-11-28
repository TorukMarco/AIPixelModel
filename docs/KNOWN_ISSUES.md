# Problemas conocidos y riesgos — inicio de 0.2

## Heredados del MVP

- El proveedor por defecto en código es Gemini; el usuario verificó OpenRouter con `AI_PROVIDER=openai-compatible`. No existe un `.env` versionado (solo ejemplos), así que la configuración efectiva depende del entorno del proceso.
- `app.gemini.client` conserva un `get_generator()` legacy con el mismo nombre que `app.providers.factory.get_generator`. Los tests usan el de la fábrica; no eliminar sin revisar importaciones.
- `DRAWING_JSON_SCHEMA` y `SYSTEM_PROMPT` son fuentes separadas de la definición de comandos. Todo comando nuevo debe sincronizarse en `models.py`, `validator.py`, `engine.py`, `schema.py` y `prompts.py`.
- `Coordinate` tiene tope 63 y `SIZE` del schema va de 16 a 64; cualquier cambio de resolución debe reflejarse en ambos sitios.
- `docs/TESTING.md` afirmaba que producción usaba siempre `GeminiDrawingGenerator`; se corrige en esta fase.
- Advertencias no bloqueantes: `DeprecationWarning` de `google-genai`, aviso de Starlette sobre `httpx` en `TestClient`.

## Pérdida de información detectada

- `GenerateResponse` no devuelve `background`; el frontend recibe `commands` pero no los consume. Hoy el estado editable no existe: solo un PNG Base64.
- No hay prompt, proveedor/modelo ni metadatos de generación en la respuesta.
- Un píxel transparente original no se distingue de uno borrado en el PNG plano.

## Riesgos de la 0.2

- Mantener la compatibilidad del contrato `POST /api/generate` y de los códigos de error.
- Evitar que un patch de IA reemplace silenciosamente ediciones manuales.
- La edición en cliente debe actuar sobre píxeles reales sin alterar las dimensiones lógicas; el grid y el zoom son solo visuales.
- El historial de ediciones debe tener un límite para no consumir memoria excesiva.
- La evaluación artística real (cinco instrucciones de referencia) requiere una clave del usuario; sin ella solo se puede validar técnicamente con mocks. No se inventarán resultados visuales.
- No se hará push a GitHub sin autorización explícita.
