-- 027: The profile store may serve/refresh only player IDs proven to exist in legacy Supabase.
-- The canonical player/roster database remains cbsspqhjkpvzceokjdhp.
-- This migration does not copy or delete canonical player, squad, transfer, or statistics rows.

begin;

create table if not exists public.tm_verified_player_profile_scope (
  tm_id text primary key check (tm_id ~ '^[0-9]+$'),
  source_project_ref text not null check (source_project_ref = 'cbsspqhjkpvzceokjdhp'),
  verified_at timestamptz not null default now()
);

alter table public.tm_verified_player_profile_scope enable row level security;
revoke all on public.tm_verified_player_profile_scope from public, anon, authenticated;
grant all on public.tm_verified_player_profile_scope to service_role;

-- Called only by the backend scope planner after it reads tm_players from BOTH projects
-- and sends the numeric-ID intersection. Empty scope is rejected to prevent accidental wipe.
create or replace function public.tm_sync_verified_player_profile_scope(
  p_tm_ids text[],
  p_source_project_ref text
)
returns jsonb
language plpgsql
security definer
set search_path = ''
as $function$
declare
  v_input_count integer;
  v_scope_count integer;
  v_matched_count integer;
  v_removed_queue integer := 0;
  v_enqueued integer := 0;
  v_queue_count integer := 0;
begin
  if p_source_project_ref is distinct from 'cbsspqhjkpvzceokjdhp' then
    raise exception 'PROFILE_SCOPE_SOURCE_MISMATCH';
  end if;

  v_input_count := coalesce(cardinality(p_tm_ids), 0);
  if v_input_count < 1 then
    raise exception 'PROFILE_SCOPE_EMPTY: legacy intersection is empty; existing scope and queue were left unchanged';
  end if;
  if v_input_count > 500000 then
    raise exception 'PROFILE_SCOPE_TOO_LARGE: received % IDs', v_input_count;
  end if;
  if exists (
    select 1
    from unnest(p_tm_ids) as incoming(tm_id)
    where nullif(pg_catalog.btrim(coalesce(incoming.tm_id, '')), '') is null
       or pg_catalog.btrim(incoming.tm_id) !~ '^[0-9]+$'
  ) then
    raise exception 'PROFILE_SCOPE_INVALID_ID: all IDs must be numeric Transfermarkt IDs';
  end if;

  delete from public.tm_verified_player_profile_scope;
  insert into public.tm_verified_player_profile_scope (tm_id, source_project_ref, verified_at)
  select distinct pg_catalog.btrim(incoming.tm_id), 'cbsspqhjkpvzceokjdhp', now()
  from unnest(p_tm_ids) as incoming(tm_id)
  on conflict (tm_id) do update
    set source_project_ref = excluded.source_project_ref,
        verified_at = excluded.verified_at;

  get diagnostics v_scope_count = row_count;
  select count(*) into v_scope_count from public.tm_verified_player_profile_scope;
  select count(*) into v_matched_count
  from public.tm_verified_player_profile_scope s
  join public.tm_players p on p.tm_id = s.tm_id;

  -- Remove unverified queue entries so the background worker cannot build unrelated imports.
  delete from public.tm_player_profile_snapshot_refresh_queue q
  where not exists (
    select 1 from public.tm_verified_player_profile_scope s where s.tm_id = q.tm_id
  );
  get diagnostics v_removed_queue = row_count;

  -- Queue only verified IDs with a corresponding imported detail row and no prepared snapshot.
  insert into public.tm_player_profile_snapshot_refresh_queue (tm_id, requested_at, reason)
  select s.tm_id, now(), 'verified_legacy_profile_scope'
  from public.tm_verified_player_profile_scope s
  join public.tm_players p on p.tm_id = s.tm_id
  left join public.tm_player_profile_snapshots snap on snap.tm_id = s.tm_id
  where snap.tm_id is null
  on conflict (tm_id) do nothing;
  get diagnostics v_enqueued = row_count;

  select count(*) into v_queue_count
  from public.tm_player_profile_snapshot_refresh_queue q
  join public.tm_verified_player_profile_scope s on s.tm_id = q.tm_id;

  return pg_catalog.jsonb_build_object(
    'verified', true,
    'source_project_ref', 'cbsspqhjkpvzceokjdhp',
    'scope_count', v_scope_count,
    'matching_profile_store_player_rows', v_matched_count,
    'snapshots_ready_in_scope', (
      select count(*) from public.tm_player_profile_snapshots snap
      join public.tm_verified_player_profile_scope s on s.tm_id = snap.tm_id
    ),
    'removed_unverified_queue_rows', v_removed_queue,
    'newly_enqueued', v_enqueued,
    'queued_in_scope', v_queue_count
  );
