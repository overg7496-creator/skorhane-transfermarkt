-- Canlı veritabanına MCP ile uygulandı (2026-12-14). Kayıt amaçlı kopyası.
-- Ölçüm: sk_pitch_player_any isim yolu 2543 ms -> 13 ms (aynı sonuç, 13 maç).
alter table public.sk_pitch_matches add column if not exists name_keys text[] not null default '{}';
create or replace function public.sk_pitch_name_keys(p_lines jsonb) returns text[]
language sql immutable set search_path to 'public', 'pg_catalog' as $$
  select coalesce(array_agg(distinct public.sk_norm(e->>1)) filter (where coalesce(e->>1,'') <> ''), '{}')
  from jsonb_array_elements(case when jsonb_typeof(p_lines)='array' then p_lines else '[]'::jsonb end) e
$$;
create or replace function public.sk_pitch_matches_name_keys_trg() returns trigger
language plpgsql set search_path to 'public', 'pg_catalog' as $$
begin new.name_keys := public.sk_pitch_name_keys(new.lines); return new; end $$;
drop trigger if exists sk_pitch_matches_name_keys on public.sk_pitch_matches;
create trigger sk_pitch_matches_name_keys before insert or update of lines on public.sk_pitch_matches
for each row execute function public.sk_pitch_matches_name_keys_trg();
update public.sk_pitch_matches set name_keys = public.sk_pitch_name_keys(lines);
create index if not exists sk_pitch_matches_name_keys_gin on public.sk_pitch_matches using gin (name_keys);
-- sk_pitch_player_any / sk_pitch_player isim yolunda "m.name_keys @> array[sk_norm(p_name)]" ön filtresi eklendi.
