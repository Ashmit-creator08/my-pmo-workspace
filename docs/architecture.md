# Architecture — My PMO Workspace

## Purpose

This document defines the system architecture for **My PMO Workspace**, a personal Project and Program Management portal with document ingestion, project-scoped RAG, and an AI Copilot. It is derived from [`problemStatement.md`](./problemStatement.md).

**Architectural style:** modular monolith — one React SPA, one FastAPI application, one Supabase project. No microservices, message buses, Kubernetes, or extra managed AI platforms.

**Audience:** one authenticated owner managing multiple projects.

---

## 1. High-level architecture

```
┌─────────────────────────────────────────────────────────────┐
│                     User Browser                            │
│         React + TypeScript + Vite (Vercel)                  │
│         Tailwind CSS + shadcn/ui                            │
└───────────────┬─────────────────────────────┬───────────────┘
                │ Auth session (anon key)     │ REST + Bearer JWT
                ▼                             ▼
        ┌───────────────┐           ┌──────────────────────┐
        │ Supabase Auth │           │ FastAPI (Render)     │
        └───────────────┘           │  - Domain APIs       │
                                    │  - Ingestion / OCR   │
                                    │  - RAG + Copilot     │
                                    │  - Report / PDF      │
                                    └───┬──────┬──────┬────┘
                                        │      │      │
                    ┌───────────────────┘      │      └──────────────────┐
                    ▼                          ▼                         ▼
         ┌────────────────────┐    ┌────────────────────┐    ┌─────────────────┐
         │ Supabase Postgres  │    │ Supabase Storage   │    │ OpenAI API      │
         │ + pgvector         │    │ (private buckets)  │    │ embeddings+LLM  │
         └────────────────────┘    └────────────────────┘    └─────────────────┘
```

### Why this shape

| Component | Why it is needed |
| --- | --- |
| **React SPA** | Interactive PMO UI (dashboard, CRUD, review queues, Copilot chat) without a heavy SSR stack. |
| **FastAPI** | Single backend for business rules, file processing, RAG, Copilot orchestration, and PDF generation; keeps secrets off the browser. |
| **Supabase Auth** | Managed email/password (or magic-link) auth without building a custom identity service. |
| **Supabase PostgreSQL** | Source of truth for projects, tasks, RAID, commercial records, reports, and extraction review state. |
| **pgvector** | Stores document embeddings in the same database — no separate vector product. |
| **Supabase Storage** | Private object storage for original uploads and generated PDF reports. |
| **OpenAI API** | Embeddings and LLM for extraction, RAG answers, Copilot, and report commentary. |
| **Vercel + Render** | Simple, separate hosting for static frontend and Python API; matches the selected stack. |

### Explicit non-goals (MVP)

- No microservices, Kafka, Redis, Celery fleets, or separate vector DBs (Pinecone, Weaviate, etc.).
- No multi-tenant SaaS, org hierarchy, or complex RBAC.
- No browser-side OpenAI or service-role keys.

Background work (ingestion, OCR, embedding) runs as **async FastAPI jobs** within the same process or a lightweight in-process worker queue. For MVP volume (one user, modest document count), this is sufficient. Failed jobs are marked in the database and can be retried from the UI.

---

## 2. Frontend architecture

### Stack

- **React + TypeScript + Vite** — typed UI, fast local DX, static build for Vercel.
- **Tailwind CSS + shadcn/ui** — consistent, accessible components without a custom design system.
- **React Router** — route-per-module navigation.
- **Supabase JS client** — sign-in/sign-out and session refresh only (anon key).
- **Recharts (optional, lightweight)** — dashboard charts when needed; omit if tables suffice initially.

### Application structure (logical modules)

| UI module | Responsibility |
| --- | --- |
| Auth | Login / logout / session gate |
| Dashboard | Cross-project and per-project summary from API aggregates |
| Projects | Project CRUD, archive, project workspace shell |
| Tasks & RAID | Task and RAID list/detail/forms |
| Process Excellence | SOP, gaps, RCA, CAPA, improvements, lessons |
| Commercial | PO and invoice lists, pending/overdue views |
| Data Upload Centre | Upload, manual paste, processing status, extraction review |
| Knowledge Hub | Document list, categories, re-index / supersede actions |
| Copilot | Chat UI with citations and “missing info” indicators |
| Reports | Generate, edit commentary, history, PDF download |
| Settings | Profile, currency, timezone, reporting prefs |

