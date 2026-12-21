# Benchmark artístico local — FASE 7A

## Estado

**Completada el 2026-12-13** en la rama `feature/pattern-engine` (commit inicial
de la fase: `64480ec`). Presupuesto **$0 COP**: sin claves, sin cambios de
`.env`, sin cambios de configuración, sin dependencias nuevas, sin instalar
Godot. Todo el trabajo fue de medición e inspección: **no se modificó lógica
de generación**.

> **Advertencia metodológica:** `pixel-art-forge audit` es una herramienta
> **diagnóstica**, no una prueba de calidad artística. La inspección visual de
> este informe la hizo el agente, no el usuario. La evaluación artística real
> con proveedor sigue **pendiente** (`docs/ART_EVALUATION.md`).

## Método (6 pasos ejecutados)

1. **Commit FASE 6B** `64480ec` (`docs(project): protect local data and update
   project documentation`), tras `git diff --check` limpio y confirmación de
   que `backend/data/` queda ignorada (`.gitignore:17`). **Sin push** (pendiente
   de autorización).
2. **Inspección de `pixel-art-forge`**: CLI con **26 comandos**
   (`canvas`, `shape`, `ramp`, `shade`, `dither`, `outline`, `blocksnap`,
   `clean`, `snap`, `recolor`, `grid`, `frames`, `flip`, `rotate`, `paste`,
   `text`, `sheet`, `loopcheck`, `audit`, `ui`, `nineslice`, `batch`, `info`,
   `preview`, `palettes`…). Solo requiere Pillow/stdlib. `batch` ejecuta decenas
   de órdenes en un proceso y reporta fallos por línea.
3. **Inspección del código real** del backend (respuesta a las 7 preguntas,
   abajo).
4. **Benchmark artístico real en modo local**: 8 assets construidos con el
   skill + `audit` + inspección visual + prueba del modo local de la app.
5. **Verificación técnica Godot** sin instalar Godot (9/9 PNG, abajo).
6. **Informe + propuesta FASE 7B** (este documento).

## Las 7 preguntas — qué hace cada parte de verdad

Distinción central: en este sistema hay **generación** (solo con proveedor
real), **composición** (local: patrones → dibujo), **edición** (humano, en el
canvas) y **reutilización** (biblioteca + aprendizaje).

### 1. Pattern Engine (`backend/app/pattern_engine/`) — ¿genera o compone?

**Compone, no genera.** `store.search()` busca patrones por texto y
resolución; `instantiate_centered()` escala y centra uno solo;
`pack_patterns()` encaja hasta 3 patrones en mosaico determinista (1 px de
hueco, límite de 16 colores, patrones que no caben se omiten). Todo el
"resultado" sale de lo que ya hay guardado en `backend/data/patterns/`
(3 patrones hoy). Es **reutilización**, no creación.

### 2. Learning Engine (`backend/app/learning_engine/`) — ¿aprende a dibujar?

**No aprende modelos; acumula patrones reutilizables.** `extraction.py`
extrae un patrón a partir de una imagen/comandos (`extract_pattern`),
`store.py` guarda eventos en `learning/events.jsonl` (append-only, 1883 bytes
sin alterar durante la FASE 7A) y los patrones aceptados se reimportan a la
biblioteca. Es **reutilización con memoria**, no entrenamiento.

### 3. Generación sin API (`fallback: "local"` en `/api/generate`) — ¿qué produce?

`_local_compose_response()` (`routes.py:102`): busca hasta 3 patrones que
coincidan con el prompt; si hay varios intenta `pack_patterns`, si no
`instantiate_centered` del mejor; renderiza con Pillow. **Determinista**: mismo
prompt + misma biblioteca = mismo PNG. Sin `fallback: "local"` la API key sigue
siendo obligatoria. **No interpreta la descripción artística**: solo hace
búsqueda por tokens en la biblioteca. Ejemplo real ejecutado en esta fase:
`{"prompt":"arbol","size":32,"fallback":"local"}` → 2 comandos (`rect`,
`ellipse`), PNG de 32×32 (guardado como
`backend/data/benchmark-7a/local-api-arbol-32.png`).

### 4. DSL (`docs/PIXEL_COMMANDS.md`) — ¿es el único canal de dibujo?

Sí. Exactamente **11 comandos** (`pixel`, `line`, `rect`, `rect_outline`,
`circle`, `ellipse`, `ellipse_outline`, `polygon`, `polygon_outline`,
`cluster`, `fill`), validados en `models.py`/`validator.py`. Cualquier cosa
que entre por API —generación real, patch de modificación o patrón guardado—
debe expresarse en ese DSL. El renderer solo conoce esos 11 tipos (sin
`eval`/`exec`).

### 5. Renderer (Pillow) — ¿qué garantiza?

