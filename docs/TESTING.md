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

Frontend (desde `frontend/`):

```powershell
npm test             # Vitest: todas las pruebas
npm run typecheck    # tsc --noEmit
npm run build        # next build
```

Una sola prueba o fichero:

```powershell
python -m pytest backend/tests/test_pattern_engine.py -q
cd frontend
npx vitest run tests/library.test.ts
```

## Recuento (verificado el 2026-12-21)

| Conjunto | Ficheros | Pruebas |
|---|---|---|
| Backend | 17 | **400** |
| Frontend | 6 | **37** |
| **Total** | 23 | **437** |

Reparto backend por fichero (colección real, incluye parametrizaciones):

| Fichero | Pruebas |
|---|---|
| `test_commands.py` | 70 |
| `test_pattern_ingest.py` | 46 |
| `test_providers.py` | 37 |
| `test_pattern_engine.py` | 34 |
| `test_api.py` | 28 |
| `test_learning_engine.py` | 25 |
| `test_configuration.py` | 22 |
| `test_retry.py` | 21 |
| `test_demo_quota.py` | 23 |
| `test_import_assets.py` | 17 |
| `test_renderer.py` | 16 |
| `test_provider_integration.py` | 16 |
| `test_pattern_api.py` | 15 |
| `test_capabilities.py` | 10 |
| `test_pattern_quality.py` | 9 |
| `test_import_asset_as_pattern.py` | 9 |
| `test_art_eval.py` | 2 |

Reparto frontend: `pixelEditor.test.ts` 11, `library.test.ts` 11,
`sessionKey.test.ts` 5, `appConfig.test.ts` 4, `studios.test.ts` 3,
`proxy.test.ts` 3.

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

`backend/tests/test_pattern_engine.py` (Pattern Engine, 34 pruebas)

- Modelo `Pattern` estricto: campos válidos, etiquetas normalizadas y sin
  duplicados, y rechazo de campo desconocido, categoría inválida, id ilegal,
  calidad fuera de rango, comandos vacíos, `size` de estructura no admitido,
  resoluciones y etiquetas incorrectas; deduplicación de resoluciones.
- Almacén local: guardado y lectura conservan los metadatos, listado
  ordenado, `get` inexistente, borrado de patrón e índice, rechazo de DSL
  ilegal, error claro con fichero corrupto, rechazo de ids con path
  traversal, creación y reconstrucción del `index.json`.
- Búsqueda determinista: orden estable, insensible a acentos, sin coincidencias,
  filtros de categoría y resolución, consulta vacía y límite `limit`.
- Instanciado: identidad, escalado hacia arriba y abajo, resolución no
  admitida, desplazamiento vertical y colocación fuera de lienzo.
- Composición: conserva el orden de pintado, fusiona paletas disjuntas,
  rechaza paleta de más de 16 colores y lista vacía, y el resultado pasa la
  validación estricta del DSL.

`backend/tests/test_pattern_api.py` (endpoints de biblioteca, 15 pruebas)

- `POST /api/patterns` devuelve 201 y el `GET` correspondiente hace
  roundtrip; 400 con la forma de error estándar ante patrón inválido o DSL
  ilegal.
- `GET /api/patterns` con filtros; 404 en inexistente; `DELETE` de patrón y
  de borrado repetido.
- `POST /api/patterns/compose` devuelve el PNG renderido en el tamaño
  pedido, admite colocación y dos patrones, y responde 404 / 422 / 400 según
  el caso.
- `POST /api/generate` con `fallback` cae a la biblioteca cuando el proveedor
  falla, conserva el error del proveedor sin `fallback` y lo conserva
  también cuando no hay patrón coincidente.
- `instantiate_centered` deja el contenido dentro del lienzo.

`backend/tests/test_pattern_quality.py` (calidad advisory al guardar, 9 pruebas)

- Análisis unitario: patrón limpio sin avisos; deriva de paleta reportada con
  el color exacto; sin paleta declarada no se evalúa la deriva; píxeles
  aislados por encima del 2%; más de 16 colores; helpers de colores usados y
  píxeles aislados sobre el renderer real.
- API: `POST /api/patterns` devuelve `quality_warnings` (vacío en patrón
  limpio), el `GET` correspondiente **no** incluye ese campo, los píxeles
  aislados avisan sin bloquear el guardado, y la deriva con paleta declarada
  la rechaza la puerta DSL existente (400 `invalid_request`).

`backend/tests/test_import_asset_as_pattern.py` (puente PNG → patrón, 9 pruebas)

- Conversión sin pérdidas: los comandos re-renderizados con el motor de la
  aplicación reproducen el PNG fuente píxel a píxel, y un bloque 10×8 colapsa
  en un único `rect` (fusión vertical).
