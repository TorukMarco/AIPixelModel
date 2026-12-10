# Arquitectura de AIPixelModel (Pixel Forge AI)

> Versión de referencia: **0.2** — commit `dc02f6e9548d4b79604c0b4cf61d03e22eac0d19`
> (tag `v0.2.0`). Este documento describe la arquitectura de esa versión; no
> incorpora cambios de 0.3/0.4/0.5.

## Capas

```
navegador (Next.js / React / TypeScript)
   │  POST /api/generate { api_key, prompt, size }
   │  POST /api/modify   { api_key, prompt, drawing, image_base64, manual_edits }
   ▼
FastAPI  (app/main.py, app/api)
   │  DrawingGenerator (inyectado según AI_PROVIDER)
   ▼
Proveedores (app/providers)
   ├─ Gemini        → google-genai
   ├─ OpenAI-compatible → httpx (OpenAI, OpenRouter, Groq, ...)
   └─ Anthropic     → httpx
   │  texto/JSON -> parseo y validación Pydantic
   ▼
Comandos (app/commands): esquema estricto + comprobación de límites
   │  Drawing validado
   ▼
Renderer (app/renderer): Pillow RGBA → PNG Base64
   │  respuesta JSON
   ▼
canvas HTML (16/32/64 píxeles reales, escalado pixelated)
   │  buffer RGBA editable + historial local
   ▼
PNG desde el canvas editado (descarga)
```

## Flujo de una generación

1. El usuario introduce la clave y la descripción. El componente `PixelForgeApp`
   captura ambos valores, bloquea el botón, borra la clave del campo y llama a
   `generatePixelArt`.
2. `POST /api/generate` valida el cuerpo con Pydantic (longitudes y no vacío).
   El manejador de `RequestValidationError` devuelve un mensaje genérico y no
   incluye los valores de entrada, para no filtrar la clave.
3. El selector de resolución envía `size` (16/32/64). El prompt del sistema indica
   obligatoriamente ese tamaño y `validate_drawing(..., expected_size)` lo exige.
4. `app.providers.factory.get_generator()` elige el adaptador configurado en
   `AI_PROVIDER`. Cada adaptador usa la clave **solo en esa petición**: nunca se
   guarda en estado del módulo, disco ni base de datos.
   - Gemini: `genai.Client(api_key=...)` con `response_json_schema`.
   - OpenAI-compatible: `POST {OPENAI_BASE_URL}/chat/completions` con
     `Authorization: Bearer …` y `response_format: {"type": "json_object"}`.
   - Anthropic: `POST {ANTHROPIC_BASE_URL}/messages` con `x-api-key` y
     `anthropic-version`.
5. `app/providers/parsing.py` convierte el texto recibido en JSON: acepta un
   envoltorio ` ```json … ``` ` y extrae el objeto `{...}` aunque haya texto
   alrededor. `app/providers/normalization.py` mapea alias conocidos (`size`,
   `dimensions`, `resolution`, `canvas`; `size` en `rect`/`circle`) a los campos
   del contrato, sin inventar valores ni ocultar campos desconocidos. Después se
   valida con `validate_drawing`.
6. `validate_drawing` aplica el esquema estricto (sin campos extra, tipos exactos,
   colores `#RRGGBB`, paleta opcional, tamaños 16/32/64, máximo 512 comandos) y
   verifica que todas las operaciones estén dentro del lienzo.
7. `render` dibuja sobre `Image.new("RGBA", ...)`; `encode_png_base64` devuelve
   el PNG original. El frontend lo pinta en un `<canvas>` sin suavizado, mantiene
   un buffer RGBA editable con historial y descarga el estado actual del canvas.

## Flujo de una modificación por IA

1. El usuario escribe una instrucción local y vuelve a pegar su API key.
2. `POST /api/modify` valida el `Drawing` actual y la imagen RGBA enviada desde el
   canvas, comprobando que coinciden en resolución.
