# SkorHane — Transfermarkt veri katmanı

Bu depo, Transfermarkt oyuncu detaylarını `felipeall/transfermarkt-api` v5.0.0 üzerinden alır; GitHub Actions içinde çalışan Python işçisi verileri Supabase PostgreSQL'e yazar. Cloudflare Worker yalnızca Supabase'ten okur, eksik/eski oyuncu alanlarını algıladığında tek oyuncu yenileme iş akışını tetikler. Tarayıcı Transfermarkt'a doğrudan bağlanmaz.

## Mimari

```text
SkorHane HTML
    │
    ▼
Cloudflare Worker (skor3)
    ├─ Supabase'ten oyuncu detaylarını okur
    ├─ eksik/eski alanları kontrol eder
    ├─ oyuncu başına kalıcı kuyruk kilidi tutar
    └─ GITHUB_ACTIONS_TOKEN ile tek oyuncu workflow_dispatch
             │
             ▼
        GitHub Actions
             ├─ felipeall/transfermarkt-api v5.0.0 (127.0.0.1:8000)
             └─ sync/sync_transfermarkt.py
                    │
                    ▼
                Supabase
```

## Aktarılan alanlar

| Alan | Felipe API endpoint | Supabase hedefi |
|---|---|---|
| Oyuncu profili ve mevcut piyasa değeri | `/players/{id}/profile` | `tm_players.profile_payload`, `current_market_value_*` |
| Piyasa değeri geçmişi | `/players/{id}/market_value` | `tm_players.market_value_payload`, `tm_market_values` |
| Transfer geçmişi ve ücretler | `/players/{id}/transfers` | `tm_players.transfers_payload`, `tm_transfers` |
| Sezon istatistikleri | `/players/{id}/stats` | `tm_players.stats_payload`, `tm_player_season_stats` |
| Sakatlık geçmişi | `/players/{id}/injuries?page_number=` | `tm_players.injuries_payload` |
| Tam sezon maç verisi (tam test/normal mod) | `/players/{id}/matches` | `current_season_payload`, sezon toplamları |
| Eksik maç/diğer yokluklar (tam test/normal mod) | `/players/{id}/absences?page_number=` | `absences_payload` |

`seasonId` ve `clubId` alanları normalize edilir. `clubFrom` / `clubTo` nesneleri kulüp adına ve gerekiyorsa şeffaf `Kulüp #ID` etiketine dönüştürülür. Transfer ücreti ve piyasa değeri için EUR sayısal değerleri ile kaynağın metin gösterimi ayrı tutulur. Kaleci sezon kayıtlarında `goals_conceded` ve `clean_sheets` alanları da saklanır.

## 1. Supabase kurulumu

