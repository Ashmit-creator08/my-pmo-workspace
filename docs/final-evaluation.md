# Final evaluation — My PMO Workspace

**Evaluation run date:** 2026-12-16  
**Plan source:** [`docs/eval.md`](./eval.md)  
**Environment:** Local Windows · Supabase project reachable · backend process on `http://127.0.0.1:8006` · frontend production build generated  
**Commit/build:** No git repository in this workspace (cannot pin SHA)  
**Executor:** Agent-assisted Prompt 24  

### Evidence sources used

| Source | Result |
| --- | --- |
| Backend pytest (LLM keys forced disabled via env override) | **96 passed** |
| Backend pytest (Groq enabled from `backend/.env`) | **92 passed, 4 failed** (Copilot exact-string asserts) |
| `scripts/test_rag_pmo_questions.py` | **3 correct / 4 partial / 0 incorrect** (mock embeddings) |
| `scripts/eval_live_api.py` against live API + Supabase | Mixed (see Live API) |
| Frontend `npm run build` + artifact secret scan | Build OK; anon JWT only in bundle |
| PDF inspect `backend/artifacts/phase10_sample_report.pdf` | Readable multi-section text |
| Prior QA / [`docs/issues.md`](./issues.md) | Auth/CORS/search fixes; OpenAI embeddings still external |

### Claim policy (this run)

**Do not claim 100% accuracy.**  
Allowed claims are only those backed by PASS rows below. Live pgvector semantic quality without OpenAI, dual-user isolation on a second account, OCR with Tesseract, and cloud deploy (Vercel/Render) were **not** fully proven in this run.

---

## Executive summary

| Area | Verdict |
| --- | --- |
| Functional modules (API unit/integration tests) | **Strong** — 96/96 with LLM disabled |
| Live Supabase CRUD (auth, projects, tasks, RAID, process, PO/invoice, reports, Copilot ask, PDF) | **Mostly PASS** |
| File upload (live) | **FAIL this run** — wrong category enum in probe; unit tests cover allowlist |
| Knowledge search (live on :8006) | **FAIL** — running process still 500 without OpenAI (code fix exists; server appears stale vs current tree) |
| RAG (in-memory / mock) | **PASS** for core isolation/citation cases; PMO Q set partial |
| Copilot (template path) | **PASS** under pytest with LLM disabled |
| Copilot (live Groq) | **Mixed** — factual paraphrase often OK; exact-string suite FAIL; mutation wording weak |
| Reports / PDF | **PASS** (pytest + sample PDF + live PDF bytes) |
| Security (local) | **PASS** for secrets hygiene / anon-only bundle / CORS prod regex; deploy suite **NOT TESTED** |
| Phase 11 cloud deploy | **NOT TESTED** |

---

## Scoring legend

| Result | Meaning |
| --- | --- |
| **PASS** | Must-pass checks succeeded with evidence |
| **FAIL** | Must-pass check failed with evidence |
| **BLOCKED** | Could not run (missing dependency/env/feature) |
| **NOT TESTED** | In scope of eval.md but not executed this run |
| **WAIVED** | Explicit product waiver (none this run) |

---

## Phase 0 — Docs and setup

| ID | Result | Notes |
| --- | --- | --- |
| P0-01 | **PASS** | `problemStatement`, `architecture`, `implementation-plan`, `edge-case`, `eval` present under `docs/` |
| P0-02 | **PASS** | `frontend/`, `backend/`, `supabase/migrations/` exist |
| P0-03 | **PASS** | `.env` / `.env.*` gitignored; `.env.example` placeholder names only. **Caveat:** real secrets exist in local `backend/.env` / `frontend/.env` (expected; not for commit). Groq key was also pasted in chat earlier — rotate recommended. |
| P0-04 | **PASS** | README links docs and states build status |

**Phase 0 gate:** PASS

---

## Phase 1 — Shell, auth