- Rechazo de entradas ilegales para el proyecto: color fuera de `forge40`,
  alfa no binario, dimensiones no cuadradas de 16/32/64 y más de 16 colores.
- Integración con el almacén: `main` importa en la raíza indicada con
  `origin: "imported"` y resoluciones declaradas; una segunda ejecución con
  el mismo id **no sobrescribe** (sale 1 y el fichero queda idéntico);
  `--dry-run` no escribe nada; un id ya presente en la biblioteca bloquea la
  importación sin tocar el patrón existente.

`backend/tests/test_pattern_ingest.py` (núcleo de ingesta de la FASE 7E, 46 pruebas)

- Gates de entrada: rechazo de no-RGBA, de tamaños distintos de 16/32/64
  cuadrados y de alfa no binario; `alpha_threshold` cuantiza antes de
  validar; archivo inexistente y PNG intacto tras guardar/cargar.
- Conversión: roundtrip píxel a píxel, fusión vertical en `rect`, modo
  estricto que rechaza color fuera de `forge40`, modo `snap` que aproxima y
  reporta cada conversión, imagen sin píxeles opacos rechazada y
  `snap_to_forge40` identidad dentro de la paleta.
- Payload y verificación: metadatos de importación (`origin`, versión,
  calidad), paleta ordenada y única, rechazo de más de 16 colores y de más
  de `max_commands`, resoluciones solo crecientes, `canvas_size` (menor
  lienzo permitido que contiene una rejilla no cuadrada), `pad_to_canvas`
  (anclaje arriba-izquierda de celdas no cuadradas),
  `normalized_reference` (la referencia de roundtrip en modo snap son los
  colores ya aproximados), `validate_pattern_dsl` (misma puerta que el
  almacén, para pre-validar el lote), detección de roundtrip inconsistente
  e instanciación de todas las resoluciones.
- Grid specs: leyenda con comentarios, `name:` o nombre del fichero,
  espejo horizontal que comparte la columna central (8 → 15), paleta
  indexada `pico8` con `.` como transparente (bug latente del importador
  original corregido), rechazo de caracteres desconocidos, filas
  irregulares, grid ausente y color de leyenda inválido; roundtrip del
  spec contra su imagen de referencia **con los colores ya en forge40**.
- Spritesheets: detección de celda por separadores, división en bandas con
  celdas uniformes y descarte de vacías, regresión de `is_empty_cell` (usa
  el máximo del alfa, no el mínimo), rechazo de hojas sin separadores y de
  bandas irregulares, división por mosaico con divisibilidad exigida,
  `parse_cell`/`parse_grid` y flujo completo celda → gates → payload →
  `Pattern` válido.
- Persistencia: políticas de colisión `fail`/`skip`/`suffix` sobre un
  almacén temporal (reserva de id sin escribir), colisión **dentro del
  propio lote** (dos veces el mismo id en una importación por lote) y
  `import-log.jsonl` en JSONL con marca de tiempo UTC; ninguna prueba toca
  la biblioteca real.

`backend/tests/test_import_assets.py` (CLI unificado de la FASE 7E, 17 pruebas)

- PNG: importación completa con metadatos, tags y registro de procedencia
  (sha256 del fuente); colisión en `fail` sin tocar el almacén; `skip` no
  escribe nada nuevo y `suffix` crea el segundo id; `--dry-run` no crea ni
  el almacén ni el log; estricto rechaza color fuera de `forge40` sin
  escribir y `--snap` lo aproxima con informe en revisión y log;
  `--resolutions` y `--quality` respetados.
- Hojas: autodetección con celdas vacías omitidas e ids por posición,
  `--cell` sobre hoja empaquetada, recorte por `--atlas` con `frames`, y
  hoja sin contenido que falla limpiamente.
- Grid specs: archivo único con id del campo `name:`, directorio con todos
  los `.txt` (una entrada de log por fuente), `--mirror-x` que amplía el
  dibujo, y `--id` rechazado con varios specs.
- Validación de argumentos: `--cell`/`--mirror-x` de fuentes equivocadas,
  `--id` ilegal, `--quality` fuera de rango y categoría desconocida
  (sale 2 de argparse); entrada inexistente sale 1 con mensaje claro.

`backend/tests/test_learning_engine.py` (Learning Engine, 25 pruebas)

- Modelo de evento: id y marca de tiempo automáticos, rechazo de origen o
  estado inválidos, de campo desconocido, de id de patrón inválido y de
  notas largas; notas recortadas y vacías a `None`.
- Log JSONL: append y listado cronológico, filtros por origen, estado y
  patrón, límite con los más recientes, log ausente vacío, línea corrupta con
  error claro, `latest_status` sobre el último evento y formato de fichero
  JSONL plano.