Un `Drawing` (comandos + paleta) se rasteriza a **PNG RGBA** con Pillow. La
salida es exacta píxel a píxel (sin antialiasing: los tests y el `audit` de
esta fase confirman 0 sospechosos de AA). Esto es lo que hace que el arte
local sea técnicamente nítido para Godot.

### 6. Editor (frontend) — ¿dónde ocurre la edición manual?

En el **buffer RGBA del canvas del frontend**, no en el backend: lápiz,
borrador, cuentagotas, zoom, cuadrícula y undo/redo sobre el buffer real. Los
patches de IA (`/api/modify`) se aplican sobre ese dibujo **preservando las
ediciones manuales** (decisión D5). Es la capa de **edición humana**, separada
de generación y composición.

### 7. Export PNG — ¿qué entrega?

La descarga sale del **buffer editado** del frontend: PNG RGBA con
transparencia y la resolución lógica original (16/32/64), no un reescalado.
Por eso un asset editado a mano conserva píxeles exactos.

## Incompatibilidad de las 5 instrucciones de referencia con el modo local

Las cinco instrucciones de `docs/ART_EVALUATION.md` (**no alteradas** en esta
fase) dicen: *"Cada una debe probarse en 16 × 16, 32 × 32 y 64 × 64 con una
clave real del proveedor configurado"*.

**Por qué son incompatibles con el modo local:** el modo local no tiene
modelo. `fallback: "local"` solo compone patrones existentes; no puede
interpretar "árbol antiguo de fantasía" ni ninguna de las cinco descripciones
más allá de una búsqueda por tokens en una biblioteca de 3 patrones. Ejecutar
las instrucciones en local **no produciría la imagen pedida**, y sacar
conclusiones de eso sería engañoso. La evaluación con proveedor real sigue
pendiente, tal como ya indica `ART_EVALUATION.md`.

**Alternativas diseñadas (no ejecutadas, para FASE 7B):**

- **B-a:** cuando haya clave real, ejecutar `eval_quality.py --confirm` con
  las5 instrucciones ×3 resoluciones (camino oficial ya documentado).
- **B-b:** mientras no haya clave, medir **cobertura de biblioteca**: prompts
  equivalentes en local y ver qué porcentaje responde la biblioteca con algo
  reconocible (métrica de composición, no de calidad artística).
- **B-c (ejecutada como baseline):** el benchmark de esta fase, construido a
  mano con `pixel-art-forge`, sirve como **línea base visual** contra la que
  comparar después la salida real del modelo.

## PASO 4 — Benchmark artístico real (modo local, $0)

Carpeta: **`backend/data/benchmark-7a/`** (nueva, ignorada por git; no toca
`patterns/` ni `events.jsonl`, verificado intactos tras la fase). Lote de
**77 pasos, 0 fallos** (`build.txt`, ejecutado con `pixel_forge.py batch`).
Paleta: `forge32`/`forge40` (rampas completas generadas con `ramp`).

| Asset | Categoría pedida / instrucción ref. | Tamaño | Colores | `audit --palette forge40 --light tl` |
| --- | --- | --- | --- | --- |
| `arbol-16.png` | árbol (ref. 1) | 16×16 | 7 | **8/8 PASS** |
| `arbol-32.png` | árbol (ref. 1) | 32×32 | 9 | **8/8 PASS** |
| `arbol-64.png` | árbol (ref. 1) | 64×64 | 9 | **8/8 PASS** |
| `roca-32.png` | roca con cristales (ref. 2) | 32×32 | 8 | **8/8 PASS** |
| `arbusto-32.png` | vegetación: arbusto con flores (ref. 3) | 32×32 | 8 | **8/8 PASS** |
| `pozo-32.png` | construcción: pozo de piedra (ref. 4) | 32×32 | 10 | **8/8 PASS** |
| `casa-64.png` | construcción: casa pequeña (ref. 5) | 64×64 | 16 | **8/8 PASS** |
| `seta-32.png` | objeto decorativo | 32×32 | 9 | **8/8 PASS** |
| `local-api-arbol-32.png` | salida real de la app (`fallback: local`) | 32×32 | 2 | **6/7 — FAIL `palette drift`** |

- **64/64 checks PASS** en los 8 assets construidos con el skill (además:
  `light consistency` PASS en los 8 con `--light tl`). Checks: recuento de
  colores, deriva de paleta, antialiasing, píxeles aislados, escala de
  trazos, bandas de sombreado, coherencia de luz y limpieza de silueta.
- **Inspección visual (previews `preview-*.png`, x8/x4):** los 8 se reconocen
  de inmediato — árbol con copa bandada y tronco con luz lateral en las tres
  resoluciones, roca angular con cristales azules, arbusto con flores rojas,
  pozo con techo y hueco, seta con manchas, casa con tejado a dos aguas,
  chimenea, ventanas y puerta. Proporciones y luz coherentes; sin ruido.
