# FASE 7D — Consolidación de importadores (auditoría, $0 COP)

Fecha: 2026-12-14 · Rama: `feature/pattern-engine` · Presupuesto: **$0 COP**
· Fase **exclusivamente de auditoría**: no se modificó código, no se tocaron
datos locales, no se alteró `forge40`, no se ejecutó ninguna importación sobre
la biblioteca real, sin dependencias nuevas, sin merges y **sin push**.

## 1. Estado Git

| Concepto | Valor |
|---|---|
| HEAD real | **`27ff103`** (esperado: `27ff103` ✓) |
| Rama | `feature/pattern-engine` |
| Remoto `origin/feature/pattern-engine` | `2fa0923` |
| Estado | **adelantado 2 commits** (`2d3f754`, `27ff103`), árbol sin cambios respecto a la FASE 7C |
| Push | **no realizado** (no autorizado) |
| Único fichero sin trackear | `backend/scripts/import_grid_spec.py` (trabajo ajeno) |

## 2. Trabajo de otra sesión — registro de protección

**Nada de lo siguiente se modificó, movió, eliminó, renombró ni se incluyó en
commits.**

### 2.1 `backend/scripts/import_grid_spec.py`

| Campo | Valor |
|---|---|
| Tamaño | 9.741 bytes · 272 líneas |
| SHA-256 | `3EB30F7C5010BA613DBF6E32A2BE4CF3F8AA8578AF723DF1F5A71DDBC5C31596` |
| Creado / modificado | 2026-12-14 00:22:18 / 00:24:47 |
| Trackeado | **NO** (sin commit, intocado) |

**Contenido y propósito:** convierte *grid specs* `.txt` (formato `legend` +
`grid` de estilo `pixel-art-forge`/`godot-pixel-studio`) en un payload de
patrón. Funciones: `parse_spec` (leyenda con valores entrecomillados o
despreocupados, paleta indexada `pico8`, `--mirror-x` para specs de media
figura), `grid_to_commands` (RLE horizontal a `rect`/`pixel`),
`to_forge40` (mapeo por color RGB más cercano, procedimiento B1),
`build_pattern` (payload con `origin: imported`, calidad 70). Escribe el JSON
y opcionalmente renderiza con el motor de la app. **No** valida contra el
modelo `Pattern` ni el DSL, **no** comprueba ids existentes y **no**
reconstruye `index.json`.

### 2.2 `backend/data/staging-7c/` — 13 ficheros, intacto desde 00:24

| Fichero | Bytes | SHA-256 (primeros 16) |
|---|---|---|
| `original/grass-tile.txt` | 643 | `7D3D4F33791A3797` |
| `original/hero-idle-half.txt` | 957 | `C83278FED589EC09` |
| `original/slime-idle.txt` | 673 | `3CB2145C2E7618D0` |
| `original/grass-tile.png` | 145 | `A52320EFD19AC0F3` (16×16) |
| `original/hero-idle.png` | 227 | `C087050A37BDE846` (15×16) |
| `original/slime-idle.png` | 193 | `FA3980C130969DE5` (16×16) |
| `original/LICENSE` | 1.066 | `323280FF41912F4F` (MIT © 2026 khalil852) |
| `patterns/grass-tile-01.json` | 5.110 | `43DAA02DD46B1512` |
| `patterns/hero-idle-01.json` | 10.418 | `445408DAAE7F4D13` |
| `patterns/slime-idle-01.json` | 6.369 | `BC5310813A5280AA` |
| `renders/grass-tile-01.png` | 150 | `4D56140FABC4AB39` (16×16) |
| `renders/hero-idle-01.png` | 236 | `8019ABD92081B18A` (16×16) |
| `renders/slime-idle-01.png` | 184 | `C002F6C2A2A61474` (16×16) |

**Contenido y propósito:** primera tanda piloto de la otra sesión — 3 *grid
specs* de ejemplo con su `LICENSE` (MIT) y PNGs de referencia, 3 patrones ya
convertidos a forge40 (mapeo por aproximación) y sus renders. Todo en
**staging aislado**, fuera de la biblioteca viva.

