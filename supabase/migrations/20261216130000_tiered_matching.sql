-- P0-1: üç seviyeli güvenli oyuncu eşleştirme (16 Ara, kullanıcı onayıyla canlıya uygulandı).
--  kesin   : aynı takım + (birebir ad | ad sırası farkı | kısa adın tüm parçaları uzun adda, ilk + son ad aynı); iki yönde tek aday.
--            Yalnız bu seviye sk_player_links'e yazılır ve Kariyer'i günceller.
--  olası   : aynı takım + aynı soyadı, ilk ad önek/kısaltma → sk_player_link_candidates (uygulanmaz).
--  belirsiz: birden çok aday → istatistik yazılmaz.
-- Ölçüm (tur.1): 370 → 411 bağlantı, mevcut 7.118 bağlantının hiçbiri değişmedi / silinmedi, tik süresi 1,9 sn.
-- GERİ DÖNÜŞ: sk_function_backup tablosundaki eski tanımlar çalıştırılır
--   (select def from sk_function_backup where name in ('sk_team_match','sk_player_season_tick') order by saved_at);
--   bağlantıların uygulama öncesi kopyası: sk_player_links_backup_20261216.

create table if not exists public.sk_function_backup (name text, saved_at timestamptz default now(), def text, primary key (name, saved_at));
alter table public.sk_function_backup enable row level security;
revoke all on public.sk_function_backup from anon, authenticated;

create or replace function public.sk_team_tokens(p text)
returns text[] language sql immutable set search_path to 'public', 'pg_catalog' as $$
  select coalesce(array_agg(t), '{}') from unnest(string_to_array(btrim(sk_norm(coalesce(p, ''))), ' ')) t
  where length(t) >= 5 and t not in ('club','sport','sports','sporting','athletic','atletico','atletic','united','city','olympique','olympiacos','racing','dynamo','dinamo','borussia','deportivo','real','royal','union','inter','internacional','rovers','wanderers','albion','county','town','athletico','football','futbol','calcio','spor','kulubu','manchester','milano','madrid','sheffield','bristol','nottingham','birmingham','glasgow','lisboa','lisbon','istanbul','buenos','aires','santiago','sevilla','praha','prague','belgrade','beograd','sofia','bucuresti','bucharest','moscow','moskva','athens','vienna','wien','london','liverpool','genova','torino','roma','lazio','saint','sankt','stade','unione','associazione','sportiva','juventud','universidad','nacional','central','esporte','clube','sportif')
$$;
revoke all on function public.sk_team_tokens(text) from public, anon, authenticated;

create or replace function public.sk_team_match(a text, b text)
returns boolean language sql immutable set search_path to 'public', 'pg_catalog' as $$
  with x as (select btrim(sk_norm(coalesce(a,''))) ka, btrim(sk_norm(coalesce(b,''))) kb, sk_team_core(a) ca, sk_team_core(b) cb)
  select case
    when ka = '' or kb = '' then false
    when ka = kb then true
    when length(ca) >= 3 and ca = cb then true
    when length(ka) >= 4 and length(kb) >= 4 and (position(ka in kb) > 0 or position(kb in ka) > 0) then true
    else exists (
      select 1 from unnest(string_to_array(ka, ' ')) t1 join unnest(string_to_array(kb, ' ')) t2 on t1 = t2
      where length(t1) >= 5 and t1 not in ('club','sport','sports','sporting','athletic','atletico','atletic','united','city','olympique','olympiacos','racing','dynamo','dinamo','borussia','deportivo','real','royal','union','inter','internacional','rovers','wanderers','albion','county','town','athletico','football','futbol','calcio','spor','kulubu','manchester','milano','madrid','sheffield','bristol','nottingham','birmingham','glasgow','lisboa','lisbon','istanbul','buenos','aires','santiago','sevilla','praha','prague','belgrade','beograd','sofia','bucuresti','bucharest','moscow','moskva','athens','vienna','wien','london','liverpool','genova','torino','roma','lazio','saint','sankt','stade','unione','associazione','sportiva','juventud','universidad','nacional','central','esporte','clube','sportif')
    ) end from x;
$$;

create table if not exists public.sk_player_link_candidates (
  tm_id text not null,
  league_code text not null,
  season_year int not null,
  pitch_pid text not null,
  tm_name text,
  pitch_name text,
  team_name text,
  tier text not null,
  reason text,
  checked_at timestamptz not null default now(),
  primary key (tm_id, league_code, season_year, pitch_pid)
);
alter table public.sk_player_link_candidates enable row level security;
revoke all on public.sk_player_link_candidates from anon, authenticated;

create or replace function public.sk_player_season_tick(p_code text, p_year integer, p_extra jsonb DEFAULT '[]'::jsonb)
 RETURNS jsonb
 LANGUAGE plpgsql
 SECURITY DEFINER
 SET search_path TO 'public', 'pg_catalog'
