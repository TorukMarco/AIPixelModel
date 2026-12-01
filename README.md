# Pixel Forge AI (antes AIPixelModel)

Repositorio: **https://github.com/TorukMarco/AIPixelModel**

Pixel Forge AI convierte una descripción en texto en **pixel art real, píxel a
píxel**. Un modelo de **texto** genera una lista tipada de comandos de dibujo;
el backend los valida y Pillow renderiza un PNG RGBA de **16 × 16, 32 × 32 o
64 × 64** píxeles. Después puedes pintar, borrar, usar el cuentagotas, hacer
zoom, deshacer/rehacer, pedir cambios por IA y descargar el PNG con transparencia.

> **¿Por qué modelos de texto y no modelos de imagen?** Los modelos de
> generación de imágenes devuelven raster a resolución fija. No pueden garantizar
> un lienzo exacto de 16/32/64 píxeles, una paleta controlada ni preservar tus
> ediciones manuales como comandos. Aquí el modelo de IA actúa como un artista
> que describe cada píxel; el renderizado lo hace el código, de forma
> determinista y verificable. El backend **rechaza** IDs de modelos de imagen
> para que nunca se presenten como generadores de pixel art.

![Interfaz de Pixel Forge AI en modo local](docs/screenshots/ui-local.jpeg)

## Funcionalidades

- Generación real de pixel art a partir de una descripción larga o corta.
- Tres resoluciones exactas: 16 × 16, 32 × 32 y 64 × 64.
- Paleta y dirección artística (categoría, silueta, iluminación, materiales…)
  en la misma respuesta del modelo.
- Editor manual: lápiz, borrador, cuentagotas, zoom, cuadrícula, deshacer y
  rehacer sobre el buffer RGBA real.
- Modificaciones por IA como **patches** que conservan lo ya dibujado y las
  ediciones manuales; se puede recuperar el estado anterior.
- Descarga del PNG desde el canvas editado, con resolución lógica exacta.
- Arquitectura multi-proveedor: Gemini, OpenAI-compatible (OpenAI,
  OpenRouter, Groq…) y Anthropic, con credenciales independientes.
- Modo demo público con **10 generaciones gratuitas por visitante**, ID anónimo,
  límite por IP, SQLite y control de concurrencia.
- Errores claros y en español; la clave nunca se registra ni se envía al frontend.

## Tecnologías

| Capa | Tecnología |
| --- | --- |
| Frontend | Next.js 15, React 19, TypeScript, Vitest |
| Backend | FastAPI, Pydantic 2, httpx, `google-genai` |
| Renderizado | Pillow (RGBA) + PNG Base64 |
| Persistencia demo | SQLite (`sqlite3` de la biblioteca estándar) |
| Pruebas | pytest (backend) y Vitest (frontend) |

## Arquitectura

```text
navegador (Next.js / React / TypeScript)
   │  GET  /api/config            → modo, proveedor, modelo, usos restantes (sin secretos)
   │  POST /api/generate          → { prompt, size, api_key? }
   │  POST /api/modify            → { prompt, drawing, image_base64, manual_edits, api_key? }
   ▼
FastAPI (app/main.py, app/api)
   │  Demo: cookie anónima + SQLite + límite IP + lock por visitante
   │  Credenciales: entorno del servidor o clave de la UI en local
   ▼
Proveedores (app/providers)
   ├─ factory.py        → selecciona proveedor y valida capacidades del modelo
   ├─ credentials.py    → resuelve la clave por proveedor (nunca la devuelve)
   ├─ capabilities.py   → rechaza modelos de imagen / no compatibles
   ├─ gemini.py         → google-genai (salida JSON estructurada)
   ├─ openai_compatible.py → httpx /chat/completions (OpenAI, OpenRouter…)
   ├─ anthropic.py      → httpx /messages
   └─ parsing.py / normalization.py / errors.py
   ▼
Comandos (app/commands): esquema estricto, 11 tipos, límites y validación
   ▼
Renderer (app/renderer): Pillow RGBA → PNG Base64
   ▼
canvas HTML escalado con image-rendering: pixelated + edición local
```

