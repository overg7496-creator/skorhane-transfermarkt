// Web sitesi hizmet çalışanı (PWA) testi, Chromium: sayfa çevrimiçi açılınca kaydedilir; ağ kesilince aynı sayfa
// "çevrimdışı – güncel değil" işaretiyle gelir, hiç açılmamış sayfa için çevrimdışı sayfası gösterilir; uygulama (/) ve
// API istekleri hizmet çalışanından geçmez.
// Kullanım: node site_sw.cjs <html klasörü>
'use strict';
const fs = require('fs'), path = require('path'), http = require('http');
const { chromium } = require('playwright');
const DIR = path.resolve(process.argv[2]), PUB = path.join(__dirname, '..', '..', 'public');
const MAP = { '/lig/super-lig': 'league.html', '/merkez': 'hub.html', '/cevrimdisi': 'offline.html' };
let apiHits = 0, appHits = 0, down = false;
const server = http.createServer((req, res) => {
  // Ağ kesintisi: bağlantı yanıtsız kapatılır (tarayıcının çevrimdışı öykünmesi hizmet çalışanı isteklerini her sürümde kapsamıyor).
  if (down) { req.socket.destroy(); return; }
  const p = req.url.split('?')[0];
  if (p === '/') { appHits++; res.writeHead(200, { 'Content-Type': 'text/html' }); res.end('<!doctype html><title>uygulama</title><p id="app">uygulama</p>'); return; }
  if (p === '/fixtures') { apiHits++; res.writeHead(200, { 'Content-Type': 'application/json' }); res.end('{"ok":true}'); return; }
  const file = MAP[p] ? path.join(DIR, MAP[p]) : path.join(PUB, p);
  fs.readFile(file, (e, b) => {
    if (e) { res.writeHead(404); res.end(); return; }
    const type = file.endsWith('.html') ? 'text/html; charset=utf-8' : file.endsWith('.js') ? 'text/javascript' : file.endsWith('.svg') ? 'image/svg+xml' : file.endsWith('.webmanifest') ? 'application/manifest+json' : 'image/png';
    res.writeHead(200, { 'Content-Type': type }); res.end(b);
  });
});
(async () => {
  await new Promise(r => server.listen(0, '127.0.0.1', r));
  const base = 'http://127.0.0.1:' + server.address().port;
  const browser = await chromium.launch(); const ctx = await browser.newContext(); const page = await ctx.newPage();
  await page.route(/^https?:\/\/(?!127\.0\.0\.1)/, r => r.fulfill({ status: 204, body: '' }));
  await page.goto(base + '/lig/super-lig');
  await page.waitForFunction(() => navigator.serviceWorker && navigator.serviceWorker.controller, null, { timeout: 15000 }).catch(() => {});
  await page.reload();
  // Sayfanın önbelleğe yazılmasını bekle (sabit süre yerine): CI makineleri yavaş olabilir.
  await page.waitForFunction(async () => !!(await caches.match(location.href)), null, { timeout: 15000, polling: 100 }).catch(() => {});
  const controlled = await page.evaluate(() => !!(navigator.serviceWorker && navigator.serviceWorker.controller));
  await page.goto(base + '/'); const appOk = await page.locator('#app').count() === 1;
  await page.evaluate(() => fetch('/fixtures').then(r => r.json()));
  down = true;
  await page.goto(base + '/lig/super-lig');
  const cachedOffline = await page.evaluate(() => ({ marked: document.body.hasAttribute('data-offline'), banner: getComputedStyle(document.querySelector('.offline')).display !== 'none', h1: (document.querySelector('h1') || {}).textContent || '' }));
  await page.goto(base + '/merkez');
  const neverOpened = await page.evaluate(() => (document.querySelector('h1') || {}).textContent || '');
  down = false;
  const manifest = await page.evaluate(async b => { const m = await (await fetch(b + '/manifest.webmanifest')).json(); return { name: m.short_name, start: m.start_url, icons: m.icons.length, maskable: m.icons.some(i => i.purpose === 'maskable') }; }, base);
  console.log(JSON.stringify({ controlled, appOk, appHits: appHits > 0, apiHits, cachedOffline: { marked: cachedOffline.marked, banner: cachedOffline.banner, title: /Süper Lig/.test(cachedOffline.h1) }, neverOpened: /Çevrimdışı/.test(neverOpened), manifest }));
  await browser.close(); server.close();
})().catch(e => { console.log(JSON.stringify({ error: String(e && e.message || e) })); process.exit(1); });
