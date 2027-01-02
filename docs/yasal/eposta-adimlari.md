# info@skorhane.com nasıl açılır (ücretsiz)

Durum (2 Ocak 2027, herkese açık kayıtlardan): skorhane.com 19 Kasım 2024'te IONOS üzerinden kaydedilmiş, süresi 19 Kasım 2027'de doluyor. Ad sunucuları Hostinger'ın park sunucuları (`artemis.dns-parking.com`, `hermes.dns-parking.com`); alan adının hiçbir DNS kaydı yok. Bu yüzden **info@skorhane.com şu an çalışmaz** ve alan adı Cloudflare'da değildir.

## 0. Önce bunu doğrula
skorhane.com senin adına mı kayıtlı? IONOS (ya da alan adını aldığın firma) hesabına girip alan adını listede gör.
**Senin değilse bu adresi kullanma:** iletiler alan adının sahibine gider. O durumda ücretsiz bir Gmail adresi aç ve bana yaz; metinlerdeki adresi değiştiririz.

## 1. Alan adını Cloudflare'a ekle
1. https://dash.cloudflare.com adresinde giriş yap → **Add a domain** (Alan adı ekle) → `skorhane.com` yaz → devam et.
2. Plan olarak **Free** (0 $) seç.
3. Cloudflare iki ad sunucusu gösterir (`….ns.cloudflare.com`). İkisini kopyala.
4. Alan adını aldığın firmanın paneline gir → skorhane.com → **Nameserver / Ad sunucusu** → "kendi ad sunucularımı kullan" → eskileri sil, Cloudflare'ın verdiği ikisini yaz → kaydet.
5. Cloudflare'a dön → **Check nameservers**. Çoğunlukla 1 saat içinde, en geç 24 saatte "Active" olur.

## 2. E-posta yönlendirmeyi aç
1. Cloudflare → sol menü **Compute → Email Service → Email Routing** → **Onboard Domain** → `skorhane.com`.
2. Cloudflare eklenecek kayıtları gösterir; **Done** de. Kendiliğinden eklenenler:

   | Tür | Ad | Değer |
   |---|---|---|
   | MX | skorhane.com | `route1.mx.cloudflare.net`, `route2.mx.cloudflare.net`, `route3.mx.cloudflare.net` |
   | TXT (SPF) | skorhane.com | `v=spf1 include:_spf.mx.cloudflare.net ~all` |
   | TXT (DKIM) | `cf2024-1._domainkey` | Cloudflare'ın ürettiği uzun değer |

   Önceden başka MX kaydı varsa Cloudflare hata verir; eski MX kaydını DNS sayfasından silip yeniden dene.
3. **Destination Addresses** → kendi Gmail adresini ekle → Gmail'e gelen iletide **Verify email address** düğmesine bas.
4. **Routing Rules** → **Create routing rule** → adres: `info` → işlem: **Send to an email** → hedef: doğruladığın Gmail → **Save**.
5. Başka bir hesaptan info@skorhane.com adresine deneme iletisi gönder; Gmail'ine düşmeli (ilk ileti istenmeyenlere düşebilir).

## 3. Aynı adresten yanıt yazmak (isteğe bağlı, ücretsiz)
Cloudflare yalnız gelen iletiyi yönlendirir; yanıtı Gmail gönderir. Bilgisayarda yapılır:
1. https://myaccount.google.com → Güvenlik → **2 Adımlı Doğrulama** açık olmalı → **Uygulama şifreleri** → yeni şifre oluştur (16 harf).
2. Gmail → Ayarlar → **Hesaplar ve İçe Aktarma** → "Postaları şu adresten gönder" → **Başka bir e-posta adresi ekle** → ad: SkorHane, adres: info@skorhane.com.
3. SMTP sunucusu `smtp.gmail.com`, bağlantı noktası `587` (TLS), kullanıcı adı: Gmail adresin, şifre: uygulama şifresi.
4. Gelen doğrulama kodunu gir.
5. Cloudflare → DNS → SPF TXT kaydını şu tek satırla değiştir (iki ayrı SPF kaydı olmaz): `v=spf1 include:_spf.mx.cloudflare.net include:_spf.google.com ~all`

Bilmen gereken: bazı alıcılar iletinin ayrıntılarında Gmail adresini de görebilir.

## 4. Kayıt ve şifre e-postaları (önemli)
E-postayla kayıtta doğrulama zorunlu. Supabase'in kendi posta sunucusu yalnız proje ekibinin adreslerine ileti gönderir; başka kullanıcılara doğrulama ya da şifre iletisi gitmez. Ayarlı değilse: Supabase → Authentication → Emails → **SMTP Settings** → Enable custom SMTP → gönderen info@skorhane.com (3. bölüm bittikten sonra), sunucu `smtp.gmail.com`, `587`, kullanıcı Gmail adresin, şifre uygulama şifresi. Gmail'in kişisel hesaplarda günlük gönderme sınırı vardır (Gmail topluluk kılavuzuna göre yaklaşık 500 ileti; Google bunu duyurmadan değiştirebilir).

**Şifreleri hiç kimseye, bana da gönderme; yalnız bu panellere yaz.**

## Kaynaklar
- Cloudflare Email Routing: https://developers.cloudflare.com/email-service/get-started/route-emails/
- Eklenen DNS kayıtları ve SPF birleştirme: https://developers.cloudflare.com/email-service/configuration/domains/
- Gmail'de başka adresten gönderme: https://support.google.com/mail/answer/22370
- Google uygulama şifreleri: https://support.google.com/accounts/answer/185833
- Gmail gönderme sınırı (topluluk kılavuzu): https://support.google.com/mail/community-guide/479162850/
- Supabase özel SMTP: https://supabase.com/docs/guides/auth/auth-smtp
