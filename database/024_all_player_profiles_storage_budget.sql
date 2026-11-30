-- 024: Prebuild every imported player profile while enforcing a conservative Free-plan storage ceiling.
-- All UI profile reads remain local to Supabase; this migration does not add runtime provider calls.

begin;

-- Report the actual PostgreSQL database footprint and the profile-preload coverage.
create or replace function public.tm_storage_budget_status()
returns jsonb
language sql
stable
security definer
set search_path = ''
as $function$
  select jsonb_build_object(
    'database_bytes', pg_catalog.pg_database_size(pg_catalog.current_database()),
    'database_mb', round(pg_catalog.pg_database_size(pg_catalog.current_database())::numeric / 1048576, 2),
    'soft_limit_bytes', 300::bigint * 1048576,
    'hard_limit_bytes', 350::bigint * 1048576,
    'soft_limit_mb', 300,
    'hard_limit_mb', 350,
    'player_count', (select count(*) from public.tm_players),
    'snapshot_count', (select count(*) from public.tm_player_profile_snapshots),
    'queue_count', (select count(*) from public.tm_player_profile_snapshot_refresh_queue),
    'profiles_ready', (
      (select count(*) from public.tm_players) =
      (select count(*) from public.tm_player_profile_snapshots)
    )
  );
$function$;

revoke all on function public.tm_storage_budget_status() from public, anon, authenticated;
grant execute on function public.tm_storage_budget_status() to service_role;

-- The 350 MiB hard ceiling deliberately leaves at least 150 MiB below the 500 MB plan quota.
-- This statement-level guard is cheap and leaves DELETE available for cleanup.
create or replace function public.tm_enforce_storage_budget()
returns trigger
language plpgsql
security definer
set search_path = ''
as $function$
declare
  v_bytes bigint;
begin
  v_bytes := pg_catalog.pg_database_size(pg_catalog.current_database());
  if v_bytes >= 350::bigint * 1048576 then
    raise exception using
      errcode = '54000',
      message = 'SKORHANE_STORAGE_BUDGET_EXCEEDED',
      detail = 'New writes are paused at 350 MiB to protect the Supabase Free 500 MB database quota. DELETE operations remain available.';
  end if;
  return null;
end;
$function$;

revoke all on function public.tm_enforce_storage_budget() from public, anon, authenticated;

do $budget_triggers$
declare
  v_table text;
begin
  foreach v_table in array array[
    'tm_players',
    'tm_player_season_stats',
    'tm_transfers',
    'tm_market_values',
    'tm_appearances',
    'tm_injuries',
    'tm_team_season_squads',
    'tm_source_records',
    'tm_player_profile_snapshots',
    'tm_league_player_season_totals_cache'
  ]
  loop
    if pg_catalog.to_regclass('public.' || v_table) is not null then
      execute pg_catalog.format('drop trigger if exists trg_storage_budget_%I on public.%I', v_table, v_table);
      execute pg_catalog.format(
        'create trigger trg_storage_budget_%I before insert or update on public.%I for each statement execute function public.tm_enforce_storage_budget()',
        v_table, v_table
      );
    end if;
  end loop;
end;
$budget_triggers$;

-- Enqueue all known players without a prepared snapshot. Re-running is safe and idempotent.
create or replace function public.tm_enqueue_all_player_profile_snapshots()
returns jsonb
language plpgsql
security definer
set search_path = ''
as $function$
declare
  v_enqueued integer := 0;
  v_players bigint := 0;
  v_snapshots bigint := 0;
  v_queued bigint := 0;
begin
  insert into public.tm_player_profile_snapshot_refresh_queue (tm_id, requested_at, reason)
  select p.tm_id, now(), 'full_profile_preload'
  from public.tm_players p
  left join public.tm_player_profile_snapshots s on s.tm_id = p.tm_id
  where nullif(pg_catalog.btrim(p.tm_id), '') is not null
    and s.tm_id is null
  on conflict (tm_id) do nothing;
  get diagnostics v_enqueued = row_count;

  select count(*) into v_players from public.tm_players;
  select count(*) into v_snapshots from public.tm_player_profile_snapshots;
  select count(*) into v_queued from public.tm_player_profile_snapshot_refresh_queue;

  return pg_catalog.jsonb_build_object(
    'players', v_players,
    'snapshots_ready', v_snapshots,
    'queued', v_queued,
    'newly_enqueued', v_enqueued
  );
end;
$function$;

revoke all on function public.tm_enqueue_all_player_profile_snapshots() from public, anon, authenticated;
grant execute on function public.tm_enqueue_all_player_profile_snapshots() to service_role;

