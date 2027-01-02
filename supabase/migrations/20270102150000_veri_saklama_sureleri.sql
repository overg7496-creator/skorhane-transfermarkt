-- Gizlilik Politikası'ndaki saklama süreleri (2 Ocak 2027). Günde bir kez, 04:17 UTC (Türkiye 07:17).
-- UYARI: cron.schedule'dan sonra ilk çalışma ESKİ SATIRLARI KALICI OLARAK SİLER; uygulamadan önce aşağıdaki "önizleme" sorgusu çalıştırılıp onay alınmalıdır.
-- DURUM: UYGULANMADI (onay bekliyor). Uygulanınca public/yasal/belgeler.json içindeki süreler şöyle yazılır:
--   Siz silene kadar → Siz silene kadar; 180 gün kullanılmayanlar günlük temizlikte silinir
--   İstek sınırını uygulamak ve kötüye kullanımı önlemek için gerekli olduğu sürece → En çok 3 gün
--   Oda kapatılınca; oynanan odalar hesabınızı silene kadar → Oda kapatılınca; oynanan odalar son hareketten en geç 31 gün sonra
--   (cümle eklenir) → 180 gün kullanılmayan sohbetler kendiliğinden silinir.
-- Yalnız kişiye bağlı geçici kayıtlar temizlenir; maç, lig ve oyuncu verisine dokunulmaz.
--
-- Önizleme (salt okunur):
--   select * from public.sk_kisisel_veri_temizle(true);
create extension if not exists pg_cron;

create or replace function public.sk_kisisel_veri_temizle(p_dene boolean default false)
returns table (tablo text, satir bigint)
language plpgsql security definer set search_path to 'public', 'pg_catalog' as $$
declare n bigint;
begin
  if p_dene then
    return query
      select 'sk_ai_conversations'::text, count(*) from sk_ai_conversations where updated_at < now() - interval '180 days'
      union all select 'sk_ai_preferences', count(*) from sk_ai_preferences where updated_at < now() - interval '180 days'
      union all select 'sk_ai_rate_limits', count(*) from sk_ai_rate_limits where window_start < now() - interval '2 days'
      union all select 'sk_game_rooms', count(*) from sk_game_rooms where updated_at < now() - interval '30 days';
    return;
  end if;
  -- Sohbetin iletileri ve değerlendirmeleri ON DELETE CASCADE ile birlikte silinir.
  delete from sk_ai_conversations where updated_at < now() - interval '180 days';
  get diagnostics n = row_count; tablo := 'sk_ai_conversations'; satir := n; return next;
  delete from sk_ai_preferences where updated_at < now() - interval '180 days';
  get diagnostics n = row_count; tablo := 'sk_ai_preferences'; satir := n; return next;
  delete from sk_ai_rate_limits where window_start < now() - interval '2 days';
  get diagnostics n = row_count; tablo := 'sk_ai_rate_limits'; satir := n; return next;
  delete from sk_game_rooms where updated_at < now() - interval '30 days';
  get diagnostics n = row_count; tablo := 'sk_game_rooms'; satir := n; return next;
end $$;
revoke all on function public.sk_kisisel_veri_temizle(boolean) from public, anon, authenticated;
grant execute on function public.sk_kisisel_veri_temizle(boolean) to service_role;

-- Aynı adla yeniden çağrılırsa iş yenilenir, ikincisi oluşmaz.
select cron.schedule('sk-kisisel-veri-temizle', '17 4 * * *', $$select public.sk_kisisel_veri_temizle(false)$$);
-- pg_cron kendi çalışma günlüğünü silmez; 7 günden eskisi temizlenir.
select cron.schedule('sk-cron-gunlugu-temizle', '27 4 * * *', $$delete from cron.job_run_details where end_time < now() - interval '7 days'$$);

-- Geri alma:
--   select cron.unschedule('sk-kisisel-veri-temizle'); select cron.unschedule('sk-cron-gunlugu-temizle');
--   drop function if exists public.sk_kisisel_veri_temizle(boolean);
