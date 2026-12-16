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
