# Arquitectura de Pixel Forge AI (AIPixelModel)

## Capas

```
navegador (Next.js / React / TypeScript)
   │  GET  /api/config  → modo, proveedor, modelo, usos restantes (sin secretos)
   │  POST /api/generate { prompt, size, api_key? }
   │  POST /api/modify   { prompt, drawing, image_base64, manual_edits, api_key? }
   ▼
FastAPI  (app/main.py, app/api)
   │  demo: cookie firmada → reserva SQLite → límite IP atómico → cap concurrent
   │  DrawingGenerator (inyectado según AI_PROVIDER o DEMO_PROVIDER)
   ▼
Proveedores (app/providers)
   ├─ factory.py    → selección y validación de capacidades del modelo
   ├─ credentials.py → clave por proveedor, nunca en la respuesta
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

1. El componente `PixelForgeApp` consulta `GET /api/config` al montarse. Según
   la respuesta muestra u oculta el campo de clave: en demo o cuando el servidor
   ya tiene clave, el visitante no introduce ninguna. El usuario escribe la
   descripción, se bloquea el botón y se llama a `generatePixelArt`.
2. `POST /api/generate` valida el cuerpo con Pydantic (longitudes y no vacío).
   El manejador de `RequestValidationError` devuelve un mensaje genérico y no
   incluye los valores de entrada, para no filtrar la clave.
3. El selector de resolución envía `size` (16/32/64). El prompt del sistema indica
   obligatoriamente ese tamaño y `validate_drawing(..., expected_size)` lo exige.
4. `app.providers.credentials.resolve_api_key()` elige la clave: en local, la
   pegada en la UI o la variable del proveedor; en demo, solo `DEMO_API_KEY`.
   `app.providers.factory.get_generator()` elige el adaptador configurado en
   `AI_PROVIDER` (o `DEMO_PROVIDER`) y `capabilities.py` valida que el modelo sea
   de texto compatible. Cada adaptador usa la clave **solo en esa petición**:
   nunca se guarda en estado del módulo, disco ni base de datos.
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

## Flujo de la demo pública

1. `GET /api/config` informa del modo, usos restantes y disponibilidad. En demo
   **redacta** proveedor, modelo y mensajes internos; nunca devuelve secretos.
2. `demo_visitor` crea una cookie `pf_visitor` con un ID aleatorio firmado
   (HMAC con `DEMO_COOKIE_SECRET`, independiente de la clave API), HttpOnly y SameSite. El middleware la
   conserva también en respuestas de error, para que un primer fallo no cambie
   de visitante. La IP se guarda solo como hash con sal del servidor.
3. `DEMO_COOKIE_SECRET` y `DEMO_IP_SALT` se validan al iniciar: si faltan, son
   cortos o iguales a la clave, la demo falla cerrada y no emite cookies.
4. Antes de llamar al proveedor se aplica, en una sola transacción, el límite de
   frecuencia por IP (hash HMAC). `DEMO_TRUSTED_PROXY_IPS` controla si se acepta
   `X-Forwarded-For`.
5. `reserve()` inserta atómicamente una reserva; un `Lock` por visitante y un
   semáforo global ordenan las llamadas locales. `confirm()` descuenta solo si
   la generación y el render terminan bien; `release()` devuelve la reserva si
   falla o caduca. Las modificaciones con IA consumen igual.
6. Los errores 402 y 403 con marcador de límite de gasto y el 429 se registran
   en `provider_failures` y se devuelven como `provider_quota_exhausted`, sin
   descontar usos. El estado se consulta en `GET /api/config`.
7. Al agotarse los 10 usos se responde `demo_limit_reached` (429). El visitante
   no puede enviar su propia clave, proveedor o modelo: se ignoran o rechazan.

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
| `GEMINI_API_KEY` / `OPENAI_API_KEY` / `OPENROUTER_API_KEY` / `ANTHROPIC_API_KEY` | backend | sin valor; uno solo basta |
| `DEMO_MODE` | backend | `false` |
| `DEMO_API_KEY` | backend | sin valor; clave privada de la demo |
| `DEMO_PROVIDER` / `DEMO_MODEL` / `DEMO_BASE_URL` | backend | heredan la configuración local |
| `DEMO_DB_PATH` | backend | `demo.sqlite3` |
| `DEMO_GUEST_LIMIT` | backend | `10` |
| `DEMO_IP_RATE_LIMIT` / `DEMO_IP_WINDOW_SECONDS` | backend | `30` / `60` |
| `DEMO_PROVIDER_COOLDOWN_SECONDS` | backend | `300` |
| `DEMO_COOKIE_SECURE` / `DEMO_COOKIE_SAMESITE` | backend | `false` / `lax` |
| `DEMO_COOKIE_SECRET` / `DEMO_IP_SALT` | backend | sin valor; obligatorios en demo, 32+ chars, distintos |
| `DEMO_MAX_CONCURRENT_GENERATIONS` | backend | `4` |
| `DEMO_TRUSTED_PROXY_IPS` | backend | vacío (ignorar `X-Forwarded-For`) |
| `CORS_ALLOW_CREDENTIALS` | backend | `false` (solo con orígenes exactos) |
| `MAX_PROVIDER_RESPONSE_BYTES` / `MAX_IMAGE_BASE64_CHARS` | backend | `2097152` |
| `BACKEND_URL` | frontend | `http://127.0.0.1:8000` (BFF route handler `/api/*`) |
| `NEXT_PUBLIC_API_URL` | frontend | vacío (mismo origen; opción avanzada) |

Todas las configuraciones viven en `backend/app/core/config.py`. Hay que
reiniciar el backend al cambiarlas. Comprueba siempre que el modelo elegido está
disponible para tu clave (ver README).

## Seguridad

- Sin `eval`, `exec` ni ejecución de código generado: solo se interpretan los once
  comandos definidos, con parámetros tipados.
- `extra="forbid"` y `strict=True` en los modelos Pydantic; unión discriminada por `type`.
- Límites absolutos de coordenadas (0–63) y comprobación adicional contra el
  lienzo elegido.
- API de mismo origen por defecto (BFF `app/api/[...path]/route.ts`); se descartaron los
  rewrites de `next.config.ts` porque fallaban con POST en este entorno. La cookie no depende de CORS.
  CORS configurable con lista exacta; credenciales solo si se activan explícitamente y nunca con `*`.
- Claves solo en variables de entorno del servidor: nunca en SQLite, logs,
  respuestas HTTP ni repositorio. `.env` está excluido de Git.
- La base de datos de la demo guarda solo IDs aleatorios, contadores, hashes de
  IP y fallos del proveedor; jamás claves, prompts ni imágenes.
- Cookie de visitante firmada con secreto exclusivo, HttpOnly y opcionalmente `Secure`;
  la IP se hashea con otro secreto independiente. Sin secretos válidos, la demo no arranca.
- La validación fallida nunca produce una imagen parcial: se renderiza solo
  después de que todo el `Drawing` sea válido.
- La demo pública incorpora identificador anónimo, límite de 10 usos, límite por
  IP, bloqueo por visitante y separación entre cuota del visitante y del
  proveedor. Para producción conviene además un WAF/reverse proxy y PostgreSQL.
