# AIPixelModel — Pixel art asistido por IA 0.2

Repositorio: **https://github.com/TorukMarco/AIPixelModel**

> **Agentes (Google Antigravity y otros):** el contexto permanente está en
> [`AGENTS.md`](AGENTS.md) y las reglas modulares en
> [`.agents/rules/`](.agents/rules/). La documentación técnica está en
> [`docs/`](docs/). Lee `AGENTS.md` antes de modificar cualquier archivo.

Aplicación web local que convierte una descripción en texto en **pixel art real**:
un modelo de IA generativa devuelve comandos de dibujo estructurados, el backend
los valida y Pillow renderiza un PNG RGBA de 16 × 16, 32 × 32 o 64 × 64 píxeles.
La versión 0.2 añade edición manual (lápiz, borrador, cuentagotas, zoom,
cuadrícula, deshacer y rehacer) y modificaciones locales mediante IA que
conservan los cambios hechos a mano. Soporta tres proveedores: Gemini,
OpenAI-compatible (OpenAI, OpenRouter, Groq, etc.) y Anthropic.

## Requisitos

- Python 3.10 o superior (probado con 3.14).
- Node.js 18 o superior (probado con Node 24).
- Una API key de Gemini, OpenRouter/OpenAI o Anthropic con acceso a un modelo de texto.

## Instalación y arranque

### 1. Backend (FastAPI, puerto 8000)

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000 --env-file .env
```

Si no quieres usar `.env`, define las variables en la terminal antes de arrancar. Por defecto se usa Gemini:

```powershell
$env:AI_PROVIDER = "gemini"
$env:GEMINI_MODEL = "gemini-2.5-flash"
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Para usar **OpenRouter** (u otro proveedor compatible):

```powershell
$env:AI_PROVIDER = "openai-compatible"
$env:OPENAI_BASE_URL = "https://openrouter.ai/api/v1"
$env:AI_MODEL = "ID_EXACTO_DEL_MODELO"
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Para **Anthropic**:

```powershell
$env:AI_PROVIDER = "anthropic"
$env:AI_MODEL = "ID_EXACTO_DEL_MODELO"
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

`AI_MODEL` es obligatorio salvo para Gemini. Los modelos disponibles de
OpenRouter se consultan en `https://openrouter.ai/api/v1/models` (petición GET
pública). Hay modelos gratuitos, por ejemplo `baidu/ernie-5.5-flash-preview:free`.

Comprueba el backend con:

```powershell
curl http://127.0.0.1:8000/api/health
# {"status":"ok"}
```

`backend/.env.example` contiene las variables disponibles (sin secretos).

### 2. Frontend (Next.js, puerto 3000)

En otra terminal:

```powershell
cd frontend
npm install
npm run dev
```

Opcionalmente copia `frontend/.env.local.example` a `frontend/.env.local` si el
backend no está en `http://localhost:8000`.

### 3. Abrir la aplicación

**http://localhost:3000**

## Cómo obtener una API key

