# Pixel Forge AI

**Pixel Forge AI converts a text description into real, pixel-by-pixel pixel art.**
A **text** model emits a strictly typed list of drawing commands; the backend
validates it and **Pillow** renders an exact **16 × 16, 32 × 32 or 64 × 64 PNG
RGBA**. You can then paint, erase, pick colors, zoom, undo/redo, request AI
edits that **preserve manual work**, and download the transparent PNG.

> **Why text models, not image models?** Image-generation models return fixed
> raster and cannot guarantee an exact 16/32/64 canvas, a controlled palette, or
> preserving manual edits as commands. Here the AI acts like an artist describing
> each pixel; rendering is deterministic and verifiable. The backend **rejects
> image-generation model IDs** so they are never presented as pixel-art generators.

- **Repository:** https://github.com/TorukMarco/AIPixelModel (project renamed **Pixel Forge AI**; formerly AIPixelModel)
- **Status:** **beta-private preparation** (working tree under review; **no commit, push or deployment** from this phase). See [`docs/ROADMAP.md`](docs/ROADMAP.md), [`docs/DECISIONS.md`](docs/DECISIONS.md), [`docs/KNOWN_ISSUES.md`](docs/KNOWN_ISSUES.md).

---

## What it solves

- Exact-size pixel art from a short or long natural-language description.
- Deterministic rendering with a controlled, validated palette and structure.
- A real editable pixel buffer, not just a generated image.
- AI **modifications as patches** over existing content that keep prior pixels
  and manual edits; you can recover the previous state.
- A public **demo** mode with per-visitor free quota, separate provider-quota
  tracking, and no secrets exposed to the browser.

## Screenshots

![Pixel Forge AI local UI](docs/screenshots/ui-local.jpeg)

*Existing screenshot from the current UI. Additional generated samples for the
visual-quality battery are produced by `backend/scripts/art_eval.py`; see
[`docs/ART_EVALUATION.md`](docs/ART_EVALUATION.md). Artistic quality is **not**
marked as validated without human visual review.*

## Features

- Real pixel art from a description; three exact resolutions **16/32/64**.
- Strict typed command contract: **11 commands** (`pixel`, `line`, `rect`,
  `rect_outline`, `circle`, `ellipse`, `ellipse_outline`, `polygon`,
  `polygon_outline`, `cluster`, `fill`); see [`docs/PIXEL_COMMANDS.md`](docs/PIXEL_COMMANDS.md).
- Validated palette + structured `art_direction`; transparent RGBA output.
- Manual editor: pencil, eraser, eyedropper, zoom, grid, undo, redo on the real RGBA buffer.
- AI modification `POST /api/modify`: **patches** applied over current content; manual edits preserved.
- PNG download from the edited canvas, exact logical resolution + transparency.
- **Multi-provider:** Gemini, OpenAI-compatible (OpenAI, OpenRouter, Groq…), Anthropic; independent credentials per provider.
- **Robustness (0.4):** strict validation before rendering; **one bounded corrective retry** for invalid JSON/commands; limited retry for transport/5xx; controlled **429** handling respecting `Retry-After`; **no** retry on auth/quota/model/config errors; quota counted once. See [`app/providers/retry.py`](backend/app/providers/retry.py).
- **Capability validation:** rejects image models; requires text output + `chat/completions`; uses live catalog when available; accepts `openrouter/free` and `*:free`; offline curated fallback. See [`backend/app/providers/capabilities.py`](backend/app/providers/capabilities.py).
- **Demo:** 10 successful generations per anonymous visitor; signed HttpOnly cookie with an **independent** secret; atomic DB quota reservations; atomic per-IP rate limit; separate provider-quota tracking; SQLite; `GET /api/config` redacts internals in demo mode.
- Clear errors (Spanish messages); **API keys are never logged, persisted, sent to the frontend, or committed**.

## Local Studio vs Demo Studio

`PixelForgeApp` loads `GET /api/config` once and renders one of two interfaces:

- **Local Studio:** full experience, API key field (key stays in tab memory only),
  provider configuration via environment, complete manual editor and AI patches.
- **Demo Studio:** public experience, **no key field and no technical settings**.
  It shows the remaining free uses, generates, edits manually, applies AI patches
  and exports PNG. The server key is never sent to the browser.

Both use the same `usePixelForge` engine, `GenerationForm`, `EditorPanel`,
`PixelCanvas` and `EditorToolbar`; only the surrounding interface differs.
No rendering or generation logic is duplicated.

## Technologies