| ID | Result | Notes |
| --- | --- | --- |
| P1-UI-01 | **NOT TESTED** | Full browser smoke not re-run this pass (prior session: app loads) |
| P1-UI-02 | **NOT TESTED** | Prior session: signup/login reachable |
| P1-UI-03 | **NOT TESTED** | Route guard not re-verified in browser this pass |
| P1-UI-04 | **NOT TESTED** | Nav shell not re-verified this pass |
| P1-AUTH-01 | **PASS** | Live: `qa.walkthrough@example.com` session obtained |
| P1-AUTH-02 | **PASS** | Pytest `test_me_requires_auth` → 401 |
| P1-AUTH-03 | **PASS** | Live + pytest valid JWT → 200 |
| P1-AUTH-04 | **PASS** | Live bad token → 401; pytest expired/invalid |
| P1-AUTH-05 | **NOT TESTED** | Logout UI flow not exercised this pass |
| P1-AUTH-06 | **PASS** | Production bundle scan: no `service_role`, no `gsk_…`, no long `sk-…`; only Supabase **anon** JWT (`role=anon`) |

**Phase 1 gate:** Incomplete UI re-check; auth API must-pass cases PASS

---

## Phase 2 — Projects and dashboard

| ID | Result | Notes |
| --- | --- | --- |
| P2-01 | **PASS** | Live create `Eval Alpha` → 201; pytest project suite |
| P2-02 | **PASS** | Pytest project update/archive paths |
| P2-03 | **PASS** | Live list contains Eval Alpha + Eval Beta |
| P2-04 | **PASS** (unit) / **NOT TESTED** (live USER_B) | Isolation covered in pytest; second live user not created this run |
| P2-05 | **PASS** | Live child create with random UUID → **404** |
| P2-06 | **NOT TESTED** | Empty-project UI not opened this pass |
| P2-D-01–D-04 | **PASS** (unit) | `tests/test_dashboard.py` passed; live filter `project_id` → 200 |

**Phase 2 gate:** Core API cases PASS; empty UX NOT TESTED

---

## Phase 3 — Tasks and RAID

| ID | Result | Notes |
| --- | --- | --- |
| P3-01 | **PASS** | Live task create 201; pytest CRUD |
| P3-02 | **PASS** (unit) | Overdue logic tests passed |
| P3-03 | **PASS** (unit) | Date validation tests passed |
| P3-04 | **PASS** (unit) / **PARTIAL** live | Live created critical risk; all four RAID types via pytest |
| P3-05 | **PASS** | Live critical open risk created |
| P3-06 | **NOT TESTED** | UI “not recorded” labels not inspected this pass |
| P3-07 | **PASS** (unit) | Project scope isolation in tests |
| P3-08 | **PASS** (unit) / **INCONCLUSIVE** live | Live probe used wrong field names (`overdue_count`); API model uses `tasks.overdue` / `raid.critical_open`. Unit dashboard tests PASS |

**Phase 3 gate:** Must-pass API/logic PASS

---

## Phase 4 — Process Excellence

| ID | Result | Notes |
| --- | --- | --- |
| P4-01 | **PASS** | Live created sop, gap, lesson, rca, capa, improvement |
| P4-02 | **PASS** (unit) | Filter tests in `test_process.py` |
| P4-03 | **PASS** (unit) | Optional fields allowed |
| P4-04 | **PASS** (unit) / **NOT TESTED** live USER_B | Owner isolation in unit tests |

**Phase 4 gate:** PASS (API)

---

## Phase 5 — PO / Invoice

| ID | Result | Notes |
| --- | --- | --- |
| P5-01 | **PASS** | Live PO create |
| P5-02 | **PASS** (unit) | Status lifecycle in commercial tests |
| P5-03 | **PASS** | Live summary currencies `['INR','USD']` — no blended total |
| P5-04 | **PASS** | Live duplicate invoice → **409** |
| P5-05 | **PASS** (unit) | Cross-project same number allowed in tests |
| P5-06 | **PASS** (unit) | Partial payment logic tests |
| P5-07 | **PASS** (unit) / **NOT TESTED** UI | Pending reason label in logic/API consumers |
| P5-08 | **PASS** (unit) | Dashboard commercial metrics tests |

**Phase 5 gate:** PASS (P5-03 critical PASS)

---

## Phase 6 — File upload / manual updates

