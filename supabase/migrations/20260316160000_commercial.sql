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
