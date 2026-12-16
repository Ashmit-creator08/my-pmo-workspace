-- Phase 8 prep: pgvector + document_chunks
-- Apply in Supabase before live RAG indexing. Verification script uses a
-- local JSON store and does not write here until the app indexing path is wired.

create extension if not exists vector;

create table if not exists public.document_chunks (
  id uuid primary key default gen_random_uuid(),
  owner_id uuid not null references public.profiles (id) on delete cascade,
  project_id uuid not null references public.projects (id) on delete cascade,
  document_id uuid not null references public.documents (id) on delete cascade,
  chunk_index integer not null check (chunk_index >= 0),
  content text not null,
  locator text not null,
  locator_extra jsonb not null default '{}'::jsonb,
  category text,
  embedding vector(1536),
  embedding_model text,
  embedding_dimensions integer,
  content_tsv tsvector generated always as (
    to_tsvector('english', coalesce(content, ''))
  ) stored,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  constraint document_chunks_content_not_blank check (char_length(trim(content)) > 0),
  constraint document_chunks_locator_not_blank check (char_length(trim(locator)) > 0),
  constraint document_chunks_unique_doc_index unique (document_id, chunk_index)
);

create index if not exists document_chunks_project_id_idx
  on public.document_chunks (project_id);
create index if not exists document_chunks_document_id_idx
  on public.document_chunks (document_id);
create index if not exists document_chunks_owner_id_idx
  on public.document_chunks (owner_id);
create index if not exists document_chunks_content_tsv_idx
  on public.document_chunks using gin (content_tsv);

-- Cosine distance index; for MVP corpora HNSW is fine once rows exist.
create index if not exists document_chunks_embedding_hnsw_idx
  on public.document_chunks
  using hnsw (embedding vector_cosine_ops);

alter table public.document_chunks enable row level security;

drop policy if exists "document_chunks_select_own" on public.document_chunks;
create policy "document_chunks_select_own"
  on public.document_chunks for select to authenticated
  using (owner_id = auth.uid());

drop policy if exists "document_chunks_insert_own" on public.document_chunks;
create policy "document_chunks_insert_own"
  on public.document_chunks for insert to authenticated
  with check (
    owner_id = auth.uid()
    and exists (
      select 1 from public.projects p
      where p.id = document_chunks.project_id and p.owner_id = auth.uid()
    )
  );

drop policy if exists "document_chunks_update_own" on public.document_chunks;
create policy "document_chunks_update_own"
  on public.document_chunks for update to authenticated
  using (owner_id = auth.uid())
  with check (owner_id = auth.uid());

drop policy if exists "document_chunks_delete_own" on public.document_chunks;
create policy "document_chunks_delete_own"
  on public.document_chunks for delete to authenticated
  using (owner_id = auth.uid());
