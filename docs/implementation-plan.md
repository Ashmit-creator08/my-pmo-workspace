# Implementation Plan — My PMO Workspace

## Purpose

Phase-wise build plan for **My PMO Workspace**, derived from [`problemStatement.md`](./problemStatement.md) and [`architecture.md`](./architecture.md).

**Rules for this plan**

- Modular monolith only (React/Vite frontend, FastAPI backend, one Supabase project).
- One authenticated user managing multiple projects — not enterprise multi-user SaaS.
- Human approval before AI-extracted data writes structured project records.
- Live operational facts come from the database; document knowledge comes from RAG.
- Do not skip phase dependencies; each phase assumes prior phases are complete unless noted.

**Stack (fixed)**

| Layer | Technology |
| --- | --- |
| Frontend | React + TypeScript + Vite, Tailwind CSS + shadcn/ui |
| Backend | Python + FastAPI |
| Data | Supabase PostgreSQL + pgvector, Supabase Storage, Supabase Auth |
| AI | OpenAI API (embeddings + LLM) |
| Reports | ReportLab |
| Hosting | Vercel (frontend), Render (backend) |

---

## Dependency overview

```
Phase 0  →  Phase 1  →  Phase 2  →  Phase 3
                              │         │
                              ├─────────┴──→ Phase 4
                              │
                              └────────────→ Phase 5
                              │
                              └────────────→ Phase 6  →  Phase 7  →  Phase 8  →  Phase 9
                              │                                              ↑
                              │         Phase 3–5 aggregates ────────────────┘
                              │
                              └────────────→ Phase 10  (needs 2–5; stronger with 9)
                                                              │
                                                              ▼
                                                          Phase 11
```

| Phase | Hard dependencies |
| --- | --- |
| 0 | None |
| 1 | Phase 0 |
| 2 | Phase 1 |
| 3 | Phase 2 |
| 4 | Phase 2 |
| 5 | Phase 2 |
| 6 | Phase 2 (Storage + document schema from 1/2) |
| 7 | Phase 6 |
| 8 | Phase 6 (Phase 7 preferred for richer content, not strictly required for raw text index) |
| 9 | Phases 2–5 (structured queries) + Phase 8 (RAG) |
| 10 | Phases 2–5 (report facts); Phase 9 optional for AI commentary |
| 11 | Phases 0–10 complete for full E2E; security/deploy can start earlier in parallel for scaffolding only |

Phases 3, 4, and 5 may proceed in parallel after Phase 2. Phase 6 should not block 3–5, but Copilot (9) and full evaluation (11) need the commercial and process modules present.

---

## Phase 0: Repository inspection, documentation and project setup

### Objective

Confirm planning docs are complete, establish the repository layout, and prepare a **runnable** local foundation (frontend + backend shells, tooling, migrations folder) so Phase 1 can focus on auth and Supabase wiring.

### Scope

- Inspect existing docs and empty/partial repo state; preserve planning docs.
- Create the agreed folder skeleton matching architecture §16.
- Scaffold React + TypeScript + Vite with Tailwind CSS and shadcn/ui baseline (no product features).
- Scaffold FastAPI with config, CORS, and `/api/health` (no auth yet).
- Add README, `.env.example`, `.gitignore`, lint/format/test baselines, and `supabase/migrations/` structure.

### Tasks

1. Review `docs/problemStatement.md`, `docs/architecture.md`, and this plan for consistency.
2. Create directory skeleton: `frontend/`, `backend/`, `supabase/migrations/`, `docs/`.
3. Set up React, TypeScript, and Vite under `frontend/` with architecture folder layout (`components/`, `features/`, `lib/`, etc.).
4. Set up Python + FastAPI under `backend/app/` with config module and package layout (`api/`, `core/`, `models/`, `services/`, `pipelines/`, `db/`).
5. Configure Tailwind CSS and shadcn/ui (`components.json`, `cn` util, baseline `Button`).
6. Add environment configuration and `.env.example` files (root + app-level) with variable names only.
7. Add root `.gitignore` (Node, Python, `.env`, OS, local tooling).
8. Add linting, formatting, and basic tests (ESLint/Prettier/Vitest; Ruff/pytest).
9. Add backend health-check endpoint `GET /api/health`.
10. Add root `README.md` with stack, docs index, and local setup instructions.
11. Create database migration structure under `supabase/migrations/` (no schema yet).
12. Update project documentation (this plan’s Phase 0 status and cross-links).

