-- Phase 4: process_records (SOP, gaps, RCA, CAPA, improvements, lessons)

create table if not exists public.process_records (
  id uuid primary key default gen_random_uuid(),
  project_id uuid not null references public.projects (id) on delete cascade,
  record_type text not null
    check (record_type in ('sop', 'gap', 'rca', 'capa', 'improvement', 'lesson')),
  title text not null,
  description text,
  owner_name text,
  priority text not null default 'medium'
    check (priority in ('low', 'medium', 'high', 'critical')),
  target_date date,
  status text not null default 'open'
    check (status in ('open', 'in_progress', 'closed')),
  notes text,
  document_reference text,
  linked_raid_id uuid references public.raid_items (id) on delete set null,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  constraint process_title_not_blank check (char_length(trim(title)) > 0)
);

create index if not exists process_project_id_idx
  on public.process_records (project_id);
create index if not exists process_type_idx
  on public.process_records (project_id, record_type);
create index if not exists process_status_idx
  on public.process_records (project_id, status);
create index if not exists process_priority_idx
  on public.process_records (project_id, priority);
create index if not exists process_linked_raid_idx
  on public.process_records (linked_raid_id);

alter table public.process_records enable row level security;

drop policy if exists "process_select_own" on public.process_records;
create policy "process_select_own"
  on public.process_records for select to authenticated
  using (
    exists (
      select 1 from public.projects p
      where p.id = process_records.project_id and p.owner_id = auth.uid()
    )
  );

drop policy if exists "process_insert_own" on public.process_records;
create policy "process_insert_own"
  on public.process_records for insert to authenticated
  with check (
    exists (
      select 1 from public.projects p
      where p.id = process_records.project_id and p.owner_id = auth.uid()
    )
  );

drop policy if exists "process_update_own" on public.process_records;
create policy "process_update_own"
  on public.process_records for update to authenticated
  using (
    exists (
      select 1 from public.projects p
      where p.id = process_records.project_id and p.owner_id = auth.uid()
    )
  )
  with check (
    exists (
      select 1 from public.projects p
      where p.id = process_records.project_id and p.owner_id = auth.uid()
    )
  );

drop policy if exists "process_delete_own" on public.process_records;
create policy "process_delete_own"
  on public.process_records for delete to authenticated
  using (
    exists (
      select 1 from public.projects p
      where p.id = process_records.project_id and p.owner_id = auth.uid()
    )
  );