**Validación en memoria (solo lectura, sin escribir nada):**

| Payload | Modelo `Pattern` | DSL | forge40 | Instanciación 16/32/64 | Avisos advisory | Duplicado con viva |
|---|---|---|---|---|---|---|
| `grass-tile-01` | OK | OK | OK | OK/OK/OK | ninguno | no |
| `hero-idle-01` | OK | OK | OK | OK/OK/OK | ninguno | no |
| `slime-idle-01` | OK | OK | OK | OK/OK/OK | ninguno | no |

Además: formato de fichero idéntico al del almacén (claves ordenadas,
indent 2, newline final), sin duplicados internos ni con la biblioteca viva.

**Conclusión:** el trabajo ajeno es **de calidad y compatible**; solo le
faltan las garantías de proceso (guarda de sobrescritura, ruta real del
almacén, índice, verificación) que aporta el importador de la FASE 7C.

## 3. Comparativa de los dos importadores

- **A** = `backend/scripts/import_asset_as_pattern.py` (FASE 7C, mío, trackeado)
- **B** = `import_grid_spec.py` (otra sesión, sin trackear)
- **C** = `backend/data/assets-7c/build-7c.txt` (guía de construcción, no importador)
- **D** = `backend/data/staging-7c/` (material piloto de B)

| Capacidad | A (PNG) | B (grid spec) |
|---|---|---|
| Importación de PNG individual | **Sí**, RGBA cuadrado 16/32/64 | No (solo render opcional) |
| Importación de spritesheets | No | No |
| División de cuadrículas | No | No (parsea la cuadrícula **de texto**) |
| Detección de celdas vacías | Sí (alfa 0 por píxel) | Sí (carácter `.`/legend transparente) |
| Transparencia | Sí, **valida alfa binario** | Sí (legend `transparent`) |
| Normalización forge40 | **Estricta**: rechaza lo que no esté en forge40 | Por **aproximación** RGB (convierte pico8/sweetie16) |
| Paletas | Paleta declarada = usados, ≤16 | Ídem + resuelve specs con **paleta indexada** (`pico8`) |
| Metadatos | `origin: imported`, tags, calidad 80 | `origin: imported`, tags, calidad 70 |
| Procedencia y licencias | En informe + tags (sin campo: `extra=forbid`) | `LICENSE` en staging + tags (mismo límite) |
| Duplicados | **Sí**: niega id existente (probado) | No: sobrescribiría si se apunta a la biblioteca |
| Compatibilidad Pattern Engine | **Vía `PatternStore.save`** (modelo + DSL + índice atómico) | Salidas válidas (verificado), pero **fuera del almacén**: sin `index.json`, sin guarda, sin roundtrip |
| Animaciones | No (patrón estático; importaría frame a frame sin metadatos de ciclo) | No (su `--mirror-x` es *media figura*, no animación) |
| Extras propios | Roundtrip píxel a píxel, instanciación por resolución, `--dry-run`, advisory | `--mirror-x`, mapeo por aproximación, specs de texto |

**C (build-7c.txt)** no importa: *construye*. Guía `batch` reproducible
byte a byte de 3 assets propios → complementaria como **fuente de recursos**
y como referencia de estilo.
**D (staging-7c)** es el corpus de prueba de B (3 specs + LICENSE + renders) →
complementaria como **material de validación**.

### Complementarias vs redundantes

- **Redundante (implementado dos veces):** construcción del payload de
  patrón (id/categoría/tags/calidad/resoluciones), la lista `forge40`, el
  manejo de transparencia y el render de verificación.
- **Complementarias (mantener las dos aportaciones):**
  - de A: gates de proceso — ruta real del almacén, anti-sobrescritura,
    roundtrip exacto, instanciación por resolución, `--dry-run`, advisory;
  - de B: parser de specs de texto, paletas indexadas, `--mirror-x`,
    mapeo por aproximación a `forge40`.

## 4. Diseño del flujo definitivo (propuesta)

**Un solo punto de entrada, sin crear un segundo sistema de biblioteca.**

