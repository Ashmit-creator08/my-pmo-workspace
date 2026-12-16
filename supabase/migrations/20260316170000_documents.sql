-- Phase 6: documents, manual_updates, extraction_candidates + private storage

-- ---------------------------------------------------------------------------
-- documents
-- ---------------------------------------------------------------------------
create table if not exists public.documents (
  id uuid primary key default gen_random_uuid(),
  owner_id uuid not null references public.profiles (id) on delete cascade,
  project_id uuid not null references public.projects (id) on delete cascade,
  category text not null
    check (category in (
      'project_status',
      'meeting_minutes',
      'project_plan',
      'sow_contract',
      'brd_requirements',
      'risk_register',
      'financial_commercial',
      'invoice_po',
      'sop',
      'technical_document',
      'other'
    )),
  description text,
  original_filename text not null,
  content_type text not null,
  file_extension text not null,
  byte_size bigint not null check (byte_size >= 0),
  storage_bucket text not null default 'project-documents',
  storage_path text not null,
  source_kind text not null default 'upload'
    check (source_kind in ('upload', 'manual')),
  processing_status text not null default 'pending'
    check (processing_status in (
      'pending',
      'processing',
      'ready',
      'failed',
      'ready_partial'
    )),
  processing_message text,
  error_code text,
  error_message text,
  extracted_text text,
  extraction_unsupported_reason text,
  retry_count integer not null default 0 check (retry_count >= 0),
  is_current boolean not null default true,
  supersedes_id uuid references public.documents (id) on delete set null,
  processed_at timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  constraint documents_filename_not_blank check (char_length(trim(original_filename)) > 0),
  constraint documents_storage_path_not_blank check (char_length(trim(storage_path)) > 0)
);

create index if not exists documents_project_id_idx on public.documents (project_id);
create index if not exists documents_owner_id_idx on public.documents (owner_id);
create index if not exists documents_status_idx
  on public.documents (project_id, processing_status);
create index if not exists documents_created_at_idx
  on public.documents (project_id, created_at desc);

alter table public.documents enable row level security;

drop policy if exists "documents_select_own" on public.documents;
create policy "documents_select_own"
  on public.documents for select to authenticated
  using (owner_id = auth.uid());

drop policy if exists "documents_insert_own" on public.documents;
create policy "documents_insert_own"
  on public.documents for insert to authenticated
  with check (
    owner_id = auth.uid()
    and exists (
      select 1 from public.projects p
      where p.id = documents.project_id and p.owner_id = auth.uid()
    )
  );

drop policy if exists "documents_update_own" on public.documents;
create policy "documents_update_own"
  on public.documents for update to authenticated
  using (owner_id = auth.uid())
  with check (owner_id = auth.uid());

drop policy if exists "documents_delete_own" on public.documents;
create policy "documents_delete_own"
  on public.documents for delete to authenticated
  using (owner_id = auth.uid());

-- ---------------------------------------------------------------------------
-- manual_updates
-- ---------------------------------------------------------------------------
create table if not exists public.manual_updates (
  id uuid primary key default gen_random_uuid(),
  owner_id uuid not null references public.profiles (id) on delete cascade,
  project_id uuid not null references public.projects (id) on delete cascade,
  document_id uuid references public.documents (id) on delete set null,
  category text not null
    check (category in (
      'project_status',
      'meeting_minutes',
      'project_plan',
      'sow_contract',
      'brd_requirements',
      'risk_register',
      'financial_commercial',
      'invoice_po',
      'sop',
      'technical_document',
      'other'
    )),
  title text,
  body text not null,
  processing_status text not null default 'pending'
    check (processing_status in (
      'pending',
      'processing',
      'ready',
      'failed',
      'ready_partial'
    )),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  constraint manual_updates_body_not_blank check (char_length(trim(body)) > 0)
);

create index if not exists manual_updates_project_id_idx
  on public.manual_updates (project_id);
create index if not exists manual_updates_owner_id_idx
  on public.manual_updates (owner_id);

alter table public.manual_updates enable row level security;

drop policy if exists "manual_updates_select_own" on public.manual_updates;
create policy "manual_updates_select_own"
  on public.manual_updates for select to authenticated
  using (owner_id = auth.uid());

