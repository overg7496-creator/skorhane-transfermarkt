-- Canlı veritabanına MCP ile uygulandı (2026-12-15): monitoring_health_system + monitoring_live_tracker_merge.
-- Tablolar: sk_provider_stats (dakikalık sağlayıcı sayaçları, 7 gün tutulur), sk_live_tracker (canlı maç güncelliği, 2 gün).
-- Fonksiyonlar (yalnız service_role): sk_monitor_record, sk_health_summary, sk_health_data_checks,
-- sk_health_league_coverage, sk_live_is_stale. Tam tanımlar Supabase'deki fonksiyonlardır; bu dosya kayıt içindir.
create table if not exists public.sk_provider_stats (
  bucket timestamptz not null, provider text not null, ok integer not null default 0, fail integer not null default 0,
  total_ms bigint not null default 0, max_ms integer not null default 0, last_error text, last_scope text,
  primary key (bucket, provider));
alter table public.sk_provider_stats enable row level security;
create index if not exists sk_provider_stats_provider_bucket_idx on public.sk_provider_stats (provider, bucket desc);
create table if not exists public.sk_live_tracker (
  match_id text primary key, league text, label text, status text, elapsed integer, score text,
  changed_at timestamptz not null, seen_at timestamptz not null, stale boolean not null default false);
alter table public.sk_live_tracker enable row level security;
create index if not exists sk_live_tracker_seen_idx on public.sk_live_tracker (seen_at desc);
-- Fonksiyon gövdeleri için Supabase'de: select pg_get_functiondef('public.sk_health_summary()'::regprocedure); vb.