La lógica específica de proveedor vive **solo en `backend/app/providers/`**; el
frontend únicamente llama a la API. Las decisiones técnicas están en
[`docs/DECISIONS.md`](docs/DECISIONS.md) y el detalle del flujo en
[`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

## Proveedores compatibles

| Proveedor | Modalidad en esta app | Cómo se conecta | Coste |
| --- | --- | --- | --- |
| **Google AI Studio (Gemini)** | Modelo de texto → comandos JSON | `AI_PROVIDER=gemini`, `GEMINI_API_KEY`, `GEMINI_MODEL` | Gemini tiene una capa gratuita y otra de pago según modelo y cuota; **verifica las condiciones vigentes**. |
| **OpenRouter** (proveedor usado originalmente) | Modelo de texto vía API compatible con OpenAI | `AI_PROVIDER=openai-compatible`, `OPENAI_BASE_URL=https://openrouter.ai/api/v1`, `OPENROUTER_API_KEY`, `AI_MODEL` | Catálogo con modelos de pago y algunos `:free` de texto sujetos a límites que cambian; consulta el catálogo y precios actuales. |
| **OpenAI** | Modelo de texto vía chat completions | Igual que OpenRouter con `OPENAI_BASE_URL=https://api.openai.com/v1` y `OPENAI_API_KEY` | Se paga por tokens; requiere créditos. |
| **Anthropic** | Modelo de texto vía Messages API | `AI_PROVIDER=anthropic`, `ANTHROPIC_API_KEY`, `AI_MODEL` | Se paga por tokens; requiere créditos. Sin modo JSON nativo. |

**Investigados pero no integrados** (no son necesarios para este pipeline):
Stability AI y Hugging Face Inference Providers sí ofrecen generación de
imágenes real, pero no encajan con el contrato de comandos píxel a píxel; sus
documentaciones oficiales están en [Stability](https://platform.stability.ai/docs/api-reference)
y [Hugging Face](https://huggingface.co/docs/inference-providers/tasks/text-to-image).
Anthropic no ofrece generación de imágenes: solo se usa aquí como proveedor de
texto.

## Guía de instalación

Requisitos: Python 3.10+ y Node.js 18+.

```powershell
git clone https://github.com/TorukMarco/AIPixelModel.git
cd AIPixelModel

# Backend
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env      # edita SOLO las variables que necesites
cd ..

# Frontend
cd frontend
npm install
cd ..
```

## Configuración de API keys

No hay que configurar todos los proveedores: **una sola clave del proveedor
elegido** basta. Elige una de estas opciones en `backend/.env`:

```dotenv
# Opción OpenRouter (recomendada; la que usaba la aplicación)
AI_PROVIDER=openai-compatible
OPENAI_BASE_URL=https://openrouter.ai/api/v1
AI_MODEL=ID_EXACTO_DEL_MODELO_DE_TEXTO
OPENROUTER_API_KEY=tu-clave-aqui
```

```dotenv
# Opción Gemini
AI_PROVIDER=gemini
GEMINI_MODEL=gemini-2.5-flash
GEMINI_API_KEY=tu-clave-aqui
```

```dotenv
# Opción OpenAI directo
AI_PROVIDER=openai-compatible
OPENAI_BASE_URL=https://api.openai.com/v1
AI_MODEL=gpt-4o-mini
OPENAI_API_KEY=tu-clave-aqui
```

```dotenv
# Opción Anthropic
AI_PROVIDER=anthropic
AI_MODEL=ID_EXACTO_DEL_MODELO_DE_TEXTO
ANTHROPIC_API_KEY=tu-clave-aqui
```

Reglas de seguridad:

- `backend/.env` está excluido de Git; `backend/.env.example` no contiene secretos.
- Las claves nunca se envían al frontend, se escriben en logs, se guardan en
  SQLite ni se incluyen en el repositorio.
- Si no configuras clave en el entorno, puedes pegarla en el campo de la UI
  (solo en modo local). Se mantiene únicamente en memoria de la pestaña.
- `GET /api/config` solo expone si hay clave configurada (`true`/`false`), nunca
  su valor.
- En despliegue, define la clave como **secreto del servicio**, no como archivo.

## How to Get Your Own AI API Key

1. **Qué es una API key.** Es un token secreto que identifica tu cuenta ante un
   proveedor. Quien la posee puede consumir créditos a tu nombre: trátala como
   una contraseña y nunca la publiques en un chat, un issue ni un commit.
2. **Por qué la necesita Pixel Forge AI.** El backend la usa para pedir al modelo
   de texto los comandos que luego se dibujan píxel a píxel. Sin clave no hay
   generación real; las pruebas automáticas usan simulaciones y no gastan cuota.
3. **Proveedores compatibles.** Gemini (Google AI Studio), OpenRouter, OpenAI y
   Anthropic. Todos son proveedores de **modelos de texto** en esta aplicación.
   Stability AI y Hugging Face se investigaron, pero no están integrados.
4. **Crear una cuenta.**
   - Gemini: entra en [Google AI Studio](https://aistudio.google.com/) con tu
     cuenta de Google y acepta sus condiciones.
   - OpenRouter: regístrate en [openrouter.ai](https://openrouter.ai/) y añade
     créditos si vas a usar modelos de pago.
   - OpenAI: crea una cuenta en [platform.openai.com](https://platform.openai.com/).
   - Anthropic: crea una cuenta en [console.anthropic.com](https://console.anthropic.com/).
5. **Dónde está el panel de claves.**
   - Gemini: [Google AI Studio → API keys](https://aistudio.google.com/app/apikey).
   - OpenRouter: [openrouter.ai/keys](https://openrouter.ai/keys).
   - OpenAI: [platform.openai.com/api-keys](https://platform.openai.com/api-keys).
   - Anthropic: [console.anthropic.com/settings/keys](https://console.anthropic.com/settings/keys).
6. **Generar la clave.** Pulsa **Create API key** (o equivalente), dale un nombre
   identifiable y cópiala en ese momento. Algunos paneles solo la muestran una vez.
   Si la pierdes, revócala y crea otra.
7. **Copiarla y configurar `.env`.** Copia `backend/.env.example` a
   `backend/.env` y pega la clave **solo** en la variable correspondiente
   (`GEMINI_API_KEY`, `OPENROUTER_API_KEY`, `OPENAI_API_KEY` o
   `ANTHROPIC_API_KEY`). Reinicia el backend. No la pegues en el README ni en
   un archivo versionado.
8. **Seleccionar proveedor y modelo.** Ajusta `AI_PROVIDER` y `AI_MODEL` (o
   `GEMINI_MODEL`). Copia el ID exacto del modelo desde el catálogo oficial:
   [modelos de OpenRouter](https://openrouter.ai/models),
   [modelos de Gemini](https://ai.google.dev/gemini-api/docs/models),
   [modelos de OpenAI](https://platform.openai.com/docs/models) y
   [modelos de Anthropic](https://docs.anthropic.com/en/docs/about-claude/models).
   El backend rechaza modelos de generación de imágenes y modelos que no
   aparecen en el catálogo de OpenRouter cuando este está disponible.
9. **Comprobar la conexión.** Arranca el backend y consulta
   `http://127.0.0.1:8000/api/config`: debe mostrar `model_available: true`.
   Luego abre la app, escribe una descripción y pulsa **Crear**. Si el proveedor
   responde, verás el PNG real en el lienzo. No hay modo de demostración con
   imágenes falsas.
10. **Errores frecuentes.** `missing_api_key` / `invalid_api_key`: revisa la
    variable y que la clave esté activa; `model_unavailable`: el ID no existe o
    no está disponible para tu cuenta, cópialo del catálogo; `quota_exceeded`:
    agotaste créditos o límite de peticiones del proveedor, espera o recarga;
    `provider_quota_exhausted`: en la demo el proveedor está temporalmente
    indisponible y **no se consumen tus usos**; `demo_limit_reached`: usaste tus
    10 generaciones; `rate_limited`: demasiadas peticiones desde tu IP, espera
    unos segundos; `invalid_commands`: el modelo no respetó el formato, vuelve
    a intentarlo o cambia de modelo.

**Condiciones económicas (verificar siempre antes de usar):** los modelos de
texto se facturan por tokens. OpenAI y Anthropic requieren créditos. Gemini
ofrece una capa gratuita limitada y planes de pago; OpenRouter tiene modelos
`:free` de texto cuyo catálogo y límites cambian, además de modelos de pago;
Hugging Face y Stability tienen sus propias condiciones. Ningún proveedor debe
considerarse "gratis para siempre": consulta sus páginas de precios oficiales
([OpenRouter](https://openrouter.ai/docs/api-reference/limits),
[Gemini](https://ai.google.dev/gemini-api/docs/pricing),
[OpenAI](https://openai.com/api/pricing/),
[Anthropic](https://www.anthropic.com/pricing#api)).

## Ejecución local

Terminal 1 (backend):

```powershell
cd backend
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000 --env-file .env
```

Terminal 2 (frontend):

```powershell
cd frontend
npm run dev
```

Abre **http://localhost:3000**. Comprueba el backend con
`curl http://127.0.0.1:8000/api/health` → `{"status":"ok"}`.

Pruebas:

```powershell
cd backend
python -m pytest tests -q

cd ../frontend
npm test
npm run typecheck
npm run build
```

## Demo pública

La demo usa **credenciales privadas del servidor**, distintas de las de tu
instalación local. El visitante nunca introduce una clave; de hecho, en modo
demo la petición ignora cualquier `api_key` que envíe.

Configura el entorno del servidor de despliegue:

```dotenv
DEMO_MODE=true
DEMO_API_KEY=clave-privada-del-proveedor-de-la-demo
DEMO_PROVIDER=openai-compatible
DEMO_MODEL=ID_DE_MODELO_DE_TEXTO
DEMO_BASE_URL=https://openrouter.ai/api/v1
DEMO_DB_PATH=demo.sqlite3
CORS_ORIGINS=https://tu-dominio-publico
DEMO_COOKIE_SECURE=true
```

- `DEMO_API_KEY` es la única clave necesaria; si falta, `/api/config` informa
  que la demo está indisponible y no se consumen usos.
- Se puede usar un proveedor/modelo distinto del local (`DEMO_PROVIDER`,
  `DEMO_MODEL`, `DEMO_BASE_URL`).
- El archivo SQLite se crea automáticamente y **no se versiona**. Para producción,
  usa un volumen persistente; para varias réplicas, una base de datos compartida.
- La cookie `pf_visitor` es HttpOnly, SameSite=Lax y lleva una firma HMAC; el
  visitante no puede elegir ni modificar su identificador.

## Sistema de 10 generaciones gratuitas

- Cada visitante anónimo recibe **10 generaciones exitosas** (`DEMO_GUEST_LIMIT`).
- Se descuenta **una** por generación o modificación con IA completada; los
  fallos no descuentan.
- Un bloqueo por visitante envuelve comprobación, llamada al proveedor y
  descuento: 16 peticiones simultáneas no pueden superar 10 usos.
- Límite adicional de peticiones por IP (hash, nunca la IP en claro), configurable
  con `DEMO_IP_RATE_LIMIT` y `DEMO_IP_WINDOW_SECONDS`.
- La cuota del proveedor se vigila por separado en la tabla `provider_failures`.
  Si se agota, la app responde `provider_quota_exhausted` ("temporalmente
  indisponible") **sin consumir usos del visitante**.
- No confundas ambos límites: `demo_limit_reached` es tuyo;
  `provider_quota_exhausted` / `quota_exceeded` es del proveedor.

## Limitaciones conocidas

- No hay cuentas de usuario, galerías ni historial persistente de imágenes.
- El estado editable y la clave pegada en la UI viven en memoria: se pierden al
  recargar.
- El historial de edición se limita a 50 instantáneas y el registro de ediciones
  manuales a 200 entradas.
- Anthropic no tiene modo JSON nativo: una respuesta mal formada se rechaza y
  hay que reintentar.
- La calidad depende de que el modelo respete el contrato de comandos; nunca se
  muestra una imagen parcial como si fuera válida.
- La demo con una sola instancia SQLite no está pensada para múltiples réplicas
  sin base de datos compartida.
- Las advertencias de `google-genai` y Starlette/TestClient no bloquean.

## Solución de problemas

| Síntoma | Causa probable | Solución |
| --- | --- | --- |
| «No se pudo conectar con el backend» | Backend apagado o CORS | Arranca uvicorn; revisa `CORS_ORIGINS`. |
| `missing_api_key` | Falta clave en `.env` y en la UI | Configura la variable del proveedor y reinicia. |
| `invalid_api_key` | Clave revocada, mal copiada o sin permisos | Genera una nueva en el panel oficial. |
| `model_unavailable` | ID incorrecto o modelo no disponible | Copia el ID exacto del catálogo y reinicia. |
| «es un modelo de generación de imágenes» | Seleccionaste un modelo de imagen | Elige un modelo de texto; esta app dibuja por comandos. |
| `quota_exceeded` / `provider_quota_exhausted` | Cuota del proveedor agotada | Espera, recarga créditos o cambia de modelo. |
| `demo_limit_reached` | Agotaste tus 10 usos | Usa una instalación local con tu clave. |
| `rate_limited` | Muchas peticiones desde tu IP | Espera el ventana configurado. |
| `invalid_commands` | El modelo devolvió JSON fuera del contrato | Reintenta o usa otro modelo de texto. |

Más detalle en [`docs/TESTING.md`](docs/TESTING.md) y
[`docs/KNOWN_ISSUES.md`](docs/KNOWN_ISSUES.md).
