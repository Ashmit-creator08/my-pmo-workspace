-- Run this once in Supabase SQL Editor (New query -> Paste -> Run)
-- Generated for My PMO Workspace setup

-- ===== 20260316120000_init_profiles.sql =====
-- Phase 1: profiles + user_settings with owner-only RLS
-- Apply via Supabase SQL editor or: supabase db push / migration up

create extension if not exists "pgcrypto";

-- ---------------------------------------------------------------------------
-- profiles (1:1 with auth.users)
-- ---------------------------------------------------------------------------
create table if not exists public.profiles (
  id uuid primary key references auth.users (id) on delete cascade,
  email text,
  display_name text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create index if not exists profiles_email_idx on public.profiles (email);

alter table public.profiles enable row level security;

drop policy if exists "profiles_select_own" on public.profiles;
create policy "profiles_select_own"
  on public.profiles
  for select
  to authenticated
  using (auth.uid() = id);

drop policy if exists "profiles_update_own" on public.profiles;
create policy "profiles_update_own"
  on public.profiles
  for update
  to authenticated
  using (auth.uid() = id)
  with check (auth.uid() = id);

drop policy if exists "profiles_insert_own" on public.profiles;
create policy "profiles_insert_own"
  on public.profiles
  for insert
  to authenticated
  with check (auth.uid() = id);

-- ---------------------------------------------------------------------------
-- user_settings (1:1 with profiles)
-- ---------------------------------------------------------------------------
create table if not exists public.user_settings (
  user_id uuid primary key references public.profiles (id) on delete cascade,
  timezone text not null default 'UTC',
  currency text not null default 'USD',
  date_format text not null default 'YYYY-MM-DD',
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  constraint user_settings_currency_len check (char_length(currency) = 3)
);

alter table public.user_settings enable row level security;

drop policy if exists "user_settings_select_own" on public.user_settings;
create policy "user_settings_select_own"
  on public.user_settings
  for select
  to authenticated
  using (auth.uid() = user_id);

drop policy if exists "user_settings_update_own" on public.user_settings;
create policy "user_settings_update_own"
  on public.user_settings
  for update
  to authenticated
  using (auth.uid() = user_id)
  with check (auth.uid() = user_id);

drop policy if exists "user_settings_insert_own" on public.user_settings;
create policy "user_settings_insert_own"
  on public.user_settings
  for insert
  to authenticated
  with check (auth.uid() = user_id);

-- ---------------------------------------------------------------------------
-- Auto-create profile + settings when a user signs up
-- ---------------------------------------------------------------------------
create or replace function public.handle_new_user()
returns trigger
language plpgsql
security definer
set search_path = public
as $$
begin
  insert into public.profiles (id, email, display_name)
  values (
    new.id,
    new.email,
    coalesce(new.raw_user_meta_data ->> 'display_name', split_part(new.email, '@', 1))
  )
  on conflict (id) do nothing;

  insert into public.user_settings (user_id)
  values (new.id)
  on conflict (user_id) do nothing;

  return new;
end;
$$;

drop trigger if exists on_auth_user_created on auth.users;
create trigger on_auth_user_created
  after insert on auth.users
  for each row
  execute function public.handle_new_user();

-- Backfill for any existing auth users (safe to re-run)
insert into public.profiles (id, email, display_name)
select
  u.id,
  u.email,
  coalesce(u.raw_user_meta_data ->> 'display_name', split_part(u.email, '@', 1))
from auth.users u
on conflict (id) do nothing;

insert into public.user_settings (user_id)
select p.id from public.profiles p
on conflict (user_id) do nothing;


-- ===== 20260316130000_projects.sql =====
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


-- ===== 20260316140000_tasks_raid.sql =====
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


-- ===== 20260316150000_process_records.sql =====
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


-- ===== 20260316160000_commercial.sql =====
-- Phase 5: purchase_orders, invoices, invoice_status_history

create table if not exists public.purchase_orders (
  id uuid primary key default gen_random_uuid(),
  project_id uuid not null references public.projects (id) on delete cascade,
  po_number text not null,
  client text,
  description text,
  value numeric(14, 2) not null check (value >= 0),
  currency text not null check (char_length(currency) = 3),
  issue_date date,
  valid_from date,
  valid_to date,
  status text not null default 'draft'
    check (status in ('draft', 'issued', 'closed', 'cancelled')),
  notes text,
  attachment_reference text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  constraint po_number_not_blank check (char_length(trim(po_number)) > 0),
  constraint purchase_orders_project_po_number_unique unique (project_id, po_number)
);

create index if not exists po_project_id_idx on public.purchase_orders (project_id);
create index if not exists po_status_idx on public.purchase_orders (project_id, status);
create index if not exists po_currency_idx on public.purchase_orders (project_id, currency);

alter table public.purchase_orders enable row level security;

drop policy if exists "po_select_own" on public.purchase_orders;
create policy "po_select_own"
  on public.purchase_orders for select to authenticated
  using (
    exists (
      select 1 from public.projects p
      where p.id = purchase_orders.project_id and p.owner_id = auth.uid()
    )
  );

drop policy if exists "po_insert_own" on public.purchase_orders;
create policy "po_insert_own"
  on public.purchase_orders for insert to authenticated
  with check (
    exists (
      select 1 from public.projects p
      where p.id = purchase_orders.project_id and p.owner_id = auth.uid()
    )
  );

drop policy if exists "po_update_own" on public.purchase_orders;
create policy "po_update_own"
  on public.purchase_orders for update to authenticated
  using (
    exists (
      select 1 from public.projects p
      where p.id = purchase_orders.project_id and p.owner_id = auth.uid()
    )
  )
  with check (
    exists (
      select 1 from public.projects p
      where p.id = purchase_orders.project_id and p.owner_id = auth.uid()
    )
  );

drop policy if exists "po_delete_own" on public.purchase_orders;
create policy "po_delete_own"
  on public.purchase_orders for delete to authenticated
  using (
    exists (
      select 1 from public.projects p
      where p.id = purchase_orders.project_id and p.owner_id = auth.uid()
    )
  );

create table if not exists public.invoices (
  id uuid primary key default gen_random_uuid(),
  project_id uuid not null references public.projects (id) on delete cascade,
  po_id uuid not null references public.purchase_orders (id) on delete restrict,
  invoice_number text not null,
  amount numeric(14, 2) not null check (amount >= 0),
  amount_paid numeric(14, 2) not null default 0 check (amount_paid >= 0),
  currency text not null check (char_length(currency) = 3),
  invoice_date date,
  submission_date date,
  due_date date,
  payment_date date,
  status text not null default 'raised'
    check (status in ('raised', 'submitted', 'approved', 'partially_paid', 'paid')),
  pending_reason text,
  next_action text,
  action_owner text,
  expected_resolution_date date,
  notes text,
  attachment_reference text,
  status_changed_at timestamptz not null default now(),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  constraint invoice_number_not_blank check (char_length(trim(invoice_number)) > 0),
  constraint invoices_project_invoice_number_unique unique (project_id, invoice_number),
  constraint invoices_amount_paid_lte_amount check (amount_paid <= amount)
);

create index if not exists invoices_project_id_idx on public.invoices (project_id);
create index if not exists invoices_po_id_idx on public.invoices (po_id);
create index if not exists invoices_status_idx on public.invoices (project_id, status);
create index if not exists invoices_due_date_idx on public.invoices (project_id, due_date);
create index if not exists invoices_currency_idx on public.invoices (project_id, currency);

alter table public.invoices enable row level security;

drop policy if exists "invoices_select_own" on public.invoices;
create policy "invoices_select_own"
  on public.invoices for select to authenticated
  using (
    exists (
      select 1 from public.projects p
      where p.id = invoices.project_id and p.owner_id = auth.uid()
    )
  );

drop policy if exists "invoices_insert_own" on public.invoices;
create policy "invoices_insert_own"
  on public.invoices for insert to authenticated
  with check (
    exists (
      select 1 from public.projects p
      where p.id = invoices.project_id and p.owner_id = auth.uid()
    )
  );

drop policy if exists "invoices_update_own" on public.invoices;
create policy "invoices_update_own"
  on public.invoices for update to authenticated
  using (
    exists (
      select 1 from public.projects p
      where p.id = invoices.project_id and p.owner_id = auth.uid()
    )
  )
  with check (
    exists (
      select 1 from public.projects p
      where p.id = invoices.project_id and p.owner_id = auth.uid()
    )
  );

drop policy if exists "invoices_delete_own" on public.invoices;
create policy "invoices_delete_own"
  on public.invoices for delete to authenticated
  using (
    exists (
      select 1 from public.projects p
      where p.id = invoices.project_id and p.owner_id = auth.uid()
    )
  );

create table if not exists public.invoice_status_history (
  id uuid primary key default gen_random_uuid(),
  invoice_id uuid not null references public.invoices (id) on delete cascade,
  from_status text,
  to_status text not null,
  changed_at timestamptz not null default now(),
  note text
);

create index if not exists invoice_status_history_invoice_idx
  on public.invoice_status_history (invoice_id, changed_at desc);

alter table public.invoice_status_history enable row level security;

drop policy if exists "invoice_history_select_own" on public.invoice_status_history;
create policy "invoice_history_select_own"
  on public.invoice_status_history for select to authenticated
  using (
    exists (
      select 1
      from public.invoices i
      join public.projects p on p.id = i.project_id
      where i.id = invoice_status_history.invoice_id
        and p.owner_id = auth.uid()
    )
  );

drop policy if exists "invoice_history_insert_own" on public.invoice_status_history;
create policy "invoice_history_insert_own"
  on public.invoice_status_history for insert to authenticated
  with check (
    exists (
      select 1
      from public.invoices i
      join public.projects p on p.id = i.project_id
      where i.id = invoice_status_history.invoice_id
        and p.owner_id = auth.uid()
    )
  );


-- ===== 20260316170000_documents.sql =====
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


-- ===== 20260316180000_extraction_phase7.sql =====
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


-- ===== 20260316190000_pgvector_chunks.sql =====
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
  embedding vector(384),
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


-- ===== 20260316200000_indexing_status_and_match.sql =====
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


-- ===== 20260316210000_copilot_conversations.sql =====
-- Phase 9: Copilot conversation history (optional persistence)

create table if not exists public.copilot_conversations (
  id uuid primary key default gen_random_uuid(),
  owner_id uuid not null references public.profiles (id) on delete cascade,
  project_id uuid references public.projects (id) on delete set null,
  title text,
  scope text not null default 'project'
    check (scope in ('project', 'all_projects')),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create index if not exists copilot_conversations_owner_idx
  on public.copilot_conversations (owner_id, updated_at desc);

create table if not exists public.copilot_messages (
  id uuid primary key default gen_random_uuid(),
  conversation_id uuid not null
    references public.copilot_conversations (id) on delete cascade,
  owner_id uuid not null references public.profiles (id) on delete cascade,
  role text not null check (role in ('user', 'assistant', 'system')),
  content text not null,
  intent text,
  sources jsonb not null default '[]'::jsonb,
  missing_information jsonb not null default '[]'::jsonb,
  proposed_actions jsonb not null default '[]'::jsonb,
  created_at timestamptz not null default now()
);

create index if not exists copilot_messages_conversation_idx
  on public.copilot_messages (conversation_id, created_at asc);

alter table public.copilot_conversations enable row level security;
alter table public.copilot_messages enable row level security;

drop policy if exists "copilot_conversations_own" on public.copilot_conversations;
create policy "copilot_conversations_own"
  on public.copilot_conversations for all to authenticated
  using (owner_id = auth.uid())
  with check (owner_id = auth.uid());

drop policy if exists "copilot_messages_own" on public.copilot_messages;
create policy "copilot_messages_own"
  on public.copilot_messages for all to authenticated
  using (owner_id = auth.uid())
  with check (owner_id = auth.uid());


-- ===== 20260316220000_reports.sql =====
-- Phase 10: reports history + private generated-reports Storage bucket

create table if not exists public.reports (
  id uuid primary key default gen_random_uuid(),
  owner_id uuid not null references public.profiles (id) on delete cascade,
  project_id uuid references public.projects (id) on delete set null,
  report_type text not null
    check (report_type in ('weekly', 'monthly', 'consolidated')),
  title text not null,
  period_start date not null,
  period_end date not null,
  generated_at timestamptz not null default now(),
  fact_snapshot jsonb not null default '{}'::jsonb,
  gaps jsonb not null default '[]'::jsonb,
  commentary_draft text,
  commentary_final text,
  status text not null default 'draft'
    check (status in ('draft', 'final')),
  storage_bucket text not null default 'generated-reports',
  storage_path text,
  pdf_byte_size bigint check (pdf_byte_size is null or pdf_byte_size >= 0),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  constraint reports_period_valid check (period_end >= period_start),
  constraint reports_title_not_blank check (char_length(trim(title)) > 0)
);

create index if not exists reports_owner_updated_idx
  on public.reports (owner_id, updated_at desc);
create index if not exists reports_project_idx
  on public.reports (project_id, generated_at desc);
create index if not exists reports_type_idx
  on public.reports (owner_id, report_type);

alter table public.reports enable row level security;

drop policy if exists "reports_select_own" on public.reports;
create policy "reports_select_own"
  on public.reports for select to authenticated
  using (owner_id = auth.uid());

drop policy if exists "reports_insert_own" on public.reports;
create policy "reports_insert_own"
  on public.reports for insert to authenticated
  with check (owner_id = auth.uid());

drop policy if exists "reports_update_own" on public.reports;
create policy "reports_update_own"
  on public.reports for update to authenticated
  using (owner_id = auth.uid())
  with check (owner_id = auth.uid());

drop policy if exists "reports_delete_own" on public.reports;
create policy "reports_delete_own"
  on public.reports for delete to authenticated
  using (owner_id = auth.uid());

-- Private PDF bucket
insert into storage.buckets (id, name, public, file_size_limit)
values ('generated-reports', 'generated-reports', false, 52428800)
on conflict (id) do update
set public = excluded.public,
    file_size_limit = excluded.file_size_limit;

drop policy if exists "generated_reports_select_own" on storage.objects;
create policy "generated_reports_select_own"
  on storage.objects for select to authenticated
  using (
    bucket_id = 'generated-reports'
    and (storage.foldername(name))[1] = auth.uid()::text
  );

drop policy if exists "generated_reports_insert_own" on storage.objects;
create policy "generated_reports_insert_own"
  on storage.objects for insert to authenticated
  with check (
    bucket_id = 'generated-reports'
    and (storage.foldername(name))[1] = auth.uid()::text
  );

drop policy if exists "generated_reports_update_own" on storage.objects;
create policy "generated_reports_update_own"
  on storage.objects for update to authenticated
  using (
    bucket_id = 'generated-reports'
    and (storage.foldername(name))[1] = auth.uid()::text
  )
  with check (
    bucket_id = 'generated-reports'
    and (storage.foldername(name))[1] = auth.uid()::text
  );

drop policy if exists "generated_reports_delete_own" on storage.objects;
create policy "generated_reports_delete_own"
  on storage.objects for delete to authenticated
  using (
    bucket_id = 'generated-reports'
    and (storage.foldername(name))[1] = auth.uid()::text
  );

-- === 20260316230000_backend_grants.sql ===
grant usage on schema public to postgres, anon, authenticated, service_role;

grant all on all tables in schema public to postgres, service_role;
grant all on all sequences in schema public to postgres, service_role;
grant all on all routines in schema public to postgres, service_role;

grant select, insert, update, delete on all tables in schema public to authenticated;
grant usage, select on all sequences in schema public to authenticated;

alter default privileges in schema public
  grant all on tables to service_role;
alter default privileges in schema public
  grant all on sequences to service_role;
alter default privileges in schema public
  grant select, insert, update, delete on tables to authenticated;


-- === 20260317120000_local_embeddings_384.sql ===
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

