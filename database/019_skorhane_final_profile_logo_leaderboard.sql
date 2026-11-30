-- SkorHane 019: player-profile club logos, covering indexes and complete
-- backfill of the indexed league leaderboard cache.
-- Safe to re-run. Existing statistics and source records are preserved.
begin;

create or replace view public.tm_club_directory
with (security_invoker = true)
as
select distinct on (r.external_id)
  r.external_id as club_id,
  coalesce(nullif(r.payload->>'club_name',''), nullif(r.payload->>'name',''), '') as name,
  coalesce(nullif(r.payload->>'short_name',''), nullif(r.payload->>'official_name','')) as short_name,
  nullif(r.payload->>'logo_url','') as logo_url,
  nullif(r.payload->>'club_code','') as club_code,
  r.record_key,
  r.fetched_at
from public.tm_source_records r
where r.source = 'felipeall'
  and r.record_type = 'club_metadata'
  and nullif(r.external_id,'') is not null
order by r.external_id, r.fetched_at desc, r.id desc;

revoke all on public.tm_club_directory from public, anon, authenticated;
grant select on public.tm_club_directory to service_role;

create index if not exists tm_source_records_club_metadata_latest_idx
  on public.tm_source_records (external_id, fetched_at desc, id desc)
  where source = 'felipeall' and record_type = 'club_metadata';

create index if not exists tm_transfers_player_profile_cover_idx
  on public.tm_transfers (tm_id, transfer_date desc, id desc)
  include (from_club, to_club, transfer_type, fee_text, fee_eur);

-- Extend the one-RPC profile bundle with the club dictionary used by career and
-- transfer rows. Include IDs from transfer history, not just season squads.
do $migration$
declare
  v_definition text;
  v_needle text := '    ''season_stats'', coalesce((';
  v_insert text := $fragment$
    'club_directory', coalesce((
      select jsonb_agg(jsonb_build_object(
        'club_id', d.club_id,
        'name', d.name,
        'short_name', d.short_name,
        'logo_url', d.logo_url,
        'club_code', d.club_code
      ) order by d.name)
      from public.tm_club_directory d
      where d.club_id in (
        select distinct nullif(s.club_id, '')
        from public.tm_player_season_stats s
        where s.tm_id = (select tm_id from target_id)
        union
        select distinct nullif(q.club_id, '')
        from public.tm_team_season_squads q
        where q.tm_id = (select tm_id from target_id)
        union
        select distinct nullif(t.payload #>> '{clubFrom,id}', '')
        from public.tm_transfers t
        where t.tm_id = (select tm_id from target_id)
        union
        select distinct nullif(t.payload #>> '{clubTo,id}', '')
        from public.tm_transfers t
        where t.tm_id = (select tm_id from target_id)
        union
        select distinct nullif(t.payload->>'club_id', '')
        from public.tm_transfers t
        where t.tm_id = (select tm_id from target_id)
      )
      or public.tm_leader_normalize_name(d.name) in (
        select distinct public.tm_leader_normalize_name(s.club_name)
        from public.tm_player_season_stats s
        where s.tm_id = (select tm_id from target_id)
          and nullif(trim(s.club_name), '') is not null
        union
        select distinct public.tm_leader_normalize_name(t.from_club)
        from public.tm_transfers t
        where t.tm_id = (select tm_id from target_id)
          and nullif(trim(t.from_club), '') is not null
        union
        select distinct public.tm_leader_normalize_name(t.to_club)
        from public.tm_transfers t
        where t.tm_id = (select tm_id from target_id)
          and nullif(trim(t.to_club), '') is not null
      )
    ), '[]'::jsonb),
$fragment$;
begin
  v_definition := pg_get_functiondef('public.tm_player_profile_bundle(text)'::regprocedure);
  if position('club_directory' in v_definition) = 0 then
    if position(v_needle in v_definition) = 0 then
      raise exception 'tm_player_profile_bundle içinde season_stats bölümü bulunamadı; profil RPC güvenle değiştirilmedi.';
    end if;
    v_definition := replace(v_definition, v_needle, v_insert || v_needle);
    execute v_definition;
  end if;
end;
$migration$;

-- The indexed cache is populated through per-player refreshes.
-- Existing rows are backfilled in bounded competition/season batches by the
-- companion script database/backfill_player_league_totals_cache_by_scope.sql.
comment on view public.tm_club_directory is
  'Latest Transfermarkt club name and PNG logo keyed by provider club ID; includes history-linked clubs through tm_player_profile_bundle.';
comment on table public.tm_league_player_season_totals_cache is
  'Indexed player totals by league and season; initial full backfill is maintained with per-player refreshes.';

commit;
notify pgrst, 'reload schema';