3. El adaptador configurado genera un patch con `PATCH_SYSTEM_PROMPT` y el estado
   actual como contexto (comandos, paleta y ediciones manuales).
4. `validate_patch` valida los comandos del patch contra el lienzo y la paleta
   actuales. `render_over` los aplica **sobre** la imagen recibida, sin borrarla.
5. La respuesta incluye los comandos aplicados y el nuevo PNG. El frontend guarda
   la imagen anterior para poder recuperarla y continúa editando sobre la nueva.

## Estado editable

- Backend: `Drawing` (`width`, `height`, `background`, `palette`, `art_direction`,
  `commands`) es la fuente semántica. `GenerateResponse` expone todos esos campos.
- Frontend: `usePixelEditor` mantiene un buffer `Uint8ClampedArray` RGBA real,
  pilas de undo/redo (máximo 50 instantáneas) y el registro de ediciones manuales.
- `lib/pixelEditor.ts` contiene la lógica pura: pintar, borrar, leer color,
  deshacer, rehacer y conservar el contexto manual para patches posteriores.
- El zoom y la cuadrícula son capas visuales; no cambian `canvas.width/height`.
- La descarga usa `canvas.toDataURL("image/png")`, por lo que incluye las
  ediciones manuales sin alterar resolución ni transparencia.

## Modelo de errores

`app/core/errors.py` define errores de aplicación con código, estado HTTP y
mensaje en español. `app/main.py` los convierte a:

```json
{ "error": { "code": "quota_exceeded", "message": "..." } }
```

- Gemini: `app/gemini/client.py` traduce las excepciones del SDK.
- OpenAI-compatible y Anthropic: `app/providers/errors.py` mapea códigos HTTP
  401/403 → clave inválida, 404 → modelo no disponible, 429 → cuota,
  5xx → conexión, resto → respuesta inválida.

En ningún caso se incluye la clave ni el texto original de la excepción. Los
comandos inválidos dan 422 y un fallo de renderizado, 500.

## Configuración

| Variable | Dónde | Valor por defecto |
| --- | --- | --- |
| `AI_PROVIDER` | backend | `gemini` (`gemini`, `openai-compatible`, `anthropic`) |
| `AI_MODEL` | backend | sin valor (obligatorio salvo Gemini) |
| `OPENAI_BASE_URL` | backend | `https://api.openai.com/v1` |
| `ANTHROPIC_BASE_URL` | backend | `https://api.anthropic.com/v1` |
| `AI_TIMEOUT_SECONDS` | backend | `60` |
| `GEMINI_MODEL` | backend | `gemini-2.5-flash` |
| `CORS_ORIGINS` | backend | `http://localhost:3000,http://127.0.0.1:3000` |
| `MAX_PROMPT_CHARS` | backend | `1000` |
| `MAX_DRAW_COMMANDS` | backend | `512` |
| `NEXT_PUBLIC_API_URL` | frontend | `http://localhost:8000` |

Todas las configuraciones viven en `backend/app/core/config.py`. Hay que
reiniciar el backend al cambiarlas. Comprueba siempre que el modelo elegido está
disponible para tu clave (ver README).

## Seguridad

- Sin `eval`, `exec` ni ejecución de código generado: solo se interpretan los once
  comandos definidos, con parámetros tipados.
- `extra="forbid"` y `strict=True` en los modelos Pydantic; unión discriminada por `type`.
- Límites absolutos de coordenadas (0–63) y comprobación adicional contra el
  lienzo elegido.
- CORS restringido al frontend local; sin credenciales.
- Sin base de datos ni archivos de configuración que contengan secretos.
- La validación fallida nunca produce una imagen parcial: se renderiza solo
  después de que todo el `Drawing` sea válido.
- Uso previsto: localhost. Para exponerlo públicamente harían falta
  autenticación, control de abuso y una revisión de seguridad adicional.
