-- Phase 8: document indexing status + match RPCs for hybrid retrieval

alter table public.documents
  add column if not exists indexing_status text not null default 'not_started'
    check (indexing_status in (
      'not_started',
      'indexing',
      'indexed',
      'failed',
      'skipped'
    ));

alter table public.documents
  add column if not exists indexing_error text;

alter table public.documents
  add column if not exists indexed_chunk_count integer not null default 0
    check (indexed_chunk_count >= 0);

alter table public.documents
  add column if not exists indexed_at timestamptz;

create index if not exists documents_indexing_status_idx
  on public.documents (project_id, indexing_status);

-- Semantic nearest-neighbour search (cosine distance via <=>).
create or replace function public.match_document_chunks(
  query_embedding vector(1536),
  match_project_id uuid,
  match_owner_id uuid,
  match_count integer default 20,
  filter_document_id uuid default null,
  current_only boolean default true
)
returns table (
  id uuid,
  document_id uuid,
  project_id uuid,
  owner_id uuid,
  chunk_index integer,
  content text,
  locator text,
  locator_extra jsonb,
  category text,
  original_filename text,
  is_current boolean,
  similarity double precision
)
language sql
stable
as $$
  select
    c.id,
    c.document_id,
    c.project_id,
    c.owner_id,
    c.chunk_index,
    c.content,
    c.locator,
    c.locator_extra,
    c.category,
    d.original_filename,
    d.is_current,
    (1 - (c.embedding <=> query_embedding))::double precision as similarity
  from public.document_chunks c
  inner join public.documents d on d.id = c.document_id
  where c.project_id = match_project_id
    and c.owner_id = match_owner_id
    and c.embedding is not null
    and (filter_document_id is null or c.document_id = filter_document_id)
    and (not current_only or d.is_current = true)
  order by c.embedding <=> query_embedding
  limit greatest(match_count, 1);
$$;

-- Keyword / full-text search for exact codes (PO, invoice, dates).
create or replace function public.keyword_document_chunks(
  query_text text,
  match_project_id uuid,
  match_owner_id uuid,
  match_count integer default 20,
  filter_document_id uuid default null,
  current_only boolean default true
)
returns table (
  id uuid,
  document_id uuid,
  project_id uuid,
  owner_id uuid,
  chunk_index integer,
  content text,
  locator text,
  locator_extra jsonb,
  category text,
  original_filename text,
  is_current boolean,
  rank double precision
)
language sql
stable
as $$
  select
    c.id,
    c.document_id,
    c.project_id,
    c.owner_id,
    c.chunk_index,
    c.content,
    c.locator,
    c.locator_extra,
    c.category,
    d.original_filename,
    d.is_current,
    ts_rank_cd(c.content_tsv, websearch_to_tsquery('english', query_text))::double precision
      as rank
  from public.document_chunks c
  inner join public.documents d on d.id = c.document_id
  where c.project_id = match_project_id
    and c.owner_id = match_owner_id
    and (filter_document_id is null or c.document_id = filter_document_id)
    and (not current_only or d.is_current = true)
    and (
      c.content_tsv @@ websearch_to_tsquery('english', query_text)
      or c.content ilike '%' || query_text || '%'
    )
  order by rank desc nulls last, c.chunk_index asc
  limit greatest(match_count, 1);
$$;

revoke all on function public.match_document_chunks(
  vector, uuid, uuid, integer, uuid, boolean
) from public;
revoke all on function public.keyword_document_chunks(
  text, uuid, uuid, integer, uuid, boolean
) from public;

grant execute on function public.match_document_chunks(
  vector, uuid, uuid, integer, uuid, boolean
) to service_role;
grant execute on function public.keyword_document_chunks(
  text, uuid, uuid, integer, uuid, boolean
) to service_role;
