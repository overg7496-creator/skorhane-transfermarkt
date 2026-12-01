-- Harden the roster seed RPC against missing (NULL) club IDs.
create or replace function public.tm_register_priority_league_roster_batch(p_rows jsonb)
returns jsonb
language plpgsql
security definer
set search_path to ''
as $function$
declare
  v_row jsonb;
  v_player jsonb;
  v_tm_id text;
  v_competition_id text;
  v_competition_name text;
  v_season_id text;
  v_expected_name text;
  v_seen integer := 0;
  v_new_players integer := 0;
  v_memberships integer := 0;
  v_payload jsonb;
begin
  if pg_catalog.jsonb_typeof(p_rows) is distinct from 'array' then
    raise exception 'PRIORITY_SEED_INVALID_BATCH: p_rows must be a JSON array';
  end if;
  if pg_catalog.jsonb_array_length(p_rows) < 1
     or pg_catalog.jsonb_array_length(p_rows) > 150 then
    raise exception 'PRIORITY_SEED_BATCH_SIZE: batches must contain 1 to 150 players';
  end if;

  for v_row in select value from pg_catalog.jsonb_array_elements(p_rows)
  loop
    v_competition_id := nullif(pg_catalog.btrim(coalesce(v_row->>'competition_id','')), '');
    v_competition_name := nullif(pg_catalog.btrim(coalesce(v_row->>'competition_name','')), '');
    v_season_id := nullif(pg_catalog.btrim(coalesce(v_row->>'season_id','')), '');
    v_tm_id := nullif(pg_catalog.btrim(coalesce(v_row->>'tm_id','')), '');
    v_player := v_row->'player';

    v_expected_name := case v_competition_id
      when 'TR1' then 'Süper Lig'
      when 'TR2' then '1. Lig'
      when 'GB1' then 'Premier League'
      when 'ES1' then 'LaLiga'
      when 'L1' then 'Bundesliga'
      when 'IT1' then 'Serie A'
      when 'FR1' then 'Ligue 1'
      else null
    end;

    if v_expected_name is null
       or v_competition_name is distinct from v_expected_name
       or v_season_id is distinct from '2026'
       or v_tm_id is null or v_tm_id !~ '^[0-9]+$'
       or pg_catalog.jsonb_typeof(v_player) is distinct from 'object'
       or nullif(pg_catalog.btrim(coalesce(v_player->>'name','')), '') is null
       or coalesce(nullif(pg_catalog.btrim(coalesce(v_row->>'club_id','')), ''), '') !~ '^[0-9]+
       or nullif(pg_catalog.btrim(coalesce(v_row->>'club_name','')), '') is null then
      raise exception 'PRIORITY_SEED_INVALID_PLAYER: league/season/player/club validation failed for %', coalesce(v_tm_id,'<empty>');
    end if;
    v_seen := v_seen + 1;
  end loop;

  select count(distinct x.tm_id)::integer
    into v_new_players
  from (
    select pg_catalog.btrim(value->>'tm_id') as tm_id
    from pg_catalog.jsonb_array_elements(p_rows)
  ) x
  where not exists (select 1 from public.tm_players p where p.tm_id = x.tm_id);

  insert into public.tm_verified_player_profile_scope (tm_id, source_project_ref, verified_at)
  select distinct pg_catalog.btrim(value->>'tm_id'), 'olhrzxtwpxdwsnifpnlu', pg_catalog.now()
  from pg_catalog.jsonb_array_elements(p_rows)
  on conflict (tm_id) do update
    set source_project_ref = excluded.source_project_ref,
        verified_at = excluded.verified_at;

  for v_row in select value from pg_catalog.jsonb_array_elements(p_rows)
  loop
    v_tm_id := pg_catalog.btrim(v_row->>'tm_id');
    v_player := v_row->'player';

    v_payload := pg_catalog.jsonb_build_object(
      'name', v_player->>'name',
      'team_name', coalesce(nullif(v_player->>'team_name',''), v_row->>'club_name'),
      'position', v_player->'position',
      'photo_url', v_player->'photo_url',
      'current_market_value_eur',
        case when coalesce(v_player->>'current_market_value_eur','') ~ '^[0-9]+(\.[0-9]+)?$'
             then v_player->'current_market_value_eur' else 'null'::jsonb end,
      'current_market_value_text', v_player->'current_market_value_text',
      'current_market_value_observed_at', v_player->'current_market_value_observed_at',
      'is_active', true,
      'profile_payload', pg_catalog.jsonb_build_object(
        'priority_league_roster', pg_catalog.jsonb_build_object(
          'competition_id', v_row->>'competition_id',
          'competition_name', v_row->>'competition_name',
          'season_id', v_row->>'season_id',
          'club_id', v_row->>'club_id',
          'club_name', v_row->>'club_name'
        )
      )
    );

    perform public.tm_upsert_player(v_tm_id, 'felipeall', v_payload);

    insert into public.tm_profile_seed_memberships (
      competition_id, competition_name, season_id, club_id, club_name,
      tm_id, player_name, position, photo_url, shirt_number, age,
      nationality, contract_expires, market_value_eur, payload, captured_at
    ) values (
      v_row->>'competition_id', v_row->>'competition_name', v_row->>'season_id',
      v_row->>'club_id', v_row->>'club_name', v_tm_id, v_player->>'name',
      nullif(v_player->>'position',''), nullif(v_player->>'photo_url',''),
      case when coalesce(v_player->>'shirt_number','') ~ '^[0-9]+$'
           then (v_player->>'shirt_number')::integer else null end,
      case when coalesce(v_player->>'age','') ~ '^[0-9]+$'
           then (v_player->>'age')::integer else null end,
      case when v_player ? 'nationality' and v_player->'nationality' <> 'null'::jsonb
           then v_player->'nationality' else null end,
      nullif(v_player->>'contract_expires',''),
      case when coalesce(v_player->>'current_market_value_eur','') ~ '^[0-9]+(\.[0-9]+)?$'
           then (v_player->>'current_market_value_eur')::numeric else null end,
      v_player, pg_catalog.now()
    )
    on conflict (competition_id, season_id, club_id, tm_id) do update set
      competition_name = excluded.competition_name,
      club_name = excluded.club_name,
      player_name = excluded.player_name,
      position = coalesce(excluded.position, tm_profile_seed_memberships.position),
      photo_url = coalesce(excluded.photo_url, tm_profile_seed_memberships.photo_url),
      shirt_number = coalesce(excluded.shirt_number, tm_profile_seed_memberships.shirt_number),
      age = coalesce(excluded.age, tm_profile_seed_memberships.age),
      nationality = coalesce(excluded.nationality, tm_profile_seed_memberships.nationality),
      contract_expires = coalesce(excluded.contract_expires, tm_profile_seed_memberships.contract_expires),
      market_value_eur = coalesce(excluded.market_value_eur, tm_profile_seed_memberships.market_value_eur),
      payload = public.tm_merge_jsonb(tm_profile_seed_memberships.payload, excluded.payload),
      captured_at = pg_catalog.now();

    v_memberships := v_memberships + 1;
  end loop;

  return pg_catalog.jsonb_build_object(
    'ok', true,
    'players_seen', v_seen,
    'new_players_added', v_new_players,
    'memberships_upserted', v_memberships,
    'competition_id', (p_rows->0)->>'competition_id',
    'season_id', (p_rows->0)->>'season_id'
  );
