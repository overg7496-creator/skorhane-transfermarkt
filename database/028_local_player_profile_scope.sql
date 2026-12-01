-- The dedicated profile project is now self-contained for player-profile reads.
-- Only numeric player IDs already present in this project's tm_players table are in scope.
-- No legacy/core Supabase connection is used by this allowlist.

alter table public.tm_verified_player_profile_scope
  drop constraint if exists tm_verified_player_profile_scope_source_project_ref_check;

alter table public.tm_verified_player_profile_scope
  add constraint tm_verified_player_profile_scope_source_project_ref_check
  check (source_project_ref = 'olhrzxtwpxdwsnifpnlu');

comment on table public.tm_verified_player_profile_scope is
  'Allowlist of numeric player IDs that exist in this same profile-store project. No legacy Supabase connection is required.';

create or replace function public.tm_sync_local_player_profile_scope(p_force_refresh boolean default false)
returns jsonb
language plpgsql
security definer
set search_path to ''
as $function$
declare
  v_scope_count integer := 0;
  v_queued_count integer := 0;
  v_snapshot_count integer := 0;
begin
  if not exists (
    select 1 from public.tm_players p
    where p.tm_id ~ '^[0-9]+$'
  ) then
    raise exception 'LOCAL_PROFILE_SCOPE_EMPTY: no numeric player IDs found in this profile store';
  end if;

  insert into public.tm_verified_player_profile_scope (tm_id, source_project_ref, verified_at)
  select p.tm_id, 'olhrzxtwpxdwsnifpnlu', now()
  from public.tm_players p
  where p.tm_id ~ '^[0-9]+$'
  on conflict (tm_id) do update
    set source_project_ref = excluded.source_project_ref,
        verified_at = excluded.verified_at;

  delete from public.tm_verified_player_profile_scope s
  where not exists (
    select 1 from public.tm_players p
    where p.tm_id = s.tm_id and p.tm_id ~ '^[0-9]+
    into v_scope_count
  from public.tm_verified_player_profile_scope s
  join public.tm_players p on p.tm_id = s.tm_id
  where s.source_project_ref = 'olhrzxtwpxdwsnifpnlu';

  if v_scope_count < 1 then
    raise exception 'LOCAL_PROFILE_SCOPE_EMPTY: no local player rows were verified';
  end if;

  if coalesce(p_force_refresh, false) then
    insert into public.tm_player_profile_snapshot_refresh_queue (tm_id, requested_at, reason)
    select s.tm_id, now(), 'local_player_profile_prebuild'
    from public.tm_verified_player_profile_scope s
    join public.tm_players p on p.tm_id = s.tm_id
    on conflict (tm_id) do update
      set requested_at = now(),
          reason = 'local_player_profile_prebuild';
  else
    insert into public.tm_player_profile_snapshot_refresh_queue (tm_id, requested_at, reason)
    select s.tm_id, now(), 'local_player_profile_missing_snapshot'
    from public.tm_verified_player_profile_scope s
    join public.tm_players p on p.tm_id = s.tm_id
    left join public.tm_player_profile_snapshots snap on snap.tm_id = s.tm_id
    where snap.tm_id is null
    on conflict (tm_id) do nothing;
  end if;

  get diagnostics v_queued_count = row_count;

  select count(*)::integer
    into v_snapshot_count
  from public.tm_player_profile_snapshots snap
  join public.tm_verified_player_profile_scope s on s.tm_id = snap.tm_id;

  return pg_catalog.jsonb_build_object(
    'verified', true,
    'source', 'same_profile_store',
    'scope_count', v_scope_count,
    'snapshots_ready', v_snapshot_count,
    'queue_upserted', v_queued_count,
    'queued_in_scope', (
      select count(*) from public.tm_player_profile_snapshot_refresh_queue q
      join public.tm_verified_player_profile_scope s on s.tm_id = q.tm_id
    )
  );
end;
$function$;

revoke all on function public.tm_sync_local_player_profile_scope(boolean) from public;
revoke all on function public.tm_sync_local_player_profile_scope(boolean) from anon;
revoke all on function public.tm_sync_local_player_profile_scope(boolean) from authenticated;
grant execute on function public.tm_sync_local_player_profile_scope(boolean) to service_role;

  );

  select count(*)::integer
    into v_scope_count
  from public.tm_verified_player_profile_scope s
  join public.tm_players p on p.tm_id = s.tm_id
  where s.source_project_ref = 'olhrzxtwpxdwsnifpnlu';

  if v_scope_count < 1 then
    raise exception 'LOCAL_PROFILE_SCOPE_EMPTY: no local player rows were verified';
  end if;

  if coalesce(p_force_refresh, false) then
    insert into public.tm_player_profile_snapshot_refresh_queue (tm_id, requested_at, reason)
    select s.tm_id, now(), 'local_player_profile_prebuild'
    from public.tm_verified_player_profile_scope s
    join public.tm_players p on p.tm_id = s.tm_id
    on conflict (tm_id) do update
      set requested_at = now(),
          reason = 'local_player_profile_prebuild';
  else
    insert into public.tm_player_profile_snapshot_refresh_queue (tm_id, requested_at, reason)
    select s.tm_id, now(), 'local_player_profile_missing_snapshot'
    from public.tm_verified_player_profile_scope s
    join public.tm_players p on p.tm_id = s.tm_id
    left join public.tm_player_profile_snapshots snap on snap.tm_id = s.tm_id
    where snap.tm_id is null
    on conflict (tm_id) do nothing;
  end if;

  get diagnostics v_queued_count = row_count;

  select count(*)::integer
    into v_snapshot_count
  from public.tm_player_profile_snapshots snap
  join public.tm_verified_player_profile_scope s on s.tm_id = snap.tm_id;

  return pg_catalog.jsonb_build_object(
    'verified', true,
    'source', 'same_profile_store',
    'scope_count', v_scope_count,
    'snapshots_ready', v_snapshot_count,
    'queue_upserted', v_queued_count,
    'queued_in_scope', (
      select count(*) from public.tm_player_profile_snapshot_refresh_queue q
      join public.tm_verified_player_profile_scope s on s.tm_id = q.tm_id
    )
  );
end;
$function$;

revoke all on function public.tm_sync_local_player_profile_scope(boolean) from public;
revoke all on function public.tm_sync_local_player_profile_scope(boolean) from anon;
revoke all on function public.tm_sync_local_player_profile_scope(boolean) from authenticated;
grant execute on function public.tm_sync_local_player_profile_scope(boolean) to service_role;