end;
$function$;

-- The Worker may enqueue only verified, locally available player IDs.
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
  v_requested integer := 0;
begin
  select count(distinct nullif(pg_catalog.btrim(candidate.tm_id), ''))::integer
  into v_requested
  from unnest(coalesce(p_tm_ids, array[]::text[])) as candidate(tm_id)
  where nullif(pg_catalog.btrim(candidate.tm_id), '') is not null;

  insert into public.tm_player_profile_snapshot_refresh_queue (tm_id, requested_at, reason)
  select distinct s.tm_id, now(),
         left(coalesce(nullif(pg_catalog.btrim(p_reason), ''), 'profile_read_miss'), 120)
  from unnest(coalesce(p_tm_ids, array[]::text[])) as candidate(tm_id)
  join public.tm_verified_player_profile_scope s
    on s.tm_id = pg_catalog.btrim(candidate.tm_id)
  join public.tm_players p on p.tm_id = s.tm_id
  on conflict (tm_id) do update
    set requested_at = least(
          public.tm_player_profile_snapshot_refresh_queue.requested_at,
          excluded.requested_at
        ),
        reason = excluded.reason;

  get diagnostics v_enqueued = row_count;
  return pg_catalog.jsonb_build_object(
    'enqueued', v_enqueued,
    'requested', v_requested,
    'rejected_unverified_or_missing', greatest(0, v_requested - v_enqueued)
  );
end;
$function$;

-- Backfill helper is now scoped to verified legacy IDs, never every row in the new project.
create or replace function public.tm_enqueue_all_player_profile_snapshots()
returns jsonb
language plpgsql
security definer
set search_path = ''
as $function$
declare
  v_enqueued integer := 0;
  v_scope bigint := 0;
  v_snapshots bigint := 0;
  v_queued bigint := 0;
begin
  select count(*) into v_scope from public.tm_verified_player_profile_scope;

  insert into public.tm_player_profile_snapshot_refresh_queue (tm_id, requested_at, reason)
  select s.tm_id, now(), 'verified_legacy_profile_preload'
  from public.tm_verified_player_profile_scope s
  join public.tm_players p on p.tm_id = s.tm_id
  left join public.tm_player_profile_snapshots snap on snap.tm_id = s.tm_id
  where snap.tm_id is null
  on conflict (tm_id) do nothing;
  get diagnostics v_enqueued = row_count;

  select count(*) into v_snapshots
  from public.tm_player_profile_snapshots snap
  join public.tm_verified_player_profile_scope s on s.tm_id = snap.tm_id;
  select count(*) into v_queued
  from public.tm_player_profile_snapshot_refresh_queue q
  join public.tm_verified_player_profile_scope s on s.tm_id = q.tm_id;

  return pg_catalog.jsonb_build_object(
    'scope_players', v_scope,
    'players', v_scope,
    'snapshots_ready', v_snapshots,
    'queued', v_queued,
    'newly_enqueued', v_enqueued,
    'verified_scope_required', true
  );
end;
$function$;

-- A missing or out-of-scope ID cannot build a snapshot, even if an old row exists in this store.
create or replace function public.tm_player_profile_snapshot_get(p_tm_id text)
returns jsonb
language plpgsql
security definer
set search_path = ''
as $function$
declare
  v_payload jsonb;
  v_player jsonb;
begin
  if nullif(pg_catalog.btrim(coalesce(p_tm_id, '')), '') is null then
    return null;
  end if;

  if not exists (
    select 1 from public.tm_verified_player_profile_scope s where s.tm_id = p_tm_id
  ) then
    return pg_catalog.jsonb_build_object(
      'player', null,
      'snapshot_scope_unverified', true
    );
  end if;

  select snap.payload into v_payload
  from public.tm_player_profile_snapshots snap
  where snap.tm_id = p_tm_id;

  if v_payload is not null then
    return v_payload;
  end if;

  perform public.tm_enqueue_player_profile_snapshots(
    array[p_tm_id], 'legacy_profile_snapshot_miss'
  );

  select jsonb_build_object(
    'tm_id', p.tm_id,
    'name', p.name,
    'team_name', p.team_name,
    'position', p.position,
    'photo_url', p.photo_url,
    'profile_payload', p.profile_payload,
    'current_market_value_eur', p.current_market_value_eur,
    'current_market_value_text', p.current_market_value_text,
    'current_market_value_date', p.current_market_value_date
  )
  into v_player
  from public.tm_players p
  where p.tm_id = p_tm_id
  limit 1;

  return jsonb_build_object('player', v_player, 'snapshot_pending', true);