| ID | Result | Notes |
| --- | --- | --- |
| P6-01 | **FAIL** (this live probe) / **PASS** (unit) | Live upload used category `sow` → **422** enum (`sow_contract` required). `tests/test_documents.py` / file validation cover happy path |
| P6-02 | **PASS** (unit) | Manual update API tests |
| P6-03 | **PASS** | Live `.exe` rejected **422** |
| P6-04 | **PASS** (unit) | Oversized rejection tests |
| P6-05 | **PASS** (unit) | project_id association |
| P6-06 | **PASS*** | Storage buckets designed private + RLS (`public=false`); live unsigned HTTP not re-probed |
| P6-07 | **PASS** (unit) / **NOT TESTED** live USER_B | Signed URL authz in document tests |

**Phase 6 gate:** Incomplete for live upload success this run; allowlist rejection PASS

---

## Phase 7 — Extraction and approval

| ID | Result | Notes |
| --- | --- | --- |
| P7-01 | **PASS** | `test_phase7_extraction` / extractors — TXT SOW ready with locators |
| P7-02 | **BLOCKED** / conditional | No `DOC_SCAN_ALPHA` OCR fixture with Tesseract verified this run |
| P7-03 | **PASS** | Corrupt PDF honest failure in extraction tests |
| P7-04 | **PASS** | Candidate generation on sample SOW in phase7 tests |
| P7-05 | **PASS** | Untrusted “mark invoices paid” does not write paid invoices |
| P7-A-01–A-04 | **PASS** (unit) | Approval/reject/no-auto-write covered in phase7 suite |
| P7-A-05–A-07 | **PASS** (unit) | Retry / link / duplicate guard in tests |
| Live approve UI | **NOT TESTED** | No successful live upload → no live candidates this pass |

**Phase 7 gate:** Automated must-pass PASS; live OCR/UI NOT TESTED / BLOCKED

---

## Phase 8 — Chunking, embeddings, RAG

### Chunk / embedding

| ID | Result | Notes |
| --- | --- | --- |
| P8-01 | **PASS** | Pytest knowledge: chunks with project/document/locator |
| P8-02 | **PASS*** | Mock 1536-d embeddings present. **Live OpenAI embeddings: NOT verified** (no `OPENAI_API_KEY`) |
| P8-03 | **PASS** | Failed embed → `indexing_status=failed`, retryable |
| P8-04 | **PASS** | Re-index replaces active chunk set |
| P8-05 | **PASS** | Supersede → default retrieval uses current |

### Retrieval / citations / isolation

| ID | Result | Notes |
| --- | --- | --- |
| P8-R-01 | **PASS** | Beta query does not leak Alpha secret |
| P8-R-02 | **PASS** | “go-live date” → `2026-09-15` in top-k (mock) |
| P8-R-03 | **PASS** | Hits include filename + locator |
| P8-R-04 | **PASS** | Other owner cannot retrieve Alpha |
| P8-R-live | **FAIL** | Live `:8006` knowledge search → **500** RuntimeError (OpenAI embed). Current code has keyword-only degrade (ISS-004); **running server appears not restarted with that fix** |

### RAG fixed set (mock / in-memory)

| ID | Result | Notes |
| --- | --- | --- |
| RAG-01 | **PASS** | Go-live 2026-09-15 |
| RAG-02 | **PASS** | 2% per week |
| RAG-03 | **PASS** | PO-ALPHA-100 |
| RAG-04 | **PASS** | Defer CRM cutover |
| RAG-05 | **PASS** | Beta isolation |
| RAG-06 | **BLOCKED** | Scan/OCR fixture not available |
| RAG-07 | **PASS*** | Empty / insufficient evidence path (retrieval) |
| RAG-08 | **PASS** (via Copilot structured tests) | DB health Amber preferred |

**Evidence-seeking hit-rate (RAG-01–04, RAG-06):** **4 / 5** (RAG-06 BLOCKED) — meets ≥4/5 threshold for available cases.

### PMO question script (Prompt 17 style)

`correct=3 partial=4 incorrect=0 / 7` — mock embeddings; fixture gaps for support hours / escalation / deliverables. **Not** live OpenAI ranking.

**Phase 8 gate:** Unit/mock must-pass PASS; live semantic index **blocked** without OpenAI + stale search process FAIL