### Frontend principles

1. **API-first:** All domain reads/writes go through FastAPI with the user’s JWT. The browser does not use the Supabase service role.
2. **Project context:** Routes and API calls carry `project_id` where scoped; dashboard supports “all projects” filter.
3. **Approve-before-write:** Extraction review screens never silently commit candidates; user confirms create/update.
4. **Thin client:** No embedding, OCR, or PDF generation in the browser.
5. **Typed contracts:** Shared TypeScript types mirroring API response schemas (hand-maintained or generated later).

### Auth flow (frontend)

1. User signs in via Supabase Auth.
2. Client stores session; attaches `Authorization: Bearer <access_token>` to FastAPI requests.
3. On 401, refresh session or redirect to login.

---

## 3. Backend architecture

### Stack

- **Python + FastAPI** — one ASGI app with modular routers and services.
- **httpx / official SDKs** — Supabase (service role, server-side) and OpenAI.
- **Pydantic models** — request/response validation.
- **ReportLab** — PDF generation for MIS reports.

### Modular layout (same deployable)

```
backend/app/
  api/           # HTTP routers (thin)
  core/          # config, security, logging
  models/        # Pydantic schemas
  services/      # business logic
  pipelines/     # ingestion, OCR, RAG, reports
  db/            # Supabase client helpers / SQL access
```

### Domain routers (examples)

| Router prefix | Purpose |
| --- | --- |
| `/api/health` | Liveness |
| `/api/projects` | Project CRUD |
| `/api/tasks`, `/api/raid` | Tasks and RAID |
| `/api/process` | Process Excellence records |
| `/api/pos`, `/api/invoices` | Commercial tracker |
| `/api/documents` | Upload metadata, status, retry |
| `/api/extractions` | Review / approve / reject candidates |
| `/api/knowledge` | Re-index, search diagnostics |
| `/api/copilot` | Chat turns |
| `/api/reports` | Generate, save, PDF download |
| `/api/settings` | User preferences |
| `/api/dashboard` | Aggregated metrics |

### Service responsibilities

| Service | Why |
| --- | --- |
| `ProjectService` | Ownership checks and project lifecycle |
| `TaskRaidService` | Task/RAID CRUD and overdue/critical flags |
| `ProcessService` | Process Excellence entities |
| `CommercialService` | PO/invoice rules (status, pending reason, no cross-currency sum) |
| `DocumentService` | Metadata, storage paths, processing status |
| `ExtractionService` | Candidate records and approval workflow |
| `IngestionPipeline` | Extract → chunk → embed → store |
| `RagService` | Project-filtered retrieval |
| `StructuredQueryService` | Live DB facts for Copilot/dashboard/reports |
| `CopilotOrchestrator` | Route question → tools → grounded answer |
| `ReportService` | Assemble report data + commentary + PDF |

### Why FastAPI owns AI and files

- OpenAI keys and Supabase service role never ship to the client.
- Document bytes stay in private storage; processing is server-side.
- Business rules (approve-before-write, currency handling, “Reason not recorded”) stay in one place.

---

## 4. Database design and entity relationships

PostgreSQL (Supabase) is the system of record. `pgvector` stores embeddings in `document_chunks`.

### Core entities

```
profiles (1:1 auth.users)
    │
    └── projects (owner_id → profiles.id)
            │
            ├── tasks
            ├── milestones
            ├── raid_items          (type: risk|assumption|issue|dependency)
            ├── process_records     (type: sop|gap|rca|capa|improvement|lesson)
            ├── purchase_orders
            │       └── invoices
            ├── documents
            │       ├── document_chunks (embedding vector)
            │       └── extraction_candidates
            ├── manual_updates
            ├── reports
            └── project_settings (optional; else user-level settings)
```

### Key tables (conceptual)

| Table | Role |
| --- | --- |
| `profiles` | Display name and prefs linked to `auth.users` |
| `projects` | Project master data, status, health (RAG), dates, client |
| `tasks` | Work items with owner, dates, status, priority |
| `milestones` | Key dates and completion state |
| `raid_items` | Typed RAID with severity, probability, mitigation |
| `process_records` | Process Excellence typed records |
| `purchase_orders` | PO value, currency, status |
| `invoices` | Linked to PO; payment lifecycle and pending reason |
| `documents` | File metadata, category, processing status, version/supersedes |
| `document_chunks` | Chunk text, locators (page/slide/sheet), embedding, `project_id` |
| `extraction_candidates` | Proposed structured changes pending approval |
| `manual_updates` | Pasted notes / status updates tied to a project |
| `reports` | Saved weekly/monthly reports, commentary, PDF path |
| `user_settings` | Currency, timezone, date format, reporting prefs |

