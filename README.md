# Pixel Forge AI (AIPixelModel) — pixel art asistido por IA

Repositorio: **https://github.com/TorukMarco/AIPixelModel**
(proyecto renombrado **Pixel Forge AI**; el código conserva el nombre `AIPixelModel`)

> **Agentes (Google Antigravity y otros):** el contexto permanente está en
> [`AGENTS.md`](AGENTS.md) y las reglas modulares en [`.agents/rules/`](.agents/rules/).
> La documentación técnica vive en [`docs/`](docs/). Lee `AGENTS.md` antes de
> modificar cualquier archivo.

Aplicación web **local** que convierte una descripción en texto en **pixel art
real**: un modelo de IA de texto devuelve una lista tipada de comandos de dibujo,
el backend los valida con un contrato estricto y **Pillow** renderiza un PNG
RGBA exacto de **16 × 16, 32 × 32 o 64 × 64** píxeles. Después puedes pintar,
borrar, recoger colores, hacer zoom, deshacer/rehacer, pedir **modificaciones por
IA que conservan tu trabajo manual** y descargar el PNG con transparencia.

> **¿Por qué modelos de texto y no de imagen?** Un modelo de imagen devuelve un
> mapa de píxeles fijo: no garantiza un lienzo exacto de 16/32/64, una paleta
> controlada ni que una edición manual sobreviva. Aquí la IA describe cada píxel
> como comandos; el render es **determinista y verificable**, y el backend
> **rechaza ids de modelos de imagen** para nunca presentarlos como generadores
> de pixel art.

## Qué incluye

- **Generación y edición** — `POST /api/generate` desde texto; editor manual
  (lápiz, borrador, cuentagotas, zoom, cuadrícula, deshacer/rehacer) sobre el
  buffer RGBA real; `POST /api/modify` aplica *patches* de IA sobre el dibujo
  actual preservando los cambios hechos a mano; descarga PNG con la resolución
  lógica original.
- **Contrato de 11 comandos** — `pixel`, `line`, `rect`, `rect_outline`,
  `circle`, `ellipse`, `ellipse_outline`, `polygon`, `polygon_outline`,
  `cluster`, `fill` ([`docs/PIXEL_COMMANDS.md`](docs/PIXEL_COMMANDS.md)),
  con validación estricta de estructura, paleta y límites.
- **Pattern Engine** — biblioteca local de patrones reutilizables
  (`backend/app/pattern_engine/`): alta/baja/consulta con `PatternStore`,
  búsqueda **determinista**, composición de fragmentos con escala exacta
  (aritmética racional) que se revalida con el validador estricto del DSL, y
  control de calidad **advisory** (`analyze_pattern`, nunca bloquea).
- **Learning Engine** — memoria local de eventos y extracción de patrones
  (`backend/app/learning_engine/`): **no entrena modelos**; guarda feedback y
  patrones extraídos en ficheros abiertos que solo influyen en la biblioteca.
- **Importador unificado** (`backend/scripts/import_assets.py`) — un único
  punto de entrada con tres adaptadores (`--source png|sheet|grid-spec`) que
  normaliza a la paleta `forge40`, verifica roundtrip píxel a píxel, incorpora
  con `PatternStore` y registra procedencia en `import-log.jsonl`. Detalle en
  [`docs/UNIFIED_IMPORTER.md`](docs/UNIFIED_IMPORTER.md).
- **Multi-proveedor** — Gemini, OpenAI-compatible (OpenAI, OpenRouter, Groq…)
  y Anthropic, con credenciales independientes por proveedor.
- **Robustez (0.4)** — validación de capacidades del modelo (rechaza modelos de
  imagen), reintento correctivo acotado, política de reintentos por proveedor,
  manejo controlado de 429 con `Retry-After` y conteo de cuota una sola vez
  (`backend/app/providers/retry.py`, `capabilities.py`).
- **Demo y estudios (0.3/0.5)** — *Local Studio* (clave del desarrollador,
  configuración completa) y *Demo Studio* (visitante sin clave, cuota gratuita
  con cookie HttpOnly firmada, reservas atómicas en SQLite, límite por IP y
  límite de concurrencia) sobre el **mismo motor**; BFF de mismo origen en
  `app/api/[...path]/route.ts` para `POST /api/*`.

## Stack tecnológico

| Capa | Tecnología |
| --- | --- |
| Frontend | Next.js 15, React 19, TypeScript 5.8, Vitest 3 (sin librerías de UI: canvas + CSS) |
| Backend | Python 3.10+, FastAPI, Pydantic 2, httpx, `google-genai` |
| Render | Pillow (RGBA) → PNG Base64 |
| Demo | SQLite (stdlib `sqlite3`), proceso único |
| Tests | pytest (backend), Vitest (frontend) |

