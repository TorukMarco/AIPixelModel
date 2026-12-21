# FASE 7E — Importador unificado (informe)

Fecha: 2026-12-21 · Rama: `feature/pattern-engine` · Presupuesto: **$0 COP**
(sin dependencias nuevas: solo Pillow, Pydantic y stdlib ya presentes).
Fase de implementación con pruebas: commits locales autorizados, **sin push**.

La FASE 7D (`docs/IMPORTERS_AUDIT.md`) diseñó el flujo; esta fase lo
implementa sin crear un segundo sistema de biblioteca.

## 1. Qué se construyó

| Fichero | Papel |
|---|---|
| `backend/scripts/pattern_ingest.py` | **Núcleo único** (testado, sin CLI): una sola implementación de todos los mecanismos compartidos |
| `backend/scripts/import_assets.py` | **CLI único**: tres adaptadores de entrada y las seis etapas del flujo |
| `backend/tests/test_pattern_ingest.py` | 46 pruebas del núcleo |
| `backend/tests/test_import_assets.py` | 17 pruebas del CLI |

### Núcleo (`pattern_ingest.py`)

- **Entrada PNG:** `load_source`/`validate_image` (RGBA, cuadrado 16/32/64,
  alfa binario) con `alpha_threshold` opcional (`quantize_alpha`) para hojas
  de terceros.
- **Conversión:** rejilla → comandos DSL con RLE horizontal + fusión vertical
  (`rect`/`pixel`), en dos modos: **estricto** (rechaza cualquier color fuera
  de `forge40`) y **snap** (`snap_to_forge40` por distancia RGB, con informe
  de cada conversión).
- **Grid specs:** `parse_spec` (legend con valores entrecomillados o no,
  paleta indexada `pico8`, `--mirror-x` con columna central compartida),
  `spec_to_commands`, `_reference_image` (rasteriza el spec **ya en forge40**)
  — lógica adoptada del trabajo de la otra sesión sin tocar su fichero.
- **Spritesheets:** `split_sheet` (mosaico, exige divisibilidad),
  `detect_grid`/`split_detected`/`_detected_bands` (bandas separadas por
  filas/columnas totalmente transparentes, con guards de "sin separadores" y
  "bandas irregulares"), `is_empty_cell`, `pad_to_canvas` (celdas no
  cuadradas ancladas arriba-izquierda en un lienzo permitido) y
  `validate_image` por celda.
- **Garantías:** `build_payload` (límites ≤16 colores y ≤`max_commands`),
  `verify_roundtrip` (píxel a píxel contra `normalized_reference`),
  `verify_resolutions`, `validate_pattern_dsl` (misma puerta que el
  almacén, para pre-validar el lote entero) y `canvas_size`.
- **Persistencia:** `allocate_id`/`allocate_ids` con políticas
  `fail`|`skip`|`suffix` — **todos los ids se reservan antes del primer
  guardado**, incluidas las colisiones **dentro del propio lote** — y
  `append_import_log` (JSONL con marca de tiempo UTC).

### CLI (`import_assets.py`)

```
import_assets.py --source png|sheet|grid-spec --input RUTA --category CAT
  [--id ID] [--tags a,b] [--resolutions 16,32] [--quality N]
  [--root DIR] [--on-collision fail|skip|suffix] [--dry-run] [--log FILE]
  [--snap] [--alpha-threshold N]
  sheet:      [--cell WxH | --grid CxC | --atlas atlas.json]   (sin flag: auto)
  grid-spec:  [--mirror-x]      (acepta fichero .txt o directorio)
```

Las seis etapas del flujo de la auditoría, en orden:

1. **Cuadrícula** — `--cell`, `--grid`, `--atlas` (frames del atlas de la
   skill `sheet`, recortados en orden, o `cell` por mosaico) o autodetección.
2. **Separar + descartar vacías** — celda 100% transparente → omitida y
   anotada en el informe.
3. **Normalizar** — estricto por defecto; `--snap` con informe impreso y
   registrado en la procedencia.
4. **Revisar** — roundtrip píxel a píxel, instanciación de todas las
   resoluciones y advisory (`analyze_pattern`); todo antes de escribir.
5. **Incorporar** — `PatternStore.save` con ids ya reservados; `--dry-run`
   no crea ni el almacén ni el log (verificado por prueba).
6. **Procedencia** — `import-log.jsonl` junto a la raíz del almacén (en la
   biblioteca real: `backend/data/import-log.jsonl`, gitignored): una
   entrada por fichero fuente con `ts`, `source`, `input`, `sha256`,
   `category`, `ids`, `snap` y `notes`.

## 2. Commits

| Commit | Contenido |
|---|---|
| `dc06497` | núcleo `pattern_ingest.py` |
| `3f592f0` | 46 pruebas del núcleo + refinos + `TESTING.md` |
| `c1d8c09` | CLI `import_assets.py` + 17 pruebas + refinos + `TESTING.md` |
| (este) | informe y continuidad |

## 3. Verificación

- **312 pruebas backend + 22 frontend = 334** (base 7D: 249 + 22 = 271;
  las 63 nuevas son de esta fase); `npm run typecheck` y `npm run build`
  exit 0. Desglose en `docs/TESTING.md`.
