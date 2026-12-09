-- Rebuild compact PitchAPI match rows with the complete advanced-metric mapping.
-- Existing rows get version 1 and are re-ingested by /pitch-ingest; new rows are version 2.
alter table public.sk_pitch_matches
  add column if not exists analytics_version smallint not null default 1;

create or replace function public.sk_pitch_known(p_code text, p_year integer)
returns jsonb language sql stable security definer set search_path = public as $$
  select coalesce(jsonb_agg(match_id), '[]'::jsonb)
  from public.sk_pitch_matches
  where league_code = p_code and season_year = p_year
    and analytics_version >= 2
    and (played_at is null
         or ingested_at >= (played_at::timestamptz + interval '30 hours')
         or ingested_at > now() - interval '25 minutes');
$$;

create or replace function public.sk_pitch_put(p_rows jsonb)
returns integer language plpgsql security definer set search_path = public as $$
declare r jsonb; n integer := 0;
begin
  if p_rows is null or jsonb_typeof(p_rows) <> 'array' then return 0; end if;
  for r in select * from jsonb_array_elements(p_rows) loop
    if coalesce(r->>'match_id','') = '' or jsonb_typeof(r->'lines') <> 'array' or jsonb_array_length(r->'lines') = 0 then continue; end if;
    insert into public.sk_pitch_matches(match_id, league_code, season_year, played_at, round, home, away, score, lines, ingested_at, analytics_version)
    values (r->>'match_id', r->>'league_code', (r->>'season_year')::int, nullif(r->>'played_at','')::date, r->>'round',
            coalesce(r->'home','{}'::jsonb), coalesce(r->'away','{}'::jsonb), coalesce(r->'score','{}'::jsonb), r->'lines', now(), 2)
    on conflict (match_id) do update set league_code = excluded.league_code, season_year = excluded.season_year,
      played_at = excluded.played_at, round = excluded.round, home = excluded.home, away = excluded.away,
      score = excluded.score, lines = excluded.lines, ingested_at = now(), analytics_version = 2;
    n := n + 1;
  end loop;
  return n;
end $$;

create or replace function public.sk_pitch_leaders(p_code text, p_year integer, p_metric text, p_top integer default 60)
returns jsonb language plpgsql stable security definer set search_path = public as $$
declare v_top integer := greatest(5, least(coalesce(p_top, 60), 800));
begin
  return (
  with src as (
    select m.match_id, m.played_at, e,
           case when e->>2 = m.home->>'id' then m.home->>'name' when e->>2 = m.away->>'id' then m.away->>'name' else null end as team,
           (e->>27)::int as played,
           (case p_metric
             when 'rating' then coalesce(nullif((e->>6)::numeric, 0), nullif((e->>7)::numeric, 0))
             when 'appearances' then case when (e->>27)::int = 1 then 1 else null end
             when 'minutes' then (e->>5)::numeric
             when 'goals' then (e->>8)::numeric when 'assists' then (e->>9)::numeric
             when 'yellow' then (e->>10)::numeric when 'red' then (e->>11)::numeric
             when 'keypasses' then (e->>13)::numeric when 'xg' then (e->>14)::numeric when 'xa' then (e->>15)::numeric
             when 'shots' then (e->>16)::numeric when 'shotsOnTarget' then (e->>17)::numeric
             when 'dribbles' then (e->>18)::numeric when 'tackles' then (e->>19)::numeric
             when 'interceptions' then (e->>20)::numeric when 'clearances' then (e->>21)::numeric
             when 'recoveries' then (e->>22)::numeric when 'duels' then (e->>23)::numeric
             when 'aerials' then (e->>24)::numeric when 'saves' then (e->>25)::numeric
             else null end) as v,
           (nullif((e->>6)::numeric, 0) is not null) as official,
           (e->>26)::int as gk
    from public.sk_pitch_matches m, jsonb_array_elements(m.lines) e
    where m.league_code = p_code and m.season_year = p_year and m.analytics_version >= 2
  ),
  per as (
    select s.e->>0 as pid, max(s.e->>1) as name, string_agg(distinct s.team, ' / ') filter (where s.team is not null) as team,
           count(*) filter (where s.played = 1) as apps, count(s.v) filter (where s.v > 0) as vcount,
           sum(s.v) as total, avg(s.v) as average,
           count(*) filter (where s.v > 0 and s.official) as official_n,
           count(*) filter (where s.v > 0 and not s.official) as estimated_n,
           max(s.gk) as gk
    from src s where s.v is not null and s.v > 0 group by s.e->>0
  ),
  stats as (select coalesce(max(apps), 0) as maxapps,
           (select count(*) from public.sk_pitch_matches where league_code = p_code and season_year = p_year and analytics_version >= 2) as matches from per),
  filtered as (
    select p.*, case when p_metric = 'rating' then round(p.average, 2) else p.total end as shown
    from per p, stats st
    where (p_metric <> 'saves' or p.gk = 1)
      and (p_metric <> 'rating' or p.vcount >= greatest(1, ceil(st.maxapps * 0.3)::int))
  ),
  ranked as (select f.*, row_number() over (order by f.shown desc, f.name) as rn from filtered f)
  select jsonb_build_object(
    'matches', (select matches from stats),
    'rows', coalesce((select jsonb_agg(jsonb_build_object('rank', r.rn, 'playerId', r.pid, 'player', r.name, 'team', coalesce(r.team, ''),
              'value', r.shown, 'appearances', r.vcount, 'officialMatches', r.official_n, 'estimatedMatches', r.estimated_n) order by r.rn)
              from ranked r where r.rn <= v_top), '[]'::jsonb),
    'updatedAt', (select max(ingested_at) from public.sk_pitch_matches where league_code = p_code and season_year = p_year and analytics_version >= 2)
  ));
end $$;

revoke all on function public.sk_pitch_known(text, integer) from public, anon, authenticated;
revoke all on function public.sk_pitch_put(jsonb) from public, anon, authenticated;
revoke all on function public.sk_pitch_leaders(text, integer, text, integer) from public, anon, authenticated;
grant execute on function public.sk_pitch_known(text, integer) to service_role;
grant execute on function public.sk_pitch_put(jsonb) to service_role;
grant execute on function public.sk_pitch_leaders(text, integer, text, integer) to service_role;