## Arquitectura

```text
navegador (Next.js / React / TypeScript)
   │  Local Studio | Demo Studio  → motor compartido usePixelForge + PixelCanvas
   │  GET  /api/config   POST /api/generate   POST /api/modify
   │  /api/patterns (CRUD)   /api/patterns/compose
   ▼
BFF Next.js /api/* (mismo origen)  →  backend
   ▼
FastAPI (app/main.py, app/api)
   │  demo: cookie firmada + reservas atómicas en SQLite + límite por IP
   ▼
Proveedores (app/providers)  ← único lugar con lógica específica de proveedor
   ▼
Comandos (app/commands): esquema estricto, 11 tipos, paleta y límites
   ├─ Pattern Engine (app/pattern_engine): biblioteca, búsqueda y composición
   └─ Learning Engine (app/learning_engine): eventos y extracción locales
   ▼
Renderer (app/renderer): Pillow RGBA → PNG Base64
   ▼
canvas editable (image-rendering: pixelated) + deshacer/rehacer
```

Decisiones en [`docs/DECISIONS.md`](docs/DECISIONS.md); flujo completo en
[`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

## Proveedores soportados

Se usan **modelos de texto** que emiten JSON de comandos; la app **no** genera
imágenes raster directamente.

| Proveedor | Conexión | Variable de clave |
| --- | --- | --- |
| **Gemini (Google AI Studio)** | `AI_PROVIDER=gemini`, `GEMINI_MODEL` | `GEMINI_API_KEY` |
| **OpenRouter** | `AI_PROVIDER=openai-compatible`, `OPENAI_BASE_URL=https://openrouter.ai/api/v1`, `AI_MODEL` | `OPENROUTER_API_KEY` |
| **OpenAI** | `AI_PROVIDER=openai-compatible`, `OPENAI_BASE_URL=https://api.openai.com/v1`, `AI_MODEL` | `OPENAI_API_KEY` |
| **Anthropic** | `AI_PROVIDER=anthropic`, `AI_MODEL` | `ANTHROPIC_API_KEY` |

Otros extremos compatibles con OpenAI (Groq, etc.) usan `openai-compatible`.
La lista autoritativa de variables está en [`backend/.env.example`](backend/.env.example).
**Nunca** se commitea una clave: `backend/.env` está gitignored y las claves no
se registran, persisten ni se envían al frontend.

## Instalación

Requisitos: **Python 3.10+** y **Node.js 18+**.

```powershell
git clone https://github.com/TorukMarco/AIPixelModel.git
cd AIPixelModel

# Backend
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env     # edita solo lo que necesites
cd ..

# Frontend
cd frontend
npm install
cd ..
```

## Ejecución local

```powershell
# Terminal 1 — backend (puerto 8000)
cd backend
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000 --env-file .env

# Terminal 2 — frontend (puerto 3000)
cd frontend
npm run dev
```

Abre **http://localhost:3000**. Comprueba `GET http://127.0.0.1:8000/api/health`
→ `{"status":"ok"}`. El frontend llama a `/api/*` en su mismo origen;
`next.config.ts` las proxea a `BACKEND_URL` (por defecto `http://127.0.0.1:8000`).

## API (resumen)

- `GET /api/health`, `GET /api/ready`, `GET /api/config` (sin secretos).
- `POST /api/generate` `{prompt, size?, api_key?}` → comandos + `image_base64`.
- `POST /api/modify` `{prompt, drawing, image_base64, manual_edits, size?, api_key?}`
  → parches aplicados sobre el dibujo actual.
- `GET|POST /api/patterns`, `GET|DELETE /api/patterns/{id}`,
  `POST /api/patterns/compose` — biblioteca de patrones.
- `size` ∈ `16 | 32 | 64`. Errores con forma `{"error": {"code", "message"}}`
  en español; las claves nunca se devuelven.

## Importador unificado de assets (FASE 7E)

Un solo CLI con tres adaptadores y seis etapas (cuadrícula → separar vacías →
normalizar → revisar → incorporar → procedencia):

```powershell
cd backend
# PNG individual (alfa binario; --snap aproxima a la paleta forge40 con informe)
python scripts/import_assets.py --source png --input assets/espada.png `
    --id espada-hierro-1 --category weapon_tool --tags importado

# Hoja de sprites: --cell/--grid/--atlas o autodetección por separadores
python scripts/import_assets.py --source sheet --input sheets/hero.png `
    --id hero --category character --cell 32x32 --snap

# Especificaciones de texto (.txt o directorio entero; --mirror-x para media figura)
python scripts/import_assets.py --source grid-spec --input specs/ --category character

# Cualquier operación puede previsualizarse sin escribir nada:
python scripts/import_assets.py ... --dry-run
```

Colisiones de id con `--on-collision fail|skip|suffix`; procedencia (sha256 del
fuente) en `backend/data/import-log.jsonl`. Documentación:
[`docs/UNIFIED_IMPORTER.md`](docs/UNIFIED_IMPORTER.md) y la auditoría previa
[`docs/IMPORTERS_AUDIT.md`](docs/IMPORTERS_AUDIT.md).

## Pruebas

```powershell
cd backend;  python -m pytest tests -q     # backend
cd ..\frontend
npm test                                    # frontend
npm run typecheck
npm run build
```

Estado verificado el **2026-12-21** (tras la unificación en `master`):
**backend 400 + frontend 37 = 437 pruebas**, typecheck y build sin errores;
ninguna prueba consume cuota real (proveedores simulados). Desglose en
[`docs/TESTING.md`](docs/TESTING.md).

## Calidad artística

La corrección técnica **no** equivale a calidad artística. Existe una batería
reproducible (`backend/scripts/art_eval.py`, 10 categorías × 16/32/64):

```powershell
cd backend
python -m scripts.art_eval --out ..\artifacts\art-eval            # requiere clave real
python -m scripts.art_eval --out ..\artifacts\art-eval --dry-run  # solo estructura, simulado
```

**La calidad artística NO está marcada como validada** sin revisión visual
humana; el estado real está en [`docs/ART_EVALUATION.md`](docs/ART_EVALUATION.md).

## Seguridad

- Claves solo en el entorno del servidor o (local) en un campo de la UI en
  memoria; **nunca** en logs, base de datos, frontend ni commits.
- `GET /api/config` solo informa `server_key_configured: true/false` y redacta
  lo interno en modo demo.
- La demo usa cookie firmada (`DEMO_COOKIE_SECRET`) e IP con hash
  (`DEMO_IP_SALT`), ambas independientes de la clave del proveedor y en modo
  *fail closed* si faltan; la cuota se reserva atómicamente en SQLite.

## Límites conocidos

Resumen en [`docs/KNOWN_ISSUES.md`](docs/KNOWN_ISSUES.md):

- Sin cuentas de usuario, galerías ni historial persistente de imágenes; el
  estado editable vive en memoria (se pierde al recargar).
- La demo SQLite es de proceso único (no escala a réplicas sin BD compartida).
- Anthropic no tiene modo JSON nativo → validación estricta + reintento
  correctivo acotado.
- La calidad depende de que el modelo respete el contrato estricto de 11
  comandos; no se muestran imágenes parciales como válidas.
- forge40 no contiene amarillos/dorados: `--snap` informa de cada aproximación.

## Documentación

| Documento | Contenido |
| --- | --- |
| [`AGENTS.md`](AGENTS.md) | Reglas permanentes para agentes (léelo antes de tocar nada) |
| [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) | Arquitectura y flujo completo |
| [`docs/PIXEL_COMMANDS.md`](docs/PIXEL_COMMANDS.md) | Contrato DSL de 11 comandos |
| [`docs/UNIFIED_IMPORTER.md`](docs/UNIFIED_IMPORTER.md) | Importador unificado (FASE 7E) |
| [`docs/IMPORTERS_AUDIT.md`](docs/IMPORTERS_AUDIT.md) | Auditoría previa (FASE 7D) |
| [`docs/TESTING.md`](docs/TESTING.md) | Recuento y desglose de pruebas |
| [`docs/ART_EVALUATION.md`](docs/ART_EVALUATION.md) | Evaluación artística (pendiente) |
| [`docs/DECISIONS.md`](docs/DECISIONS.md) / [`docs/ROADMAP.md`](docs/ROADMAP.md) / [`docs/CURRENT_TASK.md`](docs/CURRENT_TASK.md) | Decisiones, hoja de ruta y tarea activa |

## Estado

Desarrollo local por fases con autorización explícita del usuario para cada
operación sensible (push, merges, dependencias). **Ninguna fase publica ni
despliega sin autorización.** Los números de este README reflejan ejecuciones
verificadas de este repositorio; sin métricas inventadas.

---

*Proyecto personal de producción de assets para un juego en Godot con
capacidades locales y coste $0 en lo posible. Verifica siempre la disponibilidad
y el precio de los modelos en los catálogos oficiales.*
