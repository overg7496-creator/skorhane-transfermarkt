# SkorHane — yeni Supabase Free kurulumu ve 500 MB veri politikası

Bu kurulumda veritabanı sağlayıcısı olarak **Supabase Free** seçilir. Mevcut Worker, Supabase PostgREST ve RPC kullandığından Neon'a geçişte veri erişim katmanının yeniden yazılması gerekir. Supabase seçimi bu kod değişikliğini önler.

## 1. Şema: tabloları oluştur, eski veriyi kopyalama

Yeni proje boşken mevcut database klasöründeki şema migration'larını sırayla uygula:

1. 001_transfermarkt_schema.sql
2. 002_team_seasons_and_leaderboards.sql
3. 003_player_profile_bundle.sql
4. 004_league_sync_dashboard_detail.sql
5. 005_player_profile_fallbacks.sql
6. 006_player_profile_full_history.sql
7. 007_leaderboard_accuracy_and_profile_read.sql
8. 008_profile_leaderboard_accuracy_v3.sql
9. 009_leaderboard_from_player_season_stats.sql
10. 010_indexed_league_season_cache.sql
11. 011_detail_preseed_scope.sql
12. 012_leaderboard_and_detail_query_indexes.sql
13. 013_player_detail_completion_dashboard.sql
14. 014_parallel_league_detail_workers.sql
15. 014_player_profile_clubs_and_live_appearance_rollup.sql
16. 015_five_team_detail_workers.sql
17. 016_latest_season_detail_workers.sql
18. 017_detail_worker_candidate_cache.sql
19. 018_missing_field_only_team_workers.sql
20. 019_skorhane_final_profile_logo_leaderboard.sql
21. 020_player_profile_pitchapi_current_league.sql
22. 021_prebuilt_player_profile_snapshots.sql
23. 022_profile_read_model_swr_idb.sql
24. Bu dosya: 023_free_supabase_storage_controls.sql

İki ayrı 014 dosyası da uygulanmalıdır. Bu migration seti tablo, görünüm, indeks, trigger ve RPC şemasını oluşturur; eski 1.5 GB veri setini taşımaz. Worker'ın takım/lig/oyuncu uç noktalarının bir kısmı bu görünümlere ve RPC'lere bağlı olduğundan, yalnızca dört tabloyu açan dar bir şema tüm uygulamayı çalıştırmaz.

Önemli sıra: 021 ve 022 yeni proje boşken çalıştırılmalı; 023 ise oyuncu verisi içeri alınmadan önce uygulanmalıdır. Böylece 022'nin mevcut oyuncular için ilk kuyruk doldurması boş projede çalışır. 023, ilk INSERT sırasında bütün oyunculara snapshot kuyruğu açılmasını önler; profil gerçekten görüntülendiğinde Worker kendi tm_id değerini kuyruğa ekler. Sonraki UPDATE/DELETE işlemleri snapshot'ı yine geçersiz kılar.

## 2. İlk aktarım kapsamı

Önce yalnızca Victor Osimhen (401923) ile uçtan uca test yap. Test geçince ilk veri dalgasını şu sınırlarla aç:

- tm_players: yalnızca seçilen 14 ligdeki aktif/güncel oyuncular. Kimlik, ad, takım, mevki, fotoğraf URL'si ve küçük bir biyografi nesnesi.
- tm_player_season_stats: başlangıçta yalnızca 2023/24, 2024/25, 2025/26 ve 2026/27 sezonlarının normalize edilmiş sayısal toplamları.
- tm_team_season_squads: aynı dört sezon; yalnızca takım/oyuncu/pozisyon/forma/yaş/nationality/market-value sütunları.
- tm_league_player_season_totals_cache: yalnızca aynı dört sezonun oyuncu-lig toplamları; gereksiz eski sezon cache satırlarını alma.
- tm_transfers, tm_market_values, tm_injuries: normalize sütunları koru; JSON payload alanlarını boş nesne bırak (kaynak ayrıntısına ihtiyaç duyulmayan alanlarda).
- tm_source_records: yalnızca küçük kontrol/metadata kayıtları (club_metadata, competition_table, squad_sync_state, league_stats_player_checkpoint). Oyuncu profil/stat/transfer/değer/sakatlık endpoint'lerinin tam ham JSON kopyalarını buraya alma.
- tm_player_profile_snapshots: toplu ön-doldurma yok. Worker'ın gerçekten açtığı oyuncular için oluştur; düzenli bakımda public.tm_prune_player_profile_snapshots(400) çalıştır.
- Fotoğrafları dosya/BLOB olarak veritabanına yükleme; yalnızca URL sakla.

İlk kurulumda hiç alma:

- 2023/24 öncesi tam sezon istatistikleri ve sezon kadroları.
- Geçmiş maçların tüm olay/kadro/istatistik JSON arşivi (tm_appearances toplu doldurulmasın). Son 13 maç bölümü PitchAPI'den ayrı yüklenir; Transfermarkt maç arşivi başlangıç kurulumunda gerekli değildir.
- tm_players.profile_payload dışındaki büyük ham provider JSON'ları: stats_payload, current_season_payload, transfers_payload, market_value_payload, injuries_payload, absences_payload, national_career_payload. Bunları boş nesne bırak; ilgili normalize tablolar veri kaynağı olsun.
- Tam kaynak HTTP yanıtlarını tm_sync_runs.details içine kaydetme. Yalnızca sayısal özet, kısa hata metni ve run zamanı tut.
- Aynı oyuncu/sezon/lig verisini hem ham JSON hem normalize tablo hem de herkese ait önceden üretilmiş snapshot şeklinde üç kez saklama.

