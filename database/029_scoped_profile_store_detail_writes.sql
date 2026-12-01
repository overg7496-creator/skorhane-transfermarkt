-- 029: Allow only verified local player-detail writes in the supplementary profile store.
-- No writes are enabled for team rosters, club directories, or league data.
-- The legacy/core Supabase project is not accessed by this migration.

begin;

create or replace function public.tm_profile_store_write_quarantine()
returns trigger
language plpgsql
security definer
set search_path = ''
as $function$
declare
  v_new jsonb := '{}'::jsonb;
  v_old jsonb := '{}'::jsonb;
  v_new_id text;
  v_old_id text;
  v_new_allowed boolean := false;
  v_old_allowed boolean := false;
  v_new_type text;
  v_old_type text;
  v_new_source text;
  v_old_source text;
begin
  if tg_table_name = 'tm_players' and tg_op = 'DELETE' then
    raise exception 'PROFILE_STORE_PLAYER_DELETE_BLOCKED: player directory rows cannot be deleted from the profile store'
      using errcode = '55000';
  end if;

  if tg_op <> 'DELETE' then v_new := pg_catalog.to_jsonb(new); end if;
  if tg_op <> 'INSERT' then v_old := pg_catalog.to_jsonb(old); end if;

  if tg_table_name in (
    'tm_players','tm_player_season_stats','tm_transfers','tm_market_values',
    'tm_injuries','tm_appearances','tm_live_appearance_contributions',
    'tm_league_player_season_totals_cache'
  ) then
    v_new_id := nullif(pg_catalog.btrim(coalesce(v_new->>'tm_id', '')), '');
    v_old_id := nullif(pg_catalog.btrim(coalesce(v_old->>'tm_id', '')), '');
    v_new_allowed := true;
    v_old_allowed := true;
  elsif tg_table_name = 'tm_source_records' then
    v_new_id := nullif(pg_catalog.btrim(coalesce(v_new->>'external_id', '')), '');
    v_old_id := nullif(pg_catalog.btrim(coalesce(v_old->>'external_id', '')), '');
    v_new_type := coalesce(v_new->>'record_type', '');
    v_old_type := coalesce(v_old->>'record_type', '');
    v_new_source := coalesce(v_new->>'source', '');
    v_old_source := coalesce(v_old->>'source', '');

    v_new_allowed :=
      (v_new_source = 'felipeall' and v_new_type in (
        'player_profile','player_stats','player_transfers','player_market_values',
        'player_injuries','player_absences','current_season_matches','player_detail_queue'
      )) or
      (v_new_source = 'transfermarkt_native' and v_new_type = 'player_native_details');

    v_old_allowed :=
      (v_old_source = 'felipeall' and v_old_type in (
        'player_profile','player_stats','player_transfers','player_market_values',
        'player_injuries','player_absences','current_season_matches','player_detail_queue'
      )) or
      (v_old_source = 'transfermarkt_native' and v_old_type = 'player_native_details');
  end if;

  if tg_op = 'INSERT' and not v_new_allowed
     or tg_op = 'DELETE' and not v_old_allowed
     or tg_op = 'UPDATE' and (not v_new_allowed or not v_old_allowed) then
    raise exception 'PROFILE_STORE_WRITE_BLOCKED: table % is not an approved player-detail destination', tg_table_name
      using errcode = '55000';
  end if;

  if tg_op = 'UPDATE' and v_new_id is distinct from v_old_id then
    raise exception 'PROFILE_STORE_ID_CHANGE_BLOCKED: player IDs cannot be changed in table %', tg_table_name
      using errcode = '55000';
  end if;

  if tg_op <> 'DELETE' and (
    v_new_id is null or v_new_id !~ '^[0-9]+$'
    or not exists (select 1 from public.tm_verified_player_profile_scope s
                   where s.tm_id = v_new_id and s.source_project_ref = 'olhrzxtwpxdwsnifpnlu')
  ) then
    raise exception 'PROFILE_STORE_SCOPE_REJECTED: new player ID % is not in the local verified profile scope',
      coalesce(v_new_id, '<empty>') using errcode = '55000';
  end if;

  if tg_op <> 'INSERT' and (
    v_old_id is null or v_old_id !~ '^[0-9]+$'
    or not exists (select 1 from public.tm_verified_player_profile_scope s
                   where s.tm_id = v_old_id and s.source_project_ref = 'olhrzxtwpxdwsnifpnlu')
  ) then
    raise exception 'PROFILE_STORE_SCOPE_REJECTED: old player ID % is not in the local verified profile scope',
      coalesce(v_old_id, '<empty>') using errcode = '55000';
  end if;

  if tg_op = 'DELETE' then return old; end if;
  return new;
end;
$function$;

comment on function public.tm_profile_store_write_quarantine() is
  'Allows only approved player-detail and derived appearance writes for numeric IDs in the local verified profile scope. Team/roster writes and player-directory deletion remain blocked.';

notify pgrst, 'reload schema';
commit;