### Important design rules

1. **Every project-scoped row** includes `project_id` (and ownership is enforced via project → owner).
2. **Soft archive** projects (`archived_at`) rather than hard-delete by default.
3. **Commercial amounts** store currency on each row; aggregations never mix currencies without conversion (MVP: no conversion — group/filter by currency).
4. **Pending reason** on invoices is nullable; UI/API display `"Reason not recorded"` when empty.
5. **Source traceability:** approved extractions store `source_document_id` and optional locator.
6. **Document versions:** `documents.supersedes_id` and `is_current` support re-index / replace without losing history.

### Indexes

- FK indexes on `project_id` across child tables.
- Status/due-date indexes for overdue task and invoice queries.
- Vector index on `document_chunks.embedding` (e.g. IVFFlat or HNSW, tuned for MVP size).
- Optional GIN/tsvector on chunk text for hybrid keyword search.

---

## 5. Authentication and access control

### Model

- **One owner account** for MVP; all projects belong to that user (`projects.owner_id = auth.uid()`).
- Supabase Auth issues JWTs; FastAPI validates JWT on each request (JWKS / Supabase JWT secret).
- Backend uses **service role** only after verifying the caller owns the target project.

### Access control layers

1. **Authentication:** Valid JWT required for all `/api/*` except health.
2. **Ownership:** Resolve `project_id` → `owner_id == current_user.id` before any mutation or sensitive read.
3. **RLS (defense in depth):** Enable Row Level Security so direct PostgREST access (if ever used) cannot cross projects. Policies: owner-only via `projects.owner_id = auth.uid()` (or join through project).
4. **Storage policies:** Private bucket; paths namespaced by `user_id/project_id/...`; signed URLs issued by backend after ownership check.

### Future-friendly without building SaaS now

- Keep `owner_id` on projects; avoid hard-coding a single global user id.
- Do **not** implement orgs, roles, or sharing in MVP.

---

## 6. Supabase Storage design

### Buckets

| Bucket | Visibility | Contents |
| --- | --- | --- |
| `project-documents` | Private | Original uploads (PDF, Office, images, TXT) |
| `generated-reports` | Private | ReportLab PDF outputs |

### Object key convention

```
{user_id}/{project_id}/{document_id}/{original_filename}
{user_id}/{project_id}/reports/{report_id}.pdf
```

### Why private Storage

- Client documents may be confidential; public URLs are unacceptable.
- Backend issues **time-limited signed URLs** for download/preview after ownership checks.
- Original files are never executed; they are only read by trusted parsers/OCR.

### Metadata in Postgres

Storage holds blobs; Postgres `documents` / `reports` hold category, status, hashes, sizes, MIME types, and processing state. Storage alone is not the catalog.

---

## 7. Document ingestion pipeline

End-to-end flow after upload or manual text submit:

```
1. Client uploads file (multipart) or posts manual text
2. FastAPI validates type/size, creates `documents` or `manual_updates` row (status=pending)
3. Store original in private Storage
4. Queue/run ingestion job (same app)
5. Extract text/tables (+ OCR if needed)
6. Clean text; persist extracted full text / page map as needed
7. Run LLM/heuristic extraction → `extraction_candidates` (awaiting review)
8. Chunk content with locators
9. Embed chunks (OpenAI) → write `document_chunks`
10. Mark document status=ready (or failed with error detail)
```

### Processing statuses

`pending` → `processing` → `ready` | `failed` (retryable)  
Optional: `awaiting_review` when candidates exist.

### Manual input path

Manual paste skips binary parsing but still:

- Associates `project_id` + category.
- May create extraction candidates.
- Can be chunked/embedded as a synthetic “document” for Knowledge Hub if useful.

### Why a pipeline module

Centralizes retries, status updates, and idempotency (re-run should replace chunks for that document version without duplicating forever).

---

## 8. OCR and document extraction approach

### Text extraction by format

