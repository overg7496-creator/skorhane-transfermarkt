-- Migration 033: team-partitioned prepared-profile snapshots.
-- Installed on the dedicated profile-store project olhrzxtwpxdwsnifpnlu.

CREATE OR REPLACE FUNCTION public.tm_enqueue_priority_seven_player_profile_snapshots()
 RETURNS jsonb
 LANGUAGE plpgsql
 SECURITY DEFINER
 SET search_path TO ''
AS $function$
declare
  v_memberships bigint := 0;
  v_players bigint := 0;
  v_clubs bigint := 0;
  v_leagues bigint := 0;
  v_worker_partitions bigint := 0;
  v_missing_players bigint := 0;
  v_enqueued integer := 0;
  v_queued bigint := 0;
begin
  select
    count(*),
    count(distinct m.tm_id),
    count(distinct m.competition_id || ':' || m.club_id),
    count(distinct m.competition_id),
    count(distinct m.competition_id || ':' || (m.club_id::numeric % 3)::text)
  into v_memberships, v_players, v_clubs, v_leagues, v_worker_partitions
  from public.tm_profile_seed_memberships m
  where m.season_id = '2026'
    and m.competition_id in ('TR1','TR2','GB1','ES1','L1','IT1','FR1');

  if v_memberships < 1
     or v_memberships <> v_players
     or v_leagues <> 7
     or v_worker_partitions <> 21 then
    raise exception
      'PRIORITY_PROFILE_SCOPE_INVALID: memberships=%, players=%, leagues=%, worker_partitions=%; expected unique players across 7 leagues and 21 workers',
      v_memberships, v_players, v_leagues, v_worker_partitions;
  end if;

  select count(*)
  into v_missing_players
  from public.tm_profile_seed_memberships m
  left join public.tm_players p on p.tm_id = m.tm_id
  left join public.tm_verified_player_profile_scope s on s.tm_id = m.tm_id
  where m.season_id = '2026'
    and m.competition_id in ('TR1','TR2','GB1','ES1','L1','IT1','FR1')
    and (
      p.tm_id is null
      or s.tm_id is null
      or s.source_project_ref is distinct from 'olhrzxtwpxdwsnifpnlu'
    );

  if v_missing_players > 0 then
    raise exception
      'PRIORITY_PROFILE_SCOPE_UNVERIFIED: % membership rows are missing a local verified player record',
      v_missing_players;
  end if;

  insert into public.tm_player_profile_snapshot_refresh_queue (tm_id, requested_at, reason)
  select m.tm_id, pg_catalog.now(), 'priority_seven_team_worker_snapshot'
  from public.tm_profile_seed_memberships m
  where m.season_id = '2026'
    and m.competition_id in ('TR1','TR2','GB1','ES1','L1','IT1','FR1')
  on conflict (tm_id) do update
    set requested_at = excluded.requested_at,
        reason = excluded.reason;
  get diagnostics v_enqueued = row_count;

  select count(*)
  into v_queued
  from public.tm_player_profile_snapshot_refresh_queue q
  join public.tm_profile_seed_memberships m on m.tm_id = q.tm_id
  where m.season_id = '2026'
    and m.competition_id in ('TR1','TR2','GB1','ES1','L1','IT1','FR1');

  return pg_catalog.jsonb_build_object(
    'ok', true,
    'season_id', '2026',
    'leagues', v_leagues,
    'clubs', v_clubs,
    'players', v_players,
    'memberships', v_memberships,
    'worker_partitions', v_worker_partitions,
    'newly_enqueued_or_requeued', v_enqueued,
    'queued', v_queued
  );
end;
$function$;

CREATE OR REPLACE FUNCTION public.tm_priority_seven_profile_snapshot_coverage()
 RETURNS jsonb
 LANGUAGE plpgsql
 SECURITY DEFINER
 SET search_path TO ''
AS $function$
declare
  v_memberships bigint := 0;
  v_players bigint := 0;
  v_clubs bigint := 0;
  v_leagues bigint := 0;
  v_worker_partitions bigint := 0;
  v_snapshots_ready bigint := 0;
  v_queue_pending bigint := 0;
  v_by_league jsonb := '[]'::jsonb;
