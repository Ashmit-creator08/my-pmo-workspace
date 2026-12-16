# Issues log — My PMO Workspace

**QA run:** 2026-12-16  
**Fix pass:** 2026-12-16 (Prompt 23)  
**Environment:** Local Windows · private Supabase project (ref omitted) · backend `http://127.0.0.1:8006` · frontend Vite (multi-port during session)  
**Tester:** Agent-assisted manual/API walkthrough after Supabase credentials + migrations + grants  

**Method notes**

- Sign-up UI exercised in browser (account `qa.walkthrough@example.com`).
- Authenticated CRUD for projects, tasks, RAID, process, PO/invoice, reports, settings, Copilot, and dashboard verified via **signed API calls** against the live backend + Supabase.
- Embedded Cursor browser could not call `127.0.0.1` API (`Failed to fetch`) even when host PowerShell succeeded — treated as a **test harness limitation**, not an end-user Windows browser defect, unless reproduced outside Cursor.
- Real file upload / extraction approve UI path was **not** completed with a binary upload in this run (documents/extractions APIs returned empty lists).

---

## Summary

| Category | Count | IDs |
| --- | --- | --- |
| Confirmed defects | 4 | ISS-001 … ISS-004 |
| External / configuration blockers | 3 | CFG-001 … CFG-003 |
| Improvements | 3 | IMP-001 … IMP-003 |
| Fixed | 7 | ISS-001…004, IMP-001…003 |
| Still open (external) | 1 | CFG-003 |

---

## Confirmed defects

### ISS-001 — Backend rejected Supabase access tokens (ES256)

| Field | Value |
| --- | --- |
| **Module** | Auth / all authenticated APIs |
| **Severity** | Critical |
| **Status** | Fixed (2026-12-16) |
| **Root cause** | Supabase issued ES256 JWTs; backend only verified HS256 with `SUPABASE_JWT_SECRET`. |
| **Steps to reproduce** | 1. Sign in via frontend (Supabase Auth). 2. Call any `/api/*` route with the Bearer access token. |
| **Expected** | Token accepted; APIs authorize the user. |
| **Actual** | `401 invalid_token`. Token header was `alg: ES256` (JWKS). |
| **Fix** | `app/core/security.py` verifies asymmetric tokens via Supabase JWKS and keeps HS256 legacy fallback; `leeway=120`. |
| **Regression** | `tests/test_auth.py::test_decode_accepts_es256_via_jwks` |

### ISS-002 — ES256 verification required missing `cryptography` package

| Field | Value |
| --- | --- |
| **Module** | Auth |
| **Severity** | Critical |
| **Status** | Fixed (2026-12-16) |
| **Root cause** | PyJWT ES256 path needs `cryptography`; it was not listed in requirements. |
| **Steps to reproduce** | Restart API without `cryptography`; call authenticated route with ES256 token. |
| **Expected** | Token verifies. |
| **Actual** | `401` · `ES256 requires 'cryptography' to be installed.` |
| **Fix** | `cryptography==44.0.2` in `backend/requirements.txt`. |
| **Regression** | `tests/test_auth.py::test_cryptography_available_for_es256` |

### ISS-003 — CORS fails when Vite runs on a non-listed localhost port

| Field | Value |
| --- | --- |
| **Module** | Frontend ↔ Backend (Dashboard and all modules) |
| **Severity** | High |
| **Status** | Fixed (2026-12-16) |
| **Root cause** | `CORSMiddleware` only allowed an explicit origin list; Vite often picks `5174+` when `5173` is busy. |
| **Steps to reproduce** | 1. Start Vite on e.g. `5177` while `CORS_ORIGINS` only lists `5173`. 2. Sign in. 3. Open Dashboard. |
| **Expected** | Dashboard loads. |
| **Actual** | UI shows **Dashboard unavailable / Failed to fetch**. |
| **Fix** | In `development`/`dev`/`local`, also allow `LOCALHOST_ORIGIN_REGEX` for any `localhost` / `127.0.0.1` port (`main.py` + `config.py`). Production still uses the explicit list only. |
| **Regression** | `tests/test_auth.py::test_dev_cors_allows_unlisted_localhost_port`, `test_prod_cors_rejects_unlisted_origin` |

### ISS-004 — Knowledge search returns HTTP 500 when OpenAI key is unset