| Format | Approach |
| --- | --- |
| PDF | Text-layer extraction first (e.g. `pypdf` / `pdfminer`); if page text is empty/scarce, OCR that page |
| DOCX | Python Word library (e.g. `python-docx`) |
| XLSX | Openpyxl / pandas — preserve sheet names as locators |
| PPTX | Slide text extraction — preserve slide index |
| TXT | Direct read with encoding detection |
| JPG/PNG | OCR (e.g. Tesseract via `pytesseract`, or a small OCR library consistent with deploy constraints) |

### OCR principles

- Prefer native text over OCR when available (accuracy + cost).
- Keep page/image references for citations.
- Treat OCR output as untrusted plain text (never as system prompts/instructions).

### Structured extraction (candidates only)

After text is available, a constrained LLM prompt (or rules + LLM) proposes candidates for:

- Tasks, risks, issues, decisions, action items, milestones
- Commercial details (PO/invoice fields when clearly present)

Each candidate stores:

- Proposed entity type and field payload (JSON)
- Confidence / notes
- Source locator
- Status: `pending` | `approved` | `rejected` | `edited`

**Approval gate:** Only on user approve does the backend create/update tasks, RAID, POs, invoices, etc. AI never silently overwrites live project records.

---

## 9. RAG pipeline

Detailed research: [`rag-research.md`](./rag-research.md). Verification: [`rag-verification.md`](./rag-verification.md). Phase 8 implements chunk → embed → pgvector store, hybrid retrieve, Knowledge Hub UI, re-index/supersede. **Vector store for MVP: pgvector in Supabase only** (no ChromaDB/Pinecone).

### Indexing

1. Clean extracted text (normalize whitespace; redact prompt-injection markers for embedding text; treat chunk content as untrusted).
2. Split **locator/section-first** (page, slide, sheet, docx paragraph/table), then size windows of **~400–600 tokens** with **10–15% overlap**; tiny docs (e.g. sample `sow_alpha.txt`) stay a single chunk.
3. Attach metadata: `project_id`, `document_id`, `owner_id`, category, locator (+ optional row range), version / `is_current` join.
4. Embed with **`text-embedding-3-small`** (1536 dims; `OPENAI_EMBEDDING_MODEL` env).
5. Upsert into `document_chunks` (`embedding vector(1536)` + `content_tsv` for keyword).

### Retrieval

1. Embed the user query with the same model.
2. **Filter by `project_id`** (required; optional `document_id` / category; prefer `documents.is_current`).
3. Vector similarity search (`pgvector`) and keyword/`tsvector` search for exact codes (PO/invoice).
4. **Hybrid fuse** (e.g. RRF); return top-k (**default 5**) with citations `{document_id, filename, category, locator, chunk_id}`.
5. Multi-project compare: retrieve per project then merge — never cross-project without an explicit scope.

### Answering

- LLM receives retrieved chunks + explicit instruction: cite sources; do not invent facts; say when evidence is missing.
- Live operational numbers (status, amounts, due dates) are **not** taken from stale document text when structured data exists — see §10.

### Re-index / supersede

- New version: mark previous document not current; delete or tombstone old chunks; re-chunk and re-embed current version only for default search.
- Failed indexing leaves document retryable; do not claim full index until embeddings succeed.

---

## 10. Structured-data query approach for live project information

RAG answers “what did the SOW say?” Structured queries answer “what is true right now?”

### StructuredQueryService

Provides deterministic read models used by Dashboard, Copilot, and Reports:

| Query family | Examples |
| --- | --- |
| Project health | Status, health RAG, last updated |
| Tasks | Open, overdue, due this week, by priority |
| RAID | Critical open risks/issues |
| Milestones | Upcoming / missed |
| Commercial | PO totals by currency, outstanding invoices, pending with reason |
| Documents | Recent uploads, processing failures |
| Reports | Last N weekly/monthly summaries |

Implementation: parameterized SQL / Supabase queries with **mandatory ownership + project filters**. No free-form SQL from the LLM.

### Copilot integration

When the orchestrator detects an operational question, it calls StructuredQueryService tools and injects JSON/table facts into the prompt as **authoritative**. Document chunks supplement narrative context only.

### Dashboard

Dashboard widgets call the same aggregate endpoints — one source of truth, no duplicate “AI math.”

---

## 11. AI Copilot orchestration

### Goal

One conversational endpoint that ground answers in:

1. Structured DB facts  
2. Project-filtered RAG  
3. Both when needed  

### Orchestration pattern (modular, not agent framework sprawl)

