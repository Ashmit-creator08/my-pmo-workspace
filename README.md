# My PMO Workspace

Personal PMO workspace for managing multiple projects with structured data, document RAG, AI-assisted extraction (human-approved), Copilot Q&A, and PDF reports.

**Current status:** Phases 0–10 implemented + deploy/GitHub prep (Prompt 25–27). Deploy configs: `render.yaml`, `frontend/vercel.json`, `docs/deployment-plan.md`. Local run requires Supabase env files; without credentials the API boots and reports DB as not configured.

## Stack

| Layer | Technology |
| --- | --- |
| Frontend | React + TypeScript + Vite, Tailwind CSS + shadcn/ui |
| Backend | Python + FastAPI |
| Data | Supabase (PostgreSQL + pgvector, Storage, Auth) |
| AI | Groq (chat) + OpenAI (embeddings; optional chat fallback) |
| Reports | ReportLab |
| Hosting | Vercel + Render **or** Railway (API + UI); Supabase for data |

## Repository layout

```
Build 101/
├── docs/                  # Planning, eval, deploy, GitHub setup
├── frontend/              # React + Vite app (Vercel)
├── backend/               # FastAPI app (Render)
├── supabase/migrations/   # Versioned SQL migrations
├── scripts/               # Local helper scripts
├── render.yaml            # Render Blueprint
├── .env.example           # Variable names only (no secrets)
└── README.md
```

## Documentation

| Doc | Purpose |
| --- | --- |
| [`docs/problemStatement.md`](./docs/problemStatement.md) | Product problem and scope |
| [`docs/architecture.md`](./docs/architecture.md) | System design and folder conventions |
| [`docs/implementation-plan.md`](./docs/implementation-plan.md) | Phase-wise build plan |
| [`docs/edge-case.md`](./docs/edge-case.md) | Edge cases |
| [`docs/eval.md`](./docs/eval.md) | Evaluation notes |
| [`docs/deployment-plan.md`](./docs/deployment-plan.md) | Supabase + Render + Vercel deploy plan |
| [`docs/deployment-status.md`](./docs/deployment-status.md) | Live deploy progress (honest PASS/BLOCKED) |
| [`docs/railway-deploy.md`](./docs/railway-deploy.md) | Deploy API + UI on Railway |
| [`docs/environment-variables.md`](./docs/environment-variables.md) | Env var reference (no secrets) |
| [`docs/final-evaluation.md`](./docs/final-evaluation.md) | Latest evaluation results log |
| [`docs/github-setup.md`](./docs/github-setup.md) | Create/push GitHub remote (manual) |
| [`docs/issues.md`](./docs/issues.md) | QA issue log |
| [`supabase/migrations/README.md`](./supabase/migrations/README.md) | Migration apply notes + RLS summary |

## Prerequisites

- **Node.js** 20+ (LTS recommended) and npm
- **Python** 3.11+
- **Supabase** project (required for real login / DB persistence in Phase 1)
- Groq API key (Copilot / report commentary chat)
- OpenAI API key (live embeddings / Knowledge Hub indexing)

## Local setup

### 1. Create a Supabase project

