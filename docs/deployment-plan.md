# Cloud deployment plan — My PMO Workspace

**Stack (as built):** Supabase (Postgres + Auth + private Storage + pgvector) · API/UI on **Render + Vercel** *or* **Railway** (both supported)  
**Related:** [`architecture.md`](./architecture.md) · [`railway-deploy.md`](./railway-deploy.md) · [`eval.md`](./eval.md) · [`final-evaluation.md`](./final-evaluation.md) · [`issues.md`](./issues.md)

**Rules for this document**

- Do **not** invent credentials, project refs, or production URLs. Replace every `YOUR_*` placeholder with values from your own dashboards.
- Secrets belong only in host secret stores (Render / Vercel / local `.env`). Never commit them.
- Prefer `APP_ENV=production` on Render so localhost CORS regex is **off** (see ISS-003 fix).

---

## 1. Required accounts

| Account | Why |
| --- | --- |
| **Supabase** | Auth, PostgreSQL, Storage, pgvector |
| **Render** *or* **Railway** | Host FastAPI (`backend/`) |
| **Vercel** *or* **Railway** | Host Vite React build (`frontend/`) — see [`railway-deploy.md`](./railway-deploy.md) for all-on-Railway |
| **Groq** | Copilot + report commentary chat (preferred in current code) |
| **OpenAI** | Live document **embeddings** / Knowledge Hub semantic index (still required for full RAG; chat can fall back if Groq unset) |
| **Git host** (GitHub/GitLab/etc.) | Connect Render + Vercel to the repo (this workspace may not have git yet — initialize before first deploy) |

Optional: system **Tesseract** on the Render image/native environment if you need image/OCR paths (`pytesseract` is already in `backend/requirements.txt`). Without Tesseract, OCR fails honestly — that is acceptable for MVP if documented.

---

## 2. Required environment variables

### Frontend (Vercel — public build-time / runtime `VITE_*`)

| Variable | Required | Notes |
| --- | --- | --- |
| `VITE_API_BASE_URL` | Yes | HTTPS origin of the Render API, **no trailing slash** (e.g. `https://YOUR_RENDER_SERVICE.onrender.com`) |
| `VITE_SUPABASE_URL` | Yes | Supabase Project URL |
| `VITE_SUPABASE_ANON_KEY` | Yes | Supabase **anon** `public` key only |

**Never** set on Vercel: `SUPABASE_SERVICE_ROLE_KEY`, `SUPABASE_JWT_SECRET`, `OPENAI_API_KEY`, `GROQ_API_KEY`.

### Backend (Render)

| Variable | Required | Notes |
| --- | --- | --- |
| `APP_NAME` | No | Default `My PMO Workspace API` |
| `APP_ENV` | Yes | Set to `production` in cloud |
| `API_PREFIX` | No | Default `/api` |
| `CORS_ORIGINS` | Yes | Comma-separated **exact** Vercel origins (see §9) |
| `SUPABASE_URL` | Yes | Same project URL as frontend |
| `SUPABASE_SERVICE_ROLE_KEY` | Yes | **service_role** secret — server only |
| `SUPABASE_JWT_SECRET` | Recommended | Legacy HS256 fallback; modern Supabase access tokens are often **ES256** and verify via JWKS using `SUPABASE_URL` (see ISS-001) |
| `GROQ_API_KEY` | Recommended | Enables live Copilot / report commentary |
| `GROQ_CHAT_MODEL` | No | Default in code/example: `openai/gpt-oss-20b` (confirm model is available on your Groq account) |
| `OPENAI_API_KEY` | Recommended for RAG | Required for live embeddings / indexing |
| `OPENAI_CHAT_MODEL` | No | Used if Groq unset and OpenAI chat is used |
| `OPENAI_EMBEDDING_MODEL` | No | Default `text-embedding-3-small` (1536-d — matches migrations) |
| `MAX_UPLOAD_BYTES` | No | Default `20971520` (20 MiB); keep aligned with Storage bucket limit |

Templates: root [`.env.example`](../.env.example), [`backend/.env.example`](../backend/.env.example), [`frontend/.env.example`](../frontend/.env.example).  
Full table: [`environment-variables.md`](./environment-variables.md).

### Repo deploy config (Prompt 26)