- **Gemini:** [Google AI Studio](https://aistudio.google.com/app/apikey) → **Create API key**. Comprueba después que el modelo configurado aparece para tu cuenta:

```python
from getpass import getpass
from google import genai

client = genai.Client(api_key=getpass("API key: "))
for model in client.models.list():
    print(model.name)
```

- **OpenRouter:** [openrouter.ai/keys](https://openrouter.ai/keys) → **Create API key**. Consulta los modelos disponibles en `https://openrouter.ai/api/v1/models` y copia el ID exacto en `AI_MODEL`.

- **Anthropic:** [console.anthropic.com](https://console.anthropic.com/) → **API Keys** y copia el ID del modelo en `AI_MODEL`.

La clave se introduce en la aplicación en cada uso; no se guarda en el navegador ni en el servidor. **Nunca pegues una clave real en un chat ni en un archivo del repositorio:** si lo has hecho, revócala y crea una nueva.

## Primera generación real

1. Abre http://localhost:3000.
2. Pega tu API key en «API key de tu IA» (el campo sirve para cualquier proveedor). Es de contraseña y se borra al enviar.
3. Escribe una descripción en «¿Qué quieres crear?», por ejemplo:
   `Un gato sentado de perfil, con orejas triangulares y cola curvada, colores naranja y crema.`
4. Pulsa **Crear**. El botón muestra «Generando…» y bloquea solicitudes duplicadas.
5. El proveedor devuelve comandos, el backend los valida y el lienzo muestra el PNG real.

Antes de validar, el backend normaliza internamente la respuesta: extrae el JSON
incluso si el modelo añade texto alrededor y convierte alias conocidos como
`size` o `dimensions` a `width`/`height`. No inventa valores y los campos
desconocidos siguen rechazándose. Si aun así la respuesta no es válida, se
rechaza por completo: no se muestra ninguna imagen parcial como resultado correcto.

## Descargar el PNG

Tras generar o editar, pulsa **Descargar PNG**. Se guarda el estado actual del
canvas (por ejemplo `aipixelmodel-64x64.png`), con transparencia y con la
resolución lógica exacta (16 × 16, 32 × 32 o 64 × 64), no el tamaño ampliado en pantalla.

## Edición y modificaciones con IA

- Selecciona la resolución 16 × 16, 32 × 32 o 64 × 64 antes de pulsar **Crear**.
- Usa **Lápiz**, **Borrador** o **Cuentagotas** y elige un color de la paleta.
- **Zoom** cambia solo el tamaño visual; **Cuadrícula** dibuja una línea por píxel lógico.
- **Deshacer** y **Rehacer** funcionan sobre el buffer RGBA real.
- Para cambios por IA, escribe la instrucción en «Modificar con IA», vuelve a pegar
  tu API key y pulsa **Aplicar cambio**. El backend aplica un patch sobre la imagen
  actual, por lo que conserva tus ediciones manuales. «Recuperar estado anterior»
  revierte esa modificación.

## Pruebas

```powershell
cd backend
python -m pytest tests -q
```

```powershell
cd frontend
npm test
npm run typecheck
npm run build
```

Las pruebas del backend usan un generador simulado y transportes HTTP simulados,
por lo que **no gastan cuota de ningún proveedor**. La simulación existe solo en
las pruebas: la interfaz siempre llama al backend real.

## Arquitectura

- `frontend/` — Next.js + React + TypeScript. Una única pantalla, canvas HTML y CSS.
- `backend/app/api/` — endpoints HTTP y esquemas Pydantic de request/response.
- `backend/app/providers/` — adaptadores de Gemini, OpenAI-compatible y Anthropic, con parseo y errores comunes.
- `backend/app/gemini/` — cliente `google-genai`, prompt de sistema y esquema JSON para Gemini.
- `backend/app/commands/` — lenguaje de comandos tipado y validación estricta.
- `backend/app/renderer/` — motor Pillow y codificación PNG en Base64.
- `docs/` — requisitos, arquitectura, comandos, pruebas, hoja de ruta, decisiones, incidencias y evaluación artística.

El flujo completo y las decisiones de seguridad están en `docs/ARCHITECTURE.md`.
El formato de comandos está en `docs/PIXEL_COMMANDS.md`.

## Limitaciones conocidas

- Solo se usa en localhost; no hay autenticación, control de abuso ni persistencia.
  **No está preparado para despliegue público.**
- La clave viaja del navegador al backend por la conexión local y solo se usa en
  la llamada al proveedor; no se guarda en localStorage, cookies, logs ni archivos.
- La calidad del resultado depende de que el modelo configurado respete la salida
  estructurada; una respuesta inválida produce un error legible, no una imagen falsa.
- Anthropic no tiene modo JSON nativo: una respuesta mal formada se rechaza y hay
  que reintentar.
- Se soportan tres familias de proveedores; otros servicios solo entrarían si
  exponen una API compatible con OpenAI.
- Sin API key real no es posible comprobar una generación real; las pruebas
  automatizadas cubren el resto del pipeline con mocks.