### Files/modules expected to change

- `docs/` (this plan; cross-links)
- `README.md`
- `.gitignore`, `.env.example`
- `frontend/` (Vite/React/TS + Tailwind/shadcn shell)
- `backend/` (FastAPI shell + health + tests)
- `supabase/migrations/`

### Dependencies

- None (entry phase).
- Requires human access to create a Supabase project before Phase 1 connection work (can be prepared in parallel).

### Acceptance criteria

- [x] Architecture and problem statement are referenced and not contradicted by this plan.
- [x] Repo folder structure matches architecture §16 at a directory level.
- [x] `.env.example` lists required vars without secrets.
- [x] README explains docs locations, local run steps, and that product features start at Phase 1.
- [x] Frontend and backend start successfully; health endpoint returns OK; basic tests pass.

### Tests to run

- Frontend: `npm test`, `npm run lint`, `npm run build`
- Backend: `pytest`, `ruff check .`
- Manual: `GET /api/health`; Vite dev server loads Phase 0 shell; confirm no secrets committed.

### Completion deliverables

- Runnable frontend and backend foundation (no fake product features).
- `.env.example`, `.gitignore`, lint/format/test baselines.
- Migration folder structure.
- Updated `README.md` with docs index and setup instructions.
- Phase 0 marked complete in this plan.

---

## Phase 1: Frontend shell, backend foundation, authentication and Supabase connection

### Objective

Stand up a runnable modular monolith shell: authenticated user can sign in, hit a protected FastAPI health/me endpoint, and use a basic app chrome.

### Scope

- Scaffold React/Vite + Tailwind + shadcn/ui app shell (layout, routing, login).
- Scaffold FastAPI app (config, CORS, JWT validation, health).
- Supabase Auth integration (frontend session; backend JWT verify).
- Initial migrations: `profiles`, `user_settings`; enable extensions as needed later for vectors.
- Wire frontend API client with Bearer token.

**Out of scope:** Project CRUD, uploads, AI, reports.

### Tasks

1. Scaffold `frontend/` with Vite, TypeScript, Tailwind, React Router, shadcn base components.
2. Implement Auth pages and session gate; Supabase JS client with anon key only.
3. Scaffold `backend/app` with `main.py`, `core/config`, `core/security`, logging, CORS.
4. Implement JWT validation against Supabase; `/api/health` and `/api/me` (or settings stub).
5. Create Supabase migration for `profiles` (+ trigger on `auth.users`) and `user_settings`.
6. Enable RLS policies for owner-only profile/settings.
7. Connect local env vars; verify login → API call round trip.
8. Add Settings UI stub (display name, timezone, currency fields) backed by API if time allows; otherwise profile read-only is enough for this phase.

### Files/modules expected to change

- `frontend/src/App.tsx`, `features/auth/`, `lib/supabase.ts`, `lib/api.ts`, `components/`
- `backend/app/main.py`, `api/health.py`, `api/settings.py`, `core/*`, `db/*`
- `supabase/migrations/*_init_profiles.sql`
- `.env.example`, `README.md`

### Dependencies

- **Requires:** Phase 0.
- **External:** Supabase project URL, anon key, service role (backend), JWT secret; one test user.

### Acceptance criteria

- [x] User can sign up/sign in and sign out (UI + Supabase Auth client; requires project credentials).
- [x] Unauthenticated API calls to protected routes return 401.
- [x] Authenticated `/api/me` (or equivalent) returns the current user/profile (JWT mocked in tests; live DB when Supabase is configured).
- [x] Frontend never embeds service-role or OpenAI keys.
- [x] App shell (sidebar + top nav + module routes) renders after login.
- [x] Initial `profiles` / `user_settings` migration + owner-only RLS documented.

### Tests to run

- Backend: unit/integration test for JWT rejection and acceptance (mocked JWT secret).
- Frontend: smoke test that login route renders; manual E2E login once Supabase env is set.
- Manual: CORS from Vite origin to FastAPI succeeds with token; health reports DB reachability.

### Completion deliverables

- Runnable frontend and backend locally with auth shell.
- JWT-protected `/api/me` + settings update path.
- Profile/settings schema + RLS baseline migration.
- README “Phase 1 run” + exact Supabase setup instructions.
- Note: live Supabase login/DB connectivity is verified only after credentials + migration are applied by the operator.