| File | Purpose |
| --- | --- |
| [`render.yaml`](../render.yaml) | Render Blueprint (Python web service, health check, env keys) |
| [`backend/Procfile`](../backend/Procfile) | Production uvicorn start command |
| [`backend/runtime.txt`](../backend/runtime.txt) | Python version hint |
| [`frontend/vercel.json`](../frontend/vercel.json) | Vite build, SPA rewrites, basic security headers |

---

## 3. Supabase project setup

1. Create a project in the Supabase dashboard (choose region close to expected users / Render region).
2. **Authentication → Providers:** enable **Email** (password). Adjust confirm-email / site URL later to the Vercel origin (see §10).
3. **Project Settings → API:** copy:
   - Project URL → `SUPABASE_URL` / `VITE_SUPABASE_URL`
   - `anon` `public` → `VITE_SUPABASE_ANON_KEY` only
   - `service_role` `secret` → `SUPABASE_SERVICE_ROLE_KEY` (Render only)
4. **Project Settings → API → JWT:** copy JWT secret → `SUPABASE_JWT_SECRET` (Render). Keep even if you primarily use ES256/JWKS.
5. Do **not** disable RLS on app tables; migrations enable owner policies.
6. Create at least one test user after Auth site URL is set (or use Sign up in the deployed app).

---

## 4. Database migration execution

Migrations live in [`supabase/migrations/`](../supabase/migrations/) (ordered by filename). For a fresh project you may either:

**Option A — one shot (SQL Editor)**  
Run [`supabase/APPLY_ALL_MIGRATIONS.sql`](../supabase/APPLY_ALL_MIGRATIONS.sql) once in the Supabase **SQL Editor**. This script includes schema through reports **and** backend grants (`20260316230000_backend_grants`).

**Option B — file-by-file**  
Apply in this order:

1. `20260316120000_init_profiles.sql`
2. `20260316130000_projects.sql`
3. `20260316140000_tasks_raid.sql`
4. `20260316150000_process_records.sql`
5. `20260316160000_commercial.sql`
6. `20260316170000_documents.sql`
7. `20260316180000_extraction_phase7.sql`
8. `20260316190000_pgvector_chunks.sql`
9. `20260316200000_indexing_status_and_match.sql`
10. `20260316210000_copilot_conversations.sql`
11. `20260316220000_reports.sql`
12. `20260316230000_backend_grants.sql`

**Option C — Supabase CLI** (if linked): `supabase db push` against the linked project.

**Verify after migrate**

- Tables exist: `profiles`, `projects`, `tasks`, `raid_items`, `documents`, `document_chunks`, `reports`, etc.
- Backend health (once Render is up): `supabase.database.reachable` is true.
- If you see `permission denied for table …` for `service_role`, re-run grants (`20260316230000_backend_grants.sql` or [`GRANT_BACKEND_ACCESS.sql`](../supabase/GRANT_BACKEND_ACCESS.sql)) — historically CFG-002.

---

## 5. pgvector enablement

pgvector is enabled inside migration `20260316190000_pgvector_chunks.sql`:

```sql
create extension if not exists vector;
```

On Supabase this normally works on hosted Postgres without extra dashboard toggles. After apply:

- Confirm extension: `select * from pg_extension where extname = 'vector';`
- Confirm `document_chunks.embedding` is `vector(1536)` (matches OpenAI `text-embedding-3-small` used by the app).
- **Do not** point live indexing at a different embedding dimension without a new migration + re-index.

Without `OPENAI_API_KEY`, the API can still keyword-search when the current code is deployed (ISS-004); semantic index/quality remains limited until OpenAI embeddings are configured.

---

## 6. Storage bucket and policies

Created by migrations (not manually unless recovery):

| Bucket | Public | Purpose | Size hint in migration |
| --- | --- | --- | --- |
| `project-documents` | **false** | Uploaded project files | 20 MiB (`20971520`) |
| `generated-reports` | **false** | Report PDFs | 50 MiB (`52428800`) |

Policies restrict `storage.objects` so authenticated users only access objects under a folder prefixed by their `auth.uid()`. The backend uses the **service role** after ownership checks and issues signed download URLs.

**Checks**

- Dashboard → Storage: both buckets exist, **Public** = off.
- Unsigned/anonymous GET of an object URL must fail.
- Path convention expected by app/policies: `{user_id}/…` (do not flatten into a public folder).