-- Ensure roster/detail INSERTs enqueue profiles too. Duplicate writes for the same player
-- keep one queue entry; once a profile is refreshed, a later data change can enqueue it again.
create or replace function public.tm_enqueue_player_profile_snapshot()
returns trigger
language plpgsql
security definer
set search_path = ''
as $function$
declare
  v_new jsonb := '{}'::jsonb;
  v_old jsonb := '{}'::jsonb;
  v_ids text[];
  v_id text;
begin
  if tg_op <> 'DELETE' then v_new := pg_catalog.to_jsonb(new); end if;
  if tg_op <> 'INSERT' then v_old := pg_catalog.to_jsonb(old); end if;

  if tg_table_name = 'tm_source_records' then
    if coalesce(v_new->>'record_type', '') not in (
      'player_profile','player_stats','player_transfers',
      'player_market_values','player_injuries','player_absences',
      'current_season_matches'
    ) and coalesce(v_old->>'record_type', '') not in (
      'player_profile','player_stats','player_transfers',
      'player_market_values','player_injuries','player_absences',
      'current_season_matches'
    ) then
      if tg_op = 'DELETE' then return old; else return new; end if;
    end if;
    v_ids := array[v_new->>'external_id', v_old->>'external_id'];
  else
    if tg_op = 'UPDATE'
       and (v_new - array['updated_at','created_at','last_felipe_synced_at'])
           is not distinct from
           (v_old - array['updated_at','created_at','last_felipe_synced_at']) then
      return new;
    end if;
    v_ids := array[v_new->>'tm_id', v_old->>'tm_id'];
  end if;

  if tg_table_name = 'tm_players' and tg_op = 'DELETE' then
    delete from public.tm_player_profile_snapshots where tm_id = coalesce(v_old->>'tm_id','');
    delete from public.tm_player_profile_snapshot_refresh_queue where tm_id = coalesce(v_old->>'tm_id','');
    return old;
  end if;

  foreach v_id in array v_ids loop
    v_id := nullif(pg_catalog.btrim(coalesce(v_id,'')), '');
    if v_id is not null then
      insert into public.tm_player_profile_snapshot_refresh_queue (tm_id, requested_at, reason)
      values (v_id, now(), tg_table_name || ':' || pg_catalog.lower(tg_op))
      on conflict (tm_id) do nothing;
    end if;
  end loop;

  if tg_op = 'DELETE' then return old; else return new; end if;
end;
$function$;

do $snapshot_triggers$
declare
  v_table text;
begin
  foreach v_table in array array[
    'tm_players',
    'tm_player_season_stats',
    'tm_transfers',
    'tm_market_values',
    'tm_appearances',
    'tm_injuries',
    'tm_source_records',
    'tm_team_season_squads'
  ]
  loop
    if pg_catalog.to_regclass('public.' || v_table) is not null then
      execute pg_catalog.format('drop trigger if exists trg_profile_snapshot_%I on public.%I', v_table, v_table);
      execute pg_catalog.format(
        'create trigger trg_profile_snapshot_%I after insert or update or delete on public.%I for each row execute function public.tm_enqueue_player_profile_snapshot()',
        v_table, v_table
      );
    end if;
  end loop;
end;
$snapshot_triggers$;

-- Never silently evict prepared player profiles. Pruning now requires an explicit positive
-- retention number; NULL is a safe no-op.
create or replace function public.tm_prune_player_profile_snapshots(
  p_keep integer default null
)
returns integer
language plpgsql
security definer
set search_path = ''
as $function$
declare
  v_keep integer;
  v_deleted integer := 0;
begin
  if p_keep is null then
    return 0;
  end if;

  v_keep := greatest(100, least(p_keep, 1000000));
  delete from public.tm_player_profile_snapshots s
  where s.tm_id in (
    select old.tm_id
    from public.tm_player_profile_snapshots old
    order by old.refreshed_at desc, old.tm_id
    offset v_keep
  );

  get diagnostics v_deleted = row_count;
  return v_deleted;
end;
$function$;

revoke all on function public.tm_prune_player_profile_snapshots(integer) from public, anon, authenticated;
grant execute on function public.tm_prune_player_profile_snapshots(integer) to service_role;

comment on function public.tm_storage_budget_status() is
  'Current database bytes, 300 MiB soft review threshold, 350 MiB hard write ceiling, and prepared player profile coverage.';
comment on function public.tm_enqueue_all_player_profile_snapshots() is
  'Idempotently queue every imported player whose full profile snapshot has not been prepared.';
comment on function public.tm_prune_player_profile_snapshots(integer) is
  'No-op when p_keep is NULL; explicit positive retention count only. All-player profile coverage is not pruned automatically.';

notify pgrst, 'reload schema';
commit;