---

## Phase 2: Projects and dashboard

### Objective

Let the authenticated owner create and manage multiple projects and see a dashboard whose numbers come from real project records (and empty-safe aggregates for modules not yet built).

### Scope

- `projects` table, CRUD APIs, archive.
- Project workspace shell routes.
- Dashboard aggregates for project counts, status/health, last updated; placeholders or zeros for tasks/RAID/commercial/docs until later phases.
- Project filter: all vs single project.

### Tasks

1. Migration: `projects` with owner_id, status, health, client, dates, archive fields; RLS owner-only.
2. Backend: `ProjectService` + `/api/projects` CRUD/archive; ownership enforcement.
3. Backend: `/api/dashboard` returning aggregates from projects (extendable for later modules).
4. Frontend: project list, create/edit forms, archive, project workspace layout.
5. Frontend: dashboard page with all-projects and per-project filter.
6. Seed or fixture helpers for local demo projects (non-confidential).

### Files/modules expected to change

- `supabase/migrations/*_projects.sql`
- `backend/app/api/projects.py`, `api/dashboard.py`, `services/project_service.py`, `models/project.py`
- `frontend/src/features/projects/`, `features/dashboard/`, routes in `App.tsx`

### Dependencies

- **Requires:** Phase 1 (auth, API client, profiles).
- **Unblocks:** Phases 3–6, 10 (project_id everywhere).

### Acceptance criteria

- [x] Owner can create, view, edit, and archive projects.
- [x] Another user’s JWT cannot read/write these projects (ownership filter returns 404; RLS on `projects`).
- [x] Dashboard totals match project table counts/status/health.
- [x] Filtering by project scopes the dashboard view.
- [x] Project workspace navigation shell exists for child modules.
- [x] Future module KPIs render as unavailable empty/zero states (no hardcoded fake KPIs).

### Tests to run

- API tests: CRUD, archive, foreign `project_id` denied, dashboard scoping.
- Dashboard aggregate unit tests with fixture projects.
- Manual UI: create two projects after applying migration + Supabase credentials; verify dashboard numbers.

### Completion deliverables

- Projects module live (`/api/projects`, list/create/edit/archive UI, workspace shell).
- Dashboard v1 from live project aggregates (`/api/dashboard`).
- Migration + RLS for projects.
- Note: live Supabase persistence requires applying `20260316130000_projects.sql` and backend service credentials.

---

## Phase 3: Tasks and RAID

### Objective

Track tasks and RAID items per project, including overdue/critical visibility on lists and dashboard.

### Scope

- Tables: `tasks`, `milestones` (if used), `raid_items`.
- Full CRUD UI/API; overdue and critical filters.
- Dashboard widgets: open/overdue tasks, critical risks/issues, upcoming milestones.

### Tasks

1. Migrations for tasks, milestones, raid_items with `project_id` FKs and indexes.
2. Services + APIs for tasks and RAID (typed RAID: risk, assumption, issue, dependency).
3. Overdue computation (due date &lt; today and not done); critical risk/issue queries.
4. Frontend lists, forms, detail views under project workspace.
5. Extend `/api/dashboard` aggregates.
6. Optional: link comments/notes fields as specified in problem statement.

### Files/modules expected to change

- `supabase/migrations/*_tasks_raid.sql`
- `backend/app/api/tasks.py`, `api/raid.py`, `services/task_raid_service.py`
- `frontend/src/features/tasks/`, `features/raid/`
- `backend/app/api/dashboard.py`, `frontend/src/features/dashboard/`

### Dependencies

- **Requires:** Phase 2.
- **Parallel with:** Phases 4 and 5.
- **Feeds:** Phase 9 structured queries; Phase 10 report sections.

### Acceptance criteria

- [x] CRUD works for tasks and all RAID types, scoped to a project.
- [x] Overdue tasks and critical open risks/issues are identifiable in UI and API.
- [x] Dashboard reflects real task/RAID counts (and upcoming milestones).
- [x] Ownership enforced on every route (via project ownership).

### Tests to run

- API CRUD + filter tests (overdue, critical).
- Ownership denial tests for foreign `project_id`.
- Dashboard reconciliation unit/API tests.
- Manual: create due-yesterday task; confirm overdue badge/dashboard after migration.