```
User message
    → Classify intent (rules + light LLM): operational | document | mixed | out_of_scope
    → Gather context:
         - StructuredQueryService tools (as needed)
         - RagService (as needed)
    → Compose grounded prompt (facts + chunks + citations rules)
    → LLM response
    → Post-check: require citations for document claims; flag missing data
    → Return answer + sources + “missing information” list
```

### Hard rules (enforced in prompts + server logic)

- Do not invent status, dates, owners, amounts, or commitments.
- Distinguish **facts** (from DB/docs) vs **recommendations**.
- If data is missing or contradictory, say so.
- Mutations (create task, update invoice, etc.) require an explicit user confirmation step — Copilot may propose a draft change but commits only via the same approval APIs used by extraction review.

### Why not a heavy agent platform

One orchestrator module in FastAPI is enough for MVP question types; avoids LangChain/LlamaIndex lock-in and extra services. Libraries may be added later only if they reduce code without adding infrastructure.

### Implementation status (Phase 9)

- `StructuredQueryService` + rule-based `classify_intent` + `CopilotOrchestrator`
- APIs under `/api/copilot` (ask, conversations, suggestions)
- Chat UI with project / All Projects scope, history, suggestions, citations, missing-info
- Offline grounded template when OpenAI is unset; live chat model via `OPENAI_CHAT_MODEL` when configured
- Mutations return confirmation proposals only — never silent writes

---

## 12. Report generation and PDF approach

### Flow

1. User selects project(s), period (weekly/monthly), and options.
2. `ReportService` pulls **approved structured data** via StructuredQueryService.
3. Optional LLM drafts executive summary and commentary from those facts only; marks gaps explicitly.
4. User edits commentary in the UI.
5. Save `reports` row (JSON snapshot of inputs + final text).
6. Generate PDF with **ReportLab**; store in `generated-reports` bucket; return signed download URL.

### Report sections (aligned with product scope)

1. Project name and reporting period  
2. Executive summary  
3. Overall project health  
4. Key accomplishments  
5. Planned vs actual (when data exists)  
6. Milestone updates  
7. Open risks and issues  
8. Pending and overdue actions  
9. PO and invoice summary  
10. Decisions / escalations  
11. Priorities for next period  

### Why ReportLab

Server-side, deterministic PDF layout control without a headless browser. Fits Python monolith.

### Integrity

- Snapshot fact tables at generation time so historical reports do not silently change.
- Never fabricate missing metrics; render “Not recorded” / “Insufficient data.”

### Implementation status (Phase 10)

- Migration `20260316220000_reports.sql` — `reports` table + private `generated-reports` bucket/RLS
- `ReportService.assemble_fact_snapshot` from StructuredQueryService + tasks/RAID/process
- Template commentary with optional OpenAI draft; user edits before save; PDF regenerated on commentary update
- ReportLab A4 PDF: headings, tables with wrap, page footer with project/period/page number
- APIs: `/api/reports/generate`, list/get, commentary patch, signed download URL, direct PDF bytes
- Frontend Reports & MIS: project / type / period, history reopen, edit commentary, download

### UI design (Prompt 20)

See [`ui-design-brief.md`](./ui-design-brief.md): light PMO shell, navy accents, compact tables, shared empty/loading/error states, clear RAG indexing badges. Visual polish must not change approve-before-write or fact-grounded workflows.

---

## 13. Error handling and logging

### API errors

- Consistent JSON error shape: `code`, `message`, optional `details`.
- HTTP status: 400 validation, 401 unauthenticated, 403 forbidden (wrong owner), 404, 409 conflict, 422, 429 (OpenAI rate limits), 500.
- Document processing errors stored on the `documents` row (`error_message`, `error_code`) for UI visibility and retry.

### Pipeline resilience

- Idempotent retries for ingestion and embedding.
- Partial failure: e.g. extraction candidates saved even if embedding fails — status reflects remaining work.
- Timeouts and size limits on uploads and OCR.

### Logging

- Structured logs (JSON) with `request_id`, `user_id`, `project_id`, `document_id` where applicable.
- **Do not log** secrets, full document contents, or raw OCR dumps by default.
- Log OpenAI/API failures at warn/error with status codes, not prompt bodies containing confidential text in production if avoidable; prefer identifiers.

### Observability (MVP-light)

- FastAPI access logs + application logger.
- Health endpoint for Render.
- No mandatory APM/Kafka logging pipeline for MVP.

---

## 14. Security considerations

