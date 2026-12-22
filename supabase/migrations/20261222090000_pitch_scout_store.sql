-- Madde 7 (22 Aralık 2026): 77 ligin maç deposu (Durable Object SQLite) için iki okuma işlevi ve bir koruma.
-- Yeni tablo yok, veri kopyası yok; yalnız service_role çağırır.

-- 1) Sağlayıcının 20 Aralık'ta kaldırdığı resmî oyuncu puanları: { maç: { oyuncu: puan } }. Tek kopya bu depodadır.
create or replace function public.sk_pitch_official(p_code text, p_year integer)
returns jsonb language sql stable security definer set search_path to 'public', 'pg_catalog' as $$
  select coalesce(jsonb_object_agg(x.match_id, x.r), '{}'::jsonb)
  from (
    select m.match_id, jsonb_object_agg(e->>0, e->6) as r
    from sk_pitch_matches m cross join lateral jsonb_array_elements(m.lines) e
    where m.league_code = p_code and m.season_year = p_year and jsonb_typeof(e->6) = 'number' and coalesce(e->>0, '') <> ''
    group by m.match_id
  ) x
$$;
revoke all on function public.sk_pitch_official(text, integer) from public, anon, authenticated;
grant execute on function public.sk_pitch_official(text, integer) to service_role;

-- 2) Doğrulanmış oyuncu bağlantıları (ad + takım): satır başına
--    pitch kimliği | tm kimliği | doğum tarihi | piyasa değeri (EUR) | mevki kodu | ülke | ayak | boy
--    Kaynakta olmayan alan boş kalır. Keşif Merkezi'nin yaş, değer ve mevki süzgeçleri bunu kullanır (günde bir okunur, ~350 kB).
create or replace function public.sk_pitch_scout_meta()
returns text language sql stable security definer set search_path to 'public', 'pg_catalog' as $$
  select string_agg(l.pitch_pid || '|' || l.tm_id || '|'
      || coalesce(case when p.profile_payload->>'dateOfBirth' ~ '^\d{4}-\d\d-\d\d' then left(p.profile_payload->>'dateOfBirth', 10) end, '') || '|'
      || coalesce(round(p.current_market_value_eur)::text, '') || '|'
      || coalesce(case p.position
           when 'Goalkeeper' then 'GK' when 'Centre-Back' then 'CB' when 'Left-Back' then 'LB' when 'Right-Back' then 'RB'
           when 'Defensive Midfield' then 'DM' when 'Central Midfield' then 'CM' when 'Attacking Midfield' then 'AM'
           when 'Left Midfield' then 'LM' when 'Right Midfield' then 'RM' when 'Left Winger' then 'LW' when 'Right Winger' then 'RW'
           when 'Second Striker' then 'SS' when 'Centre-Forward' then 'CF' end, '') || '|'
      || coalesce(replace(p.profile_payload->'citizenship'->>0, '|', ' '), '') || '|'
      || coalesce(case when p.profile_payload->>'foot' in ('left', 'right', 'both') then p.profile_payload->>'foot' end, '') || '|'
      || coalesce(nullif(regexp_replace(coalesce(p.profile_payload->>'height', ''), '\D', '', 'g'), ''), ''), E'\n')
  from (select distinct on (pitch_pid) pitch_pid, tm_id from sk_player_links where coalesce(pitch_pid, '') <> '' and tm_id ~ '^\d+$' order by pitch_pid, season_year desc nulls last, linked_at desc) l
  left join tm_players p on p.tm_id::text = l.tm_id
$$;
revoke all on function public.sk_pitch_scout_meta() from public, anon, authenticated;
grant execute on function public.sk_pitch_scout_meta() to service_role;

-- 3) Koruma: maç yeniden okunduğunda yeni yanıtta resmî puan yoksa eldeki resmî puan silinmez (boş yanıt doğru veriyi ezmez).
create or replace function public.sk_pitch_put(p_rows jsonb)
returns integer language plpgsql security definer set search_path to 'public' as $function$
declare r jsonb; n integer := 0; v_old jsonb; v_lines jsonb;
begin
  if p_rows is null or jsonb_typeof(p_rows) <> 'array' then return 0; end if;
  for r in select * from jsonb_array_elements(p_rows) loop
    if coalesce(r->>'match_id','') = '' or jsonb_typeof(r->'lines') <> 'array' or jsonb_array_length(r->'lines') = 0 then continue; end if;
    v_lines := r->'lines';
    select jsonb_object_agg(o->>0, o->6) into v_old from public.sk_pitch_matches m cross join lateral jsonb_array_elements(m.lines) o
      where m.match_id = r->>'match_id' and jsonb_typeof(o->6) = 'number' and coalesce(o->>0, '') <> '';
    if v_old is not null then
      select jsonb_agg(case when jsonb_typeof(e->6) is distinct from 'number' and v_old ? (e->>0) then jsonb_set(e, '{6}', v_old->(e->>0)) else e end order by ord)
        into v_lines from jsonb_array_elements(v_lines) with ordinality as t(e, ord);
    end if;
    insert into public.sk_pitch_matches(match_id, league_code, season_year, played_at, round, home, away, score, lines, ingested_at)
    values (r->>'match_id', r->>'league_code', (r->>'season_year')::int, nullif(r->>'played_at','')::date, r->>'round',
            coalesce(r->'home','{}'::jsonb), coalesce(r->'away','{}'::jsonb), coalesce(r->'score','{}'::jsonb), v_lines, now())
    on conflict (match_id) do update set league_code = excluded.league_code, season_year = excluded.season_year,
      played_at = excluded.played_at, round = excluded.round, home = excluded.home, away = excluded.away,
      score = excluded.score, lines = excluded.lines, ingested_at = now();
    n := n + 1;
  end loop;
  return n;
end $function$;
revoke all on function public.sk_pitch_put(jsonb) from public, anon, authenticated;
grant execute on function public.sk_pitch_put(jsonb) to service_role;
