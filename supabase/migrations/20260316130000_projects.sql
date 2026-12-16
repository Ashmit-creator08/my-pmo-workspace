-- Phase 2: projects table with owner-only RLS

create table if not exists public.projects (
  id uuid primary key default gen_random_uuid(),
  owner_id uuid not null references public.profiles (id) on delete cascade,
  name text not null,
  client text,
  description text,
  objectives text,
  scope text,
  project_manager text,
  start_date date,
  end_date date,
  status text not null default 'planning'
    check (status in ('planning', 'active', 'on_hold', 'completed', 'cancelled')),
  health text not null default 'not_assessed'
    check (health in ('red', 'amber', 'green', 'not_assessed')),
  category text,
  stakeholders text,
  notes text,
  archived_at timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  constraint projects_name_not_blank check (char_length(trim(name)) > 0)
);

create index if not exists projects_owner_id_idx on public.projects (owner_id);
create index if not exists projects_owner_status_idx on public.projects (owner_id, status);
create index if not exists projects_owner_health_idx on public.projects (owner_id, health);
create index if not exists projects_owner_archived_idx on public.projects (owner_id, archived_at);
create index if not exists projects_name_idx on public.projects (name);

alter table public.projects enable row level security;

drop policy if exists "projects_select_own" on public.projects;
create policy "projects_select_own"
  on public.projects
  for select
  to authenticated
  using (auth.uid() = owner_id);

drop policy if exists "projects_insert_own" on public.projects;
create policy "projects_insert_own"
  on public.projects
  for insert
  to authenticated
  with check (auth.uid() = owner_id);

drop policy if exists "projects_update_own" on public.projects;
create policy "projects_update_own"
  on public.projects
  for update
  to authenticated
  using (auth.uid() = owner_id)
  with check (auth.uid() = owner_id);

drop policy if exists "projects_delete_own" on public.projects;
create policy "projects_delete_own"
  on public.projects
  for delete
  to authenticated
  using (auth.uid() = owner_id);
