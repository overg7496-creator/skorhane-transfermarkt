-- Görev 14 (15 Ara 2026): oyuncuların güncel sezon istatistikleri arka planda, PitchAPI maç deposundan hesaplanır.
-- Kaynak: Cloudflare Worker cron'unun her dakika doldurduğu sk_pitch_matches (PitchAPI, lisanslı plan).
-- Hiçbir mevcut tablo/satır silinmez veya değiştirilmez; yalnız yeni tablolar ve fonksiyonlar eklenir.
-- Toplamlar her seferinde maç deposundan BAŞTAN hesaplanır (aynı maç iki kez sayılamaz, sonradan düzeltilen maç verisi yansır).

create table if not exists public.sk_pitch_player_season (
  pid text not null,
  league_code text not null,
  season_year int not null,
  team_id text not null default '',
  player_name text,
  name_key text,
  team_name text,
  apps int not null default 0,          -- sahaya çıktığı maç (benzersiz maç kimliği)
  starts int not null default 0,
  minutes int not null default 0,
  goals int not null default 0,
  assists int not null default 0,
  yellow int,                           -- yalnız kart bilgisi kayıtlı maçlardan; bilinmiyorsa null
  red int,
  card_matches int not null default 0,  -- kart bilgisi kayıtlı olan (genişletilmiş) maç sayısı
  first_match_at date,
  last_match_at date,
  last_match_id text,
  computed_at timestamptz not null default now(),
  primary key (pid, league_code, season_year, team_id)
);
create index if not exists sk_pitch_player_season_name_idx on public.sk_pitch_player_season (league_code, season_year, name_key);
alter table public.sk_pitch_player_season enable row level security;

create table if not exists public.sk_player_links (
  tm_id text not null,
  league_code text not null,
  season_year int not null,
  pitch_pid text not null,
  team_id text not null default '',
  team_name text,
  method text not null,      -- 'name+team' : normalize ad birebir + aynı takım; tek aday
  source text not null,      -- 'supabase' | 'r2' | 'supabase+r2'
  linked_at timestamptz not null default now(),
  primary key (tm_id, league_code, season_year)
);
create index if not exists sk_player_links_pid_idx on public.sk_player_links (pitch_pid);
alter table public.sk_player_links enable row level security;

create table if not exists public.sk_player_update_status (
  tm_id text not null,
  category text not null,          -- 'season_pitch'
  source text not null,            -- 'pitchapi'
  status text not null,            -- 'ok' | 'no_match' | 'ambiguous' | 'error'
  reason text,
  fields text[],
  league_code text,
  season_year int,
  last_checked_at timestamptz not null default now(),
  last_success_at timestamptz,
  attempts int not null default 0,
  next_due_at timestamptz,
  primary key (tm_id, category)
);
alter table public.sk_player_update_status enable row level security;

create table if not exists public.sk_player_update_runs (
  id bigint generated always as identity primary key,
  ran_at timestamptz not null default now(),
  league_code text, season_year int,
  pitch_players int, matches int, linked int, ambiguous int, no_match int, r2_candidates int, ms int, error text
);
alter table public.sk_player_update_runs enable row level security;

