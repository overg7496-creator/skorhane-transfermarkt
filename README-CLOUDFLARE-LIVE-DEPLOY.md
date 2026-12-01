# SkorHane Cloudflare canlı dağıtımı

Uygulama ve API tek Cloudflare Worker alan adında yayımlanır:
- Worker: `skor3`
- Ana sayfa: `https://skor3.overg7496.workers.dev/`
- API: aynı alan adında `/player-profile`, `/player-profile-batch`, `/pitch-player-recent` vb.

`wrangler.jsonc`, `SkorHane-Worker.js` dosyasını ve `public/index.html` statik varlığını tek bir Worker dağıtımına bağlar. Wrangler deploy, daha önce Dashboard üzerinden tanımlanmış düz metin değişkenlerini `keep_vars: true` sayesinde korur. Worker secret'ları da dağıtımda silinmez. Mevcut `SUPABASE_URL` ve `SUPABASE_SERVICE_ROLE_KEY` takım/lig ve çekirdek veriler için aynen kalır.

Oyuncu profilleri ve Transfermarkt oyuncu-ID çözümlemesi ayrı, hazır profil veritabanını kullanır. Cloudflare Worker Production ayarlarında şu iki değişken tanımlı olmalıdır:
- `PLAYER_PROFILE_SUPABASE_URL` (Text): SkorHane-Free proje URL'si.
- `PLAYER_PROFILE_SUPABASE_SERVICE_ROLE_KEY` (Secret): SkorHane-Free service_role anahtarı.

Bu iki profil değişkeni varsa profil arama, snapshot okuma, toplu profil okuma ve snapshot kuyruğu yalnızca bu veritabanını kullanır. Eski `SUPABASE_URL` ve `SUPABASE_SERVICE_ROLE_KEY` değiştirilmez. Hiçbir service_role anahtarını HTML'e veya GitHub dosyalarına koymayın.

## GitHub'da bir defalık gerekli işlem

1. GitHub deposunu aç: `overg7496-creator/skorhane-transfermarkt`.
2. **Settings → Secrets and variables → Actions → New repository secret** bölümüne gir.
3. Şu iki Actions secret'ını tanımla:
   - `CLOUDFLARE_API_TOKEN`: Cloudflare hesabına ait API token.
   - `CLOUDFLARE_ACCOUNT_ID`: Worker'ın bulunduğu Cloudflare hesabının Account ID değeri.
4. Token'ı Cloudflare Dashboard → Account API Tokens bölümünde oluştur. İzin şablonunda **Edit Cloudflare Workers** seç; yalnızca Worker'ın bulunduğu hesabı kapsamına al. Token değerini GitHub koduna veya HTML'e yazma.
5. Secrets kaydedildikten sonra GitHub deposunda **Actions → Deploy SkorHane Worker and HTML → Run workflow** seçeneğini çalıştır. İlk otomatik çalıştırma eksik secret nedeniyle başarısız olduysa aynı workflow'u **Re-run jobs** ile yeniden çalıştır.

## Dağıtım doğrulaması

Actions içindeki **Validate and deploy skor3** işi yeşil tamamlanmalı. Ardından:
- `https://skor3.overg7496.workers.dev/` yeni SkorHane arayüzünü göstermeli.
- `/player-profile?tm=<TransfermarktID>` profil API'sine yanıt vermeli.
- Profil yanıtında `X-Profile-Cache` başlığı `HIT`, `MISS`, `STALE` veya `PENDING` olarak görünmeli.

Cloudflare deploy, Worker dashboard secret'larını kod deposuna indirmez veya görünür kılmaz.