### Completion deliverables

- Tasks & RAID module (all-project and project workspace views).
- Milestones CRUD for upcoming dashboard items.
- Updated dashboard aggregates from live records.
- Migration + RLS for `tasks`, `raid_items`, `milestones`.

---

## Phase 4: Process Excellence

### Objective

Provide a simple project-associated Process Excellence register (SOP, gaps, RCA, CAPA, improvements, lessons learned).

### Scope

- `process_records` (typed) with owner, priority/impact, dates, status, notes, optional document references.
- CRUD UI/API under project workspace.
- Lightweight listing filters by type/status.

**Out of scope:** Full QMS workflows, multi-level approvals.

### Tasks

1. Migration for `process_records` + indexes + RLS via project ownership.
2. `ProcessService` + `/api/process` CRUD and filters.
3. Frontend module with type-specific forms or a unified form with type selector.
4. Optional attachment reference fields pointing at `documents.id` (nullable until Phase 6).
5. Dashboard: optional count of open high-impact process items (if useful).

### Files/modules expected to change

- `supabase/migrations/*_process.sql`
- `backend/app/api/process.py`, `services/process_service.py`, `models/process.py`
- `frontend/src/features/process/`

### Dependencies

- **Requires:** Phase 2.
- **Parallel with:** Phases 3 and 5.
- **Optional link:** Phase 6 document IDs for references.

### Acceptance criteria

- [x] User can maintain all six record types with project association.
- [x] Filters by type/status work.
- [x] Records cannot be accessed across owners/projects.
- [x] Missing optional fields do not break create/update.
- [x] Gaps/RCA can optionally link to an existing issue (same project).

### Tests to run

- API CRUD per type; validation tests.
- Ownership tests.
- Link-to-issue tests for gap/RCA.
- Manual UI smoke for each type after migration.

### Completion deliverables

- Process Excellence module (six sections, filters, optional issue links).
- Schema + API + UI.
- Dashboard open high-impact process count.

---

## Phase 5: PO and Invoice Tracker

### Objective

Track purchase orders and invoices for PMO commercial visibility without becoming an ERP.

### Scope

- `purchase_orders` and `invoices` tables and CRUD.
- Status lifecycle for invoices; pending reason; action owner; dates.
- Commercial summary: totals by currency (no silent cross-currency sum); outstanding; pending/overdue.
- Display `"Reason not recorded"` when pending reason is empty.

### Tasks

1. Migrations for POs and invoices (FK invoice → PO optional/required per architecture).
2. `CommercialService` with currency-safe aggregates.
3. APIs: `/api/pos`, `/api/invoices`, commercial summary endpoint or dashboard extension.
4. Frontend commercial module: lists, forms, pending/overdue views.
5. Enforce status distinctions: raised, submitted, approved, partially paid, paid.
6. Dashboard widgets for pending PO/invoice items.

### Files/modules expected to change

- `supabase/migrations/*_commercial.sql`
- `backend/app/api/pos.py`, `api/invoices.py`, `services/commercial_service.py`
- `frontend/src/features/commercial/`
- Dashboard API/UI updates

### Dependencies

- **Requires:** Phase 2.
- **Parallel with:** Phases 3 and 4.
- **Feeds:** Phase 9 and Phase 10 commercial sections.

### Acceptance criteria

- [x] PO and invoice CRUD works per project.
- [x] Aggregates never mix currencies without conversion (MVP: group by currency).
- [x] Pending items show what/why/who/since; empty reason shows `"Reason not recorded"`.
- [x] Dashboard pending/overdue matches query results.
- [x] Ownership enforced.

### Tests to run

- Unit tests for currency aggregation rules.
- API status transition / validation tests.
- Manual: two currencies → summary shows separate buckets.

### Completion deliverables

- PO & Invoice Tracker module.
- Commercial dashboard metrics.
- Migrations + RLS.

---

## Phase 6: Data Upload Centre and manual updates

### Objective

Accept project-associated document uploads and manual text updates, store originals privately, and track processing status (processing itself is minimal until Phase 7).

### Scope

- Private Storage bucket `project-documents`.
- `documents` and `manual_updates` tables; categories from problem statement.
- Upload API (type/size validation); signed download URLs after ownership check.
- UI: upload, paste manual update, list with status, retry stub for failed rows.
- Async job hook: mark `pending` → optional no-op or “stored only” until Phase 7.

