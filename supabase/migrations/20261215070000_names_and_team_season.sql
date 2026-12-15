-- 15 Ara 2026 (canlıya uygulandı: sk_norm_dotted_i_and_tm_search_20261215, pitch_team_season_20261215, pitch_league_team_table_20261215)
-- 1) sk_norm: lower('İ') = 'i' + U+0307; eski sürüm noktayı boşluğa çeviriyordu ('İrfan' -> 'i rfan'). Nokta silinir.
create or replace function public.sk_norm(p text)
returns text language sql immutable set search_path to 'public', 'pg_catalog' as $$
  select regexp_replace(translate(replace(lower(coalesce(p, '')), U&'\0307', ''), 'áàâäãåāăąçćčďđéèêëēęěğíìîïīıłñńňóòôöõøőřśşšßťúùûüūůűýÿžźż', 'aaaaaaaaacccddeeeeeeegiiiiiilnnnooooooorsssstuuuuuuuyyzzz'), '[^a-z0-9]+', ' ', 'g');
$$;
-- Türetilmiş isim anahtarları yeniden hesaplanır (yalnız İ içeren maçlar; maç verisi değişmez).
update public.sk_pitch_matches set name_keys = public.sk_pitch_name_keys(lines) where lines::text like '%İ%';
-- 2) Harf/aksan farkına dayanıklı Transfermarkt oyuncu araması (yalnız servis rolü).
create or replace function public.sk_tm_player_search(p_term text, p_limit integer default 15)
returns setof public.tm_players language sql stable security definer set search_path to 'public' as $$
  select t.* from public.tm_players t
  where length(public.sk_norm(p_term)) >= 3 and public.sk_norm(t.name) like '%' || btrim(public.sk_norm(p_term)) || '%'
  order by t.name limit greatest(1, least(coalesce(p_limit, 15), 30));
$$;
revoke execute on function public.sk_tm_player_search(text, integer) from public, anon, authenticated;
-- 3) Takım sezon istatistikleri ve lig takım tablosu: canlı veritabanındaki tanımlar için
--    `select pg_get_functiondef('public.sk_pitch_team_season'::regproc)` vb. Bu dosyada özet:
--    sk_pitch_team_names(code, year)            -> [{id,name}] (depodaki maçlardaki takımlar)
--    sk_pitch_team_season(code, year, team_id)  -> G/B/M, gol, iç saha/deplasman, maç başı şut/xG, kart/pas (yalnız genişletilmiş satırlar), form
--    sk_pitch_league_team_table(code, year)     -> ligdeki her takımın maç başı değerleri (güçlü/gelişime açık yön sıralaması için)
--    Üçü de security definer, anon/authenticated için execute kapalı.
-- 4) sk_tm_id_overlap(text[]): R2 dizinindeki kimliklerin ana veritabanında kaç tanesinin olduğunu sayar (salt okuma, yalnız servis rolü).
