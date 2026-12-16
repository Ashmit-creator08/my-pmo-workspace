-- Phase 3: tasks, raid_items, milestones with project-scoped RLS

-- ---------------------------------------------------------------------------
-- tasks
-- ---------------------------------------------------------------------------
create table if not exists public.tasks (
  id uuid primary key default gen_random_uuid(),
  project_id uuid not null references public.projects (id) on delete cascade,
  title text not null,
  description text,
  owner_name text,
  priority text not null default 'medium'
    check (priority in ('low', 'medium', 'high', 'critical')),
  status text not null default 'todo'
    check (status in ('todo', 'in_progress', 'blocked', 'done', 'cancelled')),
  start_date date,
  due_date date,
  completion_date date,
  notes text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  constraint tasks_title_not_blank check (char_length(trim(title)) > 0)
);

create index if not exists tasks_project_id_idx on public.tasks (project_id);
create index if not exists tasks_status_idx on public.tasks (project_id, status);
create index if not exists tasks_due_date_idx on public.tasks (project_id, due_date);
create index if not exists tasks_priority_idx on public.tasks (project_id, priority);

alter table public.tasks enable row level security;

drop policy if exists "tasks_select_own" on public.tasks;
create policy "tasks_select_own"
  on public.tasks for select to authenticated
  using (
    exists (
      select 1 from public.projects p
      where p.id = tasks.project_id and p.owner_id = auth.uid()
    )
  );

drop policy if exists "tasks_insert_own" on public.tasks;
create policy "tasks_insert_own"
  on public.tasks for insert to authenticated
  with check (
    exists (
      select 1 from public.projects p
      where p.id = tasks.project_id and p.owner_id = auth.uid()
    )
  );

drop policy if exists "tasks_update_own" on public.tasks;
create policy "tasks_update_own"
  on public.tasks for update to authenticated
  using (
    exists (
      select 1 from public.projects p
      where p.id = tasks.project_id and p.owner_id = auth.uid()
    )
  )
  with check (
    exists (
      select 1 from public.projects p
      where p.id = tasks.project_id and p.owner_id = auth.uid()
    )
  );

drop policy if exists "tasks_delete_own" on public.tasks;
create policy "tasks_delete_own"
  on public.tasks for delete to authenticated
  using (
    exists (
      select 1 from public.projects p
      where p.id = tasks.project_id and p.owner_id = auth.uid()
    )
  );

-- ---------------------------------------------------------------------------
-- raid_items
-- ---------------------------------------------------------------------------
create table if not exists public.raid_items (
  id uuid primary key default gen_random_uuid(),
  project_id uuid not null references public.projects (id) on delete cascade,
  raid_type text not null
    check (raid_type in ('risk', 'assumption', 'issue', 'dependency')),
  title text not null,
  description text,
  severity text not null default 'medium'
    check (severity in ('low', 'medium', 'high', 'critical')),
  probability text
    check (probability is null or probability in ('low', 'medium', 'high')),
  owner_name text,
  identified_date date,
  target_resolution_date date,
  mitigation_plan text,
  status text not null default 'open'
    check (status in ('open', 'in_progress', 'mitigated', 'closed')),
  comments text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  constraint raid_title_not_blank check (char_length(trim(title)) > 0)
);

create index if not exists raid_project_id_idx on public.raid_items (project_id);
create index if not exists raid_type_idx on public.raid_items (project_id, raid_type);
create index if not exists raid_status_idx on public.raid_items (project_id, status);
create index if not exists raid_severity_idx on public.raid_items (project_id, severity);
create index if not exists raid_target_date_idx
  on public.raid_items (project_id, target_resolution_date);

alter table public.raid_items enable row level security;

drop policy if exists "raid_select_own" on public.raid_items;
create policy "raid_select_own"
  on public.raid_items for select to authenticated
  using (
    exists (
      select 1 from public.projects p
      where p.id = raid_items.project_id and p.owner_id = auth.uid()
    )
  );

drop policy if exists "raid_insert_own" on public.raid_items;
create policy "raid_insert_own"
  on public.raid_items for insert to authenticated
  with check (
    exists (
      select 1 from public.projects p
      where p.id = raid_items.project_id and p.owner_id = auth.uid()
    )
  );

drop policy if exists "raid_update_own" on public.raid_items;
create policy "raid_update_own"
  on public.raid_items for update to authenticated
  using (
    exists (
      select 1 from public.projects p
      where p.id = raid_items.project_id and p.owner_id = auth.uid()
    )
  )
  with check (
    exists (
      select 1 from public.projects p
      where p.id = raid_items.project_id and p.owner_id = auth.uid()
    )
  );

drop policy if exists "raid_delete_own" on public.raid_items;
create policy "raid_delete_own"
  on public.raid_items for delete to authenticated
  using (
    exists (
      select 1 from public.projects p
      where p.id = raid_items.project_id and p.owner_id = auth.uid()
    )
  );

-- ---------------------------------------------------------------------------
-- milestones
-- ---------------------------------------------------------------------------
create table if not exists public.milestones (
  id uuid primary key default gen_random_uuid(),
  project_id uuid not null references public.projects (id) on delete cascade,
  title text not null,
  due_date date,
  status text not null default 'upcoming'
    check (status in ('upcoming', 'completed', 'missed')),
  notes text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  constraint milestones_title_not_blank check (char_length(trim(title)) > 0)
);

create index if not exists milestones_project_id_idx on public.milestones (project_id);
create index if not exists milestones_due_date_idx
  on public.milestones (project_id, due_date);

alter table public.milestones enable row level security;

drop policy if exists "milestones_select_own" on public.milestones;
create policy "milestones_select_own"
  on public.milestones for select to authenticated
  using (
    exists (
      select 1 from public.projects p
      where p.id = milestones.project_id and p.owner_id = auth.uid()
    )
  );

drop policy if exists "milestones_insert_own" on public.milestones;
create policy "milestones_insert_own"
  on public.milestones for insert to authenticated
  with check (
    exists (
      select 1 from public.projects p
      where p.id = milestones.project_id and p.owner_id = auth.uid()
    )
  );

drop policy if exists "milestones_update_own" on public.milestones;
create policy "milestones_update_own"
  on public.milestones for update to authenticated
  using (
    exists (
      select 1 from public.projects p
      where p.id = milestones.project_id and p.owner_id = auth.uid()
    )
  )
  with check (
    exists (
      select 1 from public.projects p
      where p.id = milestones.project_id and p.owner_id = auth.uid()
    )
  );

drop policy if exists "milestones_delete_own" on public.milestones;
create policy "milestones_delete_own"
  on public.milestones for delete to authenticated
  using (
    exists (
      select 1 from public.projects p
      where p.id = milestones.project_id and p.owner_id = auth.uid()
    )
  );