drop policy if exists "manual_updates_insert_own" on public.manual_updates;
create policy "manual_updates_insert_own"
  on public.manual_updates for insert to authenticated
  with check (
    owner_id = auth.uid()
    and exists (
      select 1 from public.projects p
      where p.id = manual_updates.project_id and p.owner_id = auth.uid()
    )
  );

drop policy if exists "manual_updates_update_own" on public.manual_updates;
create policy "manual_updates_update_own"
  on public.manual_updates for update to authenticated
  using (owner_id = auth.uid())
  with check (owner_id = auth.uid());

drop policy if exists "manual_updates_delete_own" on public.manual_updates;
create policy "manual_updates_delete_own"
  on public.manual_updates for delete to authenticated
  using (owner_id = auth.uid());

-- ---------------------------------------------------------------------------
-- extraction_candidates
-- ---------------------------------------------------------------------------
create table if not exists public.extraction_candidates (
  id uuid primary key default gen_random_uuid(),
  document_id uuid not null references public.documents (id) on delete cascade,
  project_id uuid not null references public.projects (id) on delete cascade,
  owner_id uuid not null references public.profiles (id) on delete cascade,
  entity_type text not null
    check (entity_type in (
      'task',
      'risk',
      'issue',
      'assumption',
      'dependency',
      'milestone',
      'decision',
      'action_item',
      'note',
      'commercial'
    )),
  title text not null,
  payload jsonb not null default '{}'::jsonb,
  source_locator text,
  confidence text,
  status text not null default 'pending'
    check (status in ('pending', 'approved', 'rejected', 'edited')),
  review_notes text,
  approved_entity_id uuid,
  approved_entity_table text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  reviewed_at timestamptz,
  constraint extraction_candidates_title_not_blank
    check (char_length(trim(title)) > 0)
);

create index if not exists extraction_candidates_document_id_idx
  on public.extraction_candidates (document_id);
create index if not exists extraction_candidates_project_status_idx
  on public.extraction_candidates (project_id, status);
create index if not exists extraction_candidates_owner_id_idx
  on public.extraction_candidates (owner_id);

alter table public.extraction_candidates enable row level security;

drop policy if exists "extraction_candidates_select_own" on public.extraction_candidates;
create policy "extraction_candidates_select_own"
  on public.extraction_candidates for select to authenticated
  using (owner_id = auth.uid());

drop policy if exists "extraction_candidates_insert_own" on public.extraction_candidates;
create policy "extraction_candidates_insert_own"
  on public.extraction_candidates for insert to authenticated
  with check (owner_id = auth.uid());

drop policy if exists "extraction_candidates_update_own" on public.extraction_candidates;
create policy "extraction_candidates_update_own"
  on public.extraction_candidates for update to authenticated
  using (owner_id = auth.uid())
  with check (owner_id = auth.uid());

drop policy if exists "extraction_candidates_delete_own" on public.extraction_candidates;
create policy "extraction_candidates_delete_own"
  on public.extraction_candidates for delete to authenticated
  using (owner_id = auth.uid());

-- ---------------------------------------------------------------------------
-- Private storage bucket (no public reads)
-- ---------------------------------------------------------------------------
insert into storage.buckets (id, name, public, file_size_limit)
values ('project-documents', 'project-documents', false, 20971520)
on conflict (id) do update
set public = excluded.public,
    file_size_limit = excluded.file_size_limit;

drop policy if exists "project_documents_select_own" on storage.objects;
create policy "project_documents_select_own"
  on storage.objects for select to authenticated
  using (
    bucket_id = 'project-documents'
    and (storage.foldername(name))[1] = auth.uid()::text
  );

drop policy if exists "project_documents_insert_own" on storage.objects;
create policy "project_documents_insert_own"
  on storage.objects for insert to authenticated
  with check (
    bucket_id = 'project-documents'
    and (storage.foldername(name))[1] = auth.uid()::text
  );

drop policy if exists "project_documents_update_own" on storage.objects;
create policy "project_documents_update_own"
  on storage.objects for update to authenticated
  using (
    bucket_id = 'project-documents'
    and (storage.foldername(name))[1] = auth.uid()::text
  )
  with check (
    bucket_id = 'project-documents'
    and (storage.foldername(name))[1] = auth.uid()::text
  );

drop policy if exists "project_documents_delete_own" on storage.objects;
create policy "project_documents_delete_own"
  on storage.objects for delete to authenticated
  using (
    bucket_id = 'project-documents'
    and (storage.foldername(name))[1] = auth.uid()::text
  );