1. Supabase projesinin SQL Editor bölümünü aç.
2. `database/001_transfermarkt_schema.sql` dosyasının tamamını çalıştır. Dosya tabloları, güvenli UPSERT fonksiyonlarını ve RLS ayarlarını oluşturur.
3. `database/002_team_seasons_and_leaderboards.sql` dosyasını çalıştır. Bu migration lig/sezon kadro bağlantılarını, takım/oyuncu sezon toplamlarını, gol krallığı ve asist lideri görünümlerini oluşturur.
4. `database/003_player_profile_bundle.sql` dosyasını çalıştır. Oyuncu profilinin geçmiş verilerini tek sorguda getiren RPC'yi oluşturur.
5. `database/004_league_sync_dashboard_detail.sql` dosyasını çalıştır. Bu dosya `tm_league_sync_dashboard` görünümünü ayrıntılı veri kapsamı raporuyla yeniler ve sezon bazında `tm_league_sync_dashboard_seasons` görünümünü oluşturur. Yalnızca raporlama görünümleri/fonksiyonu oluşturulur; oyuncu, kadro, transfer, değer veya istatistik kayıtları silinmez.
6. `database/005_player_profile_fallbacks.sql` dosyasını çalıştır. Bu migration ayrı `tm_injuries` tablosunu oluşturur, eski JSON sakatlık kayıtlarını geri doldurur, oyuncu profil RPC'sine sakatlık satırlarını ekler ve `tm_player_data_diagnostic(text)` tanı fonksiyonunu oluşturur.
7. `database/006_player_profile_full_history.sql`, `database/007_leaderboard_accuracy_and_profile_read.sql`, `database/008_profile_leaderboard_accuracy_v3.sql` ve `database/009_leaderboard_from_player_season_stats.sql` dosyalarını sırasıyla çalıştır.
8. `database/010_indexed_league_season_cache.sql` dosyasını çalıştır. Bu yeni migration oyuncu sezon istatistiklerini tek seferde toplu yazan RPC'yi, lig/sezon bazında indeksli hazır okuma tablosunu ve her oyuncunun verisi geldikten sonra yalnızca o oyuncunun cache satırlarını yenileyen RPC'yi oluşturur. Eski v2 senkron checkpoint'leri kullanılmaz; güncel iş akışı 9 lig × 2022–2026 kapsamını v3 ile yeniden tarar.
9. `database/011_detail_preseed_scope.sql` dosyasını çalıştır. Oyuncu detay ön-doldurma havuzunu yalnızca `TR1,TR2,TR3A,TR3B,GB1,ES1,L1,IT1,FR1` ve 2022–2026 sezon başlangıçlarıyla sınırlar; `TR4A/B/C` ve daha eski sezonları dışarıda bırakır.
10. Detay ön-doldurma kapsamını görmek için `database/verify_detail_preseed_scope.sql` dosyasını çalıştır. Toplam tekil oyuncu, tamamlanan ve kalan detay sayısını ve 45 lig/sezon kırılımını verir.
11. Tabloların oluştuğunu doğrula: `tm_players`, `tm_player_season_stats`, `tm_transfers`, `tm_market_values`, `tm_appearances`, `tm_source_records`, `tm_sync_runs`, `tm_team_season_squads`, `tm_league_player_season_totals_cache`.
12. İki dashboard görünümünü kontrol et:

```sql
select *
from public.tm_league_sync_dashboard
order by competition_id;

select *
from public.tm_league_sync_dashboard_seasons
order by competition_id, season_id desc;
```

İlk görünüm liglerin genel veri kapsamını; ikinci görünüm her lig/sezonun takım, oyuncu, piyasa değeri, sakatlık/transfer kapsamı, performans istatistikleri, gol/asist liderleri, puan tablosu ve kadro aktarım durumunu ayrı ayrı gösterir. Ayrıca `raw_stat_metric_coverage` JSON alanı, standartlaştırılmış alanların dışındaki kaynak istatistik metriklerini de dinamik olarak listeler; her metrik için kaç oyuncuda bulunduğunu, kaç kayıt içerdiğini ve sayısal toplamını verir.
Tam 9 lig × 2022–2026 kapsamını tek tabloda kontrol etmek için aktarım bittikten sonra `database/verify_nine_league_five_season_coverage.sql` dosyasını çalıştır. Her lig/sezon için kadro, tamamlanan checkpoint, cache satırı ve eksik sayısını verir.

Şema RLS'i etkinleştirir; tablolar `anon` ve `authenticated` rollerine kapalıdır. Yazma/okuma işlemlerinde yalnızca sunucu tarafı `service_role` anahtarı kullanılır. Bu anahtarı HTML'e veya tarayıcı JavaScript'ine asla koyma.

## 2. GitHub Secrets

GitHub deposunda **Settings → Secrets and variables → Actions → Secrets** bölümünde şu anahtarlar bulunmalı:

| Secret | İçerik | Kullanım |
|---|---|---|
| `SUPABASE_URL` | Eski/core Supabase Project URL | Takım/lig gibi mevcut ana veriler |
| `SUPABASE_SERVICE_ROLE_KEY` | Eski/core Supabase service-role / secret anahtarı | Eski/core veri işçileri |
| `PLAYER_PROFILE_SUPABASE_URL` | `https://olhrzxtwpxdwsnifpnlu.supabase.co` | Oyuncu profili deposu |
| `PLAYER_PROFILE_SUPABASE_SERVICE_ROLE_KEY` | Yeni `SkorHane-Free` projesinin service-role / secret anahtarı | Oyuncu profil snapshot işçisi |