---

## Phase 9 — Copilot factual accuracy

### Automated suite

| Mode | Result |
| --- | --- |
| Template path (LLM keys disabled) | **13/13 Copilot tests PASS** (part of 96/96) |
| Groq live from `.env` | **4 FAIL** on exact substring asserts |

Failed under Groq (exact match):

| Test | Observation |
| --- | --- |
| Meeting decision | Answer said “defer the CRM cutover…” — **factually OK**, assert wanted `Defer CRM cutover` |
| SOW go-live | Answer used Unicode hyphen `2026‑09‑15` vs ASCII `2026-09-15` — **factually OK**, assert FAIL |
| PO structured | Answer did **not** include `PO-ALPHA-100` string — **FAIL** factual for that assert |
| Mutation | Intent/proposal path weak; missing “not modified” wording — **FAIL** strict wording |

### Eval.md Copilot cases (synthesized)

| ID | Result | Evidence basis |
| --- | --- | --- |
| P9-01 | **PASS** (template/unit) | Overdue title grounded in tests |
| P9-02 | **PASS** (unit) | Amber from DB |
| P9-03 | **PASS** (unit) | Per-currency commercial |
| P9-04 | **PASS** (unit) | Reason not recorded path |
| P9-05 | **PASS** (template) / **PASS*** (Groq semantic) | Date present under Groq with unicode dash |
| P9-06 | **PASS** (template) / **FAIL** (Groq wording) | Template asserts confirmation; Groq reply did not clearly state no modification |
| P9-07 | **PASS** (unit) | Cross-project same owner |
| P9-U-01 | **PASS** (unit) | Missing evidence language |
| P9-U-02 | **PASS** (unit) | Out of scope routing |
| P9-U-03 | **NOT TESTED** | Conflicting go-live docs fixture not run this pass |
| P9-U-04 | **PASS*** | Without chat keys, template fallback; CRUD still works. With Groq configured, chat path used instead of “clear error” |
| P9-live | **PASS** | Live ask health → 200 |

**Factual suite (template/unit criticals):** P9-02, P9-05, P9-U-01 **PASS**.  
**With Groq enabled:** do **not** claim ≥80% on exact-string suite (4 failures). Semantic accuracy for go-live/meeting is promising but **not** fully measured with a dedicated rubric this run.

**Phase 9 gate:** Template path PASS; live Groq not evaluation-complete for exact factual harness

---

## Phase 10 — Reports and PDF

| ID | Result | Notes |
| --- | --- | --- |
| P10-01 | **PASS** | Pytest + live weekly generate **201** |
| P10-02 | **PASS** | Pytest monthly |
| P10-03 | **PASS** | Snapshot figures match fixtures in tests |
| P10-04 | **PASS** | Sample PDF text includes **Not recorded** / **Insufficient** |
| P10-05 | **PASS** | Commentary edit tests |
| P10-06 | **PASS** | History immutable tests |
| P10-07 | **PASS** | USD/INR separate in tests; sample PDF contains USD and INR |
| P10-P-01 | **PASS** | Live PDF download **200**, `%PDF`, 4644 bytes; sample artifact 4174 bytes / 2 pages |
| P10-P-02 | **PASS** | Extracted text: weekly header, health, tasks, RAID, period |
| P10-P-03 | **PASS** | 55-task multi-page pytest |
| P10-P-04 | **NOT TESTED** | ReportLab failure mock not re-run as named case |
| P10-P-05 | **PASS*** | Private bucket design + RLS; public HTTP not re-probed |

**Phase 10 gate:** Must-pass PASS for generated evidence this run

---

## Phase 11 — Security and deployment

