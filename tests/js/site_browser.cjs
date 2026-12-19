// Web sitesi tarayıcı testi (Aşama 3): site_render.mjs'in ürettiği sayfalar gerçek bir tarayıcıda açılır.
// Kullanım: node site_browser.cjs <html klasörü> [chromium|firefox|webkit]
// Her sayfa telefon (390), tablet (820) ve masaüstü (1440) genişliğinde, açık ve koyu temada denetlenir:
//   - sütun sayısı 1 / 2 / 3, yatay taşma yok, konsol/sayfa hatası yok,
//   - dokunma hedefleri en az 44 px (tablo içi ve metin içi bağlantılar hariç),
//   - axe-core ile WCAG 2 A/AA ihlali yok (renk karşıtlığı dahil),
//   - klavye: "/" aramaya, "j" ilk satıra, "t" temayı değiştirir ve kalıcıdır, "?" kısayol penceresini açar.
// Not: Bu masaüstü tarayıcıda boyut öykünmesidir; gerçek telefon testi değildir.
'use strict';
const fs = require('fs'), path = require('path'), http = require('http');
const pw = require('playwright');
const DIR = path.resolve(process.argv[2]); const BROWSER = process.argv[3] || 'chromium';
const AXE = fs.readFileSync(require.resolve('axe-core/axe.min.js'), 'utf8');
const PIX = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII=', 'base64');
const PUB = path.join(__dirname, '..', '..', 'public');
const server = http.createServer((req, res) => {
  const p = decodeURIComponent(req.url.split('?')[0]);
  const file = p.startsWith('/icons/') || p === '/sw.js' || p === '/manifest.webmanifest' ? path.join(PUB, p) : path.join(DIR, p.replace(/^\//, ''));
  fs.readFile(file, (e, b) => { if (e) { res.writeHead(404); res.end(); return; } res.writeHead(200, { 'Content-Type': file.endsWith('.html') ? 'text/html; charset=utf-8' : file.endsWith('.js') ? 'text/javascript' : file.endsWith('.svg') ? 'image/svg+xml' : 'application/octet-stream' }); res.end(b); });
});
(async () => {
  await new Promise(r => server.listen(0, '127.0.0.1', r));
  const base = 'http://127.0.0.1:' + server.address().port;
  const browser = await pw[BROWSER].launch();
  const pages = fs.readdirSync(DIR).filter(f => f.endsWith('.html')).map(f => f.replace(/\.html$/, ''));
  const out = { browser: BROWSER, pages: pages.length, checks: 0, problems: [] };
  const expectCols = { 390: 1, 820: 2, 1440: 3 };
  for (const [w, h] of [[390, 844], [820, 1180], [1440, 900]]) for (const theme of ['dark', 'light']) for (const pg of pages) {
    const ctx = await browser.newContext({ viewport: { width: w, height: h }, colorScheme: theme });
    const page = await ctx.newPage(); const errs = [];
    page.on('pageerror', e => errs.push(e.message)); page.on('console', m => { if (m.type() === 'error' && !/Failed to load resource|service ?worker/i.test(m.text())) errs.push(m.text()); });
    await page.route(/^https?:\/\/(?!127\.0\.0\.1)/, r => r.fulfill({ status: 200, contentType: 'image/png', body: PIX }));
    await page.goto(base + '/' + pg + '.html'); await page.waitForTimeout(150);
    const m = await page.evaluate(() => {
      const small = [...document.querySelectorAll('a,button,input,summary')].filter(e => { const r = e.getBoundingClientRect(); if (!r.width || !r.height) return false; if (e.closest('.tbl,dialog,.crumb,footer') || (e.closest('p,dd') && e.tagName === 'A')) return false; return r.height < 44 && r.width < 44; }).map(e => e.outerHTML.slice(0, 60));
      return { cols: getComputedStyle(document.querySelector('.grid')).gridTemplateColumns.split(' ').length, over: document.documentElement.scrollWidth > innerWidth + 1, small, theme: document.documentElement.dataset.theme };
    });
    const tag = `${BROWSER} ${w} ${theme} ${pg}`;
    out.checks++;
    if (m.cols !== expectCols[w]) out.problems.push(`${tag}: ${m.cols} sütun (beklenen ${expectCols[w]})`);
    if (m.over) out.problems.push(`${tag}: yatay taşma`);
    if (m.small.length) out.problems.push(`${tag}: küçük dokunma hedefi ${m.small[0]}`);
    if (m.theme !== theme) out.problems.push(`${tag}: tema ${m.theme}`);
    if (errs.length) out.problems.push(`${tag}: hata ${errs[0]}`);
    if (w === 390 || w === 1440) {
      await page.addScriptTag({ content: AXE });
      const v = await page.evaluate(async () => (await window.axe.run(document, { runOnly: { type: 'tag', values: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'] } })).violations.map(x => x.id + ' (' + x.nodes.length + '): ' + (x.nodes[0] && x.nodes[0].target.join(' '))));
      for (const x of v) out.problems.push(`${tag}: axe ${x}`);
    }
    if (w === 1440 && theme === 'dark' && pg === 'league') {
      await page.keyboard.press('/');
      const focusSearch = await page.evaluate(() => document.activeElement && document.activeElement.id === 'q');
      await page.locator('h1').click(); await page.keyboard.press('j');
      const rowSel = await page.evaluate(() => !!document.querySelector('[data-row][data-sel]'));
      await page.keyboard.press('t');
      const toggled = await page.evaluate(() => document.documentElement.dataset.theme === 'light' && localStorage.getItem('canliskor.theme') === 'light');
      await page.keyboard.press('?');
      const dialog = await page.evaluate(() => document.getElementById('kisayol').open);
      out.keyboard = { focusSearch, rowSel, toggled, dialog };
    }
    await ctx.close();
  }
  await browser.close(); server.close();
  console.log(JSON.stringify(out));
})().catch(e => { console.log(JSON.stringify({ error: String(e && e.message || e) })); process.exit(1); });