begin
  select
    count(*),
    count(distinct m.tm_id),
    count(distinct m.competition_id || ':' || m.club_id),
    count(distinct m.competition_id),
    count(distinct m.competition_id || ':' || (m.club_id::numeric % 3)::text),
    count(distinct m.tm_id) filter (where snap.tm_id is not null),
    count(distinct m.tm_id) filter (where q.tm_id is not null)
  into v_memberships, v_players, v_clubs, v_leagues, v_worker_partitions,
       v_snapshots_ready, v_queue_pending
  from public.tm_profile_seed_memberships m
  left join public.tm_player_profile_snapshots snap on snap.tm_id = m.tm_id
  left join public.tm_player_profile_snapshot_refresh_queue q on q.tm_id = m.tm_id
  where m.season_id = '2026'
    and m.competition_id in ('TR1','TR2','GB1','ES1','L1','IT1','FR1');

  select coalesce(
    pg_catalog.jsonb_agg(
      pg_catalog.jsonb_build_object(
        'competition_id', x.competition_id,
        'competition_name', x.competition_name,
        'clubs', x.clubs,
        'players', x.players,
        'worker_partitions', x.worker_partitions,
        'snapshots_ready', x.snapshots_ready,
        'queued', x.queued
      ) order by x.competition_id
    ),
    '[]'::jsonb
  )
  into v_by_league
  from (
    select
      m.competition_id,
      max(m.competition_name) as competition_name,
      count(distinct m.club_id) as clubs,
      count(distinct m.tm_id) as players,
      count(distinct mod(m.club_id::numeric, 3)) as worker_partitions,
      count(distinct m.tm_id) filter (where snap.tm_id is not null) as snapshots_ready,
      count(distinct m.tm_id) filter (where q.tm_id is not null) as queued
    from public.tm_profile_seed_memberships m
    left join public.tm_player_profile_snapshots snap on snap.tm_id = m.tm_id
    left join public.tm_player_profile_snapshot_refresh_queue q on q.tm_id = m.tm_id
    where m.season_id = '2026'
      and m.competition_id in ('TR1','TR2','GB1','ES1','L1','IT1','FR1')
    group by m.competition_id
  ) x;

  return pg_catalog.jsonb_build_object(
    'season_id', '2026',
    'memberships', v_memberships,
    'players', v_players,
    'clubs', v_clubs,
    'leagues', v_leagues,
    'worker_partitions', v_worker_partitions,
    'snapshots_ready', v_snapshots_ready,
    'missing_snapshots', v_players - v_snapshots_ready,
    'queue_pending', v_queue_pending,
    'by_league', v_by_league
  );
end;
$function$;

CREATE OR REPLACE FUNCTION public.tm_refresh_priority_league_player_profile_snapshots(p_competition_id text, p_worker_index integer, p_limit integer DEFAULT 50)
 RETURNS jsonb
 LANGUAGE plpgsql
 SECURITY DEFINER
 SET search_path TO ''
AS $function$
declare
  v_item record;
  v_payload jsonb;
  v_processed integer := 0;
  v_errors integer := 0;
  v_remaining bigint := 0;
  v_scope_players bigint := 0;
  v_snapshots_ready bigint := 0;
  v_limit integer := greatest(1, least(coalesce(p_limit, 50), 100));
  v_competition text := upper(pg_catalog.btrim(coalesce(p_competition_id, '')));