- Extracción: marca el origen y calidad 0, el patrón extraído se puede
  guardar, y los endpoints `POST/GET /api/learning/events` responden con la
  forma de error estándar ante origen inválido, admiten filtros y límite, y
  `POST /api/learning/extract` crea el patrón con evento pendiente y rechaza
  id duplicado, dibujo ilegal e id inválido.
- Valoración: aceptar conserva el patrón y registra su copia; rechazar lo
  retira de la biblioteca conservando una copia reimportable; 404 si no
  existe y 400 ante estado inválido.

`backend/tests/test_provider_integration.py` (integración de proveedores, 16 pruebas)

- `POST /api/keys/verify`: devuelve el resultado del verificador, una clave
  inválida responde 200 con `valid: false` y la ausencia de clave se rechaza.
- Verificación con transporte simulado (sin red ni cuota): éxito y 401 en
  OpenAI-compatible, 429 válido con mensaje de cuota, éxito con cliente SDK
  falso en Gemini y propagación de error de conexión.
- `POST /api/patterns/from-text`: un patrón coincidente se renderiza a PNG,
  sin coincidencias 400, `prompt` ausente 400 y varios patrones se componen
  de forma determinista.
- Modo local sin clave: sin `fallback` la ausencia de clave responde 400;
  con `fallback` y coincidencia se salta el proveedor, sin coincidencia
  responde 401, y un fallo del proveedor cae al empaquetado multi-patrón.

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

`frontend/tests/pixelEditor.test.ts` (Vitest, 11 pruebas): pintado sobre un
buffer RGBA real con registro de la edición manual, borrado a transparencia,
ignorar arrastres que no cambian el color, cuentagotas, deshacer/rehacer sin
alterar las dimensiones lógicas, conservación del historial y de `manualEdits`
en patches sucesivos de IA, clonado de instantánea independiente para
revertir, coordenadas fuera de límites y parseo de colores.

`frontend/tests/sessionKey.test.ts` (Vitest): clave recién pegada,
reutilización de la clave en memoria, caída a la clave de sesión tipada,
borrado de la clave en memoria solo ante `invalid_api_key` y rechazo cuando no
hay ninguna.

`frontend/tests/appConfig.test.ts` (Vitest, 4 pruebas): cuándo pedir clave
(según modo demo y clave del servidor) y mensajes de cuota restante/agotada.

`frontend/tests/library.test.ts` (Vitest, 11 pruebas): lógica pura de los
paneles de Biblioteca y Aprendizaje — slugs compatibles con el backend,
sugerencia de slug desde una descripción libre, normalización y deduplicación
de etiquetas con variantes acentuadas, descarte de etiquetas vacías o
excesivas, plegado de acentos igual que el backend, cadena de consulta
determinista e ignorado de filtros en blanco, primera resolución admitida,
descripción de orígenes y estados en español, formato de fecha sin APIs de
localización y marca de reimportable solo en eventos rechazados con copia
completa.

`frontend/tests/studios.test.ts`: Demo Studio no renderiza campo de clave ni
configuración técnica; Local Studio conserva el campo; problemas de config se
muestran sin nombres de secretos.

`frontend/tests/proxy.test.ts`: URL del BFF de mismo origen y cabeceras
hop-by-hop que no se reenvían.

### 0.5 — beta privada (ejecutadas en este árbol)

- `test_demo_quota.py`: secretos independientes y fail-closed; firma invalidada
  por rotación; hash de IP con sal dedicada; `X-Forwarded-For` solo desde proxy
  de confianza; reserva/confirmar/liberar y expiración; 10 usos exactos;
  persistencia al reiniciar el store; dos stores concurrentes sin superar 10;
  rate limit atómico; clave del visitante y extras `provider`/`model`
  rechazados; redacción de `/api/config`; 16 llamadas concurrentes → 10 éxitos.
- `test_providers.py`: respuesta sobredimensionada se rechaza; `max_tokens`
  acotado.
- Comprobación adicional en navegador (0.5): con `DEMO_MODE=true`, proveedor
  apuntado a un puerto cerrado y proxy `/api/*`, una generación fallida
  estableció la cookie y el siguiente `/api/config` devolvió `remaining: 10`,
  confirmando que la cookie se conserva en el mismo origen.

Resultado verificado **tras la unificación (2026-12-21)**: **400 pruebas
backend (17 ficheros) + 37 frontend (6 ficheros) = 437 pruebas** pasan;
`npm run typecheck` y `npm run build` sin errores. Ninguna prueba llama a un
proveedor real ni consume cuota. Cualquier test en rojo se reporta; no se
oculta.

Recuerda: estas pruebas usan un proveedor simulado y **no validan la calidad
artística** (ver `docs/ART_EVALUATION.md`).
