// Uygulama kabuğu hizmet çalışanı (20 Ara), Chromium. workers.dev HTML yanıtında ETag vermediği için index.html her açılışta
// yeniden iniyordu. Beklenen: ilk açılıştan sonra kabuk cihazda; aynı yayında (/version sha aynı) "/" gövdesi ağdan inmez;
// yeni yayında yeni kabuk gelir (eski sürüm gösterilmez); ağ yokken kayıtlı kabuk açılır; site sayfaları ve API etkilenmez.
// Kullanım: node app_shell_sw.cjs
'use strict';
const fs = require('fs'), path = require('path'), http = require('http');
const { chromium } = require('playwright');
const PUB = path.join(__dirname, '..', '..', 'public');
let version = 'sha-1', body = 'v1', shellHits = 0, versionHits = 0, down = false, apiHits = 0;
const page = v => '<!doctype html><title>uygulama</title><p id="app">' + v + '</p><script>navigator.serviceWorker.register("/sw.js")</script>';
const server = http.createServer((req, res) => {
  if (down) { req.socket.destroy(); return; }
  const p = req.url.split('?')[0];
  if (p === '/') { shellHits++; res.writeHead(200, { 'Content-Type': 'text/html', 'Cache-Control': 'no-cache' }); res.end(page(body)); return; }
  if (p === '/version') { versionHits++; res.writeHead(200, { 'Content-Type': 'application/json', 'Cache-Control': 'no-store' }); res.end(JSON.stringify({ sha: version, worker: 'skor3' })); return; }
  if (p === '/cevrimdisi') { res.writeHead(200, { 'Content-Type': 'text/html' }); res.end('<!doctype html><h1>Çevrimdışı</h1>'); return; }
  if (p === '/fixtures') { apiHits++; res.writeHead(200, { 'Content-Type': 'application/json' }); res.end('{"ok":true}'); return; }
  fs.readFile(path.join(PUB, p), (e, b) => {
    if (e) { res.writeHead(404); res.end(); return; }
    res.writeHead(200, { 'Content-Type': p.endsWith('.js') ? 'text/javascript' : 'application/octet-stream' }); res.end(b);
  });
});
(async () => {
  await new Promise(r => server.listen(0, '127.0.0.1', r));
  const base = 'http://127.0.0.1:' + server.address().port;
  const browser = await chromium.launch(); const ctx = await browser.newContext(); const tab = await ctx.newPage();
  const text = () => tab.$eval('#app', e => e.textContent).catch(() => 'yok');
  const cachedVersion = () => tab.evaluate(async () => { const r = await caches.match('/'); return r ? r.headers.get('X-Shell-Version') : null; });
  await tab.goto(base + '/');
  await tab.waitForFunction(() => navigator.serviceWorker && navigator.serviceWorker.controller, null, { timeout: 15000 }).catch(() => {});
  await tab.reload();   // ilk denetimli açılış: kabuk ağdan gelir ve kaydedilir
  await tab.waitForFunction(async () => !!(await caches.match('/')), null, { timeout: 15000, polling: 100 }).catch(() => {});
  const out = { controlled: await tab.evaluate(() => !!navigator.serviceWorker.controller), stored: await cachedVersion() };
  const h0 = shellHits, v0 = versionHits;
  await tab.reload(); out.sameVersion = { text: await text(), shellDownloads: shellHits - h0, versionChecks: versionHits - v0 };
  await tab.goto(base + '/?m=123'); out.deepLink = { text: await text(), shellDownloads: shellHits - h0, url: new URL(tab.url()).search };
  version = 'sha-2'; body = 'v2';
  const h1 = shellHits;
  await tab.reload(); out.newRelease = { text: await text(), shellDownloads: shellHits - h1 };
  await tab.waitForFunction(async () => { const r = await caches.match('/'); return r && r.headers.get('X-Shell-Version') === 'sha-2'; }, null, { timeout: 15000, polling: 100 }).catch(() => {});
  out.storedAfter = await cachedVersion();
  const h2 = shellHits;
  await tab.reload(); out.afterRelease = { text: await text(), shellDownloads: shellHits - h2 };
  await tab.evaluate(() => fetch('/fixtures').then(r => r.json()));
  out.apiThroughNetwork = apiHits === 1;
  down = true;
  await tab.reload().catch(() => {}); out.offline = { text: await text() };
  down = false;
  console.log(JSON.stringify(out));
  await browser.close(); server.close();
})().catch(e => { console.log(JSON.stringify({ error: String(e && e.message || e) })); process.exit(1); });