end;
$function$;

revoke all on function public.tm_register_priority_league_roster_batch(jsonb) from public, anon, authenticated;
grant execute on function public.tm_register_priority_league_roster_batch(jsonb) to service_role;

       or nullif(pg_catalog.btrim(coalesce(v_row->>'club_name','')), '') is null then
      raise exception 'PRIORITY_SEED_INVALID_PLAYER: league/season/player/club validation failed for %', coalesce(v_tm_id,'<empty>');
    end if;
    v_seen := v_seen + 1;
  end loop;

  select count(distinct x.tm_id)::integer
    into v_new_players
  from (
    select pg_catalog.btrim(value->>'tm_id') as tm_id
    from pg_catalog.jsonb_array_elements(p_rows)
  ) x
  where not exists (select 1 from public.tm_players p where p.tm_id = x.tm_id);

  insert into public.tm_verified_player_profile_scope (tm_id, source_project_ref, verified_at)
  select distinct pg_catalog.btrim(value->>'tm_id'), 'olhrzxtwpxdwsnifpnlu', pg_catalog.now()
  from pg_catalog.jsonb_array_elements(p_rows)
  on conflict (tm_id) do update
    set source_project_ref = excluded.source_project_ref,
        verified_at = excluded.verified_at;

  for v_row in select value from pg_catalog.jsonb_array_elements(p_rows)
  loop
    v_tm_id := pg_catalog.btrim(v_row->>'tm_id');
    v_player := v_row->'player';

    v_payload := pg_catalog.jsonb_build_object(
      'name', v_player->>'name',
      'team_name', coalesce(nullif(v_player->>'team_name',''), v_row->>'club_name'),
      'position', v_player->'position',
      'photo_url', v_player->'photo_url',
      'current_market_value_eur',
        case when coalesce(v_player->>'current_market_value_eur','') ~ '^[0-9]+(\.[0-9]+)?$'
             then v_player->'current_market_value_eur' else 'null'::jsonb end,
      'current_market_value_text', v_player->'current_market_value_text',
      'current_market_value_observed_at', v_player->'current_market_value_observed_at',
      'is_active', true,
      'profile_payload', pg_catalog.jsonb_build_object(
        'priority_league_roster', pg_catalog.jsonb_build_object(
          'competition_id', v_row->>'competition_id',
          'competition_name', v_row->>'competition_name',
          'season_id', v_row->>'season_id',
          'club_id', v_row->>'club_id',
          'club_name', v_row->>'club_name'
        )
      )
    );

    perform public.tm_upsert_player(v_tm_id, 'felipeall', v_payload);

    insert into public.tm_profile_seed_memberships (
      competition_id, competition_name, season_id, club_id, club_name,
      tm_id, player_name, position, photo_url, shirt_number, age,
      nationality, contract_expires, market_value_eur, payload, captured_at
    ) values (
      v_row->>'competition_id', v_row->>'competition_name', v_row->>'season_id',
      v_row->>'club_id', v_row->>'club_name', v_tm_id, v_player->>'name',
      nullif(v_player->>'position',''), nullif(v_player->>'photo_url',''),
      case when coalesce(v_player->>'shirt_number','') ~ '^[0-9]+$'
           then (v_player->>'shirt_number')::integer else null end,
      case when coalesce(v_player->>'age','') ~ '^[0-9]+$'
           then (v_player->>'age')::integer else null end,
      case when v_player ? 'nationality' and v_player->'nationality' <> 'null'::jsonb
           then v_player->'nationality' else null end,
      nullif(v_player->>'contract_expires',''),
      case when coalesce(v_player->>'current_market_value_eur','') ~ '^[0-9]+(\.[0-9]+)?$'
           then (v_player->>'current_market_value_eur')::numeric else null end,
      v_player, pg_catalog.now()
    )
    on conflict (competition_id, season_id, club_id, tm_id) do update set
      competition_name = excluded.competition_name,
      club_name = excluded.club_name,
      player_name = excluded.player_name,
      position = coalesce(excluded.position, tm_profile_seed_memberships.position),
      photo_url = coalesce(excluded.photo_url, tm_profile_seed_memberships.photo_url),
      shirt_number = coalesce(excluded.shirt_number, tm_profile_seed_memberships.shirt_number),
      age = coalesce(excluded.age, tm_profile_seed_memberships.age),
      nationality = coalesce(excluded.nationality, tm_profile_seed_memberships.nationality),
      contract_expires = coalesce(excluded.contract_expires, tm_profile_seed_memberships.contract_expires),
      market_value_eur = coalesce(excluded.market_value_eur, tm_profile_seed_memberships.market_value_eur),
      payload = public.tm_merge_jsonb(tm_profile_seed_memberships.payload, excluded.payload),
      captured_at = pg_catalog.now();

    v_memberships := v_memberships + 1;
  end loop;

  return pg_catalog.jsonb_build_object(
    'ok', true,
    'players_seen', v_seen,
    'new_players_added', v_new_players,
    'memberships_upserted', v_memberships,
    'competition_id', (p_rows->0)->>'competition_id',
    'season_id', (p_rows->0)->>'season_id'
  );
end;
$function$;

revoke all on function public.tm_register_priority_league_roster_batch(jsonb) from public, anon, authenticated;
grant execute on function public.tm_register_priority_league_roster_batch(jsonb) to service_role;
