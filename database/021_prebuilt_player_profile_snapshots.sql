-- 021: Prepared player-profile snapshots.
-- The full historical bundle is stored per player. Profile reads return the prepared
-- JSON directly; source-table triggers enqueue only the affected player for refresh.

begin;

create table if not exists public.tm_player_profile_snapshots (
  tm_id text primary key,
  payload jsonb not null,
  refreshed_at timestamptz not null default now()
);

create table if not exists public.tm_player_profile_snapshot_refresh_queue (
  tm_id text primary key,
  requested_at timestamptz not null default now(),
  reason text not null default 'source_change'
);

create index if not exists tm_player_profile_snapshot_queue_requested_idx
  on public.tm_player_profile_snapshot_refresh_queue (requested_at, tm_id);

alter table public.tm_player_profile_snapshots enable row level security;
alter table public.tm_player_profile_snapshot_refresh_queue enable row level security;
revoke all on public.tm_player_profile_snapshots from public, anon, authenticated;
revoke all on public.tm_player_profile_snapshot_refresh_queue from public, anon, authenticated;
grant all on public.tm_player_profile_snapshots to service_role;
grant all on public.tm_player_profile_snapshot_refresh_queue to service_role;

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
  v_type text;
begin
  if tg_op <> 'DELETE' then
    v_new := to_jsonb(new);
  end if;
  if tg_op <> 'INSERT' then
    v_old := to_jsonb(old);
  end if;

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
    -- Timestamps alone must not invalidate the package (e.g. last-sync markers).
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
    v_id := nullif(trim(coalesce(v_id,'')), '');
    if v_id is not null then
      insert into public.tm_player_profile_snapshot_refresh_queue (tm_id, requested_at, reason)
      values (v_id, now(), tg_table_name || ':' || lower(tg_op))
      on conflict (tm_id) do update
        set requested_at = excluded.requested_at,
            reason = excluded.reason;
    end if;
  end loop;

  if tg_op = 'DELETE' then return old; else return new; end if;
end;
$function$;

do $triggers$
declare
  v_table text;
  v_kind "char";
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
  ] loop
    select c.relkind into v_kind
    from pg_catalog.pg_class c
    join pg_catalog.pg_namespace n on n.oid = c.relnamespace
    where n.nspname = 'public' and c.relname = v_table;

    if v_kind in ('r','p') then
      execute format('drop trigger if exists trg_profile_snapshot_%I on public.%I', v_table, v_table);
      execute format(
        'create trigger trg_profile_snapshot_%I after insert or update or delete on public.%I for each row execute function public.tm_enqueue_player_profile_snapshot()',
        v_table, v_table
      );
    end if;
  end loop;
end;
$triggers$;

-- A missing snapshot is built once on demand. Existing snapshots are always served
-- immediately, even when their player is queued for a background refresh.
create or replace function public.tm_player_profile_snapshot_get(p_tm_id text)
returns jsonb
language plpgsql
security definer
set search_path = ''
as $function$
declare
  v_payload jsonb;
  v_actual_id text;
begin
  if nullif(trim(coalesce(p_tm_id,'')), '') is null then
    return null;
  end if;

  select s.payload
    into v_payload
  from public.tm_player_profile_snapshots s
  where s.tm_id = p_tm_id;

  if v_payload is not null then
    return v_payload;
  end if;

  -- Queue the first-build attempt too: the synchronous caller gets the result,
  -- and a transient failure is still recoverable by the background queue runner.
  insert into public.tm_player_profile_snapshot_refresh_queue (tm_id, requested_at, reason)
  values (p_tm_id, now(), 'snapshot_cache_miss')
  on conflict (tm_id) do nothing;

  begin
    v_payload := public.tm_player_profile_bundle(p_tm_id);
  exception when others then
    -- The cache-miss queue insert above survives this subtransaction. A background
    -- retry can rebuild the package without turning prefetch into a UI error surface.
    return jsonb_build_object(
      'player', null,
      'snapshot_error', left(sqlerrm, 500)
    );
  end;
  v_actual_id := nullif(v_payload->'player'->>'tm_id','');

  if v_actual_id is not null and v_payload->'player' is not null
     and v_payload->'player' <> 'null'::jsonb then
    insert into public.tm_player_profile_snapshots (tm_id, payload, refreshed_at)
    values (v_actual_id, v_payload, now())
    on conflict (tm_id) do update
      set payload = excluded.payload,
          refreshed_at = excluded.refreshed_at;
    delete from public.tm_player_profile_snapshot_refresh_queue where tm_id in (p_tm_id, v_actual_id);
  end if;

  return v_payload;
