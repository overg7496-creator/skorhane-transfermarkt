-- Arama hızı (19 Aralık 2026): sk_tm_player_search aksansız eşleşmede her satırda sk_norm(name) hesaplıyordu
-- (6.677 satırda ~1.040 ms). sk_norm IMMUTABLE olduğu için ifade üzerinde trigram dizini kurulabilir; aynı sorgu ~19 ms.
-- Boyut ~750 kB (460 MB depolama koruması içinde). Geri almak için: drop index public.tm_players_name_norm_trgm_idx;
create index if not exists tm_players_name_norm_trgm_idx on public.tm_players using gin (public.sk_norm(name) gin_trgm_ops);
