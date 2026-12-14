# FASE 7C — Expansión controlada de la biblioteca local ($0 COP)

Fecha: 2026-12-14 · Rama: `feature/pattern-engine` · Presupuesto: **$0 COP**
(sin APIs, sin cuota, sin dependencias nuevas, sin cambios de prompts/DSL).

Objetivo: auditar los recursos de las skills instaladas, verificar licencias,
comprobar compatibilidad con el schema de patrones e importar un piloto de
recursos legales a la biblioteca local.

## PASO 1 — Estado inicial verificado

- Rama `feature/pattern-engine`, HEAD `2fa0923`, **árbol limpio al inicio**;
  `backend/data/` ignorada (`.gitignore:17`).
- Biblioteca con **3 patrones** (`arbol-prueba-1`, `arbol-compuesto-1`,
  `arbol-extraido-1`) + `index.json`, todos en `forge40` con paleta declarada
  (FASE 7B).
- Respaldo `backend/data/patterns-backup-2026-12-13-b1/` localizado; hashes
  SHA-256 registrados antes de empezar y **verificados idénticos al final**.
- Benchmark FASE 7A presente (9 PNG).

## PASO 2 — Auditoría de recursos en las skills

Skills instaladas en `C:\Users\PC\.config\opencode\skills\`: `pixel-art-forge`,
`frontend-design`, `systematic-debugging`, `tdd`.

- **Búsqueda de imágenes en las 4 skills: 0 archivos** (png/jpg/gif/bmp/webp/svg).
- **Búsqueda de imágenes trackeadas en el repo: 0.**
- `pixel-art-forge` es una **herramienta, no una biblioteca gráfica**:
  `SKILL.md` + 5 `references/` + `scripts/pixel_forge.py` (71 KB) +
  `assets/asset-brief.txt` (plantilla de brief, texto) + `LICENSE`.
  No contiene sprites, tilesets, ni assets de ejemplo: genera arte desde cero.
- La skill no incluye ninguna URL de su repositorio de origen.

## PASO 3 — Verificación de licencias

| Recurso | Licencia | Origen | ¿Uso en el proyecto? |
|---|---|---|---|
| `pixel-art-forge` (código/docs) | **MIT** © 2026 khalil852 (`LICENSE` local) | skill instalada | Sí: usar la herramienta está permitido |
| `frontend-design` | Apache 2.0 | skill instalada | Sí |
| `systematic-debugging` | MIT | skill instalada | Sí |
| `tdd` | MIT | skill instalada | Sí |
| Imágenes de terceros en skills | — | **no existen** | n/a |

- La licencia **MIT de la skill cubre su código y documentación, no imágenes**:
  como la skill no trae ninguna, **no se importó ningún recurso gráfico de
  terceros** (nada de origen desconocido, comercial ni pirata).
- El repositorio de origen de la skill no pudo localizarse en esta fase
  (búsqueda web sin cuota —HTTP 402—; URL candidata 404). **No se descargó
  nada de fuentes no verificables.**
- Observación: este repositorio **no tiene archivo `LICENSE`**; los assets
  nuevos de esta fase son de creación propia del proyecto, así que no hay
  conflicto de licencia, pero conviene definir la licencia del repo en una
  fase futura (fuera de alcance aquí).
- **Trabajo concurrente detectado (no mío, no integrado):** otra sesión creó
  a las 00:22 `backend/scripts/import_grid_spec.py` y
  `backend/data/staging-7c/` (specs `.txt` estilo `godot-pixel-studio` +
  `LICENSE` MIT khalil852 + 3 patrones convertidos en staging). No se tocó
  nada de ese trabajo; su procedencia y licencia no fueron verificadas por
  este informe más allá de leer su `LICENSE`. Coordinación decidida por el
  usuario: **cada sesión sigue su propia línea**.

### Fuente legal de los recursos nuevos

Como no había recursos gráficos de terceros verificables, la fuente legal es
la más sólida posible: **creación propia** generada con la herramienta
`pixel-art-forge` (MIT). Autoría del proyecto → uso sin restricciones.

## PASO 4 — Recursos generados (piloto)

Guía de construcción reproducible: `backend/data/assets-7c/build-7c.txt`
(27 pasos, `batch`: **27 ok / 0 failed**). Verificado que **reproducir la
guía desde cero da los mismos bytes** (SHA-256 idéntico en los 3 PNG).

| Asset | Categoría | Tamaño | Colores | Comandos | `audit` origen |
|---|---|---|---|---|---|
| `espada-hierro-1` | `weapon_tool` | 32×32 | 13 | 49 | **8/8 PASS** |
| `roca-musgo-1` | `terrain` | 32×32 | 8 | 37 | **8/8 PASS** |
| `moneda-plata-1` | `object` | 32×32 | 10 | 108 | **8/8 PASS** |

- Paleta exclusiva **forge40**, luz única del proyecto **`tl`**, alfa binario,
  coordenadas en bloque 2. `roca-musgo-1` necesitó `blocksnap --block 2`
  (7/8 → **8/8**): la cura documentada para `dominant run length`.
- Inspección visual de los 3 previews: la espada, la roca con musgo y la
  moneda de plata **leen correctamente** como sus sujetos.

## PASO 5 — Compatibilidad con el schema de patrones

Comprobado contra `pattern_engine/models.py`, `store.py` y `quality.py`
**sin modificar la arquitectura de generación** (prompts/DSL intocados):

- Campos requeridos cubiertos: `id`, `category` ( Literal válido:
  `weapon_tool`/`terrain`/`object`), `resolutions`, `palette` (1–16), 
  `structure.size ∈ {16,32,64}`, `tags`, `version`, `origin` (`imported`
  ∈ `PatternOrigin`), `quality_estimated`.
- Colores **forge40 exactos** → sin deriva; alfa binario → transparencia
  compatible; ≤512 comandos y ≤16 colores → dentro de los límites del DSL.
- `analyze_pattern` (FASE 7B) devuelve **0 avisos** en los 3.
- Normalización/paleta, detección de duplicados, `Learning Engine` y sistema
  de auditoría: todos funcionan sobre el resultado sin cambios.

## PASO 6 — Importación piloto (puente B3 skill → app)

Nuevo script versionado: **`backend/scripts/import_asset_as_pattern.py`**
(PNG → patrón, pasando por la ruta real: modelo → DSL → `PatternStore`).
Garantías que verifica antes de escribir:

1. **No sobrescribe**: si el id existe, sale con error (probado: fichero
   intacto tras el intento).
2. **Roundtrip exacto**: el patrón re-renderizado con el motor de la app es
   idéntico píxel a píxel al PNG de origen.
3. **Resoluciones declaradas instancian** (`instantiate_centered`).
4. Límites DSL (≤16 colores, ≤512 comandos, dentro de rejilla, paleta
   declarada) y **diagnóstico advisory** por pantalla.
5. `--dry-run` para validar sin escribir.

Importados los 3 recursos (staging → biblioteca viva, sin pisar nada):

- `backend/data/patterns/espada-hierro-1.json`
- `backend/data/patterns/roca-musgo-1.json`
- `backend/data/patterns/moneda-plata-1.json`

(ambas rutas viven en `backend/data/`, ignoradas por git por diseño).

## Verificación

- **`audit` de la skill sobre los renders del motor de la app**: 3/3 →
  **24/24 checks PASS** (end-to-end skill → app → skill).
- **API en vivo** (uvicorn 127.0.0.1:8000): `GET /api/patterns` → **6**;
  `?q=espada` → 1; `?category=terrain&resolution=64` → `roca-musgo-1`;
  `GET /api/patterns/moneda-plata-1` → 200; `POST /patterns/compose` → 200
  con PNG (pares: espada+moneda 16 colores, roca+moneda 14).
  *Los 3 a la vez responden 422 «supera el máximo de 16 colores»: es el
  límite documentado del DSL al fusionar paletas, comportamiento esperado.*
- **Integridad**: los 3 patrones originales y los 4 ficheros del respaldo
  B1 con SHA-256 **idénticos** antes/después; segundo intento de importación
  con el mismo id → exit 1 sin modificación.
- **Duplicados**: solo el preexistente `arbol-compuesto-1` == 
  `arbol-extraido-1` (detectado en el PASO 1; no se borra nada).
- **Pruebas**: backend **249** (240 + 9 nuevas), frontend **22**, `typecheck`
  y `build` exit 0 (base 240+22 sin regresiones; detalle en
  `docs/TESTING.md`).

## Tabla antes / después

| Métrica | Antes | Después |
|---|---|---|
| Patrones en la biblioteca | 3 | **6** |
| Categorías | 2 (`object`, `vegetation`) | **4** (+`weapon_tool`, `terrain`) |
| Orígenes | `manual`, `extracted` | + **`imported` (3)** |
| Paletas distintas | 1 (`#64a03c,#6b3f28`) | **4** (las 3 nuevas + la original) |
| Colores distintos usados (unión) | 2 | **20** |
| Duplicados por estructura | 1 (preexistente) | 1 (preexistente, sin cambios) |
| Assets con `audit` 8/8 | 8 (benchmark 7A) | **11** (+3) + 3 renders de app |
| Patrones compatibles con el schema | 3/3 | **6/6** |
| Pruebas backend + frontend | 240 + 22 | **249 + 22 = 271** |