end;
$function$;

-- Process queued players in bounded batches. SKIP LOCKED allows multiple refresh
-- runners without rebuilding the same player's bundle concurrently.
create or replace function public.tm_refresh_player_profile_snapshots(p_limit integer default 50)
returns jsonb
language plpgsql
security definer
set search_path = ''
as $function$
declare
  v_item record;
  v_payload jsonb;
  v_processed integer := 0;
  v_remaining bigint := 0;
  v_limit integer := greatest(1, least(coalesce(p_limit,50), 200));
begin
  for v_item in
    select q.tm_id, q.requested_at
    from public.tm_player_profile_snapshot_refresh_queue q
    order by q.requested_at, q.tm_id
    limit v_limit
    for update skip locked
  loop
    begin
      v_payload := public.tm_player_profile_bundle(v_item.tm_id);
    exception when others then
      update public.tm_player_profile_snapshot_refresh_queue
      set requested_at = now() + interval '10 minutes',
          reason = left('refresh_error:' || sqlerrm, 240)
      where tm_id = v_item.tm_id
        and requested_at = v_item.requested_at;
      continue;
    end;

    if v_payload->'player' is not null and v_payload->'player' <> 'null'::jsonb then
      insert into public.tm_player_profile_snapshots (tm_id, payload, refreshed_at)
      values (v_item.tm_id, v_payload, now())
      on conflict (tm_id) do update
        set payload = excluded.payload,
            refreshed_at = excluded.refreshed_at;

      delete from public.tm_player_profile_snapshot_refresh_queue
      where tm_id = v_item.tm_id
        and requested_at = v_item.requested_at;
      v_processed := v_processed + 1;
    else
      -- Keep the row queued so a player created after the initial roster import
      -- will be retried once its canonical tm_players row is available.
      update public.tm_player_profile_snapshot_refresh_queue
      set requested_at = now() + interval '10 minutes',
          reason = 'player_row_not_ready'
      where tm_id = v_item.tm_id
        and requested_at = v_item.requested_at;
    end if;
  end loop;

  select count(*) into v_remaining
  from public.tm_player_profile_snapshot_refresh_queue;

  return jsonb_build_object(
    'processed', v_processed,
    'remaining', v_remaining,
    'batch_limit', v_limit
  );
end;
$function$;

revoke all on function public.tm_enqueue_player_profile_snapshot() from public, anon, authenticated;
revoke all on function public.tm_player_profile_snapshot_get(text) from public, anon, authenticated;
revoke all on function public.tm_refresh_player_profile_snapshots(integer) from public, anon, authenticated;
grant execute on function public.tm_player_profile_snapshot_get(text) to service_role;
grant execute on function public.tm_refresh_player_profile_snapshots(integer) to service_role;

-- Existing players are warmed on visibility/prefetch; source changes enqueue only affected players.

comment on table public.tm_player_profile_snapshots is
  'Prepared JSONB bundles for instant player-profile reads; historical rows stay intact.';
comment on table public.tm_player_profile_snapshot_refresh_queue is
  'Players whose prepared profile bundle must be rebuilt after a source-data change.';
comment on function public.tm_player_profile_snapshot_get(text) is
  'Fast profile read: returns the prebuilt per-player snapshot, building only on a true cache miss.';
comment on function public.tm_refresh_player_profile_snapshots(integer) is
  'Background queue worker that rebuilds only players invalidated by source-table changes.';

notify pgrst, 'reload schema';
commit;
