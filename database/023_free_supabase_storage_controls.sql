-- 023: Free-plan storage controls for on-demand player snapshots.
-- Apply AFTER 021_prebuilt_player_profile_snapshots.sql and
-- 022_profile_read_model_swr_idb.sql, and BEFORE importing bulk player data.
--
-- New rows do not enqueue every player for a full JSON snapshot. A snapshot is
-- queued when the Worker actually reads that player's profile. UPDATE/DELETE
-- still invalidate existing snapshots after later corrections.

begin;

do $migration$
declare
  v_table text;
  v_trigger text;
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
    if to_regclass('public.' || v_table) is not null then
      v_trigger := 'trg_profile_snapshot_' || v_table;
      execute format('drop trigger if exists %I on public.%I', v_trigger, v_table);
      execute format(
        'create trigger %I after update or delete on public.%I for each row execute function public.tm_enqueue_player_profile_snapshot()',
        v_trigger,
        v_table
      );
    end if;
  end loop;
end;
$migration$;

create index if not exists tm_player_profile_snapshots_refreshed_idx
  on public.tm_player_profile_snapshots (refreshed_at desc, tm_id);

create or replace function public.tm_prune_player_profile_snapshots(
  p_keep integer default 400
)
returns integer
language plpgsql
security definer
set search_path = ''
as $function$
declare
  v_keep integer := greatest(100, least(coalesce(p_keep, 400), 1000));
  v_deleted integer := 0;
begin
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

revoke all on function public.tm_prune_player_profile_snapshots(integer)
  from public, anon, authenticated;
grant execute on function public.tm_prune_player_profile_snapshots(integer)
  to service_role;

comment on function public.tm_prune_player_profile_snapshots(integer) is
  'Keeps only the newest N prepared player snapshots (100..1000); snapshots can be regenerated from normalized source tables.';

notify pgrst, 'reload schema';
commit;