1. Create a project at [https://supabase.com](https://supabase.com).
2. In **Project Settings → API**, copy:
   - Project URL → `VITE_SUPABASE_URL` / `SUPABASE_URL`
   - `anon` `public` key → `VITE_SUPABASE_ANON_KEY` only
   - `service_role` `secret` key → `SUPABASE_SERVICE_ROLE_KEY` (backend only)
3. In **Project Settings → API → JWT Settings**, copy the JWT secret → `SUPABASE_JWT_SECRET` (backend only).
4. In **Authentication → Providers**, keep Email enabled.
5. Create one test user (Auth → Users, or use Sign up in the app).

### 2. Apply migrations

Run these in order in the Supabase **SQL Editor** (or `supabase db push`):

1. [`supabase/migrations/20260316120000_init_profiles.sql`](./supabase/migrations/20260316120000_init_profiles.sql) — `profiles`, `user_settings`, signup trigger, RLS
2. [`supabase/migrations/20260316130000_projects.sql`](./supabase/migrations/20260316130000_projects.sql) — `projects` + owner-only RLS
3. [`supabase/migrations/20260316140000_tasks_raid.sql`](./supabase/migrations/20260316140000_tasks_raid.sql) — `tasks`, `raid_items`, `milestones`
4. [`supabase/migrations/20260316150000_process_records.sql`](./supabase/migrations/20260316150000_process_records.sql) — `process_records`
5. [`supabase/migrations/20260316160000_commercial.sql`](./supabase/migrations/20260316160000_commercial.sql) — `purchase_orders`, `invoices`, `invoice_status_history`
6. [`supabase/migrations/20260316170000_documents.sql`](./supabase/migrations/20260316170000_documents.sql) — `documents`, `manual_updates`, `extraction_candidates`, private `project-documents` bucket
7. [`supabase/migrations/20260316180000_extraction_phase7.sql`](./supabase/migrations/20260316180000_extraction_phase7.sql) — expanded candidate entity types + `content_hash`

Phase 7 APIs require the documents + Phase 7 extraction migrations. Optional: install [Tesseract](https://github.com/tesseract-ocr/tesseract) for image/scanned-PDF OCR (`pytesseract` is in backend requirements).

### 3. Environment files

```bash
cp frontend/.env.example frontend/.env
cp backend/.env.example backend/.env
```

Fill real values. **Never** put the service role key or OpenAI key in frontend env vars.

### 4. Frontend

```bash
cd frontend
npm install
npm run dev
```

App: [http://localhost:5173](http://localhost:5173) (canonical FE port; `npm run dev` uses `--strictPort` so a busy port fails instead of silently moving)

Optional Windows helper from repo root: `.\scripts\start-local.ps1` (backend **8000** + frontend **5173**).

Useful scripts: `npm run build`, `npm run lint`, `npm run format`, `npm test`

### 5. Backend

```bash
cd backend
python -m venv .venv

# Windows
.venv\Scripts\activate

# macOS / Linux
source .venv/bin/activate

pip install -r requirements.txt
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Use **8000** (API) and **5173** (Vite) only for local work so CORS stays predictable.

- Health (public): [http://localhost:8000/api/health](http://localhost:8000/api/health)
- Me (JWT required): `GET /api/me`
- Settings update: `PATCH /api/me/settings`
- Projects: `GET/POST /api/projects`, `GET/PATCH /api/projects/{id}`, `POST .../archive`
- Tasks: `GET/POST /api/tasks`, `GET/PATCH/DELETE /api/tasks/{id}`
- RAID: `GET/POST /api/raid`, `GET/PATCH/DELETE /api/raid/{id}`
- Milestones: `GET/POST /api/milestones`, `GET/PATCH/DELETE /api/milestones/{id}`
- Process: `GET/POST /api/process`, `GET/PATCH/DELETE /api/process/{id}`
- POs: `GET/POST /api/pos`, `GET/PATCH/DELETE /api/pos/{id}`, `GET /api/pos/summary`
- Invoices: `GET/POST /api/invoices`, `GET/PATCH/DELETE /api/invoices/{id}`
- Documents: `POST /api/documents/upload`, `POST/GET /api/documents/manual`, `GET /api/documents`, `POST .../retry`, `GET .../download-url`
- Extractions: `GET/PATCH /api/extractions/candidates`, `POST .../approve`, `POST .../reject`
- Dashboard: `GET /api/dashboard?project_id=&include_archived=`
- OpenAPI: [http://localhost:8000/docs](http://localhost:8000/docs)

```bash
pytest
ruff check .
```

## Phase 1–2 verification checklist

| Check | How |
| --- | --- |
| Public health | `GET /api/health` returns `status: ok` and Supabase config flags |
| Protected API without token | `GET /api/me` or `/api/projects` → `401` |
| Sign up / sign in | Use `/login` after frontend + Supabase env are set |
| Projects CRUD | Create/edit/archive from `/projects`; open `/projects/{id}` workspace |
| Tasks & RAID | `/tasks-raid` (all projects) and `/projects/{id}/tasks-raid` |
| Process Excellence | `/process-excellence` and `/projects/{id}/process-excellence` |
| PO & Invoices | `/po-invoices` and `/projects/{id}/po-invoices` — multi-currency totals, pending/overdue |
| Data Upload | `/data-upload` and `/projects/{id}/data-upload` — uploads, manual paste, review queue |
| Overdue / critical | Overdue task badge; critical open risk/issue badge + filters |
| Dashboard totals | Project, task, RAID, milestone, process, commercial, and document counts from live data |
| Project filter | Dashboard project dropdown scopes aggregates to one project |
| Future KPIs | Updates still show unavailable empty states |

Automated backend tests cover JWT auth, project CRUD/archive/ownership, commercial currency rules, and dashboard calculations with fixtures. Live Supabase persistence still needs credentials + migrations applied.

## Phase roadmap (summary)

0. Project foundation  
1. Auth + app shell + Supabase connection  
2. Projects and dashboard  
3. Tasks and RAID  
4. Process Excellence  
5. PO & Invoice Tracker  
6. Data Upload Centre  
7. Extraction, OCR & approval  
8–10. RAG, Copilot, reports (implemented)  
11. Harden / cloud deploy — see [deployment plan](./docs/deployment-plan.md) and [implementation plan](./docs/implementation-plan.md)

## GitHub

Local git may be initialized with an initial commit. Creating/pushing a GitHub remote is **manual** (needs your account): see [`docs/github-setup.md`](./docs/github-setup.md).

```bash
# After remote exists
git remote -v
git push -u origin main
```

## Security notes

- Never commit `.env` files or real keys (see `.gitignore`).
- Frontend may use only the Supabase **anon** key.
- Service role, Groq, and OpenAI keys stay on the backend / host environment only.
- All `/api/*` routes except `/api/health` (and `/api/health/ready`) require a valid Bearer JWT.
- Production CORS must list exact Vercel HTTPS origins (`APP_ENV=production`).
