// SkorHane hizmet çalışanı (PWA). Web sitesi sayfalarını (/maclar, /mac, /lig, /ligler, /takim, /oyuncu, /hakem, /merkez),
// kendi simgelerini ve uygulama kabuğunu (/) ele alır; API istekleri hiç karışmadan ağdan gider.
// Sayfalar önce ağdan istenir (her zaman taze veri). Ağ yoksa en son kaydedilen sürüm "çevrimdışı – güncel değil" işaretiyle
// gösterilir; o da yoksa çevrimdışı sayfası. Canlı skor eski hâliyle gerçekmiş gibi sunulmaz.
const V = "sh-site-v2";
// Uygulama kabuğu (20 Ara): workers.dev HTML yanıtlarında ETag vermediği için index.html (~455 KB sıkıştırılmış) her açılışta
// yeniden iniyordu. Kabuk cihazda saklanır; her açılışta yalnız küçük /version yanıtı (yayın sha'sı) sorulur. Sürüm aynıysa
// kayıtlı kabuk anında verilir, farklıysa ağdan alınıp kaydedilir (eski sürüm hiç gösterilmez). Ağ yoksa kayıtlı kabuk açılır;
// uygulama kendi kayıtlı maç listesini "kaynak yanıt vermedi" işaretiyle gösterir. Her hata durumunda doğrudan ağa düşülür.
const SHELL = "sh-app-v1";
const SITE = /^\/(maclar|mac|lig|ligler|takim|oyuncu|hakem|merkez)(\/|$)/;
const STATIC = ["/cevrimdisi", "/icons/icon.svg", "/icons/icon-192.png", "/manifest.webmanifest"];
self.addEventListener("install", e => { e.waitUntil(caches.open(V).then(c => c.addAll(STATIC)).then(() => self.skipWaiting())); });
self.addEventListener("activate", e => {
  e.waitUntil(caches.keys().then(keys => Promise.all(keys.filter(k => (k.startsWith("sh-site-") && k !== V) || (k.startsWith("sh-app-") && k !== SHELL)).map(k => caches.delete(k)))).then(() => self.clients.claim()));
});
function timed(p, ms) { return Promise.race([p, new Promise((_, no) => setTimeout(() => no(new Error("zaman aşımı")), ms))]); }
async function liveVersion() {
  try { const r = await timed(fetch("/version", { cache: "no-store" }), 2500); if (!r.ok) return null; const j = await r.json(); return j && j.sha ? String(j.sha) : null; }
  catch (_) { return null; }
}
async function storeShell(res, version) {
  const body = await res.arrayBuffer();
  // Gövde çözülmüş hâliyle saklanır; sıkıştırma/uzunluk başlıkları taşınmaz.
  const h = new Headers(res.headers); h.delete("Content-Encoding"); h.delete("Content-Length"); h.set("X-Shell-Version", version);
  const c = await caches.open(SHELL);
  await c.put("/", new Response(body, { status: 200, headers: h }));
}
async function appShell(e) {
  const req = e.request;
  const cache = await caches.open(SHELL);
  const hit = await cache.match("/");
  const v = await liveVersion();
  if (hit && v && hit.headers.get("X-Shell-Version") === v) return hit;
  if (hit && !v) {
    // Sürüm öğrenilemedi (çevrimdışı/yavaş ağ): kısa süre ağ denenir, olmazsa kayıtlı kabuk.
    try { const net = await timed(fetch(req), 4000); if (net.ok) return net; } catch (_) {}
    return hit;
  }
  const net = await fetch(req);
  if (net.ok && v) {
    // Yayın tam o anda değiştiyse yanlış etiketle kaydetmemek için sürüm yeniden doğrulanır.
    const copy = net.clone();
    e.waitUntil(liveVersion().then(v2 => v2 === v ? storeShell(copy, v) : null).catch(() => {}));
  }
  return net;
}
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
  if (req.mode === "navigate" && url.pathname === "/") {
    e.respondWith(appShell(e).catch(() => fetch(req)));
    return;
  }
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
