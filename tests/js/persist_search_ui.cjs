// Kalıcılık + arama ekranı (20 Ara), Chromium; ağa çıkılmaz (Worker yanıtları taklit).
// 1) Cihazda kayıtlı gün listesi açılışta hemen çizilir. 10 dk önce kaydedilmiş canlı maç gerçek zamanlı gibi sunulmamalı:
//    dakika saydırılmaz ("CANLI" + uyarı), skor soluk, üst satır "güncelleniyor" der ("kaynak yanıt vermedi" demez).
//    Ağdan taze veri gelince işaret kalkar ve sağlayıcının dakikası görünür.
// 2) "Tümü" araması teknik direktör ve hakem bölümlerini gösterir; Wikipedia'nın İngilizce açıklaması Türkçe ülke + doğum yılına çevrilir.
// Kullanım: node persist_search_ui.cjs <index.html>
'use strict';
const fs = require('fs'), http = require('http'), path = require('path');
const { chromium } = require('playwright');
const HTML = path.resolve(process.argv[2]);
const PNG = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII=', 'base64');
// Gün anahtarı uygulamadaki gibi İstanbul saatine göre (21:00–24:00 UTC arasında UTC günü bir gün geride kalıyordu).
const ymd = d => d.toLocaleDateString('en-CA', { timeZone: 'Europe/Istanbul' });
const row = (id, home, away, short, elapsed, gh, ga, kick) => ({ goals: { home: gh, away: ga }, teams: { home: { name: home, logo: '' }, away: { name: away, logo: '' } },
  events: [], league: { id: '', code: 'tur.1', name: 'Süper Lig', country: 'Turkey', season: 2026 }, fixture: { id, date: kick, venue: null, status: { short, elapsed }, referee: '' } });
(async () => {
  const srv = http.createServer((q, r) => { r.writeHead(200, { 'content-type': 'text/html; charset=utf-8' }); r.end(fs.readFileSync(HTML)); });
  await new Promise(r => srv.listen(0, '127.0.0.1', r)); const base = 'http://127.0.0.1:' + srv.address().port + '/';
  const browser = await chromium.launch();
  const ctx = await browser.newContext({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true, locale: 'tr-TR', timezoneId: 'Europe/Istanbul', serviceWorkers: 'block' });
  const now = Date.now(), today = ymd(new Date(now)), kick = new Date(now - 40 * 60e3).toISOString(), later = new Date(now + 3 * 3600e3).toISOString();
  let release; const gate = new Promise(r => { release = r; });
  await ctx.route(url => !/^http:\/\/127\.0\.0\.1/.test(String(url)), async r => {
    const u = r.request().url();
    if (/\.(png|jpe?g|svg|webp|gif)(\?|$)/i.test(u)) return r.fulfill({ status: 200, contentType: 'image/png', body: PNG });
    if (/workers\.dev\/fixtures\?/.test(u)) {
      await gate; const part = (u.match(/[?&]part=([^&]+)/) || [])[1];
      const resp = part === '0' ? [row('p:live1', 'Galatasaray', 'Fenerbahçe', '2H', 70, 2, 1, kick), row('p:ns1', 'Beşiktaş', 'Trabzonspor', 'NS', null, null, null, later)] : [];
      return r.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ parts: 1, partSize: 40, response: resp }) });
    }
    if (/workers\.dev\/search\?/.test(u) && /type=all/.test(u)) return r.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ sections: { player: [], team: [], league: [],
      coach: [{ name: 'Okan Buruk', wiki: 'Okan Buruk', team: 'Turkish football manager (born 1973)', logo: '' }],
      referee: [{ id: 'Q321572', qid: 'Q321572', name: 'Cüneyt Çakır', country: 'Türkiye', born: '1976', photo: '', type: 'referee' }] }, items: [], count: 2, partial: false }) });
    if (/workers\.dev/.test(u)) return r.fulfill({ status: 200, contentType: 'application/json', body: '{}' });
    return r.fulfill({ status: 204, body: '' });
  });
  // Kayıt 10 dk önce: maç o an 1. yarı 30. dakikada, 1-0.
  const saved = { [today]: { savedAt: now - 10 * 60e3, rows: [row('p:live1', 'Galatasaray', 'Fenerbahçe', '1H', 30, 1, 0, kick), row('p:ns1', 'Beşiktaş', 'Trabzonspor', 'NS', null, null, null, later)] } };
  await ctx.addInitScript(([k, v]) => { try { if (!sessionStorage.getItem('seeded')) { localStorage.setItem(k, v); sessionStorage.setItem('seeded', '1'); } } catch (_) {} }, ['skorhane.fixtures.day-cache.v3', JSON.stringify(saved)]);
  const page = await ctx.newPage(); const errs = [];
  page.on('pageerror', e => errs.push(String(e.message).slice(0, 200)));
  await page.goto(base); await page.waitForTimeout(900);
  const snap = () => page.evaluate(() => {
    const m = [...document.querySelectorAll('.lg .m')].find(x => /Galatasaray/.test(x.innerText));
    return { upd: (document.querySelector('#upd') || {}).textContent || '', st: m ? m.querySelector('.st').innerText.trim() : 'satır yok',
      staleMark: !!(m && m.querySelector('.st .st-stale')), scoreStale: !!(m && m.querySelector('.sc.stale')), score: m ? m.querySelector('.sc').innerText.replace(/\s+/g, '') : '' };
  });
  const out = { before: await snap() };
  release(); await page.waitForTimeout(1500);
  out.after = await snap();
  // Arama: Tümü
  await page.evaluate(() => { const g = document.getElementById('skGuest'); if (g) g.click(); });
  await page.evaluate(() => { if (typeof openSearch === 'function') openSearch(); else document.querySelector('[data-open-search],#searchBtn,.search-btn').click(); });
  await page.waitForTimeout(500);
  await page.fill('#psq', 'okan buruk'); await page.waitForTimeout(1200);
  out.search = await page.$eval('#shBody', e => [...e.querySelectorAll('.ps2-sec')].map(s => s.querySelector('.ps2-sec-head b').innerText + ': ' + [...s.querySelectorAll('.ps2-row')].map(r => r.innerText.replace(/\s+/g, ' ').trim()).join(' / ')));
  out.errs = [...new Set(errs)];
  await ctx.close(); await browser.close(); srv.close();
  console.log(JSON.stringify(out));
})().catch(e => { console.log(JSON.stringify({ error: String(e && e.message || e) })); process.exit(1); });