-- 1) Lig/sezon için oyuncu sezon toplamları (maç deposundan baştan hesap; tek işlemde sil+yaz, okuyan boş görmez)
create or replace function public.sk_pitch_player_season_refresh(p_code text, p_year int)
returns int language plpgsql security definer set search_path = public, pg_catalog as $$
declare n int;
begin
  delete from sk_pitch_player_season where league_code = p_code and season_year = p_year;
  insert into sk_pitch_player_season (pid, league_code, season_year, team_id, player_name, name_key, team_name, apps, starts, minutes,
    goals, assists, yellow, red, card_matches, first_match_at, last_match_at, last_match_id, computed_at)
  select pid, p_code, p_year, team_id, max(name), btrim(sk_norm(max(name))), max(team),
    count(*) filter (where appeared),
    count(*) filter (where appeared and started),
    coalesce(sum(mins) filter (where appeared), 0)::int,
    coalesce(sum(g), 0)::int, coalesce(sum(a), 0)::int,
    case when count(*) filter (where ext and appeared) > 0 then coalesce(sum(y) filter (where ext), 0)::int end,
    case when count(*) filter (where ext and appeared) > 0 then coalesce(sum(r) filter (where ext), 0)::int end,
    count(*) filter (where ext and appeared),
    min(d) filter (where appeared), max(d) filter (where appeared),
    (array_agg(match_id order by d desc) filter (where appeared))[1],
    now()
  from (
    select distinct on (m.match_id, x.line->>0)
      m.match_id, m.played_at as d, x.line->>0 as pid, coalesce(x.line->>2, '') as team_id, x.line->>1 as name,
      case when x.line->>2 = m.home->>'id' then m.home->>'name' when x.line->>2 = m.away->>'id' then m.away->>'name' end as team,
      -- eski satırlarda bayraklar 1/0 sayı, yenilerde true/false olabilir
      case when lower(coalesce(x.line->>27, '')) in ('true', '1') then true
           else coalesce(nullif(x.line->>5, '')::numeric, 0) > 0 end as appeared,
      lower(coalesce(x.line->>12, '')) in ('true', '1') as started,
      coalesce(nullif(x.line->>5, '')::numeric, 0) as mins,
      coalesce(nullif(x.line->>8, '')::numeric, 0) as g,
      coalesce(nullif(x.line->>9, '')::numeric, 0) as a,
      coalesce(nullif(x.line->>10, '')::numeric, 0) as y,
      coalesce(nullif(x.line->>11, '')::numeric, 0) as r,
      jsonb_array_length(x.line) >= 33 as ext
    from sk_pitch_matches m cross join lateral jsonb_array_elements(m.lines) x(line)
    where m.league_code = p_code and m.season_year = p_year and coalesce(x.line->>0, '') <> ''
    order by m.match_id, x.line->>0
  ) l
  group by pid, team_id
  having count(*) filter (where appeared) > 0;
  get diagnostics n = row_count;
  return n;
end $$;