**Out of scope:** OCR, LLM extraction, embeddings (Phases 7–8).

### Tasks

1. Create private Storage bucket and policies; path convention `{user_id}/{project_id}/{document_id}/...`.
2. Migrations for `documents`, `manual_updates`.
3. `DocumentService`: create metadata, upload to Storage, list, status, signed URL.
4. FastAPI multipart upload + manual text endpoints.
5. Frontend Data Upload Centre UI.
6. Ensure failed validation never stores executable-dangerous types; allowlist MIME/extensions.

### Files/modules expected to change

- `supabase/migrations/*_documents.sql`
- Storage bucket config (documented in README / SQL policies)
- `backend/app/api/documents.py`, `services/document_service.py`, `pipelines/` stub
- `frontend/src/features/uploads/`

### Dependencies

- **Requires:** Phase 2 (and Phase 1 Storage credentials).
- **Unblocks:** Phases 7 and 8.
- **Independent of:** Phases 3–5 functionally (can run in parallel after Phase 2), but project context required.

### Acceptance criteria

- [x] User can upload allowed file types and paste manual updates tied to a project + category.
- [x] Files land in private storage; no public URLs.
- [x] Metadata and status visible in UI; invalid types/sizes rejected.
- [x] Signed download works only for owning user.
- [x] Processing status field exists and is updatable for later phases.
- [x] Extraction candidates require edit/approve/reject before structured writes (review gate included with Phase 6 delivery).

### Tests to run

- API tests: reject oversize/bad MIME; ownership on download.
- Manual: upload PDF/TXT; confirm Storage object path and DB row.
- Security smoke: confirm anon cannot list bucket objects.

### Completion deliverables

- Data Upload Centre UI + APIs.
- Private document storage wired.
- Document/manual_update schema.

---

## Phase 7: Document extraction, OCR and approval workflow

### Objective

Extract text (and OCR when needed), propose structured candidates, and commit to project records only after explicit user approval.

### Scope

- Text extraction for PDF, DOCX, XLSX, PPTX, TXT; OCR for images/scanned PDFs.
- `extraction_candidates` table and review API (edit/approve/reject).
- On approve: create/update tasks, RAID, milestones, commercial fields as applicable with source references.
- Document status transitions; failed processing visible and retryable.
- Treat document content as untrusted (prompt-injection safe handling).

### Tasks

1. Implement `pipelines/ingestion.py` job runner (async accept + background process).
2. Add extractors per file type + OCR path.
3. LLM/heuristic candidate generation → `extraction_candidates`.
4. APIs: list candidates, approve (with edits), reject; retry failed documents.
5. Frontend review queue UI.
6. Logging without dumping full document bodies or secrets.
7. On approve, call existing Phase 3–5 services (do not bypass ownership rules).

### Files/modules expected to change

- `supabase/migrations/*_extractions.sql`
- `backend/app/pipelines/ingestion.py`, `pipelines/ocr.py`, `pipelines/extractors/*`
- `backend/app/api/extractions.py`, `services/extraction_service.py`
- `frontend/src/features/uploads/review/`
- `backend/requirements.txt` (parser/OCR deps)

### Dependencies

- **Requires:** Phase 6.
- **Uses:** Phase 3–5 services when approving candidates into those entities (gracefully skip types if a module is missing in a branch build; full MVP expects 3–5 done).
- **Unblocks:** Richer Phase 8 content; better Phase 9 answers.

### Acceptance criteria

- [x] Uploaded docs move through pending → processing → ready/failed.
- [x] OCR used when native text is insufficient for images/scans (when Tesseract available; otherwise clear partial/failed messaging).
- [x] Candidates never auto-write structured records.
- [x] Approve/reject/edit works; approved items appear in Tasks/RAID/Commercial as chosen.
- [x] Source document reference preserved on approved items.
- [x] Retry works for failed jobs.
- [x] Link-to-existing + duplicate guards available on approve.

### Tests to run

- Unit tests for extractor selection (mock files).
- Integration: sample TXT/PDF → candidates → approve → task exists.
- Negative: ensure no DB write on reject.
- Manual OCR smoke with a sample image (non-confidential).

### Completion deliverables

- Ingestion/OCR/extraction pipeline.
- Approval workflow UI/API.
- Candidate schema + retry behavior.

---