- **Biblioteca real sin tocar:** sigue con 6 patrones y los hashes
  SHA-256 de los 3 `arbol-*` idénticos; respaldo B1 intacto. Todas las
  pruebas usan `--root` dentro de `tmp_path`.
- **Trabajo de la otra sesión intacto:** `import_grid_spec.py` sigue con
  hash `3EB30F7C…` y `staging-7c/` con sus 13 ficheros, ambos **sin
  trackear** y sin modificar.
- **Sin push:** la rama local está adelantada respecto a
  `origin/feature/pattern-engine` (`2fa0923`) en 6 commits de código +
  este de documentación. No se hizo ningún merge.

## 4. Bugs reales cazados por las pruebas (6)

1. **`is_empty_cell` miraba el mínimo del alfa**: clasificaba como vacía
   cualquier celda con margen transparente (debe ser el **máximo** == 0).
2. **`pico8` rechazaba el `.` transparente**: bug latente heredado del
   importador original (declaraba `legend["."] = ""` pero lo rechazaba
   antes); corregido en la adopción.
3. **`split_sheet` no admitía hojas con separadores** que `detect_grid` sí
   detectaba → nueva función `split_detected` que corta en las bandas.
4. **Detección ambigua sin separadores**: una banda que abarca todo el eje
   se devolvía como celda (una hoja de 48 px se habría importado entera);
   ahora falla con mensaje claro salvo que el eje sea un tamaño permitido.
5. **Roundtrip en modo `--snap` comparaba contra el original**: el patrón
   dibuja los colores aproximados → `normalized_reference` como referencia.
6. **Colisión dentro del propio lote**: dos ids iguales en la misma
   importación no se detectaban (ambos "libres") → `allocate_ids` con
   conjunto de ids reservados.

## 5. Decisiones de diseño

- **Un solo almacén:** todo aterriza en `backend/data/patterns/` vía
  `PatternStore`; el staging sigue siendo opcional (`--dry-run` o
  `--root`). `import-log.jsonl` es registro de auditoría, no biblioteca.
- **Ids:** PNG usa `--id` o el nombre del fichero; hojas usan
  `{base}-{fila:02d}{col:02d}` (estable por posición); specs usan el campo
  `name:` (o `--id` con un único fichero).
- **Grid specs normalizan siempre con informe** (comportamiento de B
  adoptado): sus fuentes son paletas ajenas (pico8, sweetie16…).
- **`pad_to_canvas` ancla arriba-izquierda**, igual que los specs: el
  roundtrip recorta la región de origen.
- **`import_asset_as_pattern.py` (FASE 7C) no se refactorizó** para
  delegar en el núcleo: sigue autónomo con sus 9 pruebas en verde.
  Unificarlo es limpieza opcional (desviación respecto al plan 7D, §4).

## 6. Uso (ejemplos reales)

```powershell
cd backend
# PNG individual
python scripts/import_assets.py --source png --input assets/espada.png `
    --id espada-hierro-1 --category weapon_tool --tags importado,7e
# Hoja con celdas de 32 px (o sin flag para autodetectar separadores)
python scripts/import_assets.py --source sheet --input sheets/hero.png `
    --id hero --category character --cell 32x32 --snap
# Especificaciones de texto (archivo o directorio entero)
python scripts/import_assets.py --source grid-spec --input specs/ `
    --category character --mirror-x --on-collision skip
# Siempre posible, sin escribir nada:
python scripts/import_assets.py ... --dry-run
```

## 7. Límites conocidos

- Celdas o rejillas mayores de 64 px → rechazo explícito (límite del DSL).
- Hojas deben ser RGBA; el alfa semitransparente requiere `--alpha-threshold`.
- forge40 no tiene amarillos/dorados: `--snap` informa de cada aproximación.
- El modelo `Pattern` no tiene campo de animación: un ciclo se importa como
  N patrones con tags (`fotograma-01..N`); añadirlo cambiaría el modelo.
- La calidad artística con proveedor real sigue pendiente
  (`docs/ART_EVALUATION.md`): las pruebas validan el pipeline, no el arte.

## 8. Relación con el trabajo de la otra sesión

- `backend/scripts/import_grid_spec.py` y `backend/data/staging-7c/` siguen
  **intactos, sin trackear y sin importar**; se respetó la decisión de que
  cada sesión siga su línea.
- Su parser fue **adoptado por lógica** (no por fichero) en el núcleo, con
  el fix del `.` en pico8; su material sigue disponible como corpus de
  validación.
- Cuando su autor lo autorice, los 3 specs de `staging-7c/` se importan con
  `--source grid-spec backend/data/staging-7c/original` (o los JSON ya
  convertidos, que pasan todas las puertas — verificado en la 7D).

## 9. Siguiente paso (opciones, ninguna ejecutada)

1. **Importar recursos reales $0** con licencia verificable (p. ej. tilesets
   CC0 de itch.io) usando `--source sheet` → tilesets y colecciones de
   personajes que hoy faltan. Requiere: autorización para descargar y
   verificar licencias.
2. **Integrar `staging-7c/`** cuando su autor lo permita.
3. **Unificar `import_asset_as_pattern.py`** como adaptador delgado del
   núcleo (limpieza opcional, requiere rehacer sus 9 pruebas sobre el CLI).
4. **Push** de los 7 commits (requiere autorización explícita).
5. **B4:** evaluación artística con proveedor real (gasta cuota).
