# RAG chunk & embedding verification

**Purpose:** Safely inspect chunks and embeddings after the chunking/embedding components run.  
**Related:** [`rag-research.md`](./rag-research.md), Phase 8 in [`implementation-plan.md`](./implementation-plan.md).

---

## What this verifies

| Check | Covered by script |
| --- | --- |
| Documents processed from sample fixtures | Yes |
| Chunk IDs + document IDs | Yes |
| Project ID + locator (page/section/sheet) | Yes |
| Readable chunk preview (truncated) | Yes |
| Embedding model name + vector dimensions | Yes |
| Whether an embedding exists per chunk | Yes |
| Optional truncated vector preview | `--show-vector-preview` |
| Never prints API keys | Yes (redacts secret-shaped strings) |
| Never dumps full document bodies | Yes (preview only) |

| Check | Not claimed by local script alone |
| --- | --- |
| Live OpenAI embeddings | Only if `OPENAI_API_KEY` is set |
| Rows written to Supabase `document_chunks` / pgvector | **Not** — local JSON store only |

---

## Prerequisites

From `backend/`:

```powershell
.\.venv\Scripts\python -m pip install -r requirements.txt
```

Optional for **live** embeddings (not required for structure verification):

1. Copy `backend/.env.example` → `backend/.env`
2. Set `OPENAI_API_KEY` (never commit it)
3. Confirm `OPENAI_EMBEDDING_MODEL=text-embedding-3-small`

Sample documents used:

| File | Role |
| --- | --- |
| `backend/tests/fixtures/samples/sow_alpha.txt` | Tiny SOW-like notes (single chunk) |
| `backend/tests/fixtures/samples/multi_section_alpha.txt` | Multi-page style headers (`page:1..3`) |

---

## How to run

```powershell
cd backend
.\.venv\Scripts\python scripts\verify_rag_chunks.py
.\.venv\Scripts\python scripts\verify_rag_chunks.py --show-vector-preview
# Fail instead of using mock embeddings:
.\.venv\Scripts\python scripts\verify_rag_chunks.py --require-openai
```

Output is printed to the console. A local index is also written to:

`backend/.rag_verify_store/index.json` (gitignored)

That file is for debugging only. It is **not** the production pgvector store.

---

## Components under test

| Module | Role |
| --- | --- |
| `app/pipelines/chunking.py` | Locator-first chunking, redaction, size/overlap |
| `app/pipelines/embed.py` | OpenAI embeddings or labeled `mock` vectors |
| `app/pipelines/local_index.py` | Extract → chunk → embed → local JSON |
| `scripts/verify_rag_chunks.py` | Safe console report |
| `supabase/migrations/20260316190000_pgvector_chunks.sql` | Schema for future live indexing |

---

## Verification report (run log)

**Run date:** 2026-03-16  
**Environment:** Local Windows; `backend/.env` **not** present → OpenAI key **not** configured.  
**Command:** `python scripts/verify_rag_chunks.py --show-vector-preview`

### Results

| Metric | Value | Notes |
| --- | --- | --- |
| Documents processed | **2** | `sow_alpha.txt`, `multi_section_alpha.txt` |
| Documents failed | **0** | Extraction + chunking succeeded |
| Chunks created | **4** | 1 + 3 (pages) |
| Failed chunks | **0** | Mock embeddings present for all |
| Embedding dimensions | **1536** | Matches `text-embedding-3-small` default |
| Embedding provider | **mock** | Not live OpenAI |
| Source references preserved | **YES** | `section:full_text`, `page:1`, `page:2`, `page:3` |

### Honesty / verdict

- **Chunking:** Verified against available sample documents.
- **Embeddings (structure):** Mock vectors of 1536 dims created and flagged `provider=mock`.
- **Live OpenAI embeddings:** **Not verified** (no API key in this environment).
- **Supabase pgvector indexing:** **Not verified** (migration added; script does not write to Postgres).

Do **not** treat this run as “production indexing complete.” Re-run with `--require-openai` after configuring secrets, then verify upserts into `document_chunks` via Knowledge Hub re-index after applying migrations.

### Phase 8 API verification (pytest)

Automated hybrid retrieval checks live in `backend/tests/test_knowledge.py` (in-memory store). Results logged in [`eval.md`](./eval.md) Phase 8 section. Live Supabase/OpenAI remain unproven until credentials are configured.

### PMO question retrieval quality (Prompt 17)

**Command:**

```powershell
cd backend
.\.venv\Scripts\python scripts\test_rag_pmo_questions.py
```

**Indexed samples (this run):** `minutes_alpha.txt`, `multi_section_alpha.txt`, `sow_alpha.txt` → 5 chunks.

**Summary:** 3 correct · 4 partially correct · 0 incorrect (mock embeddings).

| Question | Verdict | Key observation |
| --- | --- | --- |
| Scope of this project? | partial | `multi_section` `page:1` has “Scope” heading; no detailed scope body in fixtures; SOW dump often ranks first |
| Support hours documented? | partial | No fixture evidence; system still fills top-k with unrelated chunks (did not invent hours) |
| Agreed in latest meeting? | correct | Minutes decision “Defer CRM cutover” in top-k (weak rank under mock embeds) |
| Open action items in minutes? | correct | Minutes action present; SOW `Action:` lines compete for rank |
| Documented escalation process? | partial | No fixture evidence; unrelated top-k returned |
| Deliverables in the SOW? | partial | SOW chunks returned; fixtures have no Deliverables section |
| Milestone target date? | correct | **2026-09-15** in rank-1/2 with locators |

Full table, failure modes, and improvement recommendations: [`eval.md`](./eval.md) § “PMO question retrieval quality”.

**Strategy change:** None applied from this run. Recommendations are observational (score floor, category boost, richer fixtures, re-test with live OpenAI).

Sidecar output (gitignored): `backend/.rag_verify_store/pmo_question_results.txt`

---

## Re-verify after live credentials

1. Set `OPENAI_API_KEY` in `backend/.env`.
2. Run: `python scripts/verify_rag_chunks.py --require-openai --show-vector-preview`
3. Confirm summary shows `provider: openai` and dimensions `1536`.
4. Apply `20260316190000_pgvector_chunks.sql` in Supabase.
5. After the app indexing path writes to Postgres, confirm with SQL:

```sql
select document_id, chunk_index, locator,
       embedding is not null as has_embedding,
       embedding_dimensions
from document_chunks
order by document_id, chunk_index;
```

Update this section with a new dated run log when those steps succeed.