```
import_assets.py  (CLI único, FASE 7E)
├── adaptadores de entrada
│   ├── --source png         (de A: PNG individual)
│   ├── --source sheet       (NUEVO: spritesheet + --cell/--grid/auto + atlas JSON)
│   └── --source grid-spec   (de B: specs .txt legend/pico8 + --mirror-x)
├── 1. definir/detectar cuadrícula   (--cell 32x32 | --grid 8x4 | auto por separadores transparentes | --atlas atlas.json de la skill `sheet`)
├── 2. separar celdas + descartar vacías (celda 100% transparente → se omite)
├── 3. normalizar  (--strict-forge40 por defecto | --snap con informe de conversión)
├── 4. revisar     (roundtrip + analyze_pattern + --audit opcional si la skill está instalada)
├── 5. incorporar  (en lote, por PatternStore.save, --dry-run, --on-collision fail|suffix|skip)
└── 6. procedencia (tags + registro backend/data/import-log.jsonl: fecha, origen, licencia, sha256 del fuente, ids creados)
```

- **Núcleo compartido** (`backend/scripts/pattern_ingest.py` o módulo
  `app/pattern_engine/ingest.py`): decodificación PNG, RLE + fusión vertical,
  payload, gates y normalización — **una sola implementación**, testeada.
- Los adaptadores son delgados: A pasa a ser el adaptador `png`; el parser de
  B se adopta como adaptador `grid-spec` (**conservando su fichero original
  intacto y sin trackear** hasta que su autor autorice integrarlo).
- Todo aterriza en `backend/data/patterns/` vía `PatternStore`; el staging
  sigue siendo opcional como previa (`--dry-run` / `--out-dir`).
- `import-log.jsonl` es **registro de auditoría, no biblioteca**: no
  consulta ni sustituye `index.json`.

## 5. Evaluación de utilidad

**¿El importador de cuadrículas permite incorporar colecciones completas?**

- **Hoy: parcialmente.** B solo consume colecciones de *specs de texto*
  (formato tipo `godot-pixel-studio`/ASCII). Son fuentes legítimas pero
  escasas (3 specs de ejemplo). Sin spritesheets no se pueden incorporar las
  colecciones reales de $0 (tilesets CC0 de itch.io, hojas de personajes).
- **Con el sheet de la FASE 7E: sí.** Cualquier hoja PNG con licencia
  compatible pasa a ser una colección: cuadrícula fija o auto-detectada +
  celdas vacías descartadas + normalización + revisión + importación en lote.

**Capacidades de producción para Godot:**

| Tipo de recurso | Estado actual | Con FASE 7E |
|---|---|---|
| Sprites independientes (objetos, props) | **Sí** (A, ya en uso) | Sí |
| Personajes (estáticos) | **Sí** (B: `hero-idle`, `slime-idle`) | Sí + hojas |
| Vegetación / terreno (baldosas sueltas) | **Sí** (`grass-tile-01`) | Sí + tilesets |
| Tilesets (construcciones, mundos) | **No** | **Sí** (sheet + celdas) |
| Animaciones (ciclos) | **No** | Parcial: N patrones (`frames` de la skill → patrón por fotograma + tags de ciclo); el atlas JSON de `sheet` conserva el orden. El modelo `Pattern` no tiene campo de animación (y añadirlo = cambiar el DSL/modelo, fuera de alcance) |
| UI (paneles, barras) | No como patrón | Posible con `ui` de la skill → PNG → adaptador `png` |

Distinguiendo: **sprites independientes** → patrón unitario; **tilesets** →
celdas individuales con categoría `terrain` (o `texture`); **animaciones** →
secuencia de patrones con tags `fotograma-01..N` + prefijo de ciclo. La salida
hacia Godot (render de patrones a PNG/hojas) es un flujo aparte y sigue
siendo alcance futuro, no de esta fase.

## 6. Problemas de compatibilidad detectados

1. **Modelo estricto (`extra=forbid`)**: `Pattern` no admite campos de
   procedencia/licencia → obliga a registro lateral (`import-log.jsonl`) + tags.
2. **B escribe JSON directamente**: si se apuntara a la biblioteca viva
   sobrescribiría sin avisar y dejaría `index.json` desincronizado.
