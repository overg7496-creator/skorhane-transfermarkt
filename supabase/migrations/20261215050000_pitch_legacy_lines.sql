-- Eski biçimde (kart/topla buluşma/pas/faul alanları olmadan, 28 sütun) kaydedilmiş maçlar: yavaş arka plan yenilemesi için.
create or replace function public.sk_pitch_legacy(p_code text, p_year integer, p_limit integer default 2)
returns jsonb
language sql
stable security definer
set search_path to 'public'
as $$
  select coalesce(jsonb_agg(jsonb_build_object('id', match_id, 'n', jsonb_array_length(lines)) order by played_at desc nulls last), '[]'::jsonb)
  from (
    select match_id, lines, played_at from public.sk_pitch_matches
    where league_code = p_code and season_year = p_year
      and jsonb_typeof(lines) = 'array' and jsonb_array_length(lines) > 0
      and jsonb_array_length(lines->0) < 33
    order by played_at desc nulls last
    limit greatest(1, least(coalesce(p_limit, 2), 10))
  ) t;
$$;
revoke execute on function public.sk_pitch_legacy(text, integer, integer) from public, anon, authenticated;