## Phase 8: RAG Knowledge Hub and vector search

### Objective

Chunk and embed project documents into pgvector and retrieve project-filtered passages with source citations.

### Strategy reference

Implement against [`docs/rag-research.md`](./rag-research.md) (Prompt 14). Locked MVP choices:

- **Store:** Supabase Postgres + **pgvector only** (no ChromaDB/Pinecone).
- **Embed:** `text-embedding-3-small`, 1536 dimensions.
- **Chunk:** locator/section-first; ~400–600 tokens; 10–15% overlap; tiny docs unsplit.
- **Retrieve:** hybrid semantic + `tsvector`/keyword; mandatory `project_id`; default top-5 with citations.
- **Versions:** replace chunks on re-index; default search on `is_current` documents.

### Scope

- Enable `vector` extension; `document_chunks` table + vector + GIN (`content_tsv`) indexes.
- Chunking with page/slide/sheet/docx locators preserved from Phase 7 extractors.
- Knowledge Hub UI: documents, re-index, supersede/version handling.
- Retrieval API: hybrid semantic + keyword.
- Re-index replaces/tombstones old chunks for a document version.

**Out of scope:** Full Copilot chat UX (Phase 9). Research + local chunk/embed verification done (`docs/rag-research.md`, `docs/rag-verification.md`).

### Tasks

1. Migration: pgvector + `document_chunks` + indexes (`vector(1536)`, `content_tsv`) — **SQL added**; apply in Supabase when credentials available.
2. Chunker + embed components — **done** (`chunking.py`, `embed.py`); local verify script + mock embeddings verified; **wire upsert** after extraction (`ready` / `ready_partial`) to pgvector still pending.
3. `RagService` hybrid retrieve with mandatory `project_id` filter.
4. Knowledge Hub endpoints and UI (list, search trial, re-index).
5. Supersede document flow updates `is_current` and chunks.
6. Confirm embedding model via env (`OPENAI_EMBEDDING_MODEL=text-embedding-3-small`).
7. Record RAG eval results in `docs/eval.md` (start with available samples; add missing fixtures as needed).
8. Re-run `scripts/verify_rag_chunks.py --require-openai` once `OPENAI_API_KEY` is set; then verify Postgres rows.

### Files/modules expected to change

- `supabase/migrations/20260316190000_pgvector_chunks.sql` (added)
- `backend/app/pipelines/chunking.py`, `pipelines/embed.py`, `pipelines/local_index.py` (added)
- `backend/scripts/verify_rag_chunks.py` (added)
- `docs/rag-verification.md` (added)
- `backend/app/services/rag_service.py` (pending)
- `backend/app/api/knowledge.py` (pending)
- `frontend/src/features/knowledge/` (pending)
- `.env.example` (embedding model names)
- `docs/eval.md` (Phase 8 results)

### Dependencies

- **Requires:** Phase 6 (documents + extracted text storage path).
- **Strongly prefers:** Phase 7 completed so production path is extract → chunk → embed; can index plain TXT from Phase 6 for early RAG spikeing.
- **Research:** [`docs/rag-research.md`](./rag-research.md) complete before coding chunk/retrieve.
- **Unblocks:** Phase 9 document answers.

### Acceptance criteria

- [x] Chunks stored with embeddings and locators for a project document (in-memory tests; pgvector schema ready).
- [x] Retrieval never returns another project’s chunks.
- [x] Search results include document + page/section references.
- [x] Re-index/supersede does not leave duplicate active chunks for the current version.
- [x] Hybrid path can surface exact codes (e.g. `PO-ALPHA-100` from sample).
- [x] OpenAI key used only server-side.
- [x] No second vector database introduced.
- [ ] Live Supabase pgvector upsert + OpenAI embed still requires credentials (apply migrations + `.env`).

### Tests to run

- Unit: chunker boundaries; metadata attachment; tiny-doc single chunk.
- Integration: embed mock + query filter by `project_id`; keyword hit for PO/INV.
- Manual: upload two projects’ docs; query project A never cites project B.
- Eval: RAG cases in `docs/eval.md` that have fixtures available.

### Completion deliverables

- Knowledge Hub + pgvector RAG retrieval (hybrid).
- Re-index/supersede support.
- Citation metadata on hits.
- Eval notes updated for cases actually run.

---

## Phase 9: AI PMO Copilot

