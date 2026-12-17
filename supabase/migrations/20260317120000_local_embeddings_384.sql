-- Switch document chunk embeddings from OpenAI 1536-d to local bge-small 384-d.
-- Existing vectors are incompatible; clear chunks so documents can be reindexed.

drop function if exists public.match_document_chunks(
  vector, uuid, uuid, integer, uuid, boolean
);

-- Drop any IVFFlat / HNSW indexes that depend on embedding dimension.
drop index if exists public.document_chunks_embedding_idx;
drop index if exists public.document_chunks_embedding_ivfflat_idx;
drop index if exists public.document_chunks_embedding_hnsw_idx;

truncate table public.document_chunks;

alter table public.document_chunks
  alter column embedding type vector(384);

-- Mark previously indexed docs as needing a fresh embed pass.
update public.documents
set
  indexing_status = 'not_started',
  indexing_error = 'Reindex required after embedding dimension change (1536 → 384)',
  indexed_chunk_count = 0,
  indexed_at = null
where indexing_status in ('indexed', 'failed', 'indexing', 'skipped');

create or replace function public.match_document_chunks(
  query_embedding vector(384),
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

revoke all on function public.match_document_chunks(
  vector, uuid, uuid, integer, uuid, boolean
) from public;

grant execute on function public.match_document_chunks(
  vector, uuid, uuid, integer, uuid, boolean
) to service_role;