| Layer | Tech |
| --- | --- |
| Frontend | Next.js 15, React 19, TypeScript, Vitest |
| Backend | Python, FastAPI, Pydantic 2, httpx, `google-genai` |
| Rendering | Pillow (RGBA) + PNG Base64 |
| Demo persistence | SQLite (stdlib `sqlite3`), **single-process** |
| Tests | pytest (backend), Vitest (frontend) |

## Architecture

```text
browser (Next.js / React / TypeScript)
   │  Local Studio | Demo Studio  → shared usePixelForge + PixelCanvas + EditorToolbar
   │  GET  /api/config            → mode + quota only (demo) / provider info (local)
   │  POST /api/generate          → { prompt, size, api_key? }
   │  POST /api/modify            → { prompt, drawing, image_base64, manual_edits, api_key?, size? }
   ▼
Next.js BFF route handler /api/* → backend (same origin; HttpOnly cookie works without CORS)
   ▼
FastAPI (app/main.py, app/api)
   │  Demo: signed cookie (DEMO_COOKIE_SECRET) + atomic SQLite reservations
   │  + atomic IP rate limit + global concurrency cap + provider-quota tracking
   │  Credentials: server env or per-request key (local only); never echoed
   ▼
Providers (app/providers)            ← only place with provider-specific logic
   ├─ factory.py        → select adapter; validate capabilities
   ├─ capabilities.py   → text model; no image model; catalog; structured-output detection
   ├─ credentials.py    → per-provider key resolution; never returned
   ├─ retry.py          → bounded retry policy; corrective feedback; Retry-After
   ├─ gemini.py / openai_compatible.py / anthropic.py
   └─ parsing.py / normalization.py / errors.py
   ▼
Commands (app/commands): strict schema, 11 types, limits, palette/bounds validation
   ▼
Renderer (app/renderer): Pillow RGBA → PNG Base64
   ▼
Canvas (image-rendering: pixelated) + local editing
```

