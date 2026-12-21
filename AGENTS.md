# AGENTS.md — Pixel Forge AI (AIPixelModel)

Este archivo es el contexto permanente para agentes (Google Antigravity y
otros). Léelo completo antes de tocar cualquier archivo.

## Descripción y objetivo

Aplicación web local que convierte una descripción en texto en **pixel art
real**: un modelo de IA devuelve comandos de dibujo estructurados, el backend
los valida y Pillow renderiza un PNG RGBA de 16×16, 32×32 o 64×64 píxeles. El
usuario puede editar a mano (lápiz, borrador, cuentagotas) y pedir modificaciones
por IA que conservan los cambios hechos a mano.

El repositorio se conoce como **Pixel Forge AI** (nombre usado a partir de la
0.4) pero el código de la base recuperada se identifica como `AIPixelModel`.
No renombrar nada: renombrar es un cambio fuera de alcance.

Objetivo actual: **recuperar y estabilizar la experiencia de la versión 0.2
antes de añadir cualquier funcionalidad nueva.**

## Versión de referencia

- **Versión de referencia: 0.2** (tag `v0.2.0`).
- **Commit de cierre de 0.2:** `dc02f6e9548d4b79604c0b4cf61d03e22eac0d19`
  (`docs(0.2): evaluacion artistica, arquitectura y version 0.2.0`).
- No confundir con el MVP inicial `47d1ce2`.
- La rama de trabajo es `recovery/0.2`, creada exactamente sobre ese commit.
- Existen trabajo posterior (0.3, 0.4, 0.5) en otras ramas (`master` está 9
  commits por delante de `origin/master`). **Ningún cambio de esas versiones
  se incorpora sin autorización explícita del usuario.**

## Stack tecnológico

- **Backend:** Python 3.10+ (probado con 3.14), FastAPI, Pydantic v2, Pillow,
  `google-genai`, `httpx`, pytest.
- **Frontend:** Next.js 15, React 19, TypeScript 5.8, Vitest 3. Sin librerías
  de UI: canvas HTML y CSS.
- **Proveedores de IA:** Gemini, OpenAI-compatible (OpenAI, OpenRouter, Groq…)
  y Anthropic, seleccionables con `AI_PROVIDER`.
- **Sin** base de datos, sin persistencia, sin autenticación: solo localhost.

## Arquitectura general

```
frontend (Next.js)  →  POST /api/generate | POST /api/modify
    → FastAPI (backend/app/api)
    → proveedor (backend/app/providers) → JSON con comandos
    → validación estricta (backend/app/commands: DSL de 11 comandos)
    → renderer Pillow RGBA → PNG Base64
    → canvas editable del frontend (buffer RGBA + undo/redo)
```

Detalle completo en `docs/ARCHITECTURE.md`; contrato del DSL en
`docs/PIXEL_COMMANDS.md`.

## Funcionalidades que deben preservarse (0.2)

1. Generación de pixel art mediante IA (`POST /api/generate`).
2. DSL de exactamente **11 comandos**: `pixel`, `line`, `rect`, `rect_outline`,
   `circle`, `ellipse`, `ellipse_outline`, `polygon`, `polygon_outline`,
   `cluster`, `fill`.
3. Resoluciones seleccionables 16×16, 32×32 y 64×64, obligatorias en la respuesta.
4. Paleta de colores y dirección artística (`art_direction`) estructuradas.
5. Editor manual: lápiz, borrador, cuentagotas, zoom, cuadrícula.
6. Deshacer y rehacer sobre el buffer RGBA real.
7. Modificación mediante IA con patches (`POST /api/modify`) sobre el dibujo
   existente, **preservando las ediciones manuales**.
8. Recuperación del estado anterior tras un patch.
9. Descarga PNG RGBA con transparencia y resolución lógica original.
10. Soporte de los tres proveedores (Gemini, OpenAI-compatible/OpenRouter,
    Anthropic) con manejo de errores en español.

## Convenciones de desarrollo

- Cambios pequeños, commits descriptivos en español, formato
  `tipo(alcance): descripción`.