end;
$function$;

-- Scoped read RPCs are used instead of direct table reads by the Worker.
create or replace function public.tm_player_profile_snapshot_read(p_tm_id text)
returns jsonb
language sql
stable
security definer
set search_path = ''
as $function$
  select pg_catalog.jsonb_build_object(
    'tm_id', snap.tm_id,
    'payload', snap.payload,
    'refreshed_at', snap.refreshed_at
  )
  from public.tm_player_profile_snapshots snap
  join public.tm_verified_player_profile_scope scope on scope.tm_id = snap.tm_id
  where snap.tm_id = p_tm_id
  limit 1;
$function$;

create or replace function public.tm_player_profile_snapshot_read_batch(p_tm_ids text[])
returns jsonb
language sql
stable
security definer
set search_path = ''
as $function$
  select coalesce(
    pg_catalog.jsonb_agg(
      pg_catalog.jsonb_build_object(
        'tm_id', snap.tm_id,
        'payload', snap.payload,
        'refreshed_at', snap.refreshed_at
      )
      order by snap.tm_id
    ),
    '[]'::jsonb
  )
  from public.tm_player_profile_snapshots snap
  join public.tm_verified_player_profile_scope scope on scope.tm_id = snap.tm_id
  where snap.tm_id = any(coalesce(p_tm_ids, array[]::text[]));
$function$;

-- The refresh runner can process only queue rows covered by the verified intersection.
do $scope_refresh_patch$
declare
  v_definition text;
  v_patched text;
  v_next text;
begin
  v_definition := pg_catalog.pg_get_functiondef(
    'public.tm_refresh_player_profile_snapshots(integer)'::regprocedure
  );
  v_patched := v_definition;

  -- Each replacement includes the following newline/statement so it cannot
  -- match the prefix of an already-patched JOIN on a second migration run.
  if pg_catalog.position(
    'from public.tm_player_profile_snapshot_refresh_queue q join public.tm_verified_player_profile_scope scope on scope.tm_id = q.tm_id'
    in v_definition
  ) = 0 then
    v_next := pg_catalog.replace(
      v_patched,
      E'from public.tm_player_profile_snapshot_refresh_queue q\n    order by q.requested_at, q.tm_id',
      E'from public.tm_player_profile_snapshot_refresh_queue q join public.tm_verified_player_profile_scope scope on scope.tm_id = q.tm_id\n    order by q.requested_at, q.tm_id'
    );
    if v_next = v_patched then
      raise exception 'Could not scope tm_refresh_player_profile_snapshots queue selection';
    end if;
    v_patched := v_next;
  end if;

  if pg_catalog.position(
    'from public.tm_player_profile_snapshot_refresh_queue q join public.tm_verified_player_profile_scope scope on scope.tm_id = q.tm_id;'
    in v_definition
  ) = 0 then
    v_next := pg_catalog.replace(
      v_patched,
      E'from public.tm_player_profile_snapshot_refresh_queue;\n\n  return jsonb_build_object',
      E'from public.tm_player_profile_snapshot_refresh_queue q join public.tm_verified_player_profile_scope scope on scope.tm_id = q.tm_id;\n\n  return jsonb_build_object'
    );
    if v_next = v_patched then
      raise exception 'Could not scope tm_refresh_player_profile_snapshots remaining count';
    end if;
    v_patched := v_next;
  end if;

  if v_patched <> v_definition then
    execute v_patched;
  end if;
end;
$scope_refresh_patch$;

-- Source-change triggers must not enqueue a player unless the legacy ID scope approves it.
do $scope_trigger_patch$
declare
  v_definition text;
  v_patched text;
begin
  v_definition := pg_catalog.pg_get_functiondef(
    'public.tm_enqueue_player_profile_snapshot()'::regprocedure
  );
  if pg_catalog.position(
    'where exists (select 1 from public.tm_verified_player_profile_scope s where s.tm_id = v_id)'
    in v_definition
  ) = 0 then
    v_patched := pg_catalog.replace(
      v_definition,
      $old$insert into public.tm_player_profile_snapshot_refresh_queue (tm_id, requested_at, reason)
      values (v_id, now(), tg_table_name || ':' || pg_catalog.lower(tg_op))
      on conflict (tm_id) do nothing;$old$,
      $new$insert into public.tm_player_profile_snapshot_refresh_queue (tm_id, requested_at, reason)
      select v_id, now(), tg_table_name || ':' || pg_catalog.lower(tg_op)
      where exists (select 1 from public.tm_verified_player_profile_scope s where s.tm_id = v_id)
      on conflict (tm_id) do nothing;$new$
    );
    if v_patched = v_definition then
      raise exception 'Could not scope tm_enqueue_player_profile_snapshot trigger function';
    end if;
    execute v_patched;
  end if;
