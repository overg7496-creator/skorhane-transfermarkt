-- SkorHane 020: include the player's latest verified squad league/season
-- in the one-call profile bundle so PitchAPI recent-match lookups work for
-- all imported divisions, not only a small hard-coded list of clubs.
do $migration$
declare
  v_definition text;
  v_needle text := '    ''season_stats'', coalesce((';
  v_insert text := $fragment$
    'current_squad', coalesce((
      select jsonb_build_object(
        'competition_id', q.competition_id,
        'competition_name', q.competition_name,
        'season_id', q.season_id,
        'club_id', q.club_id,
        'club_name', q.club_name
      )
      from public.tm_team_season_squads q
      where q.tm_id = (select tm_id from target_id)
      order by
        case
          when public.tm_leader_normalize_name(q.club_name) =
               public.tm_leader_normalize_name((select team_name from target_player))
          then 0 else 1
        end,
        public.tm_leader_season_start_year(q.season_id) desc nulls last,
        q.updated_at desc,
        q.id desc
      limit 1
    ), '{}'::jsonb),
$fragment$;
begin
  v_definition := pg_get_functiondef('public.tm_player_profile_bundle(text)'::regprocedure);
  if position('current_squad' in v_definition) = 0 then
    if position(v_needle in v_definition) = 0 then
      raise exception 'tm_player_profile_bundle içinde season_stats bölümü bulunamadı; current_squad eklenmedi.';
    end if;
    v_definition := replace(v_definition, v_needle, v_insert || v_needle);
    execute v_definition;
  end if;
end;
$migration$;
notify pgrst, 'reload schema';