Oyuncu profil snapshot workflow'u yalnızca `PLAYER_PROFILE_*` anahtarlarını kullanır; eski/core Supabase'e bağlanmaz. Gerçek anahtarları workflow dosyalarına yazma.

## 3. Cloudflare Worker (skor3)

Cloudflare → **Workers & Pages → skor3 → Settings → Variables and Secrets** bölümünde şu iki yeni secret'ı ekle:

| Secret | İçerik |
|---|---|
| `PLAYER_PROFILE_SUPABASE_URL` | `https://olhrzxtwpxdwsnifpnlu.supabase.co` |
| `PLAYER_PROFILE_SUPABASE_SERVICE_ROLE_KEY` | Yeni `SkorHane-Free` projesinin service-role / secret anahtarı |

Mevcut `SUPABASE_URL` ve `SUPABASE_SERVICE_ROLE_KEY` değerlerini silme/değiştirme; takım ve lig uçları eski/core projeyi kullanmaya devam eder. Oyuncu arama, oyuncu kadrosu, fotoğraf ve profil uçları yalnızca `PLAYER_PROFILE_*` ile yeni projeye gider. Bu iki yeni anahtar eksikse Worker eski veritabanına geri düşmez; hata verir.

Diğer mevcut secret'ları (ör. `GITHUB_ACTIONS_TOKEN`, `PITCH_API_KEY`, `API_FOOTBALL_KEY`) koru. `GITHUB_ACTIONS_TOKEN` kullanılıyorsa yalnızca bu depoda `Actions: Read and write` izni ver; token'ı HTML'e veya GitHub kaynak dosyalarına koyma.

Son olarak GitHub'daki [`SkorHane-Worker.js` dosyasının](https://github.com/overg7496-creator/skorhane-transfermarkt/blob/free-db-transition-pitch-fixes-2026-12/SkorHane-Worker.js) tamamını Cloudflare `skor3` Worker koduyla değiştirip **Deploy** et. `SkorHane-Worker-kodu-kopyalanabilir.txt` aynı Worker kodunun kopyasıdır.

## 4. GitHub Actions çalışma biçimi

Ana iş akışı **SkorHane Transfermarkt Tek Oyuncu Yenileme** adını taşır ve yalnızca `workflow_dispatch` ile çalışır. `push` veya cron tetikleri yoktur. Aynı oyuncu ID'si için paralel iki iş çalıştırılmaz; farklı oyuncular birbirinden bağımsız işlenebilir.

İki mod bulunur:

- `refresh-player-missing`: Yalnızca eksik veya eski profil, piyasa değeri, transfer, sezon istatistiği ve sakatlık endpoint'lerini çağırır. Güncel ve doğrulanmış boş listeyi tekrar tekrar çekmez.
- `one-player-test`: Belirtilen tek oyuncunun tüm detay endpoint'lerini ve güncel sezon maç/absans verisini tam entegrasyon testi olarak çeker.

Her iki mod da Felipe API v5.0.0 sunucusunu aynı runner üzerinde `127.0.0.1:8000` adresinde başlatır. Upstream eşzamanlılığı 1'dir; istekler gecikmeli ve sınırlı tekrar denemelidir. Toplu tarama ana iş akışından çıkarılmıştır.

Diğer lig/kadro aktarım iş akışları otomatik başlamaz. `SkorHane Eksik Ligler — Paralel Takım ve Kadro Aktarımı` yalnızca Actions ekranından manuel tetiklenir. Yeni kadro tarih aralığı için kullanılan kurtarma iş akışı da yalnızca elle verilecek iki UTC sınırıyla çalışır.