begin
  if v_competition not in ('TR1','TR2','GB1','ES1','L1','IT1','FR1') then
    raise exception 'PRIORITY_SNAPSHOT_INVALID_LEAGUE: %', p_competition_id;
  end if;
  if p_worker_index is null or p_worker_index not between 0 and 2 then
    raise exception 'PRIORITY_SNAPSHOT_INVALID_WORKER: expected worker index 0, 1 or 2';
  end if;

  select count(distinct m.tm_id)
  into v_scope_players
  from public.tm_profile_seed_memberships m
  where m.competition_id = v_competition
    and m.season_id = '2026'
    and mod(m.club_id::numeric, 3) = p_worker_index;

  if v_scope_players < 1 then
    raise exception
      'PRIORITY_SNAPSHOT_EMPTY_WORKER: % worker % has no exclusive club assignments',
      v_competition, p_worker_index;
  end if;

  for v_item in
    select q.tm_id, q.requested_at
    from public.tm_player_profile_snapshot_refresh_queue q
    join public.tm_profile_seed_memberships m on m.tm_id = q.tm_id
    where m.competition_id = v_competition
      and m.season_id = '2026'
      and mod(m.club_id::numeric, 3) = p_worker_index
    order by q.requested_at, q.tm_id
    limit v_limit
    for update of q skip locked
  loop
    begin
      v_payload := public.tm_player_profile_bundle(v_item.tm_id);
    exception when others then
      update public.tm_player_profile_snapshot_refresh_queue
      set requested_at = pg_catalog.now() + interval '10 minutes',
          reason = pg_catalog.left('priority_refresh_error:' || sqlerrm, 240)
      where tm_id = v_item.tm_id
        and requested_at = v_item.requested_at;
      v_errors := v_errors + 1;
      continue;
    end;

    if v_payload->'player' is not null
       and v_payload->'player' <> 'null'::jsonb then
      insert into public.tm_player_profile_snapshots (tm_id, payload, refreshed_at)
      values (v_item.tm_id, v_payload, pg_catalog.now())
      on conflict (tm_id) do update
        set payload = public.tm_profile_jsonb_preserve_existing(
          excluded.payload,
          public.tm_player_profile_snapshots.payload
        ),
        refreshed_at = excluded.refreshed_at;

      delete from public.tm_player_profile_snapshot_refresh_queue
      where tm_id = v_item.tm_id
        and requested_at = v_item.requested_at;
      v_processed := v_processed + 1;
    else
      update public.tm_player_profile_snapshot_refresh_queue
      set requested_at = pg_catalog.now() + interval '10 minutes',
          reason = 'priority_player_row_not_ready'
      where tm_id = v_item.tm_id
        and requested_at = v_item.requested_at;
      v_errors := v_errors + 1;
    end if;
  end loop;

  select count(*)
  into v_remaining
  from public.tm_player_profile_snapshot_refresh_queue q
  join public.tm_profile_seed_memberships m on m.tm_id = q.tm_id
  where m.competition_id = v_competition
    and m.season_id = '2026'
    and mod(m.club_id::numeric, 3) = p_worker_index;

  select count(distinct m.tm_id)
  into v_snapshots_ready
  from public.tm_profile_seed_memberships m
  join public.tm_player_profile_snapshots snap on snap.tm_id = m.tm_id
  where m.competition_id = v_competition
    and m.season_id = '2026'
    and mod(m.club_id::numeric, 3) = p_worker_index;

  return pg_catalog.jsonb_build_object(
    'ok', true,
    'competition_id', v_competition,
    'worker_index', p_worker_index,
    'worker_count', 3,
    'processed', v_processed,
    'errors_deferred', v_errors,
    'remaining', v_remaining,
    'scope_players', v_scope_players,
    'snapshots_ready', v_snapshots_ready,
    'batch_limit', v_limit
  );
end;
$function$;

revoke all on function public.tm_enqueue_priority_seven_player_profile_snapshots() from public, anon, authenticated;
revoke all on function public.tm_refresh_priority_league_player_profile_snapshots(text, integer, integer) from public, anon, authenticated;
revoke all on function public.tm_priority_seven_profile_snapshot_coverage() from public, anon, authenticated;

grant execute on function public.tm_enqueue_priority_seven_player_profile_snapshots() to service_role;
grant execute on function public.tm_refresh_priority_league_player_profile_snapshots(text, integer, integer) to service_role;
grant execute on function public.tm_priority_seven_profile_snapshot_coverage() to service_role;