### Objective

Deliver a conversational Copilot that answers from structured DB facts and/or RAG, with citations, missing-data honesty, and no silent mutations.

### Scope

- `CopilotOrchestrator`: intent → StructuredQueryService and/or RagService → grounded LLM response.
- Chat UI with sources and missing-information list.
- Tooling for live health, tasks, RAID, commercial, cross-project compare.
- Draft change proposals only; commits require confirmation via existing APIs.

### Tasks

1. Implement `StructuredQueryService` read models over Phases 2–5 data.
2. Implement orchestrator + `/api/copilot` chat endpoint (stateless or light history table optional).
3. Prompt rules: facts vs recommendations; no invention; cite sources.
4. Frontend Copilot panel/page with project context selector.
5. Guardrails: refuse out-of-scope; strip document-as-instruction injection patterns in prompt assembly.
6. Optional: “propose task” returns candidate payload for user confirm.

### Files/modules expected to change

- `backend/app/services/structured_query_service.py`, `services/copilot_orchestrator.py`
- `backend/app/api/copilot.py`, `models/copilot.py`
- `frontend/src/features/copilot/`
- Prompt templates under `backend/app/pipelines/prompts/` (or similar)

### Dependencies

- **Requires:** Phase 2–5 (structured facts) and Phase 8 (RAG).
- **Benefits from:** Phase 7 (richer documents and approved data quality).
- **Feeds:** Phase 10 AI commentary (optional reuse of grounding patterns).

### Acceptance criteria

- [x] Operational questions use DB values (e.g. overdue tasks, invoice outstanding).
- [x] Document questions return citations from project-filtered RAG.
- [x] Mixed questions combine both without inventing amounts/dates.
- [x] Missing/contradictory data is stated explicitly.
- [x] Copilot cannot change project records without user confirmation.
- [x] Cross-project compare uses only the owner’s projects.
- [ ] Live OpenAI chat answers still require `OPENAI_API_KEY` (grounded template used offline).

### Tests to run

- Unit: intent routing to structured vs RAG tools.
- Integration: fixture project data → answer contains known task title/amount.
- Golden questions list (from problem statement examples) run manually or scripted.
- Negative: empty project → “information missing,” not fabricated status.

### Completion deliverables

- Copilot API + UI.
- Structured query tools + orchestration.
- Documented guardrail behavior.

---

## Phase 10: Reports and PDF generation

### Objective

Generate weekly/monthly project (and optional consolidated) reports from approved structured data, allow commentary edits, save history, and download PDFs via ReportLab.

### Scope

- `reports` table with JSON fact snapshot + final commentary + PDF storage path.
- Report assembly from StructuredQueryService.
- Optional LLM commentary grounded only in snapshot facts.
- PDF to private `generated-reports` bucket; signed download.
- UI: period select, generate, edit, history, download.

### Tasks

1. Migration for `reports`; Storage bucket for PDFs.
2. `ReportService`: gather facts, gap list, optional LLM draft, save, render PDF (ReportLab).
3. APIs: generate, update commentary, list history, download.
4. Frontend Reports & MIS module.
5. Ensure no cross-currency blending; mark missing sections clearly.

### Files/modules expected to change

- `supabase/migrations/*_reports.sql`
- `backend/app/services/report_service.py`, `pipelines/pdf_report.py`, `api/reports.py`
- `frontend/src/features/reports/`
- Storage bucket config for `generated-reports`

### Dependencies

- **Requires:** Phases 2–5 for meaningful report content.
- **Optional:** Phase 9 patterns/LLM for executive summary (can ship template-only commentary first).
- **Independent of:** Phase 7/8 for core numeric sections; narrative quality improves with them.

### Acceptance criteria

- [x] User can generate weekly and monthly reports for a project (and optional consolidated view).
- [x] Report body uses actual DB records; missing data labeled, not invented.
- [x] User can edit commentary, save history, and download a readable PDF.
- [x] PDF stored privately; download authorized.
- [x] Historical snapshot does not change when live data later changes.

### Tests to run

- Unit: report assembler with fixtures; PDF smoke (file non-empty).
- API: generate → save → download authorization.
- Manual: open PDF; verify sections and gap labels.

### Completion deliverables

- Reports module + PDF pipeline.
- Report history and private PDF storage.

---

## UI design brief and interface polish (Prompt 20)

### Objective

