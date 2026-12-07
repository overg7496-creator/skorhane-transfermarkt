-- 037: prevent the snapshot preservation merge from restoring the removed duplicate array.
-- The Worker consumes the complete appearances array; recent_appearances is redundant.

begin;

do $migration$
declare
  v_definition text;
  v_patched text;
  v_old text := 'set payload = public.tm_profile_jsonb_preserve_existing(excluded.payload, tm_player_profile_snapshots.payload),';
  v_new text := 'set payload = (public.tm_profile_jsonb_preserve_existing(excluded.payload, tm_player_profile_snapshots.payload) - ''recent_appearances''),';
begin
  select pg_catalog.pg_get_functiondef(
    'public.tm_refresh_player_profile_snapshots(integer)'::regprocedure
  ) into v_definition;

  if pg_catalog.strpos(v_definition, v_new) > 0 then
    return;
  end if;

  v_patched := pg_catalog.replace(v_definition, v_old, v_new);
  if v_patched = v_definition then
    raise exception 'Snapshot refresh patch aborted: expected preservation-aware upsert was not found';
  end if;

  execute v_patched;
end;
$migration$;

comment on function public.tm_refresh_player_profile_snapshots(integer) is
  'Refreshes prepared profiles while preserving useful fields and excluding the redundant recent_appearances copy.';

notify pgrst, 'reload schema';
commit;
