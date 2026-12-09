-- 043: Takım/lig kodundan bağımsız oyuncu arama (kod yanlış/boş olsa da Pitch verisi bulunur).
create or replace function public.sk_norm(p text) returns text language sql immutable as $$
  select regexp_replace(translate(lower(coalesce(p, '')), 'áàâäãåāăąçćčďđéèêëēęěğíìîïīıłñńňóòôöõøőřśşšßťúùûüūůűýÿžźż', 'aaaaaaaaacccddeeeeeeegiiiiiilnnnooooooorsssstuuuuuuuyyzzz'), '[^a-z0-9]+', ' ', 'g');
$$;

create or replace function public.sk_pitch_player_any(p_year integer, p_pid text, p_name text, p_limit integer default 13)
returns jsonb language sql stable security definer set search_path = public as $$
  select coalesce(jsonb_agg(x order by (x->>'played_at') desc), '[]'::jsonb) from (
    select jsonb_build_object('match_id', m.match_id, 'league_code', m.league_code, 'played_at', m.played_at, 'round', m.round, 'home', m.home, 'away', m.away,
           'score', m.score, 'line', e) as x
    from public.sk_pitch_matches m, jsonb_array_elements(m.lines) e
    where m.season_year = p_year
      and ((coalesce(p_pid, '') <> '' and e->>0 = p_pid)
           or (coalesce(p_name, '') <> '' and public.sk_norm(e->>1) = public.sk_norm(p_name)))
      and (e->>27)::int = 1
    order by m.played_at desc limit greatest(1, least(coalesce(p_limit, 13), 60))
  ) q;
$$;
revoke all on function public.sk_pitch_player_any(integer, text, text, integer) from public, anon, authenticated;
grant execute on function public.sk_pitch_player_any(integer, text, text, integer) to service_role;
revoke all on function public.sk_norm(text) from public, anon, authenticated;
grant execute on function public.sk_norm(text) to service_role;
