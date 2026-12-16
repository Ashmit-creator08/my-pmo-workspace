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