- **Hallazgo real:** la salida **de la app en modo local** aprueba 6/7 pero
  **falla `palette drift`** — los patrones almacenados usan colores
  (`#3fa34d`, `#7a4a24`) que no pertenecen a ninguna paleta estándar
  (`forge40`): la biblioteca actual **no está normalizada a paleta**. Es el
  principal candidato a arreglar en la FASE 7B.

## PASO 5 — Compatibilidad técnica con Godot (sin instalar Godot)

Script propio con Pillow sobre los **9 PNG** de la carpeta:

| Comprobación | Resultado |
| --- | --- |
| Modo `RGBA` | **9/9** |
| Alfa binario (solo 0 o 255, sin semitransparencia) | **9/9** (alfa único visto: `[0, 255]`) |
| Tamaño exacto 16/32/64 | **9/9** |
| Formato PNG | **9/9** |
| Píxeles nítidos (0 sospechosos de AA en `audit`) | **9/9** |

**Resultado: compatible Godot a nivel técnico.** Matiz honesto: la
**interpolación** no se puede verificar sin Godot; en el motor es un ajuste
de importación (`Filter` → `Nearest` en la importación del PNG), no una
propiedad del archivo. **Organización de recursos propuesta** (para la FASE
7B, aún no aplicada): un PNG por asset con nombre semántico
(`arbol-32.png`), resoluciones potencia de 2, fondo transparente, carpeta
propia del juego (por ejemplo `assets/sprites/`), importación con filtro
`Nearest` y sin reescalado automático.

## PASO 6 — Propuesta FASE 7B

**Estado (2026-12-13): B1 y B2 ejecutadas y verificadas** (commit
correspondiente). B3 y B4 siguen pendientes de aprobación.

1. **B1 — Normalizar la paleta de los patrones almacenados: COMPLETADA.**
   Los3 patrones de `backend/data/patterns/` pasaron por mapeo a la paleta
   `forge40` (colores de comando y paleta declarada; respaldo previo en
   `backend/data/patterns-backup-2026-12-13-b1/`). Resultado: `#7a4a24` →
   `#6b3f28`, `#3fa34d` → `#64a03c`, paleta declarada en los3 (antes
   `null`) y validados con el modelo real `Pattern`. `index.json` no
   requirió regeneración: no contiene colores. **Verificado en vivo:**
   `POST /api/generate` con `fallback:"local"` → `audit` **7/7 PASS**
   (antes6/7 con `palette drift` FAIL).
2. **B2 — Control de calidad advisory al guardar: COMPLETADA.**
   Nuevo módulo `backend/app/pattern_engine/quality.py`
   (`analyze_pattern`) + respuesta `PatternSaved` con `quality_warnings`
   en `POST /api/patterns`. Avisos (en español, **nunca bloquean**):
   deriva de paleta, más de16 colores y píxeles aislados >2% (mismos
   umbrales que el `audit` de la FASE 7A). Matiz honesto: la deriva con
   paleta **declarada** ya la rechazaba la puerta existente
   (`validate_drawing`,400); el warning añade cobertura donde esa puerta
   no llega (sin paleta, píxeles aislados, recuento de colores) y el
   check unitario mantiene el diagnóstico de deriva.9 pruebas nuevas
   (`test_pattern_quality.py`),**240 backend +22 frontend =262** en verde.
   `GET /api/patterns` sigue devolviendo el shape `Pattern` plano (sin el
   campo), así que el frontend no cambia. **Verificado en vivo:**
   patrón con píxel aislado →201 + aviso; deriva →400.
   *Pendiente menor:* `POST /api/learning/extract` guarda patrones sin
   pasar por este análisis (candidato a B2 en una futura iteración).
3. **B3 — Puente skill → app:** construir assets con `pixel-art-forge`
   (como los8 de esta fase) e **importarlos como patrones** de la biblioteca
   mediante `/api/patterns`, ampliando el modo local sin gastar cuota. Es la
   forma de que el modo local deje de responder solo "árbol".
4. **B4 — Evaluación artística real con proveedor** (cuando el usuario
   autorice clave nueva): `eval_quality.py --confirm` con las5
   instrucciones ×3 resoluciones y registro en `docs/ART_EVALUATION.md`.
   **Gasta cuota; no incluida en el presupuesto $0.**

## Verificación técnica de la fase

- **No se modificó código** en la FASE 7A (solo documentación); la suite
  completa corresponde a la FASE 6B: backend **231 passed**, frontend
  **22 passed**, `typecheck` y `build` exit 0 (detalle en
  `docs/TESTING.md`).
- Verificado en esta fase: `git diff --check` limpio antes del commit
  `64480ec`; `backend/data/` ignorada y sin archivos trackeados; patrones
  (`arbol-prueba-1`, `arbol-compuesto-1`, `arbol-extraido-1`, `index.json`) y
  `learning/events.jsonl` (1883 bytes) **idénticos antes y después**.
- **Pendiente:** push de `64480ec` (requiere autorización explícita);
  evaluación artística con proveedor real.
