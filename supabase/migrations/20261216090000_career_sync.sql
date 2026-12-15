-- Kariyer sekmesi kuralı: PitchAPI güncel sezon verisi aynı Transfermarkt sezon satırının alanlarını günceller.
-- Bu tablo her oyuncu / lig / takım için alan bazında kararın ve kaynağın kaydıdır (izleme ve rapor).
-- Transfermarkt tablolarına yazılmaz; hiçbir kayıt silinmez (yalnız bu tablonun kendi satırları güncellenir).
create table if not exists public.sk_career_sync (
  tm_id text not null,
  league_code text not null,
  season_year int not null,
  team_id text not null,
  team_name text,
  comp_id text,
  tm_club text,
  tm_rows int,
  tm jsonb,
  pitch jsonb,
  merged jsonb,
  field_sources jsonb,
  decision text not null,
  pitch_computed_at timestamptz,
  tm_updated_at timestamptz,
  checked_at timestamptz not null default now(),
  primary key (tm_id, league_code, season_year, team_id)
);
alter table public.sk_career_sync enable row level security;
revoke all on public.sk_career_sync from anon, authenticated;
create index if not exists sk_career_sync_decision_idx on public.sk_career_sync (decision);

create or replace function public.sk_tm_comp_for_code(p_code text)
returns text language sql immutable set search_path to 'public', 'pg_catalog' as $$
  select case p_code
    when 'eng.1' then 'GB1' when 'eng.2' then 'GB2' when 'eng.3' then 'GB3' when 'eng.4' then 'GB4'
    when 'esp.1' then 'ES1' when 'esp.2' then 'ES2' when 'ger.1' then 'L1' when 'ger.2' then 'L2' when 'ger.3' then 'L3'
    when 'ita.1' then 'IT1' when 'ita.2' then 'IT2' when 'fra.1' then 'FR1' when 'fra.2' then 'FR2'
    when 'tur.1' then 'TR1' when 'tur.2' then 'TR2' when 'ned.1' then 'NL1' when 'ned.2' then 'NL2'
    when 'por.1' then 'PO1' when 'bel.1' then 'BE1' when 'bel.2' then 'BE2' when 'aut.1' then 'A1'
    when 'sui.1' then 'C1' when 'sui.2' then 'C2' when 'sco.1' then 'SC1' when 'den.1' then 'DK1' when 'den.2' then 'DK2'
    when 'cro.1' then 'KR1' when 'pol.1' then 'PL1' when 'rou.1' then 'RO1' when 'gre.1' then 'GR1' when 'cze.1' then 'TS1'
    when 'aus.1' then 'AUS1' when 'isr.1' then 'ISR1' when 'mex.1' then 'MEXA' when 'ksa.1' then 'SA1' when 'ksa.2' then 'SA2'
    when 'swe.1' then 'SE1' when 'nor.1' then 'NO1' when 'fin.1' then 'FI1' when 'usa.1' then 'MLS1' when 'jpn.1' then 'JAP1'
    when 'kor.1' then 'RSK1' when 'uae.1' then 'UAE1' when 'rus.1' then 'RU1' when 'chn.1' then 'CSL' when 'chi.1' then 'CLPD'
    when 'qat.1' then 'QSL' when 'uefa.champions' then 'CL' when 'uefa.europa' then 'EL' when 'uefa.europa.conf' then 'UCOL'
    else null end
$$;

create or replace function public.sk_career_sync_refresh(p_code text, p_year int)
returns jsonb language plpgsql security definer set search_path to 'public', 'pg_catalog' as $$
declare v_comp text := sk_tm_comp_for_code(p_code); v_n int := 0;
  v_seasons text[] := array[p_year::text, p_year::text || '/' || lpad(((p_year + 1) % 100)::text, 2, '0')];
