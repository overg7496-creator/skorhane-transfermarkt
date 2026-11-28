-- SkorHane: strict missing-field-only worker cohort.
--
-- The existing full-roster cache remains available for other backfill flows.
-- This materialized view contains only current/latest-season players missing at
-- least one audited field: photo, position, current market value, or current
-- league-season statistics. A global unique tm_id index prevents cross-worker
-- duplicate assignments.

begin;

create materialized view public.tm_detail_missing_field_candidates_by_team_worker_cache as
with latest_seasons as (
  select
    q.competition_id,
    max(public.tm_leader_season_start_year(q.season_id)) as latest_season_start_year
  from public.tm_team_season_squads q
  where q.competition_id in (
    'TR1', 'TR2', 'TR3A', 'TR3B', 'GB1', 'ES1', 'L1', 'IT1', 'FR1'
  )
    and nullif(trim(q.tm_id), '') is not null
    and nullif(trim(q.club_id), '') is not null
  group by q.competition_id
),
eligible_members as (
  select
    q.competition_id,
    max(q.competition_name) as competition_name,
    q.season_id,
    q.club_id,
    max(q.club_name) as club_name,
    q.tm_id,
    public.tm_leader_season_start_year(q.season_id) as season_start_year,
    max(q.updated_at) as membership_updated_at
  from public.tm_team_season_squads q
  join latest_seasons ls
    on ls.competition_id = q.competition_id
   and public.tm_leader_season_start_year(q.season_id) = ls.latest_season_start_year
  where q.competition_id in (
    'TR1', 'TR2', 'TR3A', 'TR3B', 'GB1', 'ES1', 'L1', 'IT1', 'FR1'
  )
    and nullif(trim(q.tm_id), '') is not null
    and nullif(trim(q.club_id), '') is not null
  group by q.competition_id, q.season_id, q.club_id, q.tm_id
),
team_pool as (
  select
    competition_id,
    club_id,
    max(club_name) as club_name
  from eligible_members
  group by competition_id, club_id
),
numbered_teams as (
  select
    competition_id,
    club_id,
    club_name,
    ntile(5) over (
      partition by competition_id
      order by club_id
    )::integer as worker_shard_id,
    count(*) over (partition by competition_id)::integer as competition_team_count
  from team_pool
),
ranked_player_memberships as (
  select
    em.*,
    row_number() over (
      partition by em.tm_id
      order by
        em.season_start_year desc,
        em.membership_updated_at desc nulls last,
        case em.competition_id
          when 'TR1' then 1
          when 'TR2' then 2
          when 'TR3A' then 3
          when 'TR3B' then 4
          when 'GB1' then 5
          when 'ES1' then 6
          when 'L1' then 7
          when 'IT1' then 8
          when 'FR1' then 9
          else 99
        end,
        em.season_id desc,
        em.club_id asc
    ) as player_rank
  from eligible_members em
),
assigned_players as (
  select *
  from ranked_player_memberships
  where player_rank = 1
),
candidate_fields as (
  select
    p.tm_id,
    p.name,
    p.team_name,
    p.position,
    p.photo_url,
    p.current_market_value_eur,
    p.last_synced_at,
    p.last_felipe_synced_at,
    p.last_squad_seen_at,
    ap.competition_id as worker_competition_id,
    nt.worker_shard_id,
    ap.club_id as worker_club_id,
    ap.club_name as worker_club_name,
    nt.competition_team_count,
    (
      nullif(trim(p.photo_url), '') is null
      or lower(trim(p.photo_url)) = 'https://img.a.transfermarkt.technology/portrait/medium/default.jpg'
    ) as needs_photo,
    nullif(trim(p.position), '') is null as needs_position,
    p.current_market_value_eur is null as needs_market_value,
    (
      not exists (
        select 1
        from public.tm_player_season_stats s
        where s.tm_id = p.tm_id
          and s.competition_id = ap.competition_id
          and public.tm_leader_season_start_year(s.season_id) = ap.season_start_year
      )
      and (
        -- No recent source snapshot means the worker must check this player.
        not exists (
          select 1
          from public.tm_source_records checked
          where checked.source = 'felipeall'
            and checked.record_type = 'current_season_matches'
            and checked.record_key = ap.season_start_year::text
            and checked.external_id = p.tm_id
            and checked.fetched_at >= greatest(
              now() - interval '7 days',
              '2026-11-26T12:00:00+00:00'::timestamptz
            )
        )
        or
        -- A fresh snapshot only counts as missing when it proves an actual
        -- appearance in this competition. Bench/DNP and other competitions
        -- are not missing league-season statistics.
        exists (
          select 1
          from public.tm_source_records checked
          cross join lateral jsonb_array_elements(
            case
              when jsonb_typeof(checked.payload->'matches') = 'array'
                then checked.payload->'matches'
              else '[]'::jsonb
            end
          ) as match_row(value)
          where checked.source = 'felipeall'
            and checked.record_type = 'current_season_matches'
            and checked.record_key = ap.season_start_year::text
            and checked.external_id = p.tm_id
            and checked.fetched_at >= greatest(
              now() - interval '7 days',
              '2026-11-26T12:00:00+00:00'::timestamptz
            )
            and match_row.value->'competition'->>'id' = ap.competition_id
            and (
              case
                when coalesce(match_row.value->>'minutesPlayed', '') ~ '^\\d+(\\.\\d+)?
  from assigned_players ap
  join numbered_teams nt
    on nt.competition_id = ap.competition_id
   and nt.club_id = ap.club_id
  join public.tm_players p
    on p.tm_id = ap.tm_id
)
select *
from candidate_fields
where needs_photo
   or needs_position
   or needs_market_value
   or needs_current_season_stats
with data;

-- This global unique key hard-fails if one player could enter multiple workers.
create unique index tm_detail_missing_worker_cache_tm_id_uq
  on public.tm_detail_missing_field_candidates_by_team_worker_cache (tm_id);

create index tm_detail_missing_worker_cache_lookup_idx
  on public.tm_detail_missing_field_candidates_by_team_worker_cache
  (worker_competition_id, worker_shard_id, tm_id);

revoke all on table public.tm_detail_missing_field_candidates_by_team_worker_cache
  from public, anon, authenticated;
grant select on table public.tm_detail_missing_field_candidates_by_team_worker_cache
  to service_role;

create or replace view public.tm_detail_missing_field_candidates_by_team_worker
with (security_invoker = true)
as
select
  tm_id,
  name,
  team_name,
  position,
  photo_url,
  current_market_value_eur,
  last_synced_at,
  last_felipe_synced_at,
  last_squad_seen_at,
  worker_competition_id,
  worker_shard_id,
  worker_club_id,
  worker_club_name,
  competition_team_count,
  needs_photo,
  needs_position,
  needs_market_value,
  needs_current_season_stats
from public.tm_detail_missing_field_candidates_by_team_worker_cache;

revoke all on public.tm_detail_missing_field_candidates_by_team_worker
  from public, anon, authenticated;
grant select on public.tm_detail_missing_field_candidates_by_team_worker
  to service_role;

comment on materialized view public.tm_detail_missing_field_candidates_by_team_worker_cache is
  'Only current/latest-season nine-league players missing photo, position, current market value, or current league-season stats. Each tm_id is assigned once globally to one league/team shard.';

-- Refresh both caches once before the 45-worker matrix starts.
create or replace function public.tm_refresh_detail_preseed_candidates_cache()
returns jsonb
language plpgsql
security definer
set search_path = pg_catalog, public
as $function$
declare
  refreshed_rows bigint;
  missing_field_rows bigint;
begin
  perform pg_catalog.pg_advisory_xact_lock(90726051, 20261128);

  refresh materialized view concurrently
    public.tm_detail_preseed_candidates_by_team_worker_cache;
  refresh materialized view concurrently
    public.tm_detail_missing_field_candidates_by_team_worker_cache;

  select count(*) into refreshed_rows
  from public.tm_detail_preseed_candidates_by_team_worker_cache;
  select count(*) into missing_field_rows
  from public.tm_detail_missing_field_candidates_by_team_worker_cache;

  return pg_catalog.jsonb_build_object(
    'row_count', refreshed_rows,
    'missing_field_row_count', missing_field_rows,
    'refreshed_at', pg_catalog.clock_timestamp()
  );
end;
$function$;

revoke all on function public.tm_refresh_detail_preseed_candidates_cache()
  from public, anon, authenticated;
grant execute on function public.tm_refresh_detail_preseed_candidates_cache()
  to service_role;

notify pgrst, 'reload schema';

commit;

                  then (match_row.value->>'minutesPlayed')::numeric > 0
                else false
              end
              or lower(coalesce(match_row.value->>'participation', match_row.value->>'status', ''))
                in ('played', 'starting_xi', 'starting xi', 'substitute', 'substituted')
            )
        )
      )
    ) as needs_current_season_stats
  from assigned_players ap
  join numbered_teams nt
    on nt.competition_id = ap.competition_id
   and nt.club_id = ap.club_id
  join public.tm_players p
    on p.tm_id = ap.tm_id
)
select *
from candidate_fields
where needs_photo
   or needs_position
   or needs_market_value
   or needs_current_season_stats