-- 2) Transfermarkt kimliği ↔ PitchAPI oyuncu kimliği bağlantısı. Yalnız isim yetmez: normalize ad birebir AYNI ve takım
--    AYNI olmalı; tek PitchAPI adayı ve tek TM adayı varsa bağlanır. Aksi hâlde 'ambiguous' / 'no_match' kaydı yazılır.
--    p_extra: Worker'ın R2 arşiv dizininden verdiği adaylar [{"tm_id","name","club"}] (R2 verisi kopyalanmaz; yalnız kimlik).
create or replace function public.sk_player_season_tick(p_code text, p_year int, p_extra jsonb default '[]'::jsonb)
returns jsonb language plpgsql security definer set search_path = public, pg_catalog as $$
declare t0 timestamptz := clock_timestamp(); v_players int; v_matches int; v_linked int := 0; v_amb int := 0; v_nom int := 0; v_r2 int := 0;
begin
  v_players := sk_pitch_player_season_refresh(p_code, p_year);
  select count(*) into v_matches from sk_pitch_matches where league_code = p_code and season_year = p_year;

  create temp table _cand on commit drop as
  with c as (
    select tm_id::text as tm_id, name, team_name as club, 'supabase'::text as src from tm_players where coalesce(name, '') <> ''
    union all
    select e->>'tm_id', e->>'name', e->>'club', 'r2' from jsonb_array_elements(coalesce(p_extra, '[]'::jsonb)) e
     where coalesce(e->>'tm_id', '') <> '' and coalesce(e->>'name', '') <> ''
  )
  select tm_id, max(name) as name, btrim(sk_norm(max(name))) as name_key,
         (array_agg(club order by src desc) filter (where coalesce(club, '') <> ''))[1] as club,
         string_agg(distinct src, '+' order by src desc) as src
  from c group by tm_id;
  select count(*) into v_r2 from jsonb_array_elements(coalesce(p_extra, '[]'::jsonb));

  create temp table _pp on commit drop as
    select pid, team_id, team_name, name_key, btrim(sk_norm(team_name)) as team_key
    from sk_pitch_player_season where league_code = p_code and season_year = p_year;

  -- takım eşleşmesi: normalize takım adı aynı ya da biri diğerini (en az 4 harf) içeriyor
  create temp table _m on commit drop as
    select c.tm_id, c.src, p.pid, p.team_id, p.team_name
    from _cand c join _pp p on p.name_key = c.name_key
    where coalesce(c.club, '') <> '' and length(p.team_key) >= 3 and (
      btrim(sk_norm(c.club)) = p.team_key
      or (length(p.team_key) >= 4 and position(p.team_key in btrim(sk_norm(c.club))) > 0)
      or (length(btrim(sk_norm(c.club))) >= 4 and position(btrim(sk_norm(c.club)) in p.team_key) > 0));

  create temp table _ok on commit drop as
    select m.* from _m m
    where (select count(distinct m2.pid) from _m m2 where m2.tm_id = m.tm_id) = 1
      and (select count(distinct m3.tm_id) from _m m3 where m3.pid = m.pid) = 1;

  insert into sk_player_links (tm_id, league_code, season_year, pitch_pid, team_id, team_name, method, source, linked_at)
  select distinct on (tm_id) tm_id, p_code, p_year, pid, team_id, team_name, 'name+team', src, now() from _ok order by tm_id, team_id
  on conflict (tm_id, league_code, season_year) do update set pitch_pid = excluded.pitch_pid, team_id = excluded.team_id,
    team_name = excluded.team_name, method = excluded.method, source = excluded.source, linked_at = excluded.linked_at;
  get diagnostics v_linked = row_count;

  insert into sk_player_update_status (tm_id, category, source, status, reason, fields, league_code, season_year, last_checked_at, last_success_at, attempts, next_due_at)
  select distinct on (tm_id) tm_id, 'season_pitch', 'pitchapi', 'ok', null,
         array['apps','starts','minutes','goals','assists','yellow','red'], p_code, p_year, now(), now(), 0, now() + interval '1 hour'
  from _ok order by tm_id
  on conflict (tm_id, category) do update set status = 'ok', reason = null, fields = excluded.fields, league_code = excluded.league_code,
    season_year = excluded.season_year, last_checked_at = excluded.last_checked_at, last_success_at = excluded.last_success_at,
    attempts = 0, next_due_at = excluded.next_due_at, source = excluded.source;

  -- birden çok aday: bağlanmaz (yanlış oyuncuya veri yazılmaz)
  insert into sk_player_update_status (tm_id, category, source, status, reason, league_code, season_year, last_checked_at, attempts, next_due_at)
  select distinct m.tm_id, 'season_pitch', 'pitchapi', 'ambiguous', 'Aynı ad ve takımla birden çok aday', p_code, p_year, now(), 1, now() + interval '1 day'
  from _m m where not exists (select 1 from _ok o where o.tm_id = m.tm_id)
  on conflict (tm_id, category) do update set status = case when sk_player_update_status.status = 'ok' and sk_player_update_status.league_code is distinct from excluded.league_code then sk_player_update_status.status else 'ambiguous' end,
    reason = excluded.reason, last_checked_at = now(), attempts = sk_player_update_status.attempts + 1, next_due_at = excluded.next_due_at;
  get diagnostics v_amb = row_count;

  -- takımı bu ligde olan ama PitchAPI'de adı bulunamayan oyuncular (henüz oynamamış ya da ad farklı yazılmış)
  insert into sk_player_update_status (tm_id, category, source, status, reason, league_code, season_year, last_checked_at, attempts, next_due_at)
  select distinct c.tm_id, 'season_pitch', 'pitchapi', 'no_match', 'Takımı bu ligde; PitchAPI maçlarında aynı adla oyuncu yok', p_code, p_year, now(), 1, now() + interval '1 day'
  from _cand c
  where coalesce(c.club, '') <> '' and not exists (select 1 from _m m where m.tm_id = c.tm_id)
    and exists (select 1 from _pp p where btrim(sk_norm(c.club)) = p.team_key)
  on conflict (tm_id, category) do update set
    status = case when sk_player_update_status.status = 'ok' and sk_player_update_status.league_code is distinct from excluded.league_code then sk_player_update_status.status else 'no_match' end,
    reason = case when sk_player_update_status.status = 'ok' and sk_player_update_status.league_code is distinct from excluded.league_code then sk_player_update_status.reason else excluded.reason end,
    last_checked_at = now(), attempts = sk_player_update_status.attempts + 1, next_due_at = excluded.next_due_at;
  get diagnostics v_nom = row_count;

  insert into sk_player_update_runs (league_code, season_year, pitch_players, matches, linked, ambiguous, no_match, r2_candidates, ms)
  values (p_code, p_year, v_players, v_matches, v_linked, v_amb, v_nom, v_r2, (extract(epoch from clock_timestamp() - t0) * 1000)::int);
  delete from sk_player_update_runs where ran_at < now() - interval '14 days';

  return jsonb_build_object('code', p_code, 'year', p_year, 'players', v_players, 'matches', v_matches, 'linked', v_linked,
    'ambiguous', v_amb, 'noMatch', v_nom, 'r2', v_r2, 'ms', (extract(epoch from clock_timestamp() - t0) * 1000)::int);
