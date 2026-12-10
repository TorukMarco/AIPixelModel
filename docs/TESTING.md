# AIPixelModel — Pruebas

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
npm run typecheck
npm run build
```

## Cobertura

`backend/tests/test_commands.py`

- Los once comandos (`pixel`, `line`, `rect`, `rect_outline`, `circle`,
  `ellipse`, `ellipse_outline`, `polygon`, `polygon_outline`, `cluster`,
  `fill`) se validan correctamente.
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
`AI_PROVIDER` (Gemini, OpenAI-compatible o Anthropic). No hay un modo de
demostración ni resultados de ejemplo en la interfaz.

### Frontend

`frontend/tests/pixelEditor.test.ts` (Vitest, 6 pruebas): pintado, borrado,
cuentagotas, deshacer/rehacer, coordenadas fuera de límites y conservación del
registro de ediciones manuales tras un patch de IA.

Resultado verificado el **2026-12-09** sobre `recovery/0.2`
(commit `dc02f6e`): **122 pruebas backend + 6 pruebas frontend pasan**;
`npm run typecheck` sin errores. El build de producción (`npm run build`) se
verificó correctamente el 2026-12-07 tras la recuperación de la rama.

Recuerda: estas pruebas usan un proveedor simulado y **no validan la calidad
artística** (ver `docs/ART_EVALUATION.md`).