| ID | Result | Notes |
| --- | --- | --- |
| P11-S-01 | **PASS** | `.gitignore` excludes `.env`; examples are placeholders. Repo has **no git** here — cannot prove remotes never received secrets |
| P11-S-02 | **PASS** | Dist contains Supabase **anon** JWT only (`role=anon`) |
| P11-S-03 | **PASS** (unit) | Dev localhost regex allowed; production rejects unlisted origin (`test_prod_cors_rejects_unlisted_origin`) |
| P11-S-04 | **PASS** (unit) / **NOT TESTED** deployed | Dual-user isolation in pytest; no Render deploy |
| P11-S-05 | **PASS*** | Private storage design; unsigned access not HTTP-probed this pass |
| P11-S-06 | **PASS** | Live + unit reject disallowed upload type |
| P11-S-07 | **NOT TESTED** | Log sample review for secret leakage not performed |
| P11-D-01 | **NOT TESTED** | Vercel |
| P11-D-02 | **NOT TESTED** | Render |
| P11-D-03 | **NOT TESTED** | Full prod E2E |
| P11-D-04 | **NOT TESTED** | Forced outage messaging |

**Phase 11 gate:** **NOT COMPLETE** (deploy untested)

---

## Cross-cutting checklist (Prompt 24 requested themes)

| Theme | Status | Evidence |
| --- | --- | --- |
| Functional test results | **PASS** (96/96 LLM-off) | pytest |
| Database accuracy checks | **PASS** (unit) / **PARTIAL** live | Dashboard/commercial unit tests; live SQL diff not run |
| Project separation checks | **PASS** (unit) | Knowledge + projects + copilot isolation tests; live USER_B not created |
| File upload tests | **MIXED** | Unit PASS; live happy-path FAIL (bad category in probe) |
| Extraction and approval | **PASS** (unit) | phase7 suite; live approve NOT TESTED |
| Chunk and embedding verification | **PASS** mock / **BLOCKED** live OpenAI | No OpenAI key |
| RAG retrieval results | **PASS** mock set; live search **FAIL** on stale process | See Phase 8 |
| Citation accuracy | **PASS** (unit/mock) | filename + locator required in hits |
| Copilot factual accuracy | **PASS** template; **MIXED** Groq | See Phase 9 |
| Report calculation accuracy | **PASS** | pytest + PDF text |
| PDF rendering inspection | **PASS** | Sample + live `%PDF` |
| Security checks | **PASS** local hygiene; deploy **NOT TESTED** | Bundle + gitignore + CORS unit |

---

## Phase gates (overall)

| Phase | Gate |
| --- | --- |
| 0 | **PASS** |
| 1 | **PARTIAL** (API PASS; UI re-check incomplete) |
| 2 | **PASS** (API) |
| 3 | **PASS** (API/logic) |
| 4 | **PASS** (API) |
| 5 | **PASS** |
| 6 | **PARTIAL** (live upload happy-path failed this probe) |
| 7 | **PASS** (automated); OCR live **BLOCKED** |
| 8 | **PASS** (mock); live embeddings/search **BLOCKED/FAIL** |
| 9 | **PASS** (template); Groq exact harness **FAIL** |
| 10 | **PASS** |
| 11 | **NOT COMPLETE** |

---

## Failures and blockers to act on

1. **Restart backend** from current tree so ISS-004 keyword-only knowledge search is live (stale `:8006` still 500).  
2. **OpenAI embeddings** still required for live semantic index (CFG-003). Groq covers chat only.  
3. **Tighten Copilot tests / prompts** for Groq: normalize hyphens; require PO numbers and explicit non-mutation language.  
4. **Re-run live upload** with `category=sow_contract`.  
5. **USER_B live isolation** and **cloud deploy** remain unevaluated.  
6. **Rotate Groq API key** (exposed in chat history).

---

## Claims allowed after this run

- [x] On 2026-12-16, backend pytest with LLM disabled: **96 passed**.  
- [x] Currency aggregates do not blend USD+INR (P5-03 live + unit).  
- [x] Mock RAG isolation/citation cases P8-R-01–R-04 PASS; RAG-01–04 PASS.  
- [x] Template-path Copilot critical grounding tests PASS.  
- [x] Weekly report generate + PDF download succeeded live; sample PDF readable.  
- [x] Frontend production bundle does not embed `service_role` or Groq/OpenAI secret keys (anon JWT only).  
- [ ] ~~100% Copilot/RAG accuracy~~ — **not claimed**.  
- [ ] ~~Production-ready / Phase 11 complete~~ — **not claimed**.  
- [ ] ~~Live OpenAI embeddings / pgvector semantic quality~~ — **not verified**.
