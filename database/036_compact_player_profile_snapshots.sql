-- 036: remove duplicated recent-match JSON from prepared player snapshots.
-- The full appearances array already contains every item in recent_appearances.
-- The Worker prefers appearances and uses recent_appearances only as a fallback.
-- Keep the complete appearances array so the profile UI retains the same match history.

begin;

-- The previous app-specific guard stopped all updates at 350 MiB even though
-- the project still has headroom below the Supabase Free database quota.
-- Keep a 50 MiB buffer under the 500 MiB project cap and retain the WAL/combined guards.
do $guard$
declare
  v_definition text;
  v_patched text;
begin
  select pg_catalog.pg_get_functiondef(
    'public.tm_enforce_storage_budget()'::regprocedure
  ) into v_definition;

  v_patched := pg_catalog.replace(
    v_definition,
    '350::bigint * 1048576',
    '450::bigint * 1048576'
  );
  v_patched := pg_catalog.replace(
    v_patched,
    'database 350 MiB',
    'database 450 MiB'
  );

  if v_patched = v_definition
     or pg_catalog.strpos(v_patched, 'database 450 MiB') = 0 then
    raise exception 'Storage guard update aborted: expected 350 MiB limit was not found';
  end if;

  execute v_patched;
end;
$guard$;

do $migration$
declare
  v_definition text;
  v_patched text;
  v_duplicate_block text := E',\n    \'recent_appearances\', coalesce((\n      select jsonb_agg(to_jsonb(a) - \'updated_at\' - \'match_key\' order by a.played_at desc, a.id desc)\n      from (select * from distinct_appearances order by played_at desc, id desc limit 13) a\n    ), \'[]\'::jsonb)';
begin
  -- Guard the data transformation: every saved recent list must be contained
  -- in the full appearances list before the duplicate field is removed.
  if exists (
    select 1
    from public.tm_player_profile_snapshots s
    where s.payload ? 'recent_appearances'
      and (
        jsonb_typeof(s.payload->'appearances') is distinct from 'array'
        or jsonb_typeof(s.payload->'recent_appearances') is distinct from 'array'
        or not ((s.payload->'appearances') @> (s.payload->'recent_appearances'))
      )
  ) then
    raise exception 'Snapshot compaction aborted: recent_appearances is not fully contained in appearances';
  end if;

  select pg_catalog.pg_get_functiondef(
    'public.tm_player_profile_bundle(text)'::regprocedure
  ) into v_definition;

  if pg_catalog.strpos(v_definition, '''recent_appearances''') = 0 then
    raise exception 'Snapshot compaction aborted: expected recent_appearances field was not found in profile bundle';
  end if;

  v_patched := pg_catalog.replace(v_definition, v_duplicate_block, '');
  if v_patched = v_definition then
    raise exception 'Snapshot compaction aborted: SQL bundle block did not match exactly';
  end if;

  execute v_patched;
end;
$migration$;

-- Existing snapshots are compacted in place. No source/history tables are changed.
update public.tm_player_profile_snapshots
set payload = payload - 'recent_appearances'
where payload ? 'recent_appearances';

comment on function public.tm_player_profile_bundle(text) is
  'Prepared player profile bundle; keeps full appearances once and avoids a duplicate recent_appearances array.';
comment on table public.tm_player_profile_snapshots is
  'Prepared JSONB profile bundles; full appearance history is stored once per snapshot.';

notify pgrst, 'reload schema';
commit;
