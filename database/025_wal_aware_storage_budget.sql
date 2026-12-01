-- 025: WAL-aware Free-plan storage budget.
-- Database quota and disk usage are distinct; WAL consumes disk separately.

begin;

create or replace function public.tm_storage_budget_status()
returns jsonb
language sql
stable
security definer
set search_path = ''
as $function$
  with usage as (
    select
      pg_catalog.pg_database_size(pg_catalog.current_database())::bigint as database_bytes,
      coalesce((select sum(w.size)::bigint from pg_catalog.pg_ls_waldir() w), 0)::bigint as wal_bytes
  )
  select jsonb_build_object(
    'database_bytes', usage.database_bytes,
    'database_mb', round(usage.database_bytes::numeric / 1048576, 2),
    'wal_bytes', usage.wal_bytes,
    'wal_mb', round(usage.wal_bytes::numeric / 1048576, 2),
    'database_plus_wal_bytes', usage.database_bytes + usage.wal_bytes,
    'database_plus_wal_mb', round((usage.database_bytes + usage.wal_bytes)::numeric / 1048576, 2),
    'soft_limit_bytes', 300::bigint * 1048576,
    'hard_limit_bytes', 350::bigint * 1048576,
    'soft_limit_mb', 300,
    'hard_limit_mb', 350,
    'wal_soft_limit_bytes', 250::bigint * 1048576,
    'wal_hard_limit_bytes', 400::bigint * 1048576,
    'wal_soft_limit_mb', 250,
    'wal_hard_limit_mb', 400,
    'combined_soft_limit_bytes', 550::bigint * 1048576,
    'combined_hard_limit_bytes', 700::bigint * 1048576,
    'combined_soft_limit_mb', 550,
    'combined_hard_limit_mb', 700,
    'player_count', (select count(*) from public.tm_players),
    'snapshot_count', (select count(*) from public.tm_player_profile_snapshots),
    'queue_count', (select count(*) from public.tm_player_profile_snapshot_refresh_queue),
    'profiles_ready', (
      (select count(*) from public.tm_players) =
      (select count(*) from public.tm_player_profile_snapshots)
    )
  )
  from usage;
$function$;

create or replace function public.tm_enforce_storage_budget()
returns trigger
language plpgsql
security definer
set search_path = ''
as $function$
declare
  v_database_bytes bigint;
  v_wal_bytes bigint;
  v_combined_bytes bigint;
begin
  v_database_bytes := pg_catalog.pg_database_size(pg_catalog.current_database());
  select coalesce(sum(w.size)::bigint, 0)
  into v_wal_bytes
  from pg_catalog.pg_ls_waldir() w;
  v_combined_bytes := v_database_bytes + v_wal_bytes;

  if v_database_bytes >= 350::bigint * 1048576
     or v_wal_bytes >= 400::bigint * 1048576
     or v_combined_bytes >= 700::bigint * 1048576 then
    raise exception using
      errcode = '54000',
      message = 'SKORHANE_STORAGE_BUDGET_EXCEEDED',
      detail = format(
        'Bulk writes stopped: database=%s MiB, WAL=%s MiB, database+WAL=%s MiB. '
        'Free-plan safety limits are database 350 MiB, WAL 400 MiB, combined 700 MiB. '
        'DELETE operations remain available.',
        round(v_database_bytes::numeric / 1048576, 2),
        round(v_wal_bytes::numeric / 1048576, 2),
        round(v_combined_bytes::numeric / 1048576, 2)
      );
  end if;
  return null;
end;
$function$;

revoke all on function public.tm_storage_budget_status() from public, anon, authenticated;
grant execute on function public.tm_storage_budget_status() to service_role;
revoke all on function public.tm_enforce_storage_budget() from public, anon, authenticated;

do $budget_queue_trigger$
begin
  if pg_catalog.to_regclass('public.tm_player_profile_snapshot_refresh_queue') is not null then
    execute 'drop trigger if exists trg_storage_budget_tm_player_profile_snapshot_refresh_queue on public.tm_player_profile_snapshot_refresh_queue';
    execute 'create trigger trg_storage_budget_tm_player_profile_snapshot_refresh_queue before insert or update on public.tm_player_profile_snapshot_refresh_queue for each statement execute function public.tm_enforce_storage_budget()';
  end if;
end;
$budget_queue_trigger$;

comment on function public.tm_storage_budget_status() is
  'Shows database bytes, WAL bytes and combined storage estimate. Soft stops: DB 300 MiB, WAL 250 MiB, combined 550 MiB. Hard write stops: DB 350 MiB, WAL 400 MiB, combined 700 MiB.';
comment on function public.tm_enforce_storage_budget() is
  'Blocks INSERT/UPDATE above DB 350 MiB, WAL 400 MiB, or combined database plus WAL 700 MiB; DELETE remains available.';

notify pgrst, 'reload schema';
commit;