-- 039: Fast league leaders (single RPC) + persistent response cache.
-- Why: the Cloudflare free-plan Worker (50 subrequests, ~10 ms CPU) cannot page
-- thousands of tm_player_season_stats rows per request; heavy requests died and the
-- browser only saw "Failed to fetch". Aggregation now happens inside Postgres and the
-- Worker keeps slow results in sk_response_cache so they survive isolate restarts.

create table if not exists public.sk_response_cache (
  cache_key  text primary key,
  body       jsonb not null,
  expires_at timestamptz not null,
  updated_at timestamptz not null default now()
);
alter table public.sk_response_cache enable row level security;
revoke all on public.sk_response_cache from anon, authenticated;
create index if not exists sk_response_cache_expires_idx on public.sk_response_cache (expires_at);

create or replace function public.sk_cache_get(p_key text)
returns jsonb language sql stable security definer set search_path = public as $$
  select jsonb_build_object('body', c.body, 'expires_at', c.expires_at, 'updated_at', c.updated_at)
  from public.sk_response_cache c where c.cache_key = p_key
$$;

create or replace function public.sk_cache_put(p_key text, p_body jsonb, p_ttl_seconds integer)
returns void language plpgsql security definer set search_path = public as $$
begin
  -- Free-plan storage is tight: never cache big bodies and keep the table small.
  if p_key is null or length(p_key) > 300 or p_body is null or pg_column_size(p_body) > 150000 then
    return;
  end if;
  insert into public.sk_response_cache(cache_key, body, expires_at, updated_at)
  values (p_key, p_body, now() + make_interval(secs => greatest(10, least(coalesce(p_ttl_seconds, 600), 2592000))), now())
  on conflict (cache_key) do update
    set body = excluded.body, expires_at = excluded.expires_at, updated_at = now();
  -- Opportunistic pruning (bounded) of rows expired for more than 3 days.
  if random() < 0.05 then
    delete from public.sk_response_cache
    where cache_key in (select cache_key from public.sk_response_cache
                        where expires_at < now() - interval '3 days' limit 200);
  end if;
end
$$;

create or replace function public.sk_league_leaders(p_competition_id text, p_season_ids text[], p_top integer default 60)
returns jsonb language plpgsql stable security definer set search_path = public as $$
declare
  v_top integer := greatest(5, least(coalesce(p_top, 60), 200));
begin
  return (
  with base as (
    -- Season-id variants ("2026", "2026/27") describe the same season: take the max
    -- per player+club so a variant that lacks a column never hides the other one.
    select s.tm_id, s.club_id, max(s.club_name) as club_name,
      max(coalesce(s.appearances,0)) as appearances, max(coalesce(s.starts,0)) as starts,
      max(coalesce(s.goals,0)) as goals, max(coalesce(s.assists,0)) as assists,
      max(coalesce(s.minutes,0)) as minutes, max(coalesce(s.yellow_cards,0)) as yellow_cards,
      max(coalesce(s.red_cards,0)) as red_cards, max(coalesce(s.goals_conceded,0)) as goals_conceded,
      max(coalesce(s.clean_sheets,0)) as clean_sheets
    from public.tm_player_season_stats s
    where s.competition_id = p_competition_id and s.season_id = any(p_season_ids)
    group by s.tm_id, s.club_id
  ),
  tot as (
    select b.tm_id, string_agg(distinct nullif(b.club_name,''), ' / ') as club_name,
      sum(b.appearances)::int as appearances, sum(b.starts)::int as starts, sum(b.goals)::int as goals,
      sum(b.assists)::int as assists, sum(b.minutes)::int as minutes, sum(b.yellow_cards)::int as yellow_cards,
      sum(b.red_cards)::int as red_cards, sum(b.goals_conceded)::int as goals_conceded,
      sum(b.clean_sheets)::int as clean_sheets
    from base b group by b.tm_id
  ),
  named as (
    select t.*, coalesce(nullif(m.player_name,''), nullif(p.name,'')) as player_name,
           coalesce(nullif(m.photo_url,''), nullif(p.photo_url,''), '') as photo_url
    from tot t
    left join lateral (
      select mm.player_name, mm.photo_url from public.tm_profile_seed_memberships mm
      where mm.tm_id = t.tm_id and mm.competition_id = p_competition_id and mm.season_id = any(p_season_ids) limit 1
    ) m on true
    left join public.tm_players p on p.tm_id = t.tm_id
  ),
  flat as (
    select n.*, v.mk, v.mv
    from named n
    cross join lateral (values
      ('goals', n.goals), ('assists', n.assists), ('appearances', n.appearances), ('starts', n.starts),
      ('minutes', n.minutes), ('yellow', n.yellow_cards), ('red', n.red_cards),
      ('goalsConceded', n.goals_conceded), ('cleanSheets', n.clean_sheets)
    ) as v(mk, mv)
    where n.player_name is not null and v.mv > 0
  ),
  ranked as (
    select f.*,
      dense_rank() over (partition by f.mk order by f.mv desc) as rnk,
      row_number() over (partition by f.mk order by f.mv desc,
        case when f.mk = 'goals' then f.assists when f.mk = 'assists' then f.goals else 0 end desc,
        f.minutes desc, f.player_name) as rn
    from flat f
  ),
  per_metric as (
    select r.mk, jsonb_agg(jsonb_build_object(
      'playerId', r.tm_id, 'player', r.player_name, 'logo', r.photo_url, 'team', coalesce(r.club_name,''),
      'value', r.mv, 'appearances', r.appearances, 'assists', r.assists, 'goals', r.goals,
      'minutes', r.minutes, 'source', 'Supabase/Transfermarkt', 'rank', r.rnk) order by r.rn) as arr
    from ranked r where r.rn <= v_top group by r.mk
  )
  select jsonb_build_object(
    'hasStats', exists(select 1 from base),
    'expectedPlayers', (select count(distinct mm.tm_id) from public.tm_profile_seed_memberships mm
                        where mm.competition_id = p_competition_id and mm.season_id = any(p_season_ids)),
    'completedPlayers', (select count(distinct mm.tm_id) from public.tm_profile_seed_memberships mm
                         where mm.competition_id = p_competition_id and mm.season_id = any(p_season_ids)
                           and exists (select 1 from base b where b.tm_id = mm.tm_id)),
    'leaders', coalesce((select jsonb_object_agg(pm.mk, pm.arr) from per_metric pm), '{}'::jsonb)
  ));
end
$$;

revoke all on function public.sk_cache_get(text) from public, anon, authenticated;
revoke all on function public.sk_cache_put(text, jsonb, integer) from public, anon, authenticated;
revoke all on function public.sk_league_leaders(text, text[], integer) from public, anon, authenticated;
grant execute on function public.sk_cache_get(text) to service_role;
grant execute on function public.sk_cache_put(text, jsonb, integer) to service_role;
grant execute on function public.sk_league_leaders(text, text[], integer) to service_role;
