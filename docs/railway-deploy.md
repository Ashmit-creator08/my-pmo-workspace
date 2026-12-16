# Railway deployment — My PMO Workspace

**Alternative to Render + Vercel.** Supabase stays the database/auth/storage layer.

**Related:** [`deployment-plan.md`](./deployment-plan.md) · [`environment-variables.md`](./environment-variables.md) · [`deployment-status.md`](./deployment-status.md)

Repo: https://github.com/Ashmit-creator08/my-pmo-workspace

---

## Architecture on Railway

```
Browser
  ├─ HTTPS UI  ──► Railway service A (frontend/, Vite build + serve)
  └─ HTTPS API ──► Railway service B (backend/, FastAPI)
                       │
                       ├─ Supabase (Auth + Postgres + Storage + pgvector)
                       ├─ Groq (Copilot / report commentary)
                       └─ OpenAI (embeddings — optional but needed for live RAG)
```

Configs in repo:

| File | Service |
| --- | --- |
| [`backend/railway.toml`](../backend/railway.toml) | API |
| [`frontend/railway.toml`](../frontend/railway.toml) | UI |
| [`backend/nixpacks.toml`](../backend/nixpacks.toml) | Python 3.12 hint |

---

## 1. Create a Railway project

1. Sign in at [railway.app](https://railway.app) (GitHub login is fine).
2. **New Project** → **Deploy from GitHub repo** → `Ashmit-creator08/my-pmo-workspace`.
3. You will add **two services** from the same repo (API + UI).

---

## 2. Backend service (FastAPI)

1. Add a service from the repo.
2. **Settings → Root Directory:** `backend`
3. Railway should pick up `railway.toml` (build + `uvicorn` start + `/api/health`).
4. **Variables** (Variables tab) — copy from local `backend/.env` (never commit):

| Variable | Required | Notes |
| --- | --- | --- |
| `APP_ENV` | Yes | `production` |
| `APP_NAME` | No | `My PMO Workspace API` |
| `API_PREFIX` | No | `/api` |
| `LOG_LEVEL` | No | `INFO` |
| `EXPOSE_API_DOCS` | No | `false` |
| `CORS_ORIGINS` | Yes | Exact frontend HTTPS origin(s), comma-separated (set after UI URL exists; update + redeploy) |
| `SUPABASE_URL` | Yes | Same as local |
| `SUPABASE_SERVICE_ROLE_KEY` | Yes | Secret |
| `SUPABASE_JWT_SECRET` | Recommended | Secret |
| `GROQ_API_KEY` | Recommended | Copilot chat |
| `GROQ_CHAT_MODEL` | No | e.g. `openai/gpt-oss-20b` |
| `OPENAI_API_KEY` | For live RAG | Embeddings |
| `OPENAI_EMBEDDING_MODEL` | No | `text-embedding-3-small` |
| `MAX_UPLOAD_BYTES` | No | `20971520` |

5. Generate a public HTTPS domain (**Settings → Networking → Generate Domain**).
6. Confirm: `GET https://YOUR_API.up.railway.app/api/health` returns JSON with DB reachable when Supabase vars are correct.

---

## 3. Frontend service (React / Vite)

1. Add a **second** service from the same GitHub repo.
2. **Root Directory:** `frontend`
3. **Variables** (must exist **before** build — Vite inlines `VITE_*`):

| Variable | Required | Notes |
| --- | --- | --- |
| `VITE_API_BASE_URL` | Yes | Backend public URL, `https://…`, **no** trailing slash |
| `VITE_SUPABASE_URL` | Yes | Supabase project URL |
| `VITE_SUPABASE_ANON_KEY` | Yes | Anon public key only |

4. Generate a public domain for the frontend.
5. Set backend `CORS_ORIGINS` to that frontend origin (exact match), redeploy API.
6. In Supabase → **Authentication → URL configuration**: Site URL + redirect allow-list = frontend origin.

**Forbidden on the frontend service:** service role, JWT secret, Groq, OpenAI keys.

---

## 4. Deploy order (recommended)

1. Supabase migrations already applied (or run [`APPLY_ALL_MIGRATIONS.sql`](../supabase/APPLY_ALL_MIGRATIONS.sql)).
2. Deploy **backend** → note API URL → check `/api/health`.
3. Deploy **frontend** with `VITE_API_BASE_URL` set to that API URL.
4. Patch `CORS_ORIGINS` + Supabase Auth URLs → redeploy API if needed.
5. Smoke-test (login, project create, upload, Copilot, PDF) — see [`deployment-plan.md`](./deployment-plan.md) §13.

---

## 5. CLI option (optional)

```bash
# Install Railway CLI, then from repo root:
railway login
railway init   # or link existing project

# Backend
cd backend
railway up

# Frontend (separate service / linked project)
cd ../frontend
railway up
```

Use the dashboard for Root Directory + env vars if the CLI prompts are unclear.

---

## 6. Honest limits

- This document does **not** mean the app is live on Railway until health/auth/smoke checks pass on real URLs.
- Free/trial Railway plans may sleep or limit usage — verify billing in the Railway dashboard.
- Without `OPENAI_API_KEY`, Copilot can still use Groq; Knowledge Hub **semantic** indexing stays limited (keyword degrade in current API code).
- OCR still needs Tesseract on the image if you rely on scanned uploads; Nixpacks default image may not include it.

---

## 7. Quick verify checklist

| Check | Pass when |
| --- | --- |
| API health | `/api/health` → 200, DB reachable |
| UI loads | Frontend domain serves the app over HTTPS |
| Auth | Sign up / login against Supabase from the Railway UI URL |
| CORS | Dashboard API calls succeed (no browser CORS errors) |
| Upload | Document upload with category `sow_contract` works |
| Copilot | Ask with Groq configured returns 200 |
| PDF | Weekly report download starts with `%PDF` |