| Field | Value |
| --- | --- |
| **Module** | Knowledge Hub |
| **Severity** | High |
| **Status** | Fixed (2026-12-16) |
| **Root cause** | `rag_service.retrieve` always called `embed_text(..., allow_mock=False)`; missing key raised `RuntimeError` → generic 500. |
| **Steps to reproduce** | 1. Ensure `OPENAI_API_KEY` empty. 2. `POST /api/knowledge/search` with a valid project. |
| **Expected** | Graceful response — not an unhandled 500. |
| **Actual** | `500 internal_error` · `RuntimeError: OPENAI_API_KEY is not configured…` |
| **Fix** | When OpenAI is unset and mock is not allowed, skip semantic embed and run **keyword-only** retrieval; return `200` with a clear message when empty. |
| **Regression** | `tests/test_knowledge.py::test_search_api_without_openai_does_not_500`, updated `test_search_api_with_memory` |

---

## External / configuration blockers

### CFG-001 — Supabase tables missing until migrations applied

| Field | Value |
| --- | --- |
| **Module** | Database / setup |
| **Severity** | Critical (blocker until applied) |
| **Status** | Resolved for this environment |
| **Resolution** | Ran `supabase/APPLY_ALL_MIGRATIONS.sql` in SQL Editor. |

### CFG-002 — `service_role` lacked table grants after migrations

| Field | Value |
| --- | --- |
| **Module** | Database / setup |
| **Severity** | Critical (blocker until applied) |
| **Status** | Resolved for this environment (code follow-up: IMP-002 Fixed) |
| **Resolution** | Ran `supabase/GRANT_BACKEND_ACCESS.sql`. Grants are now also in migration `20260316230000_backend_grants.sql` and folded into `APPLY_ALL_MIGRATIONS.sql`. |

### CFG-003 — OpenAI API key not configured

| Field | Value |
| --- | --- |
| **Module** | Knowledge Hub (live embeddings), Copilot (live LLM), indexing |
| **Severity** | High for live RAG quality; Medium for MVP with fallbacks |
| **Status** | Partially mitigated (2026-12-16) |
| **Impact** | Live **embeddings/indexing** still need `OPENAI_API_KEY`. Copilot + report commentary now use **Groq** when `GROQ_API_KEY` is set (chat-only). Search no longer 500s without OpenAI (ISS-004). |

---

## Improvements

### IMP-001 — Single canonical local ports + start script

| Field | Value |
| --- | --- |
| **Module** | Developer experience |
| **Severity** | Low |
| **Status** | Fixed (2026-12-16) |
| **Fix** | README documents **8000** + **5173**; `frontend` `npm run dev` uses `--port 5173 --strictPort`; `scripts/start-local.ps1` launches both. |

### IMP-002 — Migrations should include `GRANT` for `service_role` / `authenticated`

| Field | Value |
| --- | --- |
| **Module** | Database |
| **Severity** | Medium |
| **Status** | Fixed (2026-12-16) |
| **Fix** | Added `supabase/migrations/20260316230000_backend_grants.sql`; appended same grants to `APPLY_ALL_MIGRATIONS.sql`. |

### IMP-003 — Knowledge search should degrade without OpenAI

| Field | Value |
| --- | --- |
| **Module** | Knowledge Hub |
| **Severity** | Medium |
| **Status** | Fixed (2026-12-16) |
| **Fix** | Same as ISS-004 — keyword-only degradation instead of 500. |

---

## Module walkthrough results

| Module | Result | Notes |
| --- | --- | --- |
| Login / Sign up | Pass | Sign-up UI created session; login form works when configured. |
| Dashboard | Pass (API) | After data: `total:1`, `active:1`, task/RAID aggregates present. UI “Failed to fetch” under old ISS-003 / harness. |
| Projects | Pass | Create `201`, patch `200`, list `200`. |
| Tasks & RAID | Pass | Task + critical risk create/list OK. |
| Process Excellence | Pass | Lesson create/list OK. |
| PO & Invoices | Pass | PO + invoice create; summary by currency OK (no blending). |
| Data Upload | Partial | `GET /documents` empty OK; **binary upload + processing not exercised this run**. |
| Extraction review | Partial | `GET /extractions/candidates` empty OK; approve/reject UI not exercised without candidates. |
| Knowledge Hub | Fixed | Search no longer 500s without OpenAI (ISS-004). |
| AI PMO Copilot | Pass | Ask health → `200` with conversation (template/offline LLM path). |
| Reports & MIS | Pass | Weekly generate `201`; list `200`; PDF download OK. |
| Settings | Pass | `PATCH /api/me/settings` updated display name. |

---

## Screenshots / UI evidence

1. **Missing Supabase frontend env** (pre-credentials): alert “Supabase Auth is not configured”.  
2. **After sign-up, Dashboard Failed to fetch** (CORS / port): heading “Dashboard unavailable” — addressed by ISS-003 + IMP-001.

---

## Prompt 23 verification

- `pytest tests/test_auth.py tests/test_knowledge.py` → **22 passed** (2026-12-16).
- Remaining open item: **CFG-003** (supply `OPENAI_API_KEY` externally for live embeddings/LLM).