end $$;

-- 3) Profil için: TM kimliğine bağlı güncel sezon satırları
create or replace function public.sk_player_pitch_season(p_tm_id text)
returns jsonb language sql stable security definer set search_path = public, pg_catalog as $$
  select coalesce(jsonb_agg(jsonb_build_object(
    'league', s.league_code, 'season', s.season_year, 'teamId', s.team_id, 'team', s.team_name, 'pid', s.pid,
    'apps', s.apps, 'starts', s.starts, 'minutes', s.minutes, 'goals', s.goals, 'assists', s.assists,
    'yellow', s.yellow, 'red', s.red, 'cardMatches', s.card_matches, 'lastMatchAt', s.last_match_at,
    'computedAt', s.computed_at, 'linkedAt', l.linked_at, 'method', l.method) order by s.last_match_at desc nulls last), '[]'::jsonb)
  from sk_player_links l
  join sk_pitch_player_season s on s.pid = l.pitch_pid and s.league_code = l.league_code and s.season_year = l.season_year
  where l.tm_id = p_tm_id
    and l.season_year = (select max(season_year) from sk_pitch_matches m where m.league_code = l.league_code);
$$;

-- 4) Günlük durum raporu
create or replace function public.sk_player_update_report()
returns jsonb language sql stable security definer set search_path = public, pg_catalog as $$
  select jsonb_build_object(
    'supabasePlayers', (select count(*) from tm_players),
    'tmSyncedLast1d', (select count(*) from tm_players where last_felipe_synced_at > now() - interval '1 day'),
    'tmSyncedLast7d', (select count(*) from tm_players where last_felipe_synced_at > now() - interval '7 day'),
    'tmNeverSynced', (select count(*) from tm_players where last_felipe_synced_at is null),
    'tmLastSync', (select max(last_felipe_synced_at) from tm_players),
    'seasonStatus', (select coalesce(jsonb_object_agg(status, n), '{}'::jsonb) from (select status, count(*) n from sk_player_update_status where category = 'season_pitch' group by status) s),
    'linkedPlayers', (select count(distinct tm_id) from sk_player_links),
    'linkedBySource', (select coalesce(jsonb_object_agg(source, n), '{}'::jsonb) from (select source, count(distinct tm_id) n from sk_player_links group by source) s),
    'pitchPlayerSeasons', (select count(*) from sk_pitch_player_season),
    'leaguesComputed', (select count(distinct league_code) from sk_pitch_player_season),
    'lastRun', (select max(ran_at) from sk_player_update_runs),
    'runs24h', (select count(*) from sk_player_update_runs where ran_at > now() - interval '1 day'),
    'leaguesRun24h', (select count(distinct league_code) from sk_player_update_runs where ran_at > now() - interval '1 day'));
$$;

revoke all on function public.sk_pitch_player_season_refresh(text, int) from public, anon, authenticated;
revoke all on function public.sk_player_season_tick(text, int, jsonb) from public, anon, authenticated;
revoke all on function public.sk_player_pitch_season(text) from public, anon, authenticated;
revoke all on function public.sk_player_update_report() from public, anon, authenticated;