with data;

-- This global unique key hard-fails if one player could enter multiple workers.
create unique index tm_detail_missing_worker_cache_tm_id_uq
  on public.tm_detail_missing_field_candidates_by_team_worker_cache (tm_id);

create index tm_detail_missing_worker_cache_lookup_idx
  on public.tm_detail_missing_field_candidates_by_team_worker_cache
  (worker_competition_id, worker_shard_id, tm_id);

revoke all on table public.tm_detail_missing_field_candidates_by_team_worker_cache
  from public, anon, authenticated;
grant select on table public.tm_detail_missing_field_candidates_by_team_worker_cache
  to service_role;

create or replace view public.tm_detail_missing_field_candidates_by_team_worker
with (security_invoker = true)
as
select
  tm_id,
  name,
  team_name,
  position,
  photo_url,
  current_market_value_eur,
  last_synced_at,
  last_felipe_synced_at,
  last_squad_seen_at,
  worker_competition_id,
  worker_shard_id,
  worker_club_id,
  worker_club_name,
  competition_team_count,
  needs_photo,
  needs_position,
  needs_market_value,
  needs_current_season_stats
from public.tm_detail_missing_field_candidates_by_team_worker_cache;

revoke all on public.tm_detail_missing_field_candidates_by_team_worker
  from public, anon, authenticated;