Document the visual system and refine the live React UI into a practical light-theme PMO workspace without changing workflows.

### Deliverables

- [`docs/ui-design-brief.md`](./ui-design-brief.md) — direction, screen inventory, review findings
- Shared layout/status primitives: `PageHeader`, `Select`, `Textarea`, `DataTable`, `IndexingStatusBadge`
- Navy/light tokens; compact tables with horizontal scroll; consistent empty/loading/error; RAG index badges
- Copy cleanup so stubs and “later phase” wording are not presented as finished features

### Acceptance

- [x] Design brief committed
- [x] App shell and primary modules use consistent headers, badges, and table shells
- [x] Existing CRUD / approve / report / Copilot flows unchanged in behaviour

---

## Phase 11: End-to-end evaluation, security checks and cloud deployment

### Objective

Prove the MVP against success criteria, harden security, and deploy frontend/backend to Vercel and Render with documented runbooks.

### Scope

- E2E evaluation script/checklist across all ten product modules.
- Security review: secrets, RLS, storage, CORS, upload limits, prompt injection, logging hygiene.
- Deploy Supabase migrations to linked project; deploy API to Render; frontend to Vercel.
- Final README: setup, run, test, deploy; `.env.example` complete.
- Edge-case and evaluation notes in `docs/` as needed.

### Tasks

1. Execute success-criteria checklist from problem statement (multi-project, dashboard accuracy, approve-before-write, RAG, Copilot, PDF, browser access).
2. Penetration-light checks: foreign project_id, unsigned storage URLs, missing auth, oversized upload.
3. Configure Render + Vercel env vars; CORS locked to production origin.
4. Apply migrations; verify pgvector and buckets in production Supabase.
5. Smoke test production login → project → upload → approve → ask Copilot → download report.
6. Write/update `docs/evaluation.md` (or equivalent) with results and known limitations.
7. Freeze MVP backlog of non-blocking follow-ups.

### Files/modules expected to change

- `README.md`, `.env.example`
- `docs/evaluation.md` (new), optional `docs/edge-cases.md`
- `backend/Dockerfile` or Render config; `vercel.json` if required
- Minor bugfix patches across modules as evaluation finds issues

### Dependencies

- **Requires:** Phases 0–10 for full MVP sign-off.
- Deploy scaffolding may be prepared earlier, but production smoke depends on feature completeness.

### Acceptance criteria

- [ ] All problem-statement success criteria pass or have documented waivers.
- [ ] No secrets in repo; service role and OpenAI keys only on Render.
- [ ] RLS and ownership checks verified in deployed environment.
- [ ] App usable from browser via Vercel + Render URLs.
- [ ] README enables a new developer to run and deploy.

### Tests to run

- Full manual E2E script (primary).
- Regression suite: auth, ownership, commercial currency rules, extraction approve/reject, RAG isolation, Copilot grounding samples, PDF download.
- Production smoke after deploy.

### Completion deliverables

- Deployed MVP.
- Evaluation report.
- Updated README and env documentation.
- Security check notes.

---

## Cross-cutting standards (all phases)

| Concern | Standard |
| --- | --- |
| Ownership | Every project-scoped API verifies `projects.owner_id == current_user`. |
| Secrets | Never in frontend or git; `.env.example` names only. |
| AI writes | Extraction/Copilot proposals only; user approval to persist. |
| Logging | Request IDs; no secrets; avoid full document bodies. |
| Migrations | All schema changes via `supabase/migrations`. |
| Testing | Prefer API tests per phase; add UI smoke for critical paths. |
| Scope creep | No microservices, Kafka, Kubernetes, multi-tenant admin. |

---

## Suggested sequencing calendar (indicative)

Not binding — use for planning only:

| Phase | Relative order |
| --- | --- |
| 0 | Immediate |
| 1 | After 0 |
| 2 | After 1 |
| 3 / 4 / 5 | Parallel after 2 |
| 6 | After 2 (parallel with 3–5) |
| 7 | After 6 (ideally after 3–5 for approve targets) |
| 8 | After 6/7 |
| 9 | After 3–5 and 8 |
| 10 | After 2–5 (ideal after 9 for commentary) |
| 11 | After 0–10 |

---

## Plan status

This document is **planning only**. Implementation starts when an explicit build phase is requested, beginning with Phase 0/1 scaffolding as directed.
