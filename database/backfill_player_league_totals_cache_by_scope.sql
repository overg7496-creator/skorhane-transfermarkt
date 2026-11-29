-- SkorHane: rebuild one league/season cache scope at a time.
-- IMPORTANT: Run once per competition_id + season_id pair. Do not remove the
-- WHERE clause or execute one unbounded all-league backfill in a single query.
-- Example below is TFF 1. Lig, season-start year 2026.
-- For another scope, replace only the two literal values in the WHERE clause.
--
-- Current available 2026 scopes in the 14-league import:
-- A1, ARG1, BE1, BRA1, C1, ES2, FR2, GB2, IT2, L2, NL1, PO1, SA1, SC1,
-- TR1 and TR2. Empty source scopes intentionally remain empty; do not insert
-- synthetic zero players for a league without source totals.
--
-- After importing new player stats, the sync workflow's per-player refresh
-- function also maintains this cache automatically.

insert into public.tm_league_player_season_totals_cache (
  competition_id, competition_name, season_id, tm_id, player_name, photo_url,
  club_name, appearances, starts, goals, assists, minutes, yellow_cards,
  second_yellow_cards, red_cards, goals_conceded, clean_sheets, updated_at
)
select
  v.competition_id,
  coalesce(v.competition_name, ''),
  v.season_id,
  v.tm_id,
  coalesce(v.player_name, v.tm_id),
  v.photo_url,
  coalesce(v.club_name, ''),
  coalesce(v.appearances, 0),
  coalesce(v.starts, 0),
  coalesce(v.goals, 0),
  coalesce(v.assists, 0),
  coalesce(v.minutes, 0),
  coalesce(v.yellow_cards, 0),
  coalesce(v.second_yellow_cards, 0),
  coalesce(v.red_cards, 0),
  coalesce(v.goals_conceded, 0),
  coalesce(v.clean_sheets, 0),
  now()
from public.tm_league_player_season_totals v
where v.competition_id = 'TR2'
  and v.season_id = '2026'
on conflict (competition_id, season_id, tm_id) do update set
  competition_name = excluded.competition_name,
  player_name = excluded.player_name,
  photo_url = coalesce(excluded.photo_url, tm_league_player_season_totals_cache.photo_url),
  club_name = excluded.club_name,
  appearances = excluded.appearances,
  starts = excluded.starts,
  goals = excluded.goals,
  assists = excluded.assists,
  minutes = excluded.minutes,
  yellow_cards = excluded.yellow_cards,
  second_yellow_cards = excluded.second_yellow_cards,
  red_cards = excluded.red_cards,
  goals_conceded = excluded.goals_conceded,
  clean_sheets = excluded.clean_sheets,
  updated_at = now();

-- Verify exactly the scope that was just refreshed:
select competition_id, season_id, count(*) as player_rows,
       count(*) filter (where goals > 0) as goal_scorers,
       count(*) filter (where assists > 0) as assist_providers
from public.tm_league_player_season_totals_cache
where competition_id = 'TR2' and season_id = '2026'
group by competition_id, season_id;
