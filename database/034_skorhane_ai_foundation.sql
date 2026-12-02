-- SkorHane AI foundation: isolated chat persistence, privacy controls and burst protection.
create table if not exists public.sk_ai_conversations (
  id uuid primary key default gen_random_uuid(),
  visitor_id uuid not null,
  scope text not null default 'main' check (scope in ('main', 'match')),
  match_id text,
  match_label text,
  title text not null default 'Yeni sohbet' check (char_length(title) <= 72),
  is_pinned boolean not null default false,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  constraint sk_ai_match_scope_check check (
    (scope = 'main' and match_id is null) or
    (scope = 'match' and match_id is not null)
  )
);

create table if not exists public.sk_ai_messages (
  id uuid primary key default gen_random_uuid(),
  conversation_id uuid not null references public.sk_ai_conversations(id) on delete cascade,
  visitor_id uuid not null,
  role text not null check (role in ('user', 'assistant')),
  content text not null check (char_length(content) <= 12000),
  metadata jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now()
);

create table if not exists public.sk_ai_preferences (
  visitor_id uuid primary key,
  language text not null default 'tr' check (language in ('tr', 'en')),
  answer_length text not null default 'auto' check (answer_length in ('auto', 'short', 'medium', 'detailed')),
  memory_enabled boolean not null default false,
  memory jsonb not null default '{}'::jsonb,
  updated_at timestamptz not null default now()
);

create table if not exists public.sk_ai_feedback (
  id uuid primary key default gen_random_uuid(),
  visitor_id uuid not null,
  conversation_id uuid not null references public.sk_ai_conversations(id) on delete cascade,
  message_id uuid not null references public.sk_ai_messages(id) on delete cascade,
  is_helpful boolean not null,
  reason text check (reason is null or char_length(reason) <= 120),
  created_at timestamptz not null default now()
);

create table if not exists public.sk_ai_rate_limits (
  bucket_key text not null,
  window_start timestamptz not null,
  request_count integer not null default 0 check (request_count >= 0),
  primary key (bucket_key, window_start)
);

create index if not exists sk_ai_conversations_visitor_updated_idx
  on public.sk_ai_conversations (visitor_id, is_pinned desc, updated_at desc);
create index if not exists sk_ai_messages_conversation_created_idx
  on public.sk_ai_messages (conversation_id, created_at asc);
create index if not exists sk_ai_messages_visitor_created_idx
  on public.sk_ai_messages (visitor_id, created_at desc);
create index if not exists sk_ai_feedback_message_idx
  on public.sk_ai_feedback (message_id, created_at desc);
create index if not exists sk_ai_rate_limits_window_idx
  on public.sk_ai_rate_limits (window_start);

alter table public.sk_ai_conversations enable row level security;
alter table public.sk_ai_messages enable row level security;
alter table public.sk_ai_preferences enable row level security;
alter table public.sk_ai_feedback enable row level security;
alter table public.sk_ai_rate_limits enable row level security;

revoke all on public.sk_ai_conversations from anon, authenticated;
revoke all on public.sk_ai_messages from anon, authenticated;
revoke all on public.sk_ai_preferences from anon, authenticated;
revoke all on public.sk_ai_feedback from anon, authenticated;
revoke all on public.sk_ai_rate_limits from anon, authenticated;

grant select, insert, update, delete on public.sk_ai_conversations to service_role;
grant select, insert, update, delete on public.sk_ai_messages to service_role;
grant select, insert, update, delete on public.sk_ai_preferences to service_role;
grant select, insert, update, delete on public.sk_ai_feedback to service_role;
grant select, insert, update, delete on public.sk_ai_rate_limits to service_role;

create or replace function public.sk_ai_consume_rate_limit(
  p_bucket_key text,
  p_limit integer default 12,
  p_window_seconds integer default 60
)
returns table (allowed boolean, request_count integer, reset_at timestamptz)
language plpgsql
set search_path = public, pg_temp
as $$
declare
  v_window_seconds integer := greatest(1, least(coalesce(p_window_seconds, 60), 3600));
  v_limit integer := greatest(1, least(coalesce(p_limit, 12), 1000));
  v_window_start timestamptz;
  v_count integer;
begin
  if p_bucket_key is null or char_length(p_bucket_key) < 12 or char_length(p_bucket_key) > 160 then
    raise exception 'Invalid rate limit bucket';
  end if;

  v_window_start := to_timestamp(
    (floor(extract(epoch from clock_timestamp()) / v_window_seconds) * v_window_seconds)::double precision
  );

  insert into public.sk_ai_rate_limits as current_bucket (bucket_key, window_start, request_count)
  values (p_bucket_key, v_window_start, 1)
  on conflict (bucket_key, window_start)
  do update set request_count = current_bucket.request_count + 1
  returning current_bucket.request_count into v_count;

  -- Opportunistic bounded cleanup so the rate-limit ledger does not grow indefinitely.
  if mod(hashtextextended(p_bucket_key, 0), 50) = 0 then
    delete from public.sk_ai_rate_limits where window_start < clock_timestamp() - interval '7 days';
  end if;

  return query select (v_count <= v_limit), v_count, v_window_start + make_interval(secs => v_window_seconds);
end;
$$;

revoke all on function public.sk_ai_consume_rate_limit(text, integer, integer) from public, anon, authenticated;
grant execute on function public.sk_ai_consume_rate_limit(text, integer, integer) to service_role;

comment on table public.sk_ai_conversations is 'SkorHane AI conversations. Server-only access; visitor UUID currently scopes browser-local histories.';
comment on table public.sk_ai_messages is 'SkorHane AI message history. Server-only access.';
comment on table public.sk_ai_preferences is 'SkorHane AI language, answer-length and opt-in football preference memory.';
comment on table public.sk_ai_feedback is 'User feedback on SkorHane AI answers.';
comment on table public.sk_ai_rate_limits is 'Hashed visitor/IP burst counters; raw IP addresses are not stored.';
