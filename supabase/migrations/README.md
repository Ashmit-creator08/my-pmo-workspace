# Database migrations

SQL migrations for Supabase PostgreSQL live in this folder.

## Conventions

- Filename format: `YYYYMMDDHHMMSS_description.sql`
- One logical change per file when practical (schema, RLS, indexes, extensions)
- Apply with the Supabase CLI or SQL editor

## Phase 1

| File | Purpose |
| --- | --- |
| `20260316120000_init_profiles.sql` | `profiles`, `user_settings`, signup trigger, owner-only RLS |

## Phase 2

| File | Purpose |
| --- | --- |
| `20260316130000_projects.sql` | `projects` master data, indexes, owner-only RLS |

Apply Phase 1 before Phase 2 (`projects.owner_id` references `profiles.id`).

## Phase 3

| File | Purpose |
| --- | --- |
| `20260316140000_tasks_raid.sql` | `tasks`, `raid_items`, `milestones` + project-scoped RLS |

Apply Phase 2 before Phase 3 (`project_id` references `projects.id`).

## Phase 4

| File | Purpose |
| --- | --- |
| `20260316150000_process_records.sql` | `process_records` (SOP/gap/RCA/CAPA/improvement/lesson) + optional `linked_raid_id` |

Apply Phase 3 before Phase 4 if linking gaps/RCA to issues (`linked_raid_id` → `raid_items`).

## Phase 5

| File | Purpose |
| --- | --- |
| `20260316160000_commercial.sql` | `purchase_orders`, `invoices`, `invoice_status_history` + project-scoped RLS |

Apply Phase 2 before Phase 5 (`project_id` references `projects.id`). Invoice numbers are unique per project; invoices require a PO (`po_id` → `purchase_orders`).

## Phase 6

| File | Purpose |
| --- | --- |
| `20260316170000_documents.sql` | `documents`, `manual_updates`, `extraction_candidates`, private `project-documents` Storage bucket + policies |

Apply Phase 1–2 before Phase 6 (`owner_id` → `profiles`, `project_id` → `projects`). Storage path convention: `{user_id}/{project_id}/{document_id}/{filename}`.

## Phase 7

| File | Purpose |
| --- | --- |
| `20260316180000_extraction_phase7.sql` | Expand `extraction_candidates.entity_type` + `content_hash` for dedupe |

Apply Phase 6 before Phase 7.

### Apply in Supabase Dashboard

1. Open your project → **SQL Editor**
2. Paste the contents of `20260316120000_init_profiles.sql`
3. Run the script
4. Confirm tables under **Table Editor**: `profiles`, `user_settings`
5. Confirm RLS is enabled on both tables

### Apply with Supabase CLI (optional)

```bash
supabase login
supabase link --project-ref <your-project-ref>
supabase db push
```

## Production / full schema apply

For a **new** production Supabase project, prefer one of:

1. **SQL Editor one-shot:** run [`../APPLY_ALL_MIGRATIONS.sql`](../APPLY_ALL_MIGRATIONS.sql) once (includes pgvector, Storage buckets, reports, and `service_role` grants).
2. **Ordered files:** apply every `20260316*.sql` in this folder by filename order (through `20260316230000_backend_grants.sql`).
3. **CLI:** `supabase db push` after `supabase link`.

**Do not** re-run the full apply script on a database that already has production data without reviewing each statement — it is intended for empty/bootstrap projects.

### Post-migrate checklist

- Extension `vector` exists; `document_chunks.embedding` is `vector(1536)`.
- Buckets `project-documents` and `generated-reports` exist and are **not** public.
- Backend with `SUPABASE_SERVICE_ROLE_KEY` can `GET /api/health` with `database.reachable: true`.
- If `permission denied for table …`, run [`../GRANT_BACKEND_ACCESS.sql`](../GRANT_BACKEND_ACCESS.sql) or `20260316230000_backend_grants.sql`.

Auth site URL / redirect allow-list should be set to the Vercel production origin after frontend deploy (see [`docs/deployment-plan.md`](../../docs/deployment-plan.md)).

### Access policies (summary)

- Authenticated users can **select/insert/update only their own** `profiles` and `user_settings` rows (`auth.uid() = id` / `user_id`).
- Authenticated users can **CRUD only their own** `projects` rows (`auth.uid() = owner_id`).
- `tasks`, `raid_items`, `milestones`, `process_records`, `purchase_orders`, `invoices`, and `invoice_status_history` are accessible only when the parent project is owned (`projects.owner_id = auth.uid()`).
- `documents`, `manual_updates`, and `extraction_candidates` are owner-scoped (`owner_id = auth.uid()`), with project ownership checks on insert.
- Storage bucket `project-documents` is private; object paths are namespaced by `auth.uid()`.
- Backend service role bypasses RLS after JWT ownership checks (defense in depth).