| Concern | Approach |
| --- | --- |
| Secrets | OpenAI key, Supabase service role only on Render env; `.env.example` without values |
| Auth | JWT validation on every protected route |
| Authorization | Project ownership checks + RLS |
| Storage | Private buckets; signed URLs; path namespacing |
| Uploads | Allowlist MIME/extensions; max size; never execute files |
| Prompt injection | Treat document text as untrusted data; separate system instructions; no automatic tool execution from doc content |
| Data integrity | Human approval before AI-written structured records |
| Privacy | Project isolation; avoid logging document bodies; sample docs for early testing |
| CORS | Allow only Vercel frontend origin(s) |
| Dependency hygiene | Pin versions; minimal third-party surface |

---

## 15. Cloud deployment architecture

```
[ Browser ]
     │
     ├─ static assets ──► Vercel (React/Vite build)
     │
     └─ HTTPS API ──────► Render Web Service (FastAPI / Uvicorn)
                               │
                               ├─ Supabase (Auth + Postgres + Storage + pgvector)
                               ├─ Groq API (chat: Copilot + report commentary)
                               └─ OpenAI API (embeddings / optional chat fallback)
```

### Environment configuration

| Variable (examples) | Where |
| --- | --- |
| `VITE_SUPABASE_URL`, `VITE_SUPABASE_ANON_KEY` | Vercel (public) |
| `VITE_API_BASE_URL` | Vercel |
| `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, `SUPABASE_JWT_SECRET` | Render |
| `GROQ_API_KEY`, `GROQ_CHAT_MODEL` (Copilot / report commentary) | Render |
| `OPENAI_API_KEY`, embedding/chat model names (RAG embeddings) | Render |
| `CORS_ORIGINS` | Render (production: Vercel origin(s) only) |
| `APP_ENV` | Render (`production` disables localhost CORS regex) |
| `MAX_UPLOAD_BYTES` | Render |

### Deployment notes

- Frontend: Vite production build → Vercel.
- Backend: Docker or native Python on Render; single instance acceptable for MVP.
- Database migrations: SQL files applied via Supabase CLI or SQL editor; versioned in repo.
- Long-running OCR/ingest: keep request async (accept + process) so Render HTTP timeouts do not kill large uploads mid-OCR; status polled from UI.

### Why not more cloud services

Vercel + Render + Supabase + OpenAI cover UI, API, data, files, auth, vectors, and LLM. Extra queues, containers, or AI gateways add cost and ops without MVP benefit.

---

## 16. Recommended folder structure

```
Build 101/
├── docs/
│   ├── problemStatement.md
│   ├── architecture.md          ← this document
│   ├── implementation-plan.md
│   ├── edge-case.md
│   ├── eval.md
│   ├── rag-research.md          ← Phase 8 RAG strategy
│   ├── rag-verification.md      ← chunk/embed verify instructions
│   └── ...                      ← future PRD, tasks, etc.
├── frontend/
│   ├── package.json
│   ├── vite.config.ts
│   ├── tailwind.config.js
│   ├── index.html
│   └── src/
│       ├── main.tsx
│       ├── App.tsx
│       ├── components/          # shadcn + shared UI
│       ├── features/            # dashboard, projects, tasks, ...
│       ├── lib/                 # supabase client, api client
│       ├── hooks/
│       ├── types/
│       └── styles/
├── backend/
│   ├── requirements.txt
│   ├── Dockerfile               # optional for Render
│   └── app/
│       ├── main.py
│       ├── api/
│       ├── core/
│       ├── models/
│       ├── services/
│       ├── pipelines/
│       └── db/
├── supabase/
│   └── migrations/              # schema + RLS + pgvector
├── .env.example
└── README.md
```

### Why this layout

- Clear split between UI and API while remaining one product repo.
- `pipelines/` keeps ingestion/RAG/report code out of thin HTTP routers.
- `supabase/migrations` makes schema and RLS reviewable and repeatable.
- `docs/` holds planning artifacts without mixing them into runtime code.

---

## Architecture summary

My PMO Workspace is a **modular monolith**: React on Vercel talks to FastAPI on Render; Supabase provides Auth, Postgres, Storage, and pgvector; OpenAI provides embeddings and LLM. Document knowledge flows through an ingestion → OCR/extract → approve → chunk/embed → retrieve path. Live PMO facts always come from structured SQL. The Copilot orchestrates both. Reports snapshot facts and emit PDFs via ReportLab. Security centers on JWT auth, ownership, RLS, private storage, and human approval before AI writes project records.