end;
$scope_trigger_patch$;

-- Storage reports now describe verified profile scope rather than every imported row
-- in the mistakenly mirrored roster tables.
do $scope_storage_patch$
declare
  v_definition text;
  v_patched text;
begin
  v_definition := pg_catalog.pg_get_functiondef(
    'public.tm_storage_budget_status()'::regprocedure
  );

  -- Storage metrics are either all on the canonical source or all on the
  -- verified profile scope. Skip a complete prior patch on repeat execution.
  if pg_catalog.position(
    '''player_count'', (select count(*) from public.tm_verified_player_profile_scope),'
    in v_definition
  ) = 0 then
    v_patched := v_definition;
    v_patched := pg_catalog.replace(
      v_patched,
      '''player_count'', (select count(*) from public.tm_players),',
      '''player_count'', (select count(*) from public.tm_verified_player_profile_scope),'
    );
    v_patched := pg_catalog.replace(
      v_patched,
      '''snapshot_count'', (select count(*) from public.tm_player_profile_snapshots),',
      '''snapshot_count'', (select count(*) from public.tm_player_profile_snapshots snap join public.tm_verified_player_profile_scope scope on scope.tm_id = snap.tm_id),'
    );
    v_patched := pg_catalog.replace(
      v_patched,
      '''queue_count'', (select count(*) from public.tm_player_profile_snapshot_refresh_queue),',
      '''queue_count'', (select count(*) from public.tm_player_profile_snapshot_refresh_queue q join public.tm_verified_player_profile_scope scope on scope.tm_id = q.tm_id),'
    );
    v_patched := pg_catalog.replace(
      v_patched,
      '''profiles_ready'', (
      (select count(*) from public.tm_players) =
      (select count(*) from public.tm_player_profile_snapshots)
    )',
      '''profiles_ready'', (
      (select count(*) from public.tm_verified_player_profile_scope) > 0
      and (select count(*) from public.tm_verified_player_profile_scope) =
          (select count(*) from public.tm_player_profile_snapshots snap join public.tm_verified_player_profile_scope scope on scope.tm_id = snap.tm_id)
      and (select count(*) from public.tm_player_profile_snapshot_refresh_queue q join public.tm_verified_player_profile_scope scope on scope.tm_id = q.tm_id) = 0
    )'
    );
    if v_patched = v_definition then
      raise exception 'Could not patch verified-scope storage metrics';
    end if;
    execute v_patched;
  end if;
end;
$scope_storage_patch$;

revoke all on function public.tm_sync_verified_player_profile_scope(text[],text) from public, anon, authenticated;
revoke all on function public.tm_enqueue_player_profile_snapshots(text[],text) from public, anon, authenticated;
revoke all on function public.tm_enqueue_all_player_profile_snapshots() from public, anon, authenticated;
revoke all on function public.tm_player_profile_snapshot_get(text) from public, anon, authenticated;
revoke all on function public.tm_player_profile_snapshot_read(text) from public, anon, authenticated;
revoke all on function public.tm_player_profile_snapshot_read_batch(text[]) from public, anon, authenticated;
revoke all on function public.tm_refresh_player_profile_snapshots(integer) from public, anon, authenticated;

grant execute on function public.tm_sync_verified_player_profile_scope(text[],text) to service_role;
grant execute on function public.tm_enqueue_player_profile_snapshots(text[],text) to service_role;
grant execute on function public.tm_enqueue_all_player_profile_snapshots() to service_role;
grant execute on function public.tm_player_profile_snapshot_get(text) to service_role;
grant execute on function public.tm_player_profile_snapshot_read(text) to service_role;
grant execute on function public.tm_player_profile_snapshot_read_batch(text[]) to service_role;
grant execute on function public.tm_refresh_player_profile_snapshots(integer) to service_role;

comment on table public.tm_verified_player_profile_scope is
  'Allowlist of player IDs proven to exist in canonical legacy Supabase; no team or player roster data is copied into this table.';
comment on function public.tm_sync_verified_player_profile_scope(text[],text) is
  'Replaces the scope only with a non-empty ID intersection supplied by the dual-project planner; prunes unverified queue rows and enqueues missing scoped snapshots.';
comment on function public.tm_player_profile_snapshot_read(text) is
  'Returns a prepared profile snapshot only when its player ID is in the verified legacy scope.';
comment on function public.tm_player_profile_snapshot_read_batch(text[]) is
  'Returns only prepared snapshots whose IDs are in the verified legacy scope.';

notify pgrst, 'reload schema';
commit;