3. **B no verifica roundtrip ni instanciación** (sus salidas actuales pasan —
   verificado en memoria —, pero es una garantía de proceso, no de azar).
4. **B declara `resolutions: [16,32,64]` siempre**: para sprites de 32/64
   incluiría *downscale* (hoy no afecta: todos sus specs son 16).
5. **Límites del DSL**: ≤16 colores y ≤512 comandos — celdas grandes
   ruidosas podrían exceder → fusionar o rechazar con mensaje claro.
6. **Alfa no binario** en hojas de terceros → umbral opcional requerido.
7. **Colisiones de id** en importación por lote frente a los 6 patrones
   existentes → estrategia `--on-collision` (por defecto `fail`).
8. **Celdas >64 px** no soportadas por el DSL (rechazo explícito).
9. **forge40 sin amarillos/dorados**: recursos con oro se aproximarán (ya
   visto en la FASE 7C) — informar en el `--snap`.
10. **Duplicado preexistente** `arbol-compuesto-1` == `arbol-extraido-1`:
    el flujo debe **detectarlo y avisar, nunca borrar**.

## Utilidad de `staging-7c/` (veredicto)

- **Útil como corpus de validación** (3 specs con licencia clara, casos
  representativos: paleta indexada, media figura con espejo, transparencia).
- **Útil como prueba de la tolerancia del pipeline**: sus 3 payloads pasan
  todas las puertas (tabla de la sección 2).
- **No debe convertirse en una biblioteca paralela**: se integra a la
  biblioteca viva solo cuando el flujo unificado lo permita, con
  procedencia registrada.

## Funcionalidades que deberíamos conservar

| De A | De B | De C/D |
|---|---|---|
| Ruta real `PatternStore.save` | Parser de specs (`legend`, `pico8`, comentarios) | Guía `batch` reproducible (assets propios) |
| Anti-sobrescritura de ids | `--mirror-x` (media figura) | Corpus de validación con `LICENSE` |
| Roundtrip píxel a píxel | Mapeo aproximado a `forge40` | Referencia de estilo (forge40 + luz `tl`) |
| Instanciación por resolución | Paletas indexadas | |
| `--dry-run` + advisory | | |

## Plan concreto para la FASE 7E

1. **Núcleo único**: extraer de A el motor de puerta (decodificación, RLE +
   fusión vertical, payload, gates) a un módulo testeado; adoptar el parser
   de B como adaptador (su fichero original **no se toca**).
2. **CLI `import_assets.py`** con los 3 adaptadores (`png`, `sheet`,
   `grid-spec`) y las 6 etapas del flujo de la sección 4.
3. **Spritesheet**: `--cell WxH` o `--grid CxC`, auto-detección por
   separadores transparentes, descarte de celdas vacías, soporte del atlas
   JSON de la skill (`{"image", "cell", "frames"}`).
4. **Normalización**: `--strict-forge40` (defecto) / `--snap` con informe;
   umbral de alfa opcional.
5. **Procedencia**: `import-log.jsonl` + tags; sin campos nuevos en `Pattern`.
6. **Tests** (nuevos, con almacén temporal — nunca la biblioteca viva):
   parsers, auto-cuadrícula, celdas vacías, snap/strict, colisiones de id,
   roundtrip, integración `PatternStore`; mantener las 249 + 22 actuales.
7. **Verificación**: backend/frontend/typecheck/build en verde; informe de
   la 7E; **commit local autorizado en fase de implementación; push no**.
8. **No** incluir `import_grid_spec.py` ni `staging-7c/` en ningún commit
   sin autorización explícita de su autor.

## Incumplimientos/restricciones de esta fase

- Código modificado: **ninguno** (`git status` solo muestra el fichero ajeno
  y este informe, sin trackear).
- Datos locales: **solo lectura** (hashes registrados; validación en memoria).
- Importaciones sobre la biblioteca real: **ninguna**.
- Dependencias, ramas, backups, merges, push: **sin cambios**.
- Commits: **ninguno** (la política Git los reserva para fases de
  implementación con pruebas satisfactorias); este informe queda pendiente de
  autorización para su commit o para incluirse con la FASE 7E.