---

## 7. Backend deployment (Render)

### Service type

- **Web Service** connected to the git repo.
- **Root directory:** `backend` (or monorepo equivalent).
- **Runtime:** Python 3.11+ (match local).
- **Build command:** `pip install -r requirements.txt`
- **Start command:**  
  `uvicorn app.main:app --host 0.0.0.0 --port $PORT`  
  (Render injects `PORT`; do not hard-code `8000` in production.)

No Dockerfile is required for MVP; native Python on Render is enough. Add Docker later only if you need system Tesseract baked in.

### Render settings checklist

1. Set all backend env vars from §2 (`APP_ENV=production`).
2. Attach a persistent **disk** only if you later store local files (MVP stores blobs in Supabase Storage — disk not required).
3. Choose a region; note cold starts on free/sleeping tiers.
4. Confirm `cryptography` installs (required for ES256 JWT — ISS-002); it is pinned in `requirements.txt`.
5. After first deploy, open `/api/health` and `/docs` over **HTTPS**.

### Health payload expectations

`GET /api/health` should return `status: ok` and include Supabase reachability. Current code also reports LLM chat/embedding configuration flags (no secrets). If an older process is running, restart so it matches the latest tree (see final-evaluation note about stale local `:8006`).

---

## 8. Frontend deployment (Vercel)

1. Import the same git repo into Vercel.
2. **Root Directory:** `frontend`.
3. **Framework preset:** Vite.
4. **Build command:** `npm run build` (runs `tsc -b && vite build`).
5. **Output directory:** `dist`.
6. Set `VITE_*` env vars **before** building (Vite inlines them at build time).
7. Deploy. Note the production URL (and any preview URLs you will allow in CORS).

**Local parity:** `npm run dev` pins port `5173` with `--strictPort`. Production uses Vercel HTTPS hostnames instead.

---

## 9. CORS and allowed origins

On Render set `CORS_ORIGINS` to the **exact** browser origins that call the API, for example:

```text
https://YOUR_VERCEL_PROJECT.vercel.app
```

If you use a custom domain, include `https://YOUR_CUSTOM_DOMAIN` as well. Comma-separate multiple origins with **no** wildcards in the env string.

**Behaviour in code**

- `APP_ENV=production` (or anything other than `development`/`dev`/`local`): only the explicit `CORS_ORIGINS` list is allowed.
- Development only: an additional localhost / `127.0.0.1` regex allows Vite fallback ports (ISS-003). **Do not** leave `APP_ENV=development` on Render.

After changing CORS, redeploy/restart the API and hard-refresh the browser.

---

## 10. HTTPS and authentication checks

| Check | How |
| --- | --- |
| Frontend HTTPS | Open the Vercel URL; certificate valid |
| API HTTPS | Open Render URL `/api/health` over `https://` |
| Mixed content | `VITE_API_BASE_URL` must be `https://…` when the UI is HTTPS |
| Supabase Auth URL | Authentication → URL configuration: **Site URL** = Vercel production origin; add redirect URLs for that origin (and preview if used) |
| Login | Sign up / sign in via the deployed UI |
| JWT | Backend accepts current Supabase access tokens (ES256 via JWKS using `SUPABASE_URL`, HS256 fallback via `SUPABASE_JWT_SECRET`) |
| No token | `GET /api/me` without `Authorization` → **401** |
| Anon vs service | Frontend bundle must not contain `service_role` (verified in local final eval; re-check after each frontend env change) |

---

## 11. Health checks

| Check | Target | Expect |
| --- | --- | --- |
| Liveness | `GET {RENDER}/api/health` | HTTP 200, `status: ok` |
| DB | Same payload `supabase.database` | `reachable: true` after migrations + grants |
| Auth config | `supabase.jwt_configured` | `true` when URL and/or JWT secret set |
| Chat LLM | `llm.chat` (current code) | `configured` / `provider` reflect Groq or OpenAI without leaking keys |
| Embeddings | `llm.embeddings.openai_configured` | `true` only when OpenAI key set |
| Frontend → API | Browser network tab after login | Dashboard fetch succeeds (no CORS error) |

Configure Render’s HTTP health check path to `/api/health` if available.

---

## 12. Backup and recovery guidance

