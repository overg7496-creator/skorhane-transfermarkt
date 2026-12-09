-- Read-only audit for the 19 supplemental leagues.
-- Safe to run against either Supabase project. This file contains SELECT statements only.
-- Do not run a backfill until capacity and per-endpoint gaps have been reviewed.

-- 1) Database and WAL usage. The optional RPC exists only on projects that installed
-- the SkorHane storage-budget migrations.
select
  current_database() as database_name,
  pg_size_pretty(pg_database_size(current_database())) as database_size,
  pg_database_size(current_database()) as database_size_bytes,
  to_regprocedure('public.tm_storage_budget_status()') as storage_budget_status_rpc;

-- 1a) Run separately only when the RPC above is not null:
-- select public.tm_storage_budget_status();

-- 2) Largest relations, including heap, indexes and TOAST.
select
  schemaname,
  relname,
  pg_total_relation_size(relid) as total_bytes,
  pg_relation_size(relid) as heap_bytes,
  pg_indexes_size(relid) as index_bytes,
  pg_size_pretty(pg_total_relation_size(relid)) as total_pretty
from pg_catalog.pg_statio_user_tables
order by pg_total_relation_size(relid) desc
limit 30;

-- 3) League membership. These are distinct players per competition, not additive
-- unique-player totals across competitions.
with wanted(competition_id) as (
  values
    ('L2'), ('TR3A'), ('TR3B'), ('TR4A'), ('TR4B'), ('TR4C'),
    ('A1'), ('BRA1'), ('GB2'), ('NL1'), ('BE1'), ('ES2'),
    ('PO1'), ('FR2'), ('SA1'), ('SC1'), ('IT2'), ('C1'), ('ARG1')
)
select
  q.competition_id,
  max(q.competition_name) as competition_name,
  count(distinct q.tm_id) as unique_players,
  count(*) as squad_rows
from public.tm_team_season_squads q
join wanted w using (competition_id)
where nullif(trim(q.tm_id), '') is not null
group by q.competition_id
order by q.competition_id;

-- 4) Global unique player cohort across all 19 leagues and actual child-table coverage.
with wanted(competition_id) as (
  values
    ('L2'), ('TR3A'), ('TR3B'), ('TR4A'), ('TR4B'), ('TR4C'),
    ('A1'), ('BRA1'), ('GB2'), ('NL1'), ('BE1'), ('ES2'),
    ('PO1'), ('FR2'), ('SA1'), ('SC1'), ('IT2'), ('C1'), ('ARG1')
),
players as (
  select distinct q.tm_id
  from public.tm_team_season_squads q
  join wanted w using (competition_id)
  where nullif(trim(q.tm_id), '') is not null
)
select
  count(*) as unique_players,
  count(*) filter (where exists (
    select 1 from public.tm_player_season_stats s where s.tm_id = p.tm_id
  )) as players_with_career_stats,
  count(*) filter (where exists (
    select 1 from public.tm_market_values m where m.tm_id = p.tm_id
  )) as players_with_market_history,
  count(*) filter (where exists (
    select 1 from public.tm_injuries i where i.tm_id = p.tm_id
  )) as players_with_injury_rows,
  count(*) filter (where exists (
    select 1 from public.tm_transfers t where t.tm_id = p.tm_id
  )) as players_with_transfer_rows
from players p;

-- 5) Source snapshot size by endpoint. A checked empty response is not proof
-- that the endpoint failed; compare these counts with actual child-table rows.
with wanted(competition_id) as (
  values
    ('L2'), ('TR3A'), ('TR3B'), ('TR4A'), ('TR4B'), ('TR4C'),
    ('A1'), ('BRA1'), ('GB2'), ('NL1'), ('BE1'), ('ES2'),
    ('PO1'), ('FR2'), ('SA1'), ('SC1'), ('IT2'), ('C1'), ('ARG1')
),
players as (
  select distinct q.tm_id
  from public.tm_team_season_squads q
  join wanted w using (competition_id)
  where nullif(trim(q.tm_id), '') is not null
)
select
  r.record_type,
  count(distinct r.external_id) as checked_players,
  count(*) as snapshot_rows,
  pg_size_pretty(sum(pg_column_size(r.payload))::bigint) as payload_size,
  round(avg(pg_column_size(r.payload))) as average_payload_bytes
from public.tm_source_records r
join players p on p.tm_id = r.external_id
where r.source = 'felipeall'
group by r.record_type
order by r.record_type;