grant select on public.tm_detail_missing_field_candidates_by_team_worker
  to service_role;

comment on materialized view public.tm_detail_missing_field_candidates_by_team_worker_cache is
  'Only current/latest-season nine-league players missing photo, position, current market value, or current league-season stats. Each tm_id is assigned once globally to one league/team shard.';

-- Refresh both caches once before the 45-worker matrix starts.
create or replace function public.tm_refresh_detail_preseed_candidates_cache()
returns jsonb
language plpgsql
security definer
set search_path = pg_catalog, public
as $function$
declare
  refreshed_rows bigint;
  missing_field_rows bigint;
begin
  perform pg_catalog.pg_advisory_xact_lock(90726051, 20261128);

  refresh materialized view concurrently
    public.tm_detail_preseed_candidates_by_team_worker_cache;
  refresh materialized view concurrently
    public.tm_detail_missing_field_candidates_by_team_worker_cache;

  select count(*) into refreshed_rows
  from public.tm_detail_preseed_candidates_by_team_worker_cache;
  select count(*) into missing_field_rows
  from public.tm_detail_missing_field_candidates_by_team_worker_cache;

  return pg_catalog.jsonb_build_object(
    'row_count', refreshed_rows,
    'missing_field_row_count', missing_field_rows,
    'refreshed_at', pg_catalog.clock_timestamp()
  );
end;
$function$;

revoke all on function public.tm_refresh_detail_preseed_candidates_cache()
  from public, anon, authenticated;
grant execute on function public.tm_refresh_detail_preseed_candidates_cache()
  to service_role;

notify pgrst, 'reload schema';

commit;
