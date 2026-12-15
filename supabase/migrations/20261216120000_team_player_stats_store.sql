-- Error 1102 (Cloudflare ücretsiz plan CPU sınırı): /pitch-team-stats her maç için PitchAPI'den 3 yanıt (players, events,
-- lineups) indirip Worker içinde ayrıştırıyordu. Aynı toplamlar depoda zaten duran maç satırlarından (sk_pitch_matches.lines)
-- PostgreSQL içinde hesaplanır; Worker yalnız sonucu aktarır. Yalnız okuma yapar, yeni tablo / veri kopyası oluşturmaz.
-- Satır biçimi: 0 pid, 1 ad, 2 takım, 5 dakika, 6 resmî puan, 8 gol, 9 asist, 10 sarı, 11 kırmızı, 12 ilk 11, 16 şut,
-- 17 isabetli şut, 19 top kapma, 20 araya girme, 25 kurtarış, 26 kaleci, 27 oynadı, 29 pas, 30 isabetli pas (≥33 sütun).
-- 33 sütundan kısa (eski) satırlarda kart ve pas yoktur: bilinmeyen değer 0 sayılmaz, cardMatches / passMatches ile bildirilir.
create or replace function public.sk_pitch_team_player_stats(p_code text, p_year integer, p_team text)
returns jsonb language sql stable security definer set search_path to 'public', 'pg_catalog' as $$
  with lg as materialized (
    select match_id, played_at, home, away, score, lines from sk_pitch_matches where league_code = p_code and season_year = p_year
  ),
  sides as materialized (
    select x.team->>'id' as tid, max(x.team->>'name') as nm, count(*) as n
    from lg cross join lateral (values (lg.home), (lg.away)) as x(team) group by 1
  ),
  cand as materialized (select tid, nm, n, btrim(sk_norm(nm)) = btrim(sk_norm(p_team)) as exact from sides where sk_team_match(nm, p_team)),
  pick as (select tid, nm from cand order by exact desc, n desc limit 1),
  tm as materialized (
    select lg.*, (lg.home->>'id') = (select tid from pick) as is_home from lg
    where (select tid from pick) is not null and ((lg.home->>'id') = (select tid from pick) or (lg.away->>'id') = (select tid from pick))
  ),
  res as (
    select match_id, played_at, lines,
      nullif(case when is_home then score->>'h' else score->>'a' end, '')::int as gf,
      nullif(case when is_home then score->>'a' else score->>'h' end, '')::int as ga
    from tm
  ),
  ln as (
    select e, jsonb_array_length(e) >= 33 as ext from res cross join lateral jsonb_array_elements(res.lines) e
    where e->>2 = (select tid from pick)
      and (coalesce(e->>27, '0') in ('1', 'true') or coalesce(e->>12, '0') in ('1', 'true') or coalesce(nullif(e->>5, '')::numeric, 0) > 0)
  ),
  pl as (
    select e->>0 as pid, max(e->>1) as name, count(*) as apps,
      sum(case when coalesce(e->>12, '0') in ('1', 'true') then 1 else 0 end) as starts,
      sum(coalesce(nullif(e->>8, '')::numeric, 0)) as goals, sum(coalesce(nullif(e->>9, '')::numeric, 0)) as assists,
      sum(nullif(e->>5, '')::numeric) as minutes, bool_and(nullif(e->>5, '') is not null) as minutes_known,
      sum(nullif(e->>6, '')::numeric) as rating_total, count(nullif(e->>6, '')) as rating_count,
      sum(coalesce(nullif(e->>16, '')::numeric, 0)) as shots, sum(coalesce(nullif(e->>17, '')::numeric, 0)) as sot,
      sum(coalesce(nullif(e->>19, '')::numeric, 0)) as tackles, sum(coalesce(nullif(e->>20, '')::numeric, 0)) as inter,
      sum(coalesce(nullif(e->>25, '')::numeric, 0)) as saves, bool_or(coalesce(e->>26, '0') in ('1', 'true')) as gk,
      sum(coalesce(nullif(e->>10, '')::numeric, 0)) filter (where ext) as yellow, sum(coalesce(nullif(e->>11, '')::numeric, 0)) filter (where ext) as red,
      count(*) filter (where ext) as card_matches,
      sum(coalesce(nullif(e->>29, '')::numeric, 0)) filter (where ext) as passes, sum(coalesce(nullif(e->>30, '')::numeric, 0)) filter (where ext) as acc
    from ln group by 1
  ),
  enrich as (
    select pl.*, t.photo_url, t.position
    from pl
    left join lateral (select l.tm_id from sk_player_links l where l.pitch_pid = pl.pid and l.league_code = p_code and l.season_year = p_year limit 1) k on true
    left join tm_players t on t.tm_id::text = k.tm_id
  )
  select jsonb_build_object(
    'teamId', (select tid from pick), 'teamName', (select nm from pick), 'leagueMatchCount', (select count(*) from lg),
    'totalMatches', (select count(*) from res where gf is not null and ga is not null),
    'team', jsonb_build_object(
      'matches', (select count(*) from res where gf is not null and ga is not null),
      'wins', (select count(*) from res where gf > ga), 'draws', (select count(*) from res where gf = ga), 'losses', (select count(*) from res where gf < ga),
      'goalsFor', coalesce((select sum(gf) from res), 0), 'goalsAgainst', coalesce((select sum(ga) from res), 0),
      'points', (select 3 * count(*) filter (where gf > ga) + count(*) filter (where gf = ga) from res),
      'cleanSheets', (select count(*) from res where ga = 0),
      'form', coalesce((select jsonb_agg(case when gf > ga then 'W' when gf = ga then 'D' else 'L' end order by played_at) from res where gf is not null and ga is not null), '[]'::jsonb),
      'penaltyGoals', 0, 'penaltyEventsKnownMatches', 0, 'penaltyEventsAllKnown', false),
    'players', coalesce((select jsonb_agg(jsonb_build_object(
        'id', pid, 'name', name, 'photo', coalesce(photo_url, ''), 'position', coalesce(position, case when gk then 'Goalkeeper' else '' end),
        'apps', apps, 'starts', starts, 'startsKnown', true, 'goals', goals, 'assists', assists,
        'minutes', case when minutes_known then minutes end, 'minutesKnown', minutes_known,
        'ratingTotal', coalesce(rating_total, 0), 'ratingCount', rating_count,
        'shots', shots, 'shotsOnTarget', sot, 'tackles', tackles, 'interceptions', inter, 'saves', saves,
        'passes', coalesce(passes, 0), 'accuratePasses', coalesce(acc, 0), 'passMatches', card_matches,
        'yellowCards', coalesce(yellow, 0), 'redCards', coalesce(red, 0), 'cardMatches', card_matches)
      order by apps desc, goals desc) from enrich), '[]'::jsonb),
    'computedAt', now())
$$;
revoke all on function public.sk_pitch_team_player_stats(text, integer, text) from public, anon, authenticated;