13. `database/019_skorhane_final_profile_logo_leaderboard.sql` dosyasını çalıştır. Bu migration Transfermarkt kulüp sözlüğünü oluşturur, oyuncu profil RPC'sine kariyer ve transfer geçmişindeki kulüplerin PNG logo eşlemesini ekler ve profil/transfer aramalarına indeks ekler. Bu migration toplu istatistik cache'ini yeniden oluşturmaz; büyük veri güncellemeleri sorgu zaman aşımına girmemesi için lig/sezon kapsamları halinde yapılır.
14. `database/020_player_profile_pitchapi_current_league.sql` dosyasını çalıştır. Oyuncu profil paketine en güncel takım/lig/sezon kaydını ekler; profilin Son 13 Maç bölümü için 14 ligdeki güncel takım adından bağımsız, doğrudan lig kodu üretir.
15. İndeksli lig istatistik cache'ini `database/backfill_player_league_totals_cache_by_scope.sql` dosyasındaki UPSERT sorgusunu her `competition_id` / `season_id` çifti için ayrı çalıştırarak doldur. Kayıt olmayan bir lig/sezon için sıfır istatistik satırı üretme; kaynak görünüm boşsa önce o lig için oyuncu istatistik senkronunu tamamla. 29 Kasım 2026 doğrulamasında 2026 sezonu için cache'e 2.401 satır işlendi; ARG1 ve BRA1 için kaynak görünüm 2026 sezonunda boş olduğundan sentetik kayıt üretilmedi.

## 5. Tek seferlik canlıya alma ve test

1. Yeni Supabase kurulumunda `database/001`–`020` migration dosyalarını sıra numarasına göre uygula. Aynı numaralı 014 migration dosyalarının ikisini de uygula. Mevcut projede zaten uygulanmış migration'ları tekrar çalıştırma; bu güncellemede özellikle 019 ve 020'nin uygulanmış olduğunu doğrula.
2. GitHub Secrets içine `SUPABASE_URL` ve `SUPABASE_SERVICE_ROLE_KEY` ekle.
3. Cloudflare `skor3` Worker secret'larına `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY` ve `GITHUB_ACTIONS_TOKEN` ekle. PitchAPI maç/oyuncu verisi ve Son 13 Maç için `PITCH_API_KEY`; TFF 1. Lig günlük fikstür tamamlaması için `API_FOOTBALL_KEY` de gereklidir. API-Football anahtarı olmadan bu yedek fikstür isteği çalışmaz.
4. `SkorHane-Worker.js` dosyasının tamamını Cloudflare `skor3` Worker koduyla değiştir ve Deploy et.
5. SkorHane HTML kaynağını `SkorHane-HTML-kopyalanabilir.txt` dosyasının tamamıyla değiştir.
6. 2026 sezonu lig istatistik cache'i bu projede 14 lig için kapsam bazında dolduruldu. Başka sezon/lig eklerken `database/backfill_player_league_totals_cache_by_scope.sql` sorgusunu her `competition_id` / `season_id` kapsamı için ayrı çalıştır; kaynak görünüm boşsa senkron tamamlanmadan sıfır satır üretme.
7. GitHub → Actions → **Validate SkorHane final frontend and Worker** iş akışının `success` olduğunu doğrula.
8. Uygulamada TFF 1. Lig için `477932` (Süleyman Luş) profilini, 14 ligden bir alt lig oyuncusunu ve `108390` (Real Madrid) profilini aç; takım/kariyer/transfer logolarını ve oyuncu lig eşleşmesini kontrol et.
9. PitchAPI tarafında `PITCH_API_KEY` ve abonelik kapsamı izin veriyorsa Son 13 Maç tablosunda tarih, rakip, skor, puan, gol, asist ve dakika sütunlarının dolduğunu doğrula.
10. Bir TFF 1. Lig maç gününde ana sayfayı kontrol et. API-Football yedeğinin devreye girmesi için `API_FOOTBALL_KEY` tanımlı olmalı.

Supabase'te elle kontrol için:

```sql
select
  tm_id, name, current_market_value_text, current_market_value_eur,
  last_felipe_synced_at,
  jsonb_array_length(coalesce(stats_payload->'stats', '[]'::jsonb)) as raw_stats
from public.tm_players
where tm_id = '401923';

select season_id, competition_name, club_name, appearances, goals, assists,
       goals_conceded, clean_sheets
from public.tm_player_season_stats
where tm_id = '401923'
order by season_id desc;

select transfer_date, from_club, to_club, transfer_type, fee_text, fee_eur
from public.tm_transfers
where tm_id = '401923'
order by transfer_date desc;

select valuation_date, display_value, value_eur, club_name
from public.tm_market_values
where tm_id = '401923'
order by valuation_date desc;
```

## 6. Boş yanıt, 404/429 ve veri koruma kuralları

- `404`, `429`, timeout, HTTP 5xx, geçersiz JSON veya beklenmeyen response şeması oyuncuyu tamamlandı olarak işaretlemez.
- Geçici hatalarda oyuncu başına `retry_at` ve artan bekleme süresi tutulur. Kalıcı 404/410/422 veya çok sayıda başarısız deneme `blocked` durumuna geçer; profil açıldıkça aynı oyuncu için yeni workflow spam'i oluşmaz.
- Boş `stats`, `transfers` veya `marketValueHistory` cevabı eski dolu kayıtların üzerine yazılmaz. Kaynak kontrol zamanı yine güncellenerek sağlayıcının gerçekten boş döndüğü kaydedilir.
- Boş sakatlık listesi yalnızca taze ve doğrulanmış provider cevabıysa boş kabul edilir. Önceden alınmış, eski `[]` değeri doğrulanmış sayılmaz.
- Güncel piyasa değeri `NULL` veya boş string ile ezilmez; yeni bir değer yoksa mevcut değer korunur.
- Gerçekten transferi/sakatlığı olmayan oyuncuya sahte satır üretilmez. Boş sonuç, boş olarak gösterilir.
- Worker kuyruğundaki `queued`, `running`, `retry`, `blocked`, `dispatch-failed` ve `completed` durumları Python işçisi tarafından aynı Supabase kaydında güncellenir.

## 7. Güvenlik ve veri kaynağı notu

Depo Public olsa bile Supabase service-role anahtarı, GitHub PAT veya başka bir özel token kod dosyalarında tutulmamalıdır. Yalnızca GitHub Secrets ve Cloudflare Worker Secrets kullan. Depoda açıkça yazılmış token veya özel anahtar bulunursa derhal iptal et/yenile.

`felipeall/transfermarkt-api`, Transfermarkt'ın dahili ve belgelenmemiş JSON arayüzünü kullanır; upstream değişiklikleri servisi etkileyebilir. Kütüphanenin lisansı Transfermarkt verisi için ayrıca kullanım hakkı vermez. Ticari/yayın ortamında kullanımdan önce Transfermarkt'ın geçerli koşullarını ve veri kullanım izinlerini kontrol et.

## 8. Dosya özeti