Provider-specific logic lives **only in `backend/app/providers/`**; the frontend only calls the API.
Decisions in [`docs/DECISIONS.md`](docs/DECISIONS.md); flow in [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

## Supported providers

This app uses **text models** that emit JSON drawing commands + Pillow; it does **not** generate raster images directly.

| Provider | How it connects | Credential env |
| --- | --- | --- |
| **Gemini (Google AI Studio)** | `AI_PROVIDER=gemini`, `GEMINI_MODEL` | `GEMINI_API_KEY` |
| **OpenRouter** | `AI_PROVIDER=openai-compatible`, `OPENAI_BASE_URL=https://openrouter.ai/api/v1`, `AI_MODEL` | `OPENROUTER_API_KEY` |
| **OpenAI** | `AI_PROVIDER=openai-compatible`, `OPENAI_BASE_URL=https://api.openai.com/v1`, `AI_MODEL` | `OPENAI_API_KEY` |
| **Anthropic** | `AI_PROVIDER=anthropic`, `AI_MODEL` | `ANTHROPIC_API_KEY` |

Other OpenAI-compatible endpoints (Groq, etc.) use `openai-compatible`. **No new providers added in 0.4.** Model must be **text** (not image); capability validation rejects incompatible IDs. **Anthropic has no native JSON mode** → strict validation + corrective retry. **Not integrated:** Stability AI, Hugging Face image generation (different contract).

## Getting your own AI API key (step by step)

**A key is a secret password. Never publish it in a chat, issue, commit, log, or README.** Local keys are configured by whoever runs the project; the public demo uses credentials configured on the server.

1. **Create an account** on your provider:
   - Gemini: [Google AI Studio](https://aistudio.google.com/) → accept terms.
   - OpenRouter: [openrouter.ai](https://openrouter.ai/) (add credits for paid models; some `:free` text models exist with changing limits).
   - OpenAI: [platform.openai.com](https://platform.openai.com/).
   - Anthropic: [console.anthropic.com](https://console.anthropic.com/).
2. **Find the key panel:**
   - Gemini: [AI Studio → API keys](https://aistudio.google.com/app/apikey)
   - OpenRouter: [openrouter.ai/keys](https://openrouter.ai/keys)
   - OpenAI: [platform.openai.com/api-keys](https://platform.openai.com/api-keys)
   - Anthropic: [console.anthropic.com/settings/keys](https://console.anthropic.com/settings/keys)
3. **Create the key**, name it, copy it immediately (many panels show it once). If lost, revoke and recreate.
4. **Configure `.env`** (local only): `cp backend/.env.example backend/.env` (PowerShell: `Copy-Item backend/.env.example backend/.env`), then set **only** the provider you use. `backend/.env` is git-ignored; `.env.example` has no secrets. In production, inject the key as a **service secret**, not a file.
5. **Select provider + model:** `AI_PROVIDER` + `AI_MODEL` (or `GEMINI_MODEL`). Copy the **exact** text-model ID from the official catalog. Models for image generation are rejected.
6. **Restart the backend**, then check `http://127.0.0.1:8000/api/config` → `model_available: true`. (`server_key_configured` is true/false only; never the value.) Alternatively, in **local** mode you can paste the key in the UI field; it stays **in memory only** for the session.
7. **No key needed for tests** — they use mocked providers. No automatic spending in tests.
8. **Common errors:** `missing_api_key`, `invalid_api_key`, `model_unavailable`, `quota_exceeded`, `provider_quota_exhausted`, `demo_limit_reached`, `rate_limited`, `invalid_commands`. See troubleshooting.

**Economics (verify current terms yourself):** text models bill per token. OpenAI/Anthropic require credits. Gemini has limited free + paid tiers. OpenRouter has paid + `:free` text (limits change). Nothing is "free forever" — check official pricing before using.

## Environment variables

See [`backend/.env.example`](backend/.env.example) for the authoritative list. Key ones:

| Variable | Purpose |
| --- | --- |
| `AI_PROVIDER` | `gemini` \| `openai-compatible` \| `anthropic` |
| `AI_MODEL` | Exact **text** model ID (non-image) |
| `GEMINI_API_KEY` / `GEMINI_MODEL` | Gemini credentials + model |
| `OPENROUTER_API_KEY` | OpenRouter credential (with `openai-compatible` + OpenRouter base URL) |
| `OPENAI_API_KEY` / `OPENAI_BASE_URL` | OpenAI / other compatible endpoint + base URL |
| `ANTHROPIC_API_KEY` / `ANTHROPIC_BASE_URL` | Anthropic credential + base URL |
| `AI_TIMEOUT_SECONDS` | Per-provider-call timeout (default 60) |
| `CORS_ORIGINS` | Comma-separated allowed origins |
| `MAX_PROMPT_CHARS` / `MAX_DRAW_COMMANDS` | Input limits |
| `DEMO_MODE` / `DEMO_API_KEY` | Enable demo; **server-only** key (never exposed; never accepts visitor key) |
| `DEMO_PROVIDER` / `DEMO_MODEL` / `DEMO_BASE_URL` | Demo-specific provider/model/base URL |
| `DEMO_DB_PATH` | SQLite path (auto-created; not versioned) |
| `DEMO_GUEST_LIMIT` | Free generations per visitor (default 10) |
| `DEMO_IP_RATE_LIMIT` / `DEMO_IP_WINDOW_SECONDS` | Per-IP rate limit (hashed IP; no cleartext) |
| `DEMO_PROVIDER_COOLDOWN_SECONDS` | Provider-quota cooldown |
| `DEMO_COOKIE_SECRET` / `DEMO_IP_SALT` | Independent 32+ char secrets; mandatory in demo mode, no fallback |
| `DEMO_COOKIE_SECURE` / `DEMO_COOKIE_SAMESITE` | `Secure` and `SameSite` for the visitor cookie |
| `DEMO_MAX_CONCURRENT_GENERATIONS` | Cap on simultaneous paid provider calls (default 4) |
| `DEMO_TRUSTED_PROXY_IPS` | Exact proxy IPs allowed to set `X-Forwarded-For`; empty = ignore it |
| `CORS_ALLOW_CREDENTIALS` / `CORS_ORIGINS` | Cross-origin mode only; never combine credentials with `*` |
| `MAX_PROVIDER_RESPONSE_BYTES` / `MAX_IMAGE_BASE64_CHARS` | Response and upload bounds |
| `BACKEND_URL` (frontend) | Backend target for the same-origin `/api/*` BFF route handler |

## Local installation

Requires **Python 3.10+** and **Node.js 18+**.

```powershell
git clone https://github.com/TorukMarco/AIPixelModel.git
cd AIPixelModel

# Backend
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env        # edit ONLY what you need
cd ..

# Frontend
cd frontend
npm install
cd ..
```

## Run locally

```powershell
# Terminal 1 — backend
cd backend
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000 --env-file .env

# Terminal 2 — frontend
cd frontend
npm run dev
```

Open **http://localhost:3000**. The browser calls `/api/*` on that same origin;
`next.config.ts` proxies those requests to `BACKEND_URL` (default
`http://127.0.0.1:8000`). Check `curl http://127.0.0.1:8000/api/health` →
`{"status":"ok"}` and `curl http://127.0.0.1:8000/api/ready` →
`{"status":"ready"}`. A remote backend via `NEXT_PUBLIC_API_URL` is possible but
then the backend needs exact-origin CORS with credentials.

## API

- `GET /api/health` → `{"status":"ok"}`
- `GET /api/ready` → `{"status":"ready"}` or `{"status":"unavailable"}` (demo secrets/storage check).
- `GET /api/config` → in demo: mode, `guest_limit`, `remaining`, `demo_available`, `provider_available` and boolean `server_key_configured`; provider/model are redacted. In local: provider/model availability for the developer. **No secrets or internal URLs.**
- `POST /api/generate` `{prompt, size?, api_key?}` → `{width, height, background, palette, art_direction, commands, image_base64, mime_type, filename, remaining?, demo_mode?}`
- `POST /api/modify` `{prompt, drawing, image_base64, manual_edits, size?, api_key?}` → `{width, height, applied_commands, image_base64, mime_type, filename, remaining?, demo_mode?}`
  - `drawing` is **strict**: `width` + `height` (not `size`), `background`, `palette`, `art_direction`, `commands`. Patch response is strict `{"commands": [...]}`.
- `size` ∈ `16 | 32 | 64`. `filename` is `aipixelmodel-{w}x{h}.png` (kept for backwards compatibility).
- Errors: `{error:{code,message}}`; secrets never echoed.

## Automated tests

```powershell
cd backend;  python -m pytest tests -q          # backend
cd ..\frontend
npm test                                        # frontend
npm run typecheck
npm run build
```

Current status (this repo, verified in this working tree): **backend 210 passed; frontend 21 passed; typecheck + production build OK; browser check of same-origin cookie OK; no test consumes real quota.** Non-blocking warnings documented. See [`docs/TESTING.md`](docs/TESTING.md).

## Visual / artistic quality evaluation

Technical correctness ≠ artistic quality. A reproducible battery (10 categories × 16/32/64) is included:

```powershell
cd backend
python -m scripts.art_eval --out ..\artifacts\art-eval   # needs a valid provider key
python -m scripts.art_eval --out ..\artifacts\art-eval --dry-run   # structure only, mocked, NOT real art
```

It writes organized PNGs + contact sheet + `manifest.json` + a **human scoring template**. **Artistic quality is not marked validated** without human visual review. See [`docs/ART_EVALUATION.md`](docs/ART_EVALUATION.md).

## Public demo

```dotenv
DEMO_MODE=true
DEMO_API_KEY=server-private-provider-key
DEMO_PROVIDER=openai-compatible
DEMO_MODEL=exact-text-model-id
DEMO_BASE_URL=https://openrouter.ai/api/v1
DEMO_DB_PATH=/persistent-volume/demo.sqlite3
DEMO_COOKIE_SECRET=<random-32+-chars>
DEMO_IP_SALT=<different-random-32+-chars>
DEMO_COOKIE_SECURE=true
DEMO_COOKIE_SAMESITE=lax
DEMO_MAX_CONCURRENT_GENERATIONS=4
DEMO_TRUSTED_PROXY_IPS=127.0.0.1
```

- With `DEMO_MODE=true`, missing/short/reused secrets make the demo **fail closed**:
  `/api/config` reports it unavailable, generation returns `demo_misconfigured`,
  and no guessable cookie is issued. `DEMO_COOKIE_SECRET` and `DEMO_IP_SALT` are
  generated independently (`openssl rand -hex 32`) and are never derived from
  `DEMO_API_KEY`.
- The public frontend talks to `/api/*` on its own origin through the Next.js
  route handler, so the HttpOnly cookie works without exposing the backend or enabling
  cross-origin credentials. Only use `NEXT_PUBLIC_API_URL` + exact-origin CORS if
  you deliberately split the domains; never combine credentials with `*`.
- **10 successful generations per anonymous visitor.** Each request atomically
  reserves a use in SQLite before contacting the provider, confirms it only on
  success and releases it on failure/expiration; retries inside one call do not
  double-charge. Repeated/malformed requests are stopped by an atomic per-IP
  hash limit and a global concurrency cap. Provider quota is tracked separately
  (`provider_quota_exhausted`, no visitor use).
- Visitor `api_key`, `provider` and `model` fields are ignored/rejected; the
  server configuration cannot be changed from the browser.
- SQLite auto-created, not versioned. Requires a **persistent volume** and a
  **single backend process**; see "Deployment preparation".

## Deployment preparation (private beta, not deployed here)

1. Run one backend process with a persistent volume mounted at `DEMO_DB_PATH`.
   If the host cannot keep SQLite files, use a shared database (not included).
2. Inject `DEMO_API_KEY`, `DEMO_COOKIE_SECRET`, `DEMO_IP_SALT` as platform
   secrets. Do not put them in the repository or a Docker image.
3. Serve Next.js and let the `/api/*` BFF route forward to `BACKEND_URL`, or use exact
   CORS origins with credentials. Terminate HTTPS and set
   `DEMO_COOKIE_SECURE=true`.
4. If the backend sits behind a reverse proxy, list the proxy IP in
   `DEMO_TRUSTED_PROXY_IPS` so `X-Forwarded-For` is honoured for IP limits;
   leave it empty otherwise.
5. Check `GET /api/health` and `GET /api/ready` before enabling traffic. Rollback:
   stop the new release and restart the previous image **with the same volume**
   so visitor quotas are preserved; do not delete the SQLite file.

Nothing in this phase creates accounts, deployments or external services.

## Known limitations

See [`docs/KNOWN_ISSUES.md`](docs/KNOWN_ISSUES.md). Highlights:

- **No user accounts, galleries, or persistent image history.** Editable state + pasted key are in-memory; lost on reload.
- Edit history limited to **50 snapshots**; manual-edit context to **200** entries.
- **Anthropic has no native JSON mode** → strict validation + bounded corrective retry; malformed output can still be rejected.
- **Quality depends on the model honoring the strict contract**; no partial images shown as valid; bounded retry (not infinite).
- **SQLite demo is single-process.** Not ready for horizontal scaling/multiple replicas without a shared DB; no PostgreSQL/Redis in 0.4.
- `DRAWING_JSON_SCHEMA`/`SYSTEM_PROMPT` are separate sources that must stay in sync with the 11-command contract.
- Non-blocking warnings (`google-genai` `DeprecationWarning`, Starlette `httpx2` in `TestClient`).
- Output filename stays `aipixelmodel-{w}x{h}.png` for compatibility.

## Roadmap

See [`docs/ROADMAP.md`](docs/ROADMAP.md). **0.4** = robustness, capability validation, reproducible art evaluation, editor/modify hardening, demo audit, cleanup, docs. **Not in scope:** persistence/accounts/galleries, multi-replica DB, new providers, direct image generation, or public deployment without explicit authorization. **No push/publication without explicit authorization.**

## Security notes

- Keys only in server env or (local) in-memory UI field; **never** logged, persisted, sent to frontend, or committed.
- `backend/.env` git-ignored; `.env.example` has no secrets.
- `GET /api/config` reports only `server_key_configured: true/false` and redacts demo internals.
- In demo, visitor `api_key`, `provider` and `model` cannot alter server credentials.
- Cookie signature uses `DEMO_COOKIE_SECRET`; IP hashing uses a different `DEMO_IP_SALT`; both fail closed.
- Demo SQLite stores no keys/prompts; IPs are HMAC hashes; quota uses DB reservations.

## Troubleshooting

| Symptom | Cause | Fix |
| --- | --- | --- |
| Can't connect to backend | server off / CORS | start uvicorn; check `CORS_ORIGINS` |
| `missing_api_key` | no key in env/UI | set provider var; restart |
| `invalid_api_key` | revoked/wrong/no permission | new key from official panel |
| `model_unavailable` | bad/incompatible ID | exact text-model ID; `model_available` |
| image-generation model rejected | image model selected | choose a **text** model |
| `quota_exceeded` / `provider_quota_exhausted` | provider limit/credits | wait; add credits; change model; (demo: no use consumed) |
| `demo_limit_reached` | 10 used | use local with own key |
| `rate_limited` | per-IP | wait |
| `demo_misconfigured` | missing/short cookie secret or IP salt | generate two different 32+ char secrets; restart |
| `reservation_expired` | generation took too long or was retried after expiry | retry; reserve TTL is server-side |
| cookie lost between pages | frontend/backend split without CORS credentials | use the same-origin `/api/*` BFF route, or configure exact CORS + credentials |
| `ECONNRESET` / HTTP 500 on POST `/api/generate` | Next.js dev rewrite failing on request bodies | use the BFF route handler (`app/api/[...path]/route.ts`); rewrites are disabled |
| `invalid_commands` | model broke strict contract | bounded corrective retry already applied; retry or use a stronger structured-output model |
| `Cannot find module './571.js'` / `ENOENT ... pages-manifest.json` | `next dev` and `next build` shared `.next` | stop dev, delete `frontend/.next`, run `npm run dev` again; do not build while dev is running |

---

*No invented metrics; numbers reflect this repository's verified runs. Verify provider pricing and model availability yourself.*
