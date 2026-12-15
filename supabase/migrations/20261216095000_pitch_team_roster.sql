-- Kadro yedeği: Transfermarkt DB'de kaydı olmayan takımlar için son 150 günün PitchAPI maç kadrolarında yer alan oyuncular.
-- Yalnız okuma yapar. (Canlıya uygulandı.)
create or replace function public.sk_pitch_team_roster(p_team text)
returns jsonb language sql stable security definer set search_path to 'public', 'pg_catalog' as $$
  with k as (select btrim(sk_norm(coalesce(p_team, ''))) as key),
  side as (
    select m.match_id, m.league_code, m.season_year, m.played_at, m.lines, x.team
    from sk_pitch_matches m
    cross join lateral (values (m.home), (m.away)) as x(team)
    where m.league_code not like 'fifa.%' and m.played_at >= current_date - 150
      and sk_team_match(x.team->>'name', p_team)
  ),
  pick as (
    select s.team->>'id' as tid, max(s.team->>'name') as tname, max(s.team->>'logo') as logo, count(*) as n,
           bool_or(btrim(sk_norm(s.team->>'name')) = (select key from k)) as exact
    from side s group by 1 order by exact desc, n desc limit 1
  ),
  pl as (
    select l->>0 as pid, max(l->>1) as name, bool_or(coalesce(l->>26, '0') in ('1', 'true')) as gk,
           count(*) filter (where coalesce(l->>27, '0') in ('1', 'true')) as apps, count(*) as squads, max(s.played_at) as last_at
    from side s join pick on pick.tid = s.team->>'id'
    cross join lateral jsonb_array_elements(s.lines) l
    where l->>2 = pick.tid and coalesce(l->>0, '') <> ''
    group by 1
  )
  select jsonb_build_object(
    'team', (select tname from pick), 'teamId', (select tid from pick), 'logo', (select logo from pick), 'matches', (select n from pick),
    'players', coalesce((select jsonb_agg(jsonb_build_object('pid', pid, 'name', name, 'gk', gk, 'apps', apps, 'squads', squads, 'lastAt', last_at)
      order by gk desc, apps desc, name) from pl), '[]'::jsonb))
$$;
revoke all on function public.sk_pitch_team_roster(text) from public, anon, authenticated;