## Respuestas a las seis preguntas de evaluación

1. **¿Qué recursos había disponibles?** Cero recursos gráficos preexistentes
   en las skills ni en el repo: solo una herramienta (`pixel-art-forge`, MIT).
   No había biblioteca de imágenes que importar.
2. **¿Son legales y están licenciados?** Sí para lo usado: la herramienta es
   MIT (khalil852) y los 3 assets importados son **creación propia**, con lo
   que no hay terceros cuyos derechos verificar. No se importó nada de origen
   dudoso, comercial o pirata; nada de fuentes no verificables.
3. **¿Son compatibles con el pipeline (schema, forge40, transparencia,
   paleta, duplicados, metadatos, Learning Engine, auditoría)?** Sí, todos:
   gates de modelo + DSL + roundtrip + instanciación + advisory pasados, y
   comprobado en vivo contra la API y la skill.
4. **¿Amplían de verdad la composición?** Sí: la biblioteca pasa de responder
   solo «árbol» a ofrecer **terreno, arma y objeto** en categorías nuevas,
   recuperables por búsqueda/filtro y componibles (`compose` 200). Sigue
   siendo una biblioteca pequeña (6 patrones) y de calidad no validada con
   proveedor real.
5. **¿Limitaciones?** Ver siguiente sección.
6. **¿Propuesta para la siguiente fase?** (a) coordinar/fusionar con el
   trabajo concurrente de la otra sesión (specs `godot-pixel-studio`),
   (b) ampliar categorías (`character`, `head_face`) con más assets propios,
   (c) **B4**: evaluación artística real con clave nueva (gasta cuota),
   (d) definir la licencia del repositorio.

## Limitaciones

- La **calidad artística con proveedor real sigue sin validar**
  (`docs/ART_EVALUATION.md`); `audit` es un diagnóstico, no una prueba de
  calidad.
- Los recursos importados son **creación propia generada localmente**: no
  enriquecen el estilo con tradición ajena, solo amplían cobertura de
  categorías a $0.
- `backend/data/` no se trackea: los patrones y assets existen solo en esta
  máquina (diseño de la FASE 6B); el puente y sus tests sí están versionados.
- Componer los 3 patrones nuevos a la vez supera el límite de 16 colores del
  DSL (respuesta 422 esperada).
- Repositorio sin archivo `LICENSE` (definir fuera de alcance).
- Trabajo concurrente de otra sesión sin integrar ni verificar.

## Commits de la fase

- `feat(scripts): puente PNG→patrón para importar assets locales (FASE 7C)`
  — `backend/scripts/import_asset_as_pattern.py` + 
  `backend/tests/test_import_asset_as_pattern.py`.
- `docs(fase-7c): informe de expansión de biblioteca, recuento de pruebas y
  continuidad` — este informe + `docs/TESTING.md` + `docs/CURRENT_TASK.md`.
- **Sin push** (no autorizado en esta fase).