| Layer | Guidance |
| --- | --- |
| **Postgres** | Use Supabase dashboard backups / PITR per your plan. Before risky migrations, export a logical backup or snapshot. |
| **Schema** | Migrations are the source of truth in git. Re-apply from `APPLY_ALL_MIGRATIONS.sql` only on empty/dev databases — never blindly re-run full apply on production with data without review. |
| **Storage** | Private buckets are not a substitute for backups. For MVP, document that uploaded files + generated PDFs live in Supabase Storage; enable any Supabase backup options available on your plan or periodically copy critical buckets. |
| **Secrets** | Store Render/Vercel/Supabase secrets in a password manager; rotate if leaked (e.g. keys pasted into chat). |
| **App rollback** | Redeploy previous git commit on Render/Vercel. DB roll-forward with new migrations preferred over destructive down-migrations. |
| **Disaster smoke** | After restore: health → login → one project read → one document signed URL → one report PDF. |

---

## 13. Post-deployment smoke tests

Run against **production** (or a dedicated staging project). Use sample/non-confidential data only.

| # | Smoke | Pass criteria |
| --- | --- | --- |
| 1 | Health | `/api/health` OK + DB reachable |
| 2 | Sign up / login | Session established; redirect into app shell |
| 3 | `/api/me` | 200 with user id matching session |
| 4 | Create project | Persists; appears in list |
| 5 | Task + RAID | Create open overdue task + critical risk; dashboard shows non-zero metrics |
| 6 | PO currencies | USD + INR POs; summary returns separate currency buckets (no blended total) |
| 7 | Upload | Upload TXT/PDF with valid category (e.g. `sow_contract`); private storage object created |
| 8 | Extraction approve | Candidate appear → reject leaves no structured row; approve creates owned row with source ref |
| 9 | Index / search | With OpenAI key: index completes; search returns citations. Without OpenAI: search must **not** 500 (keyword/empty message) |
| 10 | Copilot | Ask project health; answer uses DB facts; mutation ask does not silently change invoices |
| 11 | Report PDF | Generate weekly report; download `%PDF`; content readable |
| 12 | Isolation | Second user cannot read first user’s project (403/404) |
| 13 | CORS negative | Request from an origin **not** in `CORS_ORIGINS` fails browser CORS |
| 14 | Secrets | Production frontend bundle scan: no service_role / Groq / OpenAI secrets |

Record results with date/environment (extend [`final-evaluation.md`](./final-evaluation.md) or a new `docs/eval-results.md`).

---

## 14. Known costs / billing considerations to verify

Prices change — **verify current pricing** in each vendor’s dashboard before go-live. Typical MVP cost drivers:

| Vendor | What to verify |
| --- | --- |
| **Supabase** | Free vs Pro: DB size, egress, Auth MAUs, Storage GB, backup/PITR availability |
| **Render** | Free web service may **spin down** (cold starts, failed smoke during sleep); paid instance for always-on MVP. Bandwidth and build minutes. |
| **Vercel** | Hobby vs Pro: bandwidth, serverless/build limits; preview deployments multiply CORS origins if you allow them |
| **Groq** | Token usage for Copilot + report commentary; model availability per account |
| **OpenAI** | Embedding tokens dominate Knowledge Hub indexing; chat tokens only if used as fallback |
| **Domains** | Custom domain DNS + TLS (usually included); email confirmations may need SMTP limits on Supabase Auth |

**Operational tip:** For demos, keep one always-on Render instance or accept cold-start latency on the first API call after idle.

---

## Suggested deploy order

1. Create Supabase project → apply migrations (§3–§6).  
2. Deploy Render API with secrets → confirm `/api/health`.  
3. Deploy Vercel frontend with `VITE_API_BASE_URL` pointing at Render.  
4. Set Supabase Auth Site URL + `CORS_ORIGINS`.  
5. Run smoke tests (§13).  
6. Only then enable real user traffic / optional custom domain.

---

## Out of scope / honesty notes

- This plan does **not** invent production URLs or claim the app is already deployed.
- Phase 11 deploy checks in [`final-evaluation.md`](./final-evaluation.md) were **NOT TESTED** for Vercel/Render as of the last local evaluation.
- Live semantic RAG quality requires OpenAI embeddings aligned to `vector(1536)`; Groq alone does not replace that path in the current build.