| Dosya | Rol |
|---|---|
| `sync/sync_transfermarkt.py` | Felipe API çağrıları, dönüşümler, tek oyuncu yenileme kuyruğu, güvenli UPSERT |
| `sync/sync_squads_and_clubs.py` | Lig/kulüp/kadro aktarımı (ayrı manuel workflow) |
| `.github/workflows/transfermarkt-sync.yml` | Tek oyuncu / eksik alan odaklı manuel yenileme ve doğrulama |
| `.github/workflows/refresh-imported-player-details.yml` | Elle verilen UTC aralığı için isteğe bağlı toplu kurtarma |
| `.github/workflows/import-missing-leagues.yml` | Manuel eksik lig/kadro aktarımı |
| `.github/workflows/validate-detail-queues.yml` / `test-sync-workers.yml` | Manuel test ve kuyruk kontrolü |
| `database/001_transfermarkt_schema.sql` | Tablolar, güvenli merge RPC'leri, RLS ve ek sezon kolonları |
| `database/002_team_seasons_and_leaderboards.sql` | Lig/sezon kadroları, takım sezon özetleri, gol ve asist liderleri |
| `database/003_player_profile_bundle.sql` | Oyuncu profili için birleşik geçmiş veri RPC'si |
| `database/004_league_sync_dashboard_detail.sql` | Lig ve sezon bazında ayrıntılı veri kapsamı dashboard görünümleri |
| `database/006_player_profile_full_history.sql` – `009_leaderboard_from_player_season_stats.sql` | Oyuncu geçmişi, güvenilir lig/sezon istatistik eşlemesi ve liderlik görünümleri |
| `database/010_indexed_league_season_cache.sql` | Toplu sezon-istatistik UPSERT'i ve indeksli lig/sezon okuma cache'i |
| `database/019_skorhane_final_profile_logo_leaderboard.sql` | PNG kulüp sözlüğü ve oyuncu profil/kulüp eşlemesi |
| `database/020_player_profile_pitchapi_current_league.sql` | Oyuncu profiline son takım/lig/sezon kodunu ekler |
| `database/backfill_player_league_totals_cache_by_scope.sql` | Lig/sezon bazında sınırlı istatistik cache UPSERT şablonu |
| `database/011_detail_preseed_scope.sql` | Oyuncu detay ön-doldurmasını 9 lig × 2022–2026 ile sınırlar |
| `database/verify_detail_preseed_scope.sql` | Tekil oyuncu detay havuzunu ve 45 lig/sezon kırılımını denetler |
| `database/verify_nine_league_five_season_coverage.sql` | 9 lig × 5 sezon için 45 satırlık tamlık denetimi |
| `SkorHane-Worker.js` | Canlı Cloudflare Worker |
| `SkorHane-Worker-kodu-kopyalanabilir.txt` | Worker ile birebir kopya |
| `SkorHane-HTML-kodu-kopyalanabilir.txt` | Oyuncu profil ekranı ve yenileme durumu UI'si |
| `tests/` | Ağ gerektirmeyen Python regresyon testleri |



## 9. Oyuncu profilini anında besleme ve tanılama

Oyuncu profilinde son maçlar için önce `tm_appearances` kullanılır; bu tabloda kayıt yoksa `tm_players.current_season_payload.matches` içindeki mevcut maç kayıtları son 13 maç yedeği olarak gösterilir. Kariyer için önce `tm_player_season_stats`, yoksa oyuncunun ham `stats_payload` kaydı kullanılır. Piyasa değeri ve transfer geçmişinde de normalize tablolar boşsa kayıtlı JSON snapshot'ları okunur. Sakatlıklar `tm_injuries` tablosunda normalize edilir ve eski JSON verileri migration sırasında geri doldurulur.

Canlı Supabase'deki tek bir oyuncunun gerçek satır sayılarını kontrol etmek için SQL Editor'da aşağıdakini çalıştır (ID'yi değiştir):

```sql
select public.tm_player_data_diagnostic('401923');
```

Felipe API üzerinden dcaribou'dan bağımsız, seçilen oyuncuların ayrıntılarını toplu yenilemek için GitHub → Actions → **SkorHane Transfermarkt Tek Oyuncu Yenileme** → **preseed-players** seç. `player_ids` alanına virgülle ayrılmış en fazla 20 Transfermarkt ID yaz. Bu mod her seçili oyuncu için tam ayrıntı yenilemesi yapar: profil, sezon istatistiği, sakatlık, transfer, piyasa değeri geçmişi ve güncel sezon maçları. Yalnızca `felipeall/transfermarkt-api` kullanılır; `dcaribou` çağrılmaz. İş sonunda GitHub Actions logları altı Supabase tablosunun gerçek satır sayılarını listeler. `tm_players` içinde bulunmayan ID'ler otomatik oluşturulmaz; önce ilgili oyuncunun kadro/oyuncu kaydı Supabase'e eklenmiş olmalı.
