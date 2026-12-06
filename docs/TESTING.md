# Pixel Forge AI — Pruebas

## Ejecución

Desde la raíz del repositorio:

```powershell
python -m pytest backend/tests -q
```

O desde `backend/`:

```powershell
python -m pytest tests -q
```

Frontend:

```powershell
cd frontend
npm test          # Vitest
npm run typecheck
npm run build
```

## Cobertura

`backend/tests/test_commands.py`

- Los seis comandos (`pixel`, `line`, `rect`, `circle`, `polygon`, `fill`) se validan correctamente.
- Resoluciones permitidas 16, 32 y 64.
- Rechazo de colores inválidos y de tipos incorrectos (float, bool, string).
- Rechazo de comandos desconocidos, campos extra y estructuras malformadas.
- Rechazo de coordenadas fuera del lienzo y de figuras que lo exceden.
- Rechazo de dimensiones > 64 y de tamaños no permitidos.
- Rechazo de más de 512 comandos y de respuestas JSON inválidas.

`backend/tests/test_renderer.py`

- Cada comando produce los píxeles esperados sobre una imagen real de Pillow.
- Modo RGBA, fondo transparente, `fill` respeta los límites de región.
- El PNG codificado en Base64 conserva la transparencia al decodificarlo.
- La resolución de salida es exactamente la resolución lógica.

`backend/tests/test_api.py`

- `GET /api/health`.
- `POST /api/generate` con `FakeGenerator` inyectado mediante
  `app.dependency_overrides[get_generator]`: comprueba dimensiones, comandos
  validados, nombre de archivo, PNG real y que la clave no aparece en la respuesta.
- Errores mapeados: clave inválida (401), cuota (429), respuesta inválida (502),
  comandos inválidos (422) y validación de entrada (400).
- El manejador de errores de validación no devuelve los valores enviados.
- CORS: se permite el origen local y se rechaza un origen externo.
- Traducción de errores del SDK de Gemini para clave inválida y cuota excedida.
- Regresión: el generador envía `response_json_schema` (no `response_schema`
  con uniones discriminadas de Pydantic) y mapea una clave inválida a 401.

`backend/tests/test_configuration.py` (Fase 0.3)

- Precedencia de clave: la pegada en la UI gana en local; si falta, se usa la
  variable del proveedor; en demo se ignora la del visitante y se usa `DEMO_API_KEY`.
- Error `missing_api_key` nombra la variable sin revelar secretos; demo sin clave
  devuelve `demo_unavailable`.
- `capabilities.py` rechaza modelos de imagen (`gpt-image`, Nano Banana,
  `flash-image`) y acepta modelos de texto conocidos; comprueba output modalities
  y endpoints contra el catálogo público de OpenRouter (simulado en pruebas).
- La fábrica acepta proveedor/modelo/base URL de la demo.
- HTTP 402 y 403 con límite de gasto se mapean a `provider_quota_exhausted`.

`backend/tests/test_demo_quota.py` (Fase 0.3)

- SQLite: 10 usos exactos, descuento solo tras éxito, límite por IP,
  seguimiento separado de fallos del proveedor y ninguna clave en el archivo.
- Endpoint demo: usa la clave privada aunque el visitante envíe otra, devuelve
  `remaining` y cookie HttpOnly; una cookie falsificada crea otro visitante.
- Primer fallo no consume usos; error de cuota del proveedor reporta
  `provider_quota_exhausted` sin descontar.
- Límite IP aplicado antes de la llamada al proveedor.
- 16 peticiones concurrentes con el mismo visitante: exactamente 10 éxitos.

`backend/tests/test_providers.py`

- Adaptador OpenAI-compatible: forma de la petición, cabecera Bearer, modo JSON,
  JSON con y sin envoltorio Markdown, rechazo de JSON inválido y mapeo de
  401/404/429/503.
- Adaptador Anthropic: cabeceras `x-api-key` y `anthropic-version`, bloques de
  texto y rechazo de respuestas vacías.
- Parseo compartido: se extrae el JSON aun con texto alrededor; se rechaza si no hay JSON.
- Normalización interna: alias `size`/`dimensions`/`resolution`/`canvas` → `width`/`height`,
  `size` en `rect`/`circle` → `width`/`height`/`radius`. Se comprueba que no inventa
  dimensiones, que no oculta campos desconocidos y que `size: 65` sigue siendo rechazado.
- Fábrica: cada valor de `AI_PROVIDER` selecciona el adaptador correcto y se
  rechaza un proveedor desconocido.
- Falta de `AI_MODEL` produce un error de configuración claro.

## Generador simulado

`tests/conftest.py` define `FakeGenerator`, que devuelve un `Drawing` válido o
lanza un error de aplicación. Se inyecta con `dependency_overrides`, por lo que
**no se realiza ninguna llamada real al proveedor y no se consume cuota**.

La simulación existe exclusivamente en las pruebas. En producción,
`app.providers.factory.get_generator()` selecciona el adaptador configurado en
`AI_PROVIDER` (o `DEMO_PROVIDER`). El modo demo público usa la clave privada del
servidor y sigue llamando al proveedor real: **no hay resultados de ejemplo ni
imágenes simuladas** en la interfaz.

### Frontend

`frontend/tests/pixelEditor.test.ts` (Vitest, 8 pruebas): pintado, borrado,
cuentagotas, deshacer/rehacer, coordenadas fuera de límites, conservación del
registro de ediciones manuales tras un patch de IA y exactitud en 64×64.

`frontend/tests/sessionKey.test.ts` (Vitest, 3 pruebas): clave recién pegada,
reutilización de la clave en memoria y rechazo cuando no hay ninguna.

`frontend/tests/appConfig.test.ts` (Vitest, 4 pruebas): cuándo pedir clave
(según modo demo y clave del servidor) y mensajes de cuota restante/agotada.

### 0.5 — beta privada (ejecutadas en este árbol)

- `test_demo_quota.py`: secretos independientes y fail-closed; firma invalidada
  por rotación; hash de IP con sal dedicada; `X-Forwarded-For` solo desde proxy
  de confianza; reserva/confirmar/liberar y expiración; 10 usos exactos; persistencia
  al reiniciar el store; dos stores concurrentes sin superar 10; rate limit atómico;
  clave del visitante y extras `provider`/`model` rechazados; redacción de
  `/api/config`; 16 llamadas concurrentes → 10 éxitos.
- `test_providers.py`: respuesta sobredimensionada se rechaza; `max_tokens` acotado.
- `frontend/tests/studios.test.ts`: Demo Studio no renderiza campo de clave ni
  configuración técnica; Local Studio conserva el campo; problemas de config se
  muestran sin nombres de secretos.
- `frontend/tests/proxy.test.ts`: URL del BFF de mismo origen y cabeceras
  hop-by-hop que no se reenvían.

Resultado verificado: **208 pruebas backend + 21 frontend pasan**; `npm test`,
`npm run typecheck` y `npm run build` correctos. Ninguna prueba llama a un
proveedor real ni consume cuota. Comprobación adicional en navegador: con
`DEMO_MODE=true`, proveedor apuntado a un puerto cerrado y proxy `/api/*`, una
generación fallida estableció la cookie y el siguiente `/api/config` devolvió
`remaining: 10`, confirmando que la cookie se conserva en el mismo origen.
Cualquier test en rojo se reporta; no se oculta.