- Documentación en español; se conservan en inglés los términos técnicos
  consagrados (commit, branch, build, typecheck, etc.).
- Errores de aplicación en español con forma
  `{"error": {"code": "...", "message": "..."}}`; nunca filtrar la API key.
- Sin `eval`/`exec`; el renderer solo conoce los 11 tipos del DSL.
- No duplicar información entre documentos: cada tema vive en su archivo
  (`docs/` es la fuente de verdad; `AGENTS.md` solo da contexto y restricciones).

## Comandos de instalación, ejecución y prueba

Backend (puerto 8000):

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000 --env-file .env
```

Frontend (puerto 3000):

```powershell
cd frontend
npm install
npm run dev
```

Pruebas y verificación (resultado esperado en la 0.2: 122 backend + 6 frontend):

```powershell
python -m pytest backend/tests -q      # desde la raíz
cd frontend
npm test                               # Vitest
npm run typecheck                      # tsc --noEmit
npm run build                          # next build
```

Las pruebas usan un generador simulado inyectado con
`dependency_overrides`: **no gastan cuota** y no demuestran calidad artística.

## Restricciones: prompts, DSL, generación y editor

- **No cambiar** los prompts artísticos (`backend/app/gemini/prompts.py`), el
  contrato del DSL, la semántica de los 11 comandos ni la interfaz, salvo que
  el usuario lo solicite expresamente.
- Un cambio en cualquier comando exige sincronizar **cinco archivos**:
  `models.py`, `validator.py`, `engine.py`, `schema.py` y `prompts.py`
  (ver `docs/KNOWN_ISSUES.md`).
- **No** alterar el comportamiento de generación ni de modificación por IA
  (patches sobre la imagen actual, preservación de ediciones manuales).
- **No** actualizar dependencias, refactorizar de forma amplia ni introducir
  funcionalidades nuevas sin autorización.
- La validación técnica (pruebas, typecheck, build) **no** equivale a calidad
  artística real: `docs/ART_EVALUATION.md` deja la evaluación con proveedor
  real expresamente pendiente. Nunca afirmes que la calidad artística esté
  validada sin evidencia en ese documento.
- Las pruebas simuladas **no** demuestran que el modelo genere mejores
  dibujos; solo validan el pipeline.

## Git: operaciones prohibidas

- Prohibido: `git reset --hard`, `git clean`, `git push` (sin autorización
  explícita), eliminar ramas, eliminar commits, descartar cambios sin commit,
  sobrescribir `master`, hacer merge de versiones posteriores (0.3/0.4/0.5)
  sin autorización.
- Antes de cambiar de rama o de base: inspeccionar `git status`, confirmar
  que no hay cambios sin commit y preservar el trabajo actual en una rama o
  respaldo independiente.
- Existen respaldos que **no deben tocarse**: `backup/beta-2026-12-07`,
  `backup/pre-0.2-recovery-2026-12-07` y el stash
  `backup-beta-before-0.4-recovery`.

## Obligación de revisar el estado antes de modificar

Antes de modificar cualquier archivo:

1. Ejecuta `git status` y `git log --oneline -5` y anota la rama y el HEAD.
2. Comprueba en `docs/CURRENT_TASK.md` cuál es la tarea activa y el punto de
   continuidad.
3. Revisa `docs/DECISIONS.md` y `docs/KNOWN_ISSUES.md` por si la tarea ya
   tiene una decisión registrada.
4. Confirma con el usuario si algo queda ambiguo.

## Trabajo paso a paso

- Ejecuta **solo** la tarea solicitada; no adelantes tareas no pedidas
  (nuevas funcionalidades, refactors, dependencias, renombres, cambios de
  interfaz).
- Trabaja en pasos pequeños y verifica tras cada uno (pruebas/typecheck
  cuando el cambio lo requiera).
- No inventes resultados: si una prueba no se ejecutó, indícalo como pendiente.
- Si detectas un riesgo de pérdida de trabajo, **detente** y explícalo antes
  de continuar.
- El detalle de la tarea en curso está en `docs/CURRENT_TASK.md`; ahí se
  actualiza el punto exacto de continuidad al terminar cada tarea.