Bu kapsam bir başlangıç bütçesidir, kesin boyut garantisi değildir. Hedef kullanım tavanı 350 MB; 300 MB'da yeni bulk import durdurulup boyut kontrolü yapılmalı, 350 MB'a ulaşınca yeni veri aktarımı durmalı. 500 MB kota sınırına kadar doldurmayı bekleme.

## 3. Snapshot kontrolü

23 numaralı migration sonrası profil snapshot'ları yalnızca istek üzerine üretilir. İlk boş veritabanı aktarımında yeni INSERT kayıtları snapshot kuyruğunu topluca doldurmaz; Worker profil açılışında tm_enqueue_player_profile_snapshots RPC'si ile yalnızca istenen oyuncuyu kuyruğa ekler. Sonraki UPDATE/DELETE işlemleri mevcut snapshot'ı geçersiz kılar. Temizlik sorgusu:

    select public.tm_prune_player_profile_snapshots(400);

Veritabanı boyutu:

    select
      pg_size_pretty(pg_database_size(current_database())) as database_size,
      pg_database_size(current_database()) as database_bytes;

Tablo boyutları:

    select
      relname as table_name,
      pg_size_pretty(pg_total_relation_size(relid)) as total_size,
      pg_total_relation_size(relid) as total_bytes
    from pg_catalog.pg_statio_user_tables
    where schemaname = 'public'
    order by pg_total_relation_size(relid) desc
    limit 20;

Snapshot sayısını 400 ile sınırlamak, tüm oyuncuların profilini önceden çoğaltmaktan daha düşük depolama maliyeti sağlar. Eski snapshot silinince oyuncunun normalize kaynağı silinmez; sonraki profil talebinde yeniden kuyruğa alınabilir.

## 4. Supabase anahtarları ve veritabanı parolası

- Project URL: Supabase Dashboard -> Project Settings / API veya Connect.
- Backend anahtarı: Settings -> API Keys -> Secret keys bölümünden `sb_secret_...` biçimindeki anahtarı oluştur/kopyala. Publishable key kullanma.
- GitHub Actions ve Cloudflare değişkeninin adı geriye dönük uyumluluk için hâlâ `SUPABASE_SERVICE_ROLE_KEY` olarak kalır; bu değişkene yeni `sb_secret_...` değerini koy. Worker ve Python senkron kodları bu anahtarı yalnızca `apikey` başlığında gönderir; legacy JWT `service_role` kullanılırsa Authorization Bearer da eklenir.
- Secret key'i asla HTML'e, Git deposuna veya sohbete yazma. Sadece GitHub Actions Secrets ve Cloudflare Worker Secrets içinde sakla.
- Veritabanı parolası Worker ve GitHub Actions REST/RPC bağlantısı için gerekmez. Yalnızca psql/DBeaver gibi doğrudan PostgreSQL bağlantısı yapacaksan gerekir. Parolayı Dashboard'da Connect penceresinden veya Database Settings bölümünden Reset database password ile kendin belirle; panel parolayı tekrar göstermez. Bağlantı URI'sinde özel karakterleri yüzde kodla.

## 5. Osimhen + PitchAPI test sırası

1. Project URL değerini GitHub Actions Secrets ve Cloudflare Worker değişkenlerine koy.
2. Settings -> API Keys -> Secret keys bölümünden aldığın `sb_secret_...` anahtarını iki yerde de `SUPABASE_SERVICE_ROLE_KEY` adıyla kaydet.
3. Cloudflare Worker'da mevcut `PITCH_API_KEY` değerini koru; tanımlı değilse kendi sağlayıcı panelinden Secret olarak ekle. Anahtarları sohbete veya HTML'e yazma.
4. Worker kodunu bu dalın SkorHane-Worker.js dosyasından dağıt.
5. GitHub Actions'tan yalnızca tek oyuncu yenileme iş akışını Osimhen ID 401923 ile çalıştır; ardından snapshot queue iş akışını çalıştır.
6. GET /player-profile?tm=401923 sonucunda profileReady: true, doğru oyuncu adı ve en az bir gerçek profil alanını doğrula.
7. PitchAPI için oyuncunun güncel takım/lig/sezonu snapshot'taki current_squad alanında olmalı. Ardından /pitch-player-recent?name=...&team=...&code=tur.1&season=2026&limit=13 test edilir. Bu testte gerçek takım adı ve PitchAPI'nin erişim planı esas alınır.

Cloudflare dağıtımı ve GitHub Secrets güncellemesi dış hesap panellerinde yapılır. Secret key verildikten sonra ilk canlı çağrıyı yalnızca Osimhen için yap; genel lig/kadro aktarım workflow'larını başlatma.

## 5. Ücretsiz plan kısıtı

Supabase Free veritabanı kotası proje başına 500 MB'tır; düşük etkinlikte bir hafta sonra proje duraklatılabilir. Ücretsiz projeyi canlı tutmak için uygulamadan düzenli gerçek istek gelmesi gerekir. Veri bütçesi ve otomatik duraklatma riski birlikte izlenmelidir.
