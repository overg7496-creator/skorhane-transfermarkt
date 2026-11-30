-- 023: prepared-profile queue ordering and indexed exact-player lookup.
-- This migration was applied to production before being committed to the repository.

begin;

alter table public.tm_player_profile_snapshot_refresh_queue
  add column if not exists priority smallint not null default 3;

create or replace function public.tm_player_profile_snapshot_priority(p_tm_id text)
returns smallint
language sql
stable
set search_path = ''
as $function$
  select case
    when upper(coalesce((
      select s.competition_id
      from public.tm_team_season_squads s
      where s.tm_id = p_tm_id
      order by public.tm_leader_season_start_year(s.season_id) desc nulls last,
               s.updated_at desc nulls last,
               s.id desc
      limit 1
    ), '')) in ('TR1', 'TR2') then 1
    when upper(coalesce((
      select s.competition_id
      from public.tm_team_season_squads s
      where s.tm_id = p_tm_id
      order by public.tm_leader_season_start_year(s.season_id) desc nulls last,
               s.updated_at desc nulls last,
               s.id desc
      limit 1
    ), '')) in ('GB1', 'ES1', 'IT1', 'L1', 'FR1') then 2
    else 3
  end::smallint;
$function$;

revoke all on function public.tm_player_profile_snapshot_priority(text)
  from public, anon, authenticated;
grant execute on function public.tm_player_profile_snapshot_priority(text)
  to service_role;

create index if not exists tm_squads_player_latest_priority_idx
  on public.tm_team_season_squads
  (tm_id, public.tm_leader_season_start_year(season_id) desc, updated_at desc, id desc)
  include (competition_id);

with latest_competition as materialized (
  select distinct on (s.tm_id)
    s.tm_id,
    upper(s.competition_id) as competition_id
  from public.tm_team_season_squads s
  order by s.tm_id,
           public.tm_leader_season_start_year(s.season_id) desc nulls last,
           s.updated_at desc nulls last,
           s.id desc
)
update public.tm_player_profile_snapshot_refresh_queue q
set priority = case
  when l.competition_id in ('TR1', 'TR2') then 1
  when l.competition_id in ('GB1', 'ES1', 'IT1', 'L1', 'FR1') then 2
  else 3
end
from latest_competition l
where l.tm_id = q.tm_id
  and q.priority is distinct from case
    when l.competition_id in ('TR1', 'TR2') then 1
    when l.competition_id in ('GB1', 'ES1', 'IT1', 'L1', 'FR1') then 2
    else 3
  end;

create index if not exists tm_player_profile_snapshot_queue_priority_idx
  on public.tm_player_profile_snapshot_refresh_queue (priority, requested_at, tm_id);

create or replace function public.tm_enqueue_player_profile_snapshots(
  p_tm_ids text[],
  p_reason text default 'profile_read_miss'
)
returns jsonb
language plpgsql
security definer
set search_path = ''
as $function$
declare
  v_enqueued integer := 0;
begin
  insert into public.tm_player_profile_snapshot_refresh_queue (tm_id, requested_at, reason, priority)
  select distinct
    nullif(trim(candidate.tm_id), ''),
    now(),
    left(coalesce(nullif(trim(p_reason), ''), 'profile_read_miss'), 120),
    public.tm_player_profile_snapshot_priority(nullif(trim(candidate.tm_id), ''))
  from unnest(coalesce(p_tm_ids, array[]::text[])) as candidate(tm_id)
  where nullif(trim(candidate.tm_id), '') is not null
  on conflict (tm_id) do update
    set requested_at = least(
          public.tm_player_profile_snapshot_refresh_queue.requested_at,
          excluded.requested_at
        ),
        reason = excluded.reason,
        priority = least(
          public.tm_player_profile_snapshot_refresh_queue.priority,
          excluded.priority
        );

  get diagnostics v_enqueued = row_count;
  return jsonb_build_object('enqueued', v_enqueued);
end;
$function$;

revoke all on function public.tm_enqueue_player_profile_snapshots(text[],text)
  from public, anon, authenticated;
grant execute on function public.tm_enqueue_player_profile_snapshots(text[],text)
  to service_role;

do $patch_queue_order$
declare
  v_definition text;
  v_patched text;
begin
  v_definition := pg_get_functiondef(
    'public.tm_refresh_player_profile_snapshots(integer)'::regprocedure
  );
  v_patched := replace(
    v_definition,
    'order by q.requested_at, q.tm_id',
    'order by q.priority, q.requested_at, q.tm_id'
  );
  if v_patched = v_definition
     and position('order by q.priority, q.requested_at, q.tm_id' in v_definition) = 0 then
    raise exception 'Could not locate queue ordering in tm_refresh_player_profile_snapshots';
  end if;
  if v_patched <> v_definition then
    execute v_patched;
  end if;
end;
$patch_queue_order$;

do $patch_fast_player_lookup$
declare
  v_definition text;
  v_patched text;
begin
  v_definition := pg_get_functiondef(
    'public.tm_player_profile_bundle(text)'::regprocedure
  );
  v_patched := regexp_replace(
    v_definition,
    '(?s)from public\.tm_players p\s+where p\.tm_id = p_tm_id\s+or\s+\(.*?\)\s+order by \(p\.tm_id = p_tm_id\) desc\s+limit 1',
    'from public.tm_players p
    where p.tm_id = p_tm_id
    limit 1',
    'g'
  );
  if v_patched = v_definition
     and position('regexp_replace(p.tm_id' in v_definition) = 0 then
    raise exception 'Could not locate the legacy tm_players OR/regexp lookup';
  end if;
  if v_patched = v_definition
     and position('regexp_replace(p.tm_id' in v_definition) > 0 then
    raise exception 'The tm_players lookup optimization did not match its target';
  end if;
  if v_patched <> v_definition then
    execute v_patched;
  end if;
end;
$patch_fast_player_lookup$;

comment on column public.tm_player_profile_snapshot_refresh_queue.priority is
  '1=Türkiye TR1/TR2, 2=Big Five GB1/ES1/IT1/L1/FR1, 3=other competitions.';

notify pgrst, 'reload schema';
commit;