AS $function$
declare t0 timestamptz := clock_timestamp(); v_players int; v_matches int; v_linked int := 0; v_amb int := 0; v_nom int := 0; v_r2 int := 0; v_prob int := 0;
begin
  v_players := sk_pitch_player_season_refresh(p_code, p_year);
  select count(*) into v_matches from sk_pitch_matches where league_code = p_code and season_year = p_year;
  create temp table _cand on commit drop as
  with c as (
    select tm_id::text as tm_id, name, team_name as club, 'supabase'::text as src from tm_players where coalesce(name, '') <> ''
    union all
    select e->>'tm_id', e->>'name', e->>'club', 'r2' from jsonb_array_elements(coalesce(p_extra, '[]'::jsonb)) e
     where coalesce(e->>'tm_id', '') <> '' and coalesce(e->>'name', '') <> '')
  select tm_id, max(name) as name, btrim(sk_norm(max(name))) as name_key,
         (array_agg(club order by src desc) filter (where coalesce(club, '') <> ''))[1] as club,
         string_agg(distinct src, '+' order by src desc) as src
  from c group by tm_id;
  select count(*) into v_r2 from jsonb_array_elements(coalesce(p_extra, '[]'::jsonb));
  create temp table _pp on commit drop as
    select pid, team_id, team_name, name_key, player_name from sk_pitch_player_season where league_code = p_code and season_year = p_year;
  -- Önce kulüp → PitchAPI takımı eşlemesi (benzersiz kulüp adları üzerinde), sonra yalnız aynı takım içinde ad karşılaştırması.
  create temp table _cs on commit drop as
    select club, btrim(sk_norm(club)) as k, sk_team_core(club) as c, sk_team_tokens(club) as tk from (select distinct club from _cand where coalesce(club, '') <> '') x;
  create temp table _ts on commit drop as
    select team_name, btrim(sk_norm(team_name)) as k, sk_team_core(team_name) as c, sk_team_tokens(team_name) as tk from (select distinct team_name from _pp) x;
  -- sk_team_match ile aynı kural; normalize/çekirdek/kelime parçaları ad başına bir kez hesaplanır.
  create temp table _tmap on commit drop as
    select cs.club, ts.team_name from _cs cs cross join _ts ts
    where cs.k <> '' and ts.k <> '' and (cs.k = ts.k or (length(cs.c) >= 3 and cs.c = ts.c)
      or (length(cs.k) >= 4 and length(ts.k) >= 4 and (position(cs.k in ts.k) > 0 or position(ts.k in cs.k) > 0)) or cs.tk && ts.tk);
  create temp table _all on commit drop as
    select c.tm_id, c.src, c.name as tm_name, p.pid, p.team_id, p.team_name, p.player_name, sk_name_tier(c.name_key, p.name_key) as tier
    from _cand c join _tmap m on m.club = c.club join _pp p on p.team_name = m.team_name
    where (split_part(c.name_key, ' ', -1) = split_part(p.name_key, ' ', -1)
           or (select array_agg(x order by x) from unnest(string_to_array(c.name_key, ' ')) x) = (select array_agg(x order by x) from unnest(string_to_array(p.name_key, ' ')) x))
      and sk_name_tier(c.name_key, p.name_key) is not null;
  create temp table _m on commit drop as
    with r as (select a.*, case tier when 'exact' then 1 when 'swap' then 2 when 'subset' then 3 else 9 end as rk from _all a where tier <> 'probable'),
    best as (select r.*, min(rk) over (partition by pid) as pbest, min(rk) over (partition by tm_id) as tbest from r)
    select tm_id, src, pid, team_id, team_name, tier from best where rk = pbest and rk = tbest;
  create temp table _ok on commit drop as
    select m.* from _m m
    where (select count(distinct m2.pid) from _m m2 where m2.tm_id = m.tm_id) = 1
      and (select count(distinct m3.tm_id) from _m m3 where m3.pid = m.pid) = 1;
  insert into sk_player_links (tm_id, league_code, season_year, pitch_pid, team_id, team_name, method, source, linked_at)
  select distinct on (tm_id) tm_id, p_code, p_year, pid, team_id, team_name,
         case tier when 'exact' then 'name+team' when 'swap' then 'name-swap+team' else 'name-subset+team' end, src, now()
  from _ok order by tm_id, team_id
  on conflict (tm_id, league_code, season_year) do update set pitch_pid = excluded.pitch_pid, team_id = excluded.team_id,
    team_name = excluded.team_name, method = excluded.method, source = excluded.source, linked_at = excluded.linked_at;
  get diagnostics v_linked = row_count;
  -- Olası eşleşmeler: kesin eşleşmesi olmayan oyuncu/aday çiftleri; kayıt altına alınır, uygulanmaz.
  insert into sk_player_link_candidates (tm_id, league_code, season_year, pitch_pid, tm_name, pitch_name, team_name, tier, reason, checked_at)
  select a.tm_id, p_code, p_year, a.pid, a.tm_name, a.player_name, a.team_name, 'probable', 'Aynı takım ve soyadı; ilk ad kısaltma/önek', now()
  from _all a
  where a.tier = 'probable' and not exists (select 1 from _ok o where o.tm_id = a.tm_id or o.pid = a.pid)
  on conflict (tm_id, league_code, season_year, pitch_pid) do update set tm_name = excluded.tm_name, pitch_name = excluded.pitch_name,
    team_name = excluded.team_name, tier = excluded.tier, reason = excluded.reason, checked_at = excluded.checked_at;
  get diagnostics v_prob = row_count;
  insert into sk_player_update_status (tm_id, category, source, status, reason, fields, league_code, season_year, last_checked_at, last_success_at, attempts, next_due_at)
  select distinct on (tm_id) tm_id, 'season_pitch', 'pitchapi', 'ok', null,
         array['apps','starts','minutes','goals','assists','yellow','red'], p_code, p_year, now(), now(), 0, now() + interval '1 hour'
  from _ok order by tm_id
  on conflict (tm_id, category) do update set status = 'ok', reason = null, fields = excluded.fields, league_code = excluded.league_code,
    season_year = excluded.season_year, last_checked_at = excluded.last_checked_at, last_success_at = excluded.last_success_at,
    attempts = 0, next_due_at = excluded.next_due_at, source = excluded.source;
  insert into sk_player_update_status (tm_id, category, source, status, reason, league_code, season_year, last_checked_at, attempts, next_due_at)
  select distinct m.tm_id, 'season_pitch', 'pitchapi', 'ambiguous', 'Aynı ad ve takımla birden çok aday', p_code, p_year, now(), 1, now() + interval '1 day'
  from _m m where not exists (select 1 from _ok o where o.tm_id = m.tm_id)
  on conflict (tm_id, category) do update set status = case when sk_player_update_status.status = 'ok' and sk_player_update_status.league_code is distinct from excluded.league_code then sk_player_update_status.status else 'ambiguous' end,
    reason = excluded.reason, last_checked_at = now(), attempts = sk_player_update_status.attempts + 1, next_due_at = excluded.next_due_at;
  get diagnostics v_amb = row_count;
  insert into sk_player_update_status (tm_id, category, source, status, reason, league_code, season_year, last_checked_at, attempts, next_due_at)
  select distinct c.tm_id, 'season_pitch', 'pitchapi', case when exists (select 1 from _all a where a.tm_id = c.tm_id and a.tier = 'probable') then 'probable' else 'no_match' end,
         case when exists (select 1 from _all a where a.tm_id = c.tm_id and a.tier = 'probable') then 'Olası eşleşme var; doğrulanmadığı için uygulanmadı' else 'Takımı bu ligde; PitchAPI maçlarında aynı adla oyuncu yok' end,
         p_code, p_year, now(), 1, now() + interval '1 day'
  from _cand c
  where coalesce(c.club, '') <> '' and not exists (select 1 from _m m where m.tm_id = c.tm_id)
    and exists (select 1 from _tmap t where t.club = c.club)
  on conflict (tm_id, category) do update set
    status = case when sk_player_update_status.status = 'ok' and sk_player_update_status.league_code is distinct from excluded.league_code then sk_player_update_status.status else excluded.status end,
    reason = case when sk_player_update_status.status = 'ok' and sk_player_update_status.league_code is distinct from excluded.league_code then sk_player_update_status.reason else excluded.reason end,
    last_checked_at = now(), attempts = sk_player_update_status.attempts + 1, next_due_at = excluded.next_due_at;
  get diagnostics v_nom = row_count;
  perform sk_career_sync_refresh(p_code, p_year);
  insert into sk_player_update_runs (league_code, season_year, pitch_players, matches, linked, ambiguous, no_match, r2_candidates, ms)
  values (p_code, p_year, v_players, v_matches, v_linked, v_amb, v_nom, v_r2, (extract(epoch from clock_timestamp() - t0) * 1000)::int);
  delete from sk_player_update_runs where ran_at < now() - interval '14 days';
  return jsonb_build_object('code', p_code, 'year', p_year, 'players', v_players, 'matches', v_matches, 'linked', v_linked,
    'ambiguous', v_amb, 'noMatch', v_nom, 'probable', v_prob, 'r2', v_r2, 'ms', (extract(epoch from clock_timestamp() - t0) * 1000)::int);
end $function$;
revoke all on function public.sk_player_season_tick(text, integer, jsonb) from public, anon, authenticated;
revoke all on function public.sk_name_tier(text, text) from public, anon, authenticated;
revoke all on function public.sk_team_core(text) from public, anon, authenticated;
