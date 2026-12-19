// SkorHane web sitesi hizmet çalışanı (PWA). Yalnız web sitesi sayfalarını (/maclar, /mac, /lig, /ligler, /takim, /oyuncu,
// /hakem, /merkez) ve kendi simgelerini ele alır; uygulama (/) ve API istekleri hiç karışmadan ağdan gider.
// Sayfalar önce ağdan istenir (her zaman taze veri). Ağ yoksa en son kaydedilen sürüm "çevrimdışı – güncel değil" işaretiyle
// gösterilir; o da yoksa çevrimdışı sayfası. Canlı skor eski hâliyle gerçekmiş gibi sunulmaz.
const V = "sh-site-v2";
const SITE = /^\/(maclar|mac|lig|ligler|takim|oyuncu|hakem|merkez)(\/|$)/;
const STATIC = ["/cevrimdisi", "/icons/icon.svg", "/icons/icon-192.png", "/manifest.webmanifest"];
self.addEventListener("install", e => { e.waitUntil(caches.open(V).then(c => c.addAll(STATIC)).then(() => self.skipWaiting())); });
self.addEventListener("activate", e => {
  e.waitUntil(caches.keys().then(keys => Promise.all(keys.filter(k => k.startsWith("sh-site-") && k !== V).map(k => caches.delete(k)))).then(() => self.clients.claim()));
});
// En çok 60 sayfa saklanır (en eskiler silinir); simgeler ve çevrimdışı sayfası korunur.
async function trim(cache) {
  const keys = (await cache.keys()).filter(r => SITE.test(new URL(r.url).pathname));
  for (const r of keys.slice(0, Math.max(0, keys.length - 60))) await cache.delete(r);
}
async function offlineCopy(req) {
  const hit = await caches.match(req);
  if (hit) {
    const html = await hit.text();
    return new Response(html.replace("<body", "<body data-offline"), { headers: { "Content-Type": "text/html; charset=utf-8" } });
  }
  return (await caches.match("/cevrimdisi")) || new Response("Çevrimdışı", { status: 503, headers: { "Content-Type": "text/plain; charset=utf-8" } });
}
self.addEventListener("fetch", e => {
  const req = e.request;
  if (req.method !== "GET") return;
  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return;
  if (req.mode === "navigate" && SITE.test(url.pathname)) {
    e.respondWith(fetch(req).then(res => {
      // Kayıt waitUntil içinde: tarayıcı hizmet çalışanını yazma bitmeden durdurmasın (yoksa çevrimdışı kopya kaybolur).
      if (res.ok) { const copy = res.clone(); e.waitUntil(caches.open(V).then(c => c.put(req, copy).then(() => trim(c))).catch(() => {})); }
      return res;
    }).catch(() => offlineCopy(req)));
    return;
  }
  if (url.pathname.startsWith("/icons/")) e.respondWith(caches.match(req).then(hit => hit || fetch(req)));
});