begin
  if v_comp is null then return jsonb_build_object('code', p_code, 'skipped', 'no_competition_map'); end if;
  with p as (
    select l.tm_id, s.team_id, s.team_name, s.apps, s.starts, s.minutes, s.goals, s.assists, s.yellow, s.red, s.card_matches, s.computed_at
    from sk_player_links l
    join sk_pitch_player_season s on s.pid = l.pitch_pid and s.league_code = l.league_code and s.season_year = l.season_year
    where l.league_code = p_code and l.season_year = p_year
  ), t as (
    -- Aynı sezon Transfermarkt'ta hem "2026" hem "2026/27" olarak tutulabiliyor: kulüp başına en yeni tek kayıt alınır (çift sayım yok).
    select distinct on (st.tm_id, st.club_id) st.tm_id, st.club_id, st.club_name, st.appearances, st.starts, st.minutes, st.goals,
           st.assists, st.yellow_cards, st.red_cards, st.updated_at
    from tm_player_season_stats st
    where st.competition_id = v_comp and st.season_id = any (v_seasons) and st.tm_id in (select tm_id from p)
    order by st.tm_id, st.club_id, st.updated_at desc
  ), j as (
    select p.*, t.club_name as tm_club, t.appearances as tm_apps, t.starts as tm_starts, t.minutes as tm_minutes, t.goals as tm_goals,
           t.assists as tm_assists, t.yellow_cards as tm_yellow, t.red_cards as tm_red, t.updated_at as tm_upd,
           (select count(*) from t t2 where t2.tm_id = p.tm_id and sk_team_match(t2.club_name, p.team_name)) as n_match,
           (select count(*) from t t3 where t3.tm_id = p.tm_id and t3.appearances > 0) as n_comp
    from p left join t on t.tm_id = p.tm_id and sk_team_match(t.club_name, p.team_name)
  ), d as (
    select j.*,
      case when coalesce(apps, 0) <= 0 then 'no_pitch_data'
           when n_match > 1 then 'ambiguous_team'
           when tm_club is null and n_comp > 0 then 'team_mismatch'
           when tm_club is null then 'tm_row_missing'
           when apps < coalesce(tm_apps, 0) then 'tm_newer'
           when apps = tm_apps and goals is not distinct from tm_goals and minutes is not distinct from tm_minutes
                and (assists is null or assists = tm_assists) and (starts is null or starts = tm_starts) then 'verified'
           else 'updated' end as decision,
      (yellow is not null and card_matches >= apps) as cards_ok
    from j
  )
  insert into sk_career_sync (tm_id, league_code, season_year, team_id, team_name, comp_id, tm_club, tm_rows, tm, pitch, merged,
                              field_sources, decision, pitch_computed_at, tm_updated_at, checked_at)
  select distinct on (tm_id, team_id) tm_id, p_code, p_year, team_id, team_name, v_comp, tm_club, n_match::int,
    case when tm_club is null then null else jsonb_build_object('apps', tm_apps, 'starts', tm_starts, 'minutes', tm_minutes, 'goals', tm_goals,
      'assists', tm_assists, 'yellow', tm_yellow, 'red', tm_red) end,
    jsonb_build_object('apps', apps, 'starts', starts, 'minutes', minutes, 'goals', goals, 'assists', assists, 'yellow', yellow, 'red', red,
      'cardMatches', card_matches),
    case when decision in ('updated', 'verified', 'tm_row_missing') then jsonb_build_object(
      'apps', apps, 'starts', coalesce(starts, tm_starts), 'minutes', coalesce(minutes, tm_minutes), 'goals', coalesce(goals, tm_goals),
      'assists', coalesce(assists, tm_assists),
      'yellow', case when cards_ok then yellow else tm_yellow end, 'red', case when cards_ok then red else tm_red end)
      when tm_club is not null then jsonb_build_object('apps', tm_apps, 'starts', tm_starts, 'minutes', tm_minutes, 'goals', tm_goals,
      'assists', tm_assists, 'yellow', tm_yellow, 'red', tm_red) else null end,
    case when decision in ('updated', 'verified', 'tm_row_missing') then jsonb_build_object(
      'apps', 'pitchapi', 'goals', case when goals is null then 'transfermarkt' else 'pitchapi' end,
      'minutes', case when minutes is null then 'transfermarkt' else 'pitchapi' end,
      'starts', case when starts is null then 'transfermarkt' else 'pitchapi' end,
      'assists', case when assists is null then 'transfermarkt' else 'pitchapi' end,
      'yellow', case when cards_ok then 'pitchapi' else 'transfermarkt' end, 'red', case when cards_ok then 'pitchapi' else 'transfermarkt' end)
      else jsonb_build_object('all', 'transfermarkt') end,
    decision, computed_at, tm_upd, now()
  from d order by tm_id, team_id
  on conflict (tm_id, league_code, season_year, team_id) do update set team_name = excluded.team_name, comp_id = excluded.comp_id,
    tm_club = excluded.tm_club, tm_rows = excluded.tm_rows, tm = excluded.tm, pitch = excluded.pitch, merged = excluded.merged,
    field_sources = excluded.field_sources, decision = excluded.decision, pitch_computed_at = excluded.pitch_computed_at,
    tm_updated_at = excluded.tm_updated_at, checked_at = excluded.checked_at;
  get diagnostics v_n = row_count;
  return jsonb_build_object('code', p_code, 'year', p_year, 'comp', v_comp, 'rows', v_n);
end $$;
revoke all on function public.sk_career_sync_refresh(text, int) from public, anon, authenticated;
revoke all on function public.sk_tm_comp_for_code(text) from public, anon, authenticated;
