-- Phase 7: expand extraction candidate entity types for richer review

alter table public.extraction_candidates
  drop constraint if exists extraction_candidates_entity_type_check;

alter table public.extraction_candidates
  add constraint extraction_candidates_entity_type_check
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
    'commercial',
    'invoice',
    'project_update',
    'process_observation'
  ));

-- Optional content hash for duplicate suppression across reprocesses
alter table public.extraction_candidates
  add column if not exists content_hash text;

create index if not exists extraction_candidates_content_hash_idx
  on public.extraction_candidates (project_id, content_hash)
  where content_hash is not null;
