// Takım ekranı durumları (20 Ara gezgin bulguları), Chromium; canlı API yanıtları HAR dosyasından tekrar oynatılır (ağa çıkılmaz).
//  - Lig kodu olmayan takım (CD Olimpia): İstatistikler sekmesi "data.source" okurken çöküyor (JS hatası), sonraki sekmeler
//    "Puan durumu yükleniyor…" yazısında donuyordu; /tm-team-data boş kodla 400 alıyordu.
//  - Son 5 sezon kartı: gözlemci kartı bulamadığı için hiç yüklenmiyor, her takımda "bulunamadı" yazıyordu (Galatasaray dahil).
// Kullanım: node team_screen_states.cjs <index.html> [record]   (record: canlı API'den HAR kaydı yeniden alınır)
'use strict';
const fs = require('fs'), http = require('http'), path = require('path');
const { chromium } = require('playwright');
const HTML = path.resolve(process.argv[2]); const RECORD = process.argv[3] === 'record';
const HAR = path.join(__dirname, '..', 'fixtures', 'team_screen', 'api.har');
const PNG = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII=', 'base64');
(async () => {
  const srv = http.createServer((q, r) => { r.writeHead(200, { 'content-type': 'text/html; charset=utf-8' }); r.end(fs.readFileSync(HTML)); });
  await new Promise(r => srv.listen(0, '127.0.0.1', r)); const base = 'http://127.0.0.1:' + srv.address().port + '/';
  const launch = RECORD && process.env.HTTPS_PROXY ? { proxy: { server: process.env.HTTPS_PROXY, bypass: '127.0.0.1' } } : {};
  const browser = await chromium.launch(launch);
  const ctx = await browser.newContext({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true, locale: 'tr-TR', timezoneId: 'Europe/Istanbul', serviceWorkers: 'block',
    ...(RECORD ? { recordHar: { path: HAR, urlFilter: /workers\.dev/, content: 'embed', mode: 'minimal' } } : {}) });
  // HAR'da olmayan istekler ağa çıkmaz: Worker için boş yanıt, diğer her şey (görsel, Supabase, YouTube) boş/1 piksel.
  const missing = [];
  await ctx.route(url => !/^http:\/\/127\.0\.0\.1/.test(String(url)) && (RECORD ? !/workers\.dev/.test(String(url)) : true), r => {
    const u = r.request().url();
    if (/\.(png|jpe?g|svg|webp|gif|jfif)(\?|$)/i.test(u)) return r.fulfill({ status: 200, contentType: 'image/png', body: PNG });
    if (/workers\.dev/.test(u)) { missing.push(u.replace(/^https:\/\/[^/]+/, '').slice(0, 120)); return r.fulfill({ status: 200, contentType: 'application/json', body: '{}' }); }
    return r.fulfill({ status: 204, body: '' });
  });
  // Playwright'ta sonra kaydedilen yönlendirme önce çalışır: HAR en son eklenir, bulunamayan istek yukarıdaki boş yanıta düşer.
  if (!RECORD) await ctx.routeFromHAR(HAR, { url: /workers\.dev/, notFound: 'fallback' });
  const page = await ctx.newPage(); const errs = [], tm = [];
  page.on('pageerror', e => errs.push(String(e.message).slice(0, 200)));
  page.on('request', r => { if (/\/tm-team-data\?code=&/.test(r.url())) tm.push(r.url()); });
  await page.goto(base); await page.waitForTimeout(1000);
  const g = page.locator('#skGuest'); if (await g.isVisible().catch(() => false)) await g.click();
  const openTeam = async (name, code) => { await page.evaluate(([n, c]) => { showSheet(); openTeam(JSON.stringify(['', c, n, n, '', '', 2026, ''])); }, [name, code]); await page.waitForTimeout(RECORD ? 6000 : 1500); };
  const tabText = async label => {
    await page.evaluate(t => { const b = [...document.querySelectorAll('#shBody .stabs.team-reference-tabs > div')].find(x => x.getClientRects().length && x.innerText.trim() === t); if (b) b.click(); }, label);
    await page.waitForTimeout(RECORD ? 4000 : 800);
    return page.$eval('#shBody', e => { const t = e.innerText; const m = t.match(/[^\n]*(yükleniyor|bulunamadı|görüntülenemiyor)[^\n]*/gi); return (m || []).join(' ¦ '); });
  };
  const out = { olimpia: {}, gs: {} };
  await openTeam('CD Olimpia', '');
  for (const t of ['Puan Durumu', 'İstatistikler', 'En İyi Oyuncular']) out.olimpia[t] = await tabText(t);
  out.olimpia.history = await (async () => { await tabText('Özet'); await page.$eval('#shBody [data-team-lazy="history"]', e => e.scrollIntoView()).catch(() => {}); await page.waitForTimeout(RECORD ? 3000 : 600); return page.$eval('#shBody [data-team-lazy="history"]', e => e.innerText.replace(/\s+/g, ' ').slice(0, 160)).catch(() => 'kart yok'); })();
  await openTeam('Galatasaray', 'tur.1');
  out.gs.before = await page.$eval('#shBody [data-team-lazy="history"]', e => e.innerText.replace(/\s+/g, ' ').slice(0, 160)).catch(() => 'kart yok');
  out.gs.beforePending = await page.$eval('#shBody [data-team-lazy="history"]', e => !!e.querySelector('.ts3-hist-skel') || /yükleniyor/.test(e.innerText)).catch(() => false);
  await page.$eval('#shBody [data-team-lazy="history"]', e => e.scrollIntoView()).catch(() => {});
  await page.waitForTimeout(RECORD ? 4000 : 1200);
  out.gs.after = await page.$eval('#shBody [data-team-lazy="history"]', e => e.innerText.replace(/\s+/g, ' ').slice(0, 300)).catch(() => 'kart yok');
  out.gs.seasons = (out.gs.after.match(/\d{4}\/\d{4} \d+\. sıra/g) || []).length;
  out.errs = [...new Set(errs)]; out.emptyCodeTmCalls = tm.length; out.missing = [...new Set(missing)].slice(0, 10);
  await ctx.close(); await browser.close(); srv.close();
  console.log(JSON.stringify(out));
})().catch(e => { console.log(JSON.stringify({ error: String(e && e.message || e) })); process.exit(1); });
