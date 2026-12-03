-- Reconcile Transfermarkt season totals with the locally imported match appearance rollup.
-- Missing values stay NULL; the UI must not invent zero starts/cards for seasons with no match-level data.
do $block$
declare
  v_def text;
  v_join text;
begin
  select pg_catalog.pg_get_functiondef(
    'public.tm_player_profile_bundle(text)'::regprocedure
  ) into v_def;

  v_join :=
    '    from public.tm_player_season_stats s' || E'\n' ||
    '    left join public.tm_appearance_season_totals h' || E'\n' ||
    '      on h.tm_id = s.tm_id' || E'\n' ||
    '     and public.tm_leader_season_start_year(h.season_id) = public.tm_leader_season_start_year(s.season_id)' || E'\n' ||
    '     and pg_catalog.lower(pg_catalog.btrim(coalesce(h.competition_name, ''''))) = pg_catalog.lower(pg_catalog.btrim(coalesce(s.competition_name, '''')))' || E'\n' ||
    '     and pg_catalog.lower(pg_catalog.btrim(coalesce(h.club_name, ''''))) = pg_catalog.lower(pg_catalog.btrim(coalesce(s.club_name, '''')))';

  if pg_catalog.strpos(v_def, 'left join public.tm_appearance_season_totals h') = 0 then
    v_def := pg_catalog.replace(
      v_def,
      '    from public.tm_player_season_stats s' || E'\n' ||
      '    where s.tm_id = (select tm_id from target_id)',
      v_join || E'\n' ||
      '    where s.tm_id = (select tm_id from target_id)'
    );
  end if;

  -- Support both the original bundle and the already-deployed coalesce-based reconciliation.
  v_def := pg_catalog.replace(v_def,
    '      max(s.starts) as starts,',
    '      case when max(s.starts) is null and max(h.starts) is null then null else greatest(coalesce(max(s.starts),0),coalesce(max(h.starts),0))::integer end as starts,');
  v_def := pg_catalog.replace(v_def,
    '      greatest(coalesce(max(s.starts),0),coalesce(max(h.starts),0))::integer as starts,',
    '      case when max(s.starts) is null and max(h.starts) is null then null else greatest(coalesce(max(s.starts),0),coalesce(max(h.starts),0))::integer end as starts,');
  v_def := pg_catalog.replace(v_def,
    '      max(s.yellow_cards) as yellow_cards,',
    '      case when max(s.yellow_cards) is null and max(h.yellow_cards) is null then null else greatest(coalesce(max(s.yellow_cards),0),coalesce(max(h.yellow_cards),0))::integer end as yellow_cards,');
  v_def := pg_catalog.replace(v_def,
    '      greatest(coalesce(max(s.yellow_cards),0),coalesce(max(h.yellow_cards),0))::integer as yellow_cards,',
    '      case when max(s.yellow_cards) is null and max(h.yellow_cards) is null then null else greatest(coalesce(max(s.yellow_cards),0),coalesce(max(h.yellow_cards),0))::integer end as yellow_cards,');
  v_def := pg_catalog.replace(v_def,
    '      max(s.red_cards) as red_cards,',
    '      case when max(s.red_cards) is null and max(h.red_cards) is null then null else greatest(coalesce(max(s.red_cards),0),coalesce(max(h.red_cards),0))::integer end as red_cards,');
  v_def := pg_catalog.replace(v_def,
    '      greatest(coalesce(max(s.red_cards),0),coalesce(max(h.red_cards),0))::integer as red_cards,',
    '      case when max(s.red_cards) is null and max(h.red_cards) is null then null else greatest(coalesce(max(s.red_cards),0),coalesce(max(h.red_cards),0))::integer end as red_cards,');

  if pg_catalog.strpos(v_def, 'left join public.tm_appearance_season_totals h') = 0
     or pg_catalog.strpos(v_def, 'case when max(s.starts) is null and max(h.starts) is null then null') = 0
     or pg_catalog.strpos(v_def, 'case when max(s.yellow_cards) is null and max(h.yellow_cards) is null then null') = 0
     or pg_catalog.strpos(v_def, 'case when max(s.red_cards) is null and max(h.red_cards) is null then null') = 0 then
    raise exception 'Player season rollup reconciliation could not be applied safely';
  end if;

  execute v_def;
end;
$block$;
