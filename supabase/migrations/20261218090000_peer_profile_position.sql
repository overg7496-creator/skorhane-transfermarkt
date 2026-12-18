-- Gelişime açık yönler: Transfermarkt mevkisi Supabase'te yoksa (R2 oyuncuları) istemcinin bildiği mevki kullanılır.
-- Mevcut tek argümanlı fonksiyon değişmez; bu ayrı (aşırı yüklenmiş) bir fonksiyondur. Yalnız okuma. (Canlıya uygulandı.)
create or replace function public.sk_peer_group(p_pos text)
returns text language sql immutable set search_path to 'public', 'pg_catalog' as $$
  select case
    when p is null or p = '' then null
    when p ~ '(goalkeeper|kaleci)' then 'GK'
    when p ~ '(midfield|midfielder|orta saha|ortasaha|on numara)' then 'MID'
    when p ~ '(centre-back|center back|left-back|right-back|defender|stoper|bek|savunma|defans)' then 'DEF'
    when p ~ '(winger|forward|striker|kanat|forvet|santrfor|hucum|golcu)' then 'FWD'
  end from (select btrim(lower(translate(coalesce(p_pos, ''), 'ğüşıöçĞÜŞİÖÇ', 'gusiocGUSIOC'))) as p) x
$$;
create or replace function public.sk_player_peer_profile_tm(p_tm_id text, p_position text)
returns jsonb language plpgsql stable security definer set search_path to 'public', 'pg_catalog' as $function$
declare v_pid text; v_code text; v_year int; v_pos text; v_grp text;
begin
  select l.pitch_pid, l.league_code, l.season_year into v_pid, v_code, v_year
  from sk_player_links l join sk_pitch_player_season s on s.pid = l.pitch_pid and s.league_code = l.league_code and s.season_year = l.season_year
  where l.tm_id = p_tm_id and l.league_code not like 'uefa.%'
    and l.season_year = (select max(season_year) from sk_pitch_matches m where m.league_code = l.league_code)
  order by s.minutes desc limit 1;
  if v_pid is null then return jsonb_build_object('available', false, 'reason', 'no_link'); end if;
  select position into v_pos from tm_players where tm_id::text = p_tm_id;
  v_grp := sk_peer_group(v_pos);
  if v_grp is null then v_pos := nullif(btrim(coalesce(p_position, '')), ''); v_grp := sk_peer_group(v_pos); end if;
  if v_grp is null then return jsonb_build_object('available', false, 'reason', 'no_position', 'code', v_code, 'season', v_year); end if;
  return sk_player_peer_profile(v_pid, v_code, v_year, v_grp) || jsonb_build_object('available', true, 'position', v_pos);
end $function$;
revoke all on function public.sk_player_peer_profile_tm(text, text) from public, anon, authenticated;
revoke all on function public.sk_peer_group(text) from public, anon, authenticated;
