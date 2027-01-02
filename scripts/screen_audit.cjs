#!/usr/bin/env node
// SkorHane ekran gezgini ve hız ölçer (Playwright).
// Uygulamayı (public/index.html) yerel bir HTTP sunucusundan açar, CANLI Worker API'sine (gerçek veri) bağlanır ve her ekranı/sekmeyi
// gerçek kullanıcı gibi tıklayarak gezer. Her adım için:
//   - ilk görüntü (dokunmadan ekranda bir şey görünene kadar), veri (yükleniyor metni/iskelet kalkana kadar), son veri (ağ susana kadar) süreleri, ms;
//   - adımın attığı Worker istekleri: yol, durum, süre, boyut, X-Cache (HIT/MISS/STALE), X-Subrequests (sağlayıcıya giden alt istek), Server-Timing;
//   - konsol hataları, ağ hataları, yatay taşma, "undefined/null/NaN/[object Object]" metinleri, kırık görseller, 44 px altı dokunma alanları.
// Kullanım:
//   node scripts/screen_audit.cjs [--width 390] [--theme dark|light] [--net wifi|4g] [--runs 2] [--out dir] [--budget scripts/screen_budget.json]
//     [--only home,match,...] [--stub-images] [--html public/index.html] [--api https://skor3.overg7496.workers.dev]
// --runs 2: ilk tur soğuk (cihaz önbelleği boş), ikinci tur sıcak (aynı tarayıcı bağlamında yeniden açılış).
// --budget: hedef süreleri aşan adım varsa çıkış kodu 1 (regresyon testi).
// Not: Bu betik bilgisayardaki Chromium'da mobil boyutla çalışır; gerçek Android cihaz testi DEĞİLDİR.
'use strict';
const fs = require('fs');
const path = require('path');
const http = require('http');
const { chromium } = require('playwright');

const argv = process.argv.slice(2);
const arg = (k, d) => { const i = argv.indexOf('--' + k); return i >= 0 && argv[i + 1] && !argv[i + 1].startsWith('--') ? argv[i + 1] : d; };
const flag = k => argv.includes('--' + k);
const WIDTH = Number(arg('width', 390));
const HEIGHT = WIDTH >= 1024 ? 900 : WIDTH >= 768 ? 1024 : 844;
const THEME = arg('theme', 'dark');
const NET = arg('net', 'wifi');
const RUNS = Number(arg('runs', 2));
const OUT = path.resolve(arg('out', 'screen-audit-out'));
const HTML = path.resolve(arg('html', path.join(__dirname, '..', 'public', 'index.html')));
const API = arg('api', 'https://skor3.overg7496.workers.dev').replace(/\/$/, '');
const BUDGET = arg('budget', '');
const ONLY = (arg('only', '') || '').split(',').filter(Boolean);
const STUB_IMAGES = flag('stub-images');
const STEP_TIMEOUT = Number(arg('step-timeout', 25000));
// Yavaş 4G (Chrome DevTools "Slow 4G" ön ayarına yakın): 150 ms gecikme, 1,6 Mbit/s indirme, 0,75 Mbit/s yükleme.
const NETS = { wifi: null, '4g': { offline: false, latency: 150, downloadThroughput: 1.6 * 1024 * 1024 / 8, uploadThroughput: 0.75 * 1024 * 1024 / 8 } };
const LOADING_RE = /yükleniyor|getiriliyor|hazırlanıyor|alınıyor|güncelleniyor…|yükleniyor…/i;
const BAD_TEXT_RE = /\bundefined\b|\bNaN\b|\[object Object\]|(?:^|[\s:>(])null(?:$|[\s<),.])/;
const PIXEL = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII=', 'base64');
fs.mkdirSync(path.join(OUT, 'shots'), { recursive: true });

function serve() {
  return new Promise(resolve => {
    const srv = http.createServer((q, r) => {
      if (q.url === '/' || q.url.startsWith('/?') || q.url.startsWith('/index')) { r.writeHead(200, { 'content-type': 'text/html; charset=utf-8', 'cache-control': 'no-store' }); r.end(fs.readFileSync(HTML)); return; }
      r.writeHead(404); r.end();
    }).listen(0, '127.0.0.1', () => resolve(srv));
  });
}

async function main() {
  const srv = await serve();
  const base = 'http://127.0.0.1:' + srv.address().port + '/';
  const launch = {};
  if (process.env.HTTPS_PROXY) launch.proxy = { server: process.env.HTTPS_PROXY, bypass: '127.0.0.1,localhost' };
  const browser = await chromium.launch(launch);
  const context = await browser.newContext({ viewport: { width: WIDTH, height: HEIGHT }, deviceScaleFactor: 1, hasTouch: WIDTH < 1024, isMobile: WIDTH < 768, locale: 'tr-TR', timezoneId: 'Europe/Istanbul', serviceWorkers: 'block' });
  // SK_NO_SHELL: sayfa kendini canlıdaki sürümle değiştirmesin; ölçülen hep --html dosyasıdır.
  await context.addInitScript(theme => { window.SK_NO_SHELL = true; try { localStorage.setItem('canliskor.theme', theme); } catch (_) {} }, THEME);
  if (STUB_IMAGES) await context.route(/\.(png|jpe?g|svg|webp|gif)(\?|$)/i, r => r.request().url().startsWith(base) ? r.continue() : r.fulfill({ status: 200, contentType: 'image/png', body: PIXEL }));
  const results = [];
  for (let run = 0; run < RUNS; run++) {
    const label = run === 0 ? 'soğuk' : 'sıcak';
    const page = await context.newPage();
    if (NETS[NET]) { const cdp = await context.newCDPSession(page); await cdp.send('Network.enable'); await cdp.send('Network.emulateNetworkConditions', NETS[NET]); }
    const steps = await crawl(page, base, label);
    results.push(...steps);
    await page.close();
  }
  await browser.close(); srv.close();
  const summary = { at: new Date().toISOString(), width: WIDTH, theme: THEME, net: NET, api: API, stubImages: STUB_IMAGES, steps: results };
  const tag = `w${WIDTH}-${THEME}-${NET}`;
  fs.writeFileSync(path.join(OUT, `audit-${tag}.json`), JSON.stringify(summary, null, 1));
  fs.writeFileSync(path.join(OUT, `audit-${tag}.md`), markdown(summary));
  console.log(markdown(summary));
  if (BUDGET) {
    const budget = JSON.parse(fs.readFileSync(BUDGET, 'utf8'));
    const misses = checkBudget(results, { rules: budget.targets || [] }).map(x => '- ' + x);
    fs.writeFileSync(path.join(OUT, `targets-${tag}.md`), '# Brief hedefini karşılamayan adımlar\n\n' + (misses.join('\n') || 'Yok') + '\n');
    console.log('\nBrief hedefini karşılamayan adım sayısı: ' + misses.length);
    const fails = checkBudget(results, budget);
    if (fails.length) { console.error('GERİLEME EŞİĞİ AŞILDI:\n' + fails.join('\n')); process.exit(1); }
  }
}

async function crawl(page, base, label) {
  const inflight = new Map(), reqLog = [], consoleErrors = [], netErrors = [];
  page.on('console', m => { if (m.type() === 'error') consoleErrors.push({ t: Date.now(), text: m.text().slice(0, 300) }); });
  page.on('pageerror', e => consoleErrors.push({ t: Date.now(), text: 'JS: ' + String(e.message || e).slice(0, 300) }));
  page.on('request', r => { if (r.url().startsWith(API)) inflight.set(r, Date.now()); });
  const done = async (r, failed) => {
    const t0 = inflight.get(r); if (t0 == null) return; inflight.delete(r);
    const entry = { start: t0, end: Date.now(), path: r.url().slice(API.length).slice(0, 160), failed: failed || '' };
    try {
      const res = await r.response();
      if (res) { const h = res.headers(); entry.status = res.status(); entry.cache = h['x-cache'] || h['x-profile-cache'] || ''; entry.cf = h['cf-cache-status'] || ''; entry.age = h['age'] || ''; entry.sub = h['x-subrequests'] || ''; entry.timing = h['server-timing'] || ''; entry.bytes = Number(h['content-length']) || (await res.body().catch(() => Buffer.alloc(0))).length; entry.enc = h['content-encoding'] || ''; }
    } catch (_) {}
    reqLog.push(entry);
    if (failed || (entry.status >= 400)) netErrors.push({ t: entry.end, text: (entry.status || '') + ' ' + entry.path + ' ' + (failed || '') });
  };
  page.on('requestfinished', r => done(r, ''));
  page.on('requestfailed', r => { if (r.url().startsWith(API)) done(r, (r.failure() && r.failure().errorText) || 'failed'); else if (!STUB_IMAGES || !/\.(png|jpe?g|svg|webp|gif)/i.test(r.url())) netErrors.push({ t: Date.now(), text: 'FAIL ' + r.url().slice(0, 120) + ' ' + ((r.failure() && r.failure().errorText) || '') }); });

  const steps = [];
  const quiet = async (from, maxMs) => { // ağ susana kadar (700 ms boyunca bekleyen Worker isteği yok)
    const stop = from + maxMs; let lastBusy = Date.now();
    while (Date.now() < stop) { if (inflight.size) lastBusy = Date.now(); else if (Date.now() - lastBusy > 700) break; await page.waitForTimeout(100); }
    const ends = reqLog.filter(x => x.start >= from - 50).map(x => x.end);
    return ends.length ? Math.max(...ends) - from : 0;
  };
  async function step(screen, tab, scope, action, opts = {}) {
    if (ONLY.length && !ONLY.includes(screen)) return null;
    const from = Date.now();
    await page.evaluate(() => { window.__skMark = performance.now(); });
    let actionError = '';
    try { await action(); } catch (e) { actionError = String(e.message || e).split('\n')[0].slice(0, 200); }
    const wait = async (fn, arg) => { try { return await page.waitForFunction(fn, arg, { timeout: STEP_TIMEOUT, polling: 'raf' }).then(h => h.jsonValue()); } catch (_) { return null; } };
    const first = actionError ? null : await wait(sel => { const el = document.querySelector(sel); if (!el) return false; const r = el.getBoundingClientRect(); return r.width > 0 && r.height > 0 && el.innerText.trim().length > 0 ? performance.now() - window.__skMark : false; }, scope);
    const data = actionError ? null : await wait(([sel, re]) => { const el = document.querySelector(sel); if (!el) return false; const rx = new RegExp(re, 'i'); const txt = el.innerText; if (!txt.trim() || rx.test(txt) || el.querySelector('.team-skel,.kd-spin,.skeleton,[aria-busy="true"]')) return false; return performance.now() - window.__skMark; }, [scope, LOADING_RE.source]);
    const last = await quiet(from, opts.quietMax || 20000);
    const issues = await page.evaluate(([sel, badRe, stub]) => {
      const out = { bad: [], overflow: [], brokenImg: [], smallTap: 0, smallList: [], empty: [], loadingLeft: '' };
      const el = document.querySelector(sel) || document.body;
      const vw = document.documentElement.clientWidth;
      if (document.documentElement.scrollWidth > vw + 1) out.overflow.push('sayfa ' + document.documentElement.scrollWidth + '>' + vw);
      const walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT); const rx = new RegExp(badRe);
      while (walker.nextNode()) { const t = walker.currentNode.textContent; if (rx.test(t)) { const p = walker.currentNode.parentElement; if (p && p.offsetParent !== null && !p.closest('script,style')) out.bad.push(t.trim().slice(0, 80)); } }
      for (const n of el.querySelectorAll('*')) {
        const r = n.getBoundingClientRect(); if (!r.width || !r.height) continue;
        const cs = getComputedStyle(n);
        // Yatay kaydırılan satırların (sekme/çip şeritleri, tablolar) içindeki öğeler taşma sayılmaz: kaydırılabilir bir ata aranır.
        if (r.right > vw + 2 && cs.position !== 'fixed') { let a = n.parentElement, scrollable = false; while (a && a !== document.body) { const ox = getComputedStyle(a).overflowX; if (ox === 'auto' || ox === 'scroll' || ox === 'hidden' || ox === 'clip') { scrollable = true; break; } a = a.parentElement; } if (!scrollable) out.overflow.push(((n.getAttribute('class') || '').slice(0, 40) || n.tagName) + ' sağ=' + Math.round(r.right)); }
        // Dokunma hedefi: düğme, bağlantı, seçim kutusu, giriş alanı; 44×44 px altı (tıklama alanı ::after ile büyütülmüşse o ölçülür).
        if ((n.tagName === 'BUTTON' || n.getAttribute('role') === 'button' || n.tagName === 'A' || n.tagName === 'SELECT' || (n.tagName === 'INPUT' && !/^(hidden|checkbox|radio)$/i.test(n.type))) && r.width < 400) {
          const a = getComputedStyle(n, '::after'); const aw = a.content !== 'none' && a.position === 'absolute' ? parseFloat(a.width) || 0 : 0, ah = a.content !== 'none' && a.position === 'absolute' ? parseFloat(a.height) || 0 : 0;
          const w = Math.max(r.width, aw), h = Math.max(r.height, ah);
          if (w < 44 || h < 44) { out.smallTap++; const cls = x => x && typeof x.className === 'string' && x.className.trim() ? '.' + x.className.trim().split(/\s+/)[0] : x ? x.tagName.toLowerCase() : '';
            const c = typeof n.className === 'string' && n.className.trim() ? cls(n) : (n.parentElement ? cls(n.parentElement) + ' > ' : '') + n.tagName.toLowerCase();
            out.smallList.push(c + ' ' + Math.round(w) + 'x' + Math.round(h) + ' ' + cs.position + (a.content !== 'none' ? ' +after' : '')); }
        }
      }
      for (const img of el.querySelectorAll('img')) { if (img.complete && img.naturalWidth === 0 && img.getAttribute('src') && img.offsetParent !== null) out.brokenImg.push(img.getAttribute('src').slice(0, 100)); }
      for (const e of el.querySelectorAll('.empty')) if (e.offsetParent !== null) out.empty.push(e.innerText.trim().slice(0, 90));
      const m = el.innerText.match(/[^\n]*(yükleniyor|getiriliyor|hazırlanıyor)[^\n]*/i); if (m) out.loadingLeft = m[0].slice(0, 90);
      out.overflow = [...new Set(out.overflow)].slice(0, 6); out.bad = [...new Set(out.bad)].slice(0, 8); out.empty = [...new Set(out.empty)].slice(0, 6); out.brokenImg = [...new Set(out.brokenImg)].slice(0, 6); out.smallList = [...new Set(out.smallList)].slice(0, 12);
      return out;
    }, [scope, BAD_TEXT_RE.source, STUB_IMAGES]).catch(e => ({ error: String(e.message || e) }));
    const reqs = reqLog.filter(x => x.start >= from - 50 && x.start <= from + Math.max(last, 100) + 50);
    const name = `${label}-${screen}-${tab}`.replace(/[^\wçğıöşüÇĞİÖŞÜ.-]+/g, '_');
    await page.screenshot({ path: path.join(OUT, 'shots', `w${WIDTH}-${THEME}-${NET}-${name}.png`) }).catch(() => {});
    const rec = { run: label, screen, tab, actionError, firstMs: first == null ? null : Math.round(first), dataMs: data == null ? null : Math.round(data), lastMs: last, requests: reqs.map(x => ({ path: x.path, status: x.status, ms: x.end - x.start, bytes: x.bytes, cache: x.cache, cf: x.cf, age: x.age, sub: x.sub, timing: x.timing, enc: x.enc, failed: x.failed })), providerSubrequests: reqs.reduce((n, x) => n + (Number(x.sub) || 0), 0), consoleErrors: consoleErrors.filter(x => x.t >= from).map(x => x.text).slice(0, 5), netErrors: netErrors.filter(x => x.t >= from).map(x => x.text).slice(0, 5), issues };
    steps.push(rec);
    process.stderr.write(`[${label}] ${screen}/${tab}: ilk ${rec.firstMs} ms, veri ${rec.dataMs} ms, son ${rec.lastMs} ms, ${reqs.length} istek${actionError ? ' HATA ' + actionError : ''}\n`);
    return rec;
  }
  // Sekme satırı arka planda yeniden çizilirse (veri gelince innerHTML yenilenir) bulunan öğe DOM'dan kopabilir: bir kez yeniden bulunur.
  const tap = async getEl => {
    for (let attempt = 0; ; attempt++) {
      try { const el = getEl(); await el.scrollIntoViewIfNeeded({ timeout: 4000 }); await el.click({ timeout: 4000 }); return; }
      catch (e) { if (attempt >= 1 || !/not attached|detached/i.test(String(e && e.message))) throw e; await page.waitForTimeout(50); }
    }
  };
  const click = sel => async () => tap(() => page.locator(sel).first());
  const back = async () => { const b = page.locator('#shBack'); if (await b.isVisible().catch(() => false)) { await b.click().catch(() => {}); await page.waitForTimeout(250); } };
  const closeAll = async () => { for (let i = 0; i < 6 && await page.locator('#sheet').isVisible().catch(() => false); i++) await back(); };
  // Gösterge çizgisi (.sk-tab-ink, aria-hidden) sekme değildir; çubuğun son çocuğu olduğu için sıra numaralarını etkilemez.
  const tabsOf = async (sel) => page.$$eval(sel, bs => bs.filter(b => b.offsetParent !== null && b.getAttribute('aria-hidden') !== 'true').map((b, i) => ({ i, text: b.innerText.trim().replace(/\s+/g, ' ').slice(0, 40) })));
  async function eachTab(screen, tabSel, scope, subSel) {
    const tabs = await tabsOf(tabSel);
    for (const t of tabs) {
      await step(screen, t.text || 'sekme' + t.i, scope, async () => tap(() => page.locator(tabSel).nth(t.i)));
      if (subSel) {
        const subs = (await tabsOf(subSel)).slice(1, 8); // ilk alt sekme zaten açık
        for (const s of subs) await step(screen, (t.text || '') + ' › ' + s.text, scope, async () => tap(() => page.locator(subSel).nth(s.i)));
      }
    }
  }

  // 1) ANA SAYFA: soğuk/sıcak açılış
  await step('home', 'açılış', '#list', async () => { await page.goto(base, { waitUntil: 'commit' }); await page.evaluate(() => { window.__skMark = 0; }).catch(() => {}); }, { quietMax: 25000 });
  await page.waitForFunction(() => document.querySelectorAll('#list .m').length > 0, null, { timeout: 30000 }).catch(() => {});
  // İlk açılışta giriş ekranı gelir; gerçek kullanıcı gibi "Hesap oluşturmadan devam et" seçilir (ölçüme dahil değil).
  const guest = page.locator('#skGuest');
  if (await guest.isVisible().catch(() => false)) { await guest.click().catch(() => {}); await page.waitForTimeout(400); }
  for (const t of await tabsOf('#tabs > *')) await step('home', 'sekme ' + t.text, '#list', click(`#tabs > * >> nth=${t.i}`));
  await page.locator('#tabs > *').first().click().catch(() => {});
  const today = await page.$eval('#dates .on', e => e.dataset.d).catch(() => '');
  const shift = (d, n) => { const x = new Date(d + 'T12:00:00Z'); x.setUTCDate(x.getUTCDate() + n); return x.toISOString().slice(0, 10); };
  if (today) {
    await step('home', 'tarih dün', '#list', click(`#dates [data-d="${shift(today, -1)}"]`));
    await step('home', 'tarih yarın', '#list', click(`#dates [data-d="${shift(today, 1)}"]`));
    await step('home', 'tarih bugün', '#list', click(`#dates [data-d="${today}"]`));
  }

  // 2) MAÇ EKRANLARI: bitmiş (öncelik Süper Lig), canlı (varsa), başlamamış (yarın)
  const pickMatch = async status => page.evaluate(st => {
    const rows = [...document.querySelectorAll('#list .m[data-m]')].filter(r => r.offsetParent !== null);
    const ok = r => st === 'FT' ? ['FT', 'AET', 'PEN'].includes(r.dataset.status) : st === 'LIVE' ? ['1H', '2H', 'HT', 'ET', 'LIVE', 'P', 'BT'].includes(r.dataset.status) : ['NS', 'TBD'].includes(r.dataset.status);
    const pref = rows.filter(r => ok(r) && /tur\.1|eng\.1|esp\.1|ita\.1|ger\.1/.test(r.dataset.m));
    const r = pref[0] || rows.find(ok); return r ? r.dataset.m : '';
  }, status);
  async function matchScreen(kind, id) {
    if (!id) { steps.push({ run: label, screen: 'match', tab: kind + ' (bu gün yok)', skipped: true }); return; }
    await step('match', kind + ' açılış', '#shBody', click(`#list .m[data-m="${id}"]`));
    const title = await page.$eval('#shTitle', e => e.innerText).catch(() => '');
    steps[steps.length - 1].title = title;
    await eachTab('match', '#shBody .stabs.match-tabs > [data-mt]', '#shBody', '#shBody .chips > *');
    // Hakem ekranı (varsa)
    if (await page.locator('#shBody [data-referee-open]').count()) { await step('referee', 'açılış (' + kind + ')', '#shBody', click('#shBody [data-referee-open]')); await back(); }
    await closeAll();
  }
  await matchScreen('bitmiş', await pickMatch('FT'));
  await matchScreen('canlı', await pickMatch('LIVE'));

  // 3) OYUNCU + TAKIM: bitmiş maçın kadrosundan
  const ft = await pickMatch('FT');
  if (ft) {
    await page.locator(`#list .m[data-m="${ft}"]`).first().click().catch(() => {});
    await page.waitForTimeout(1500);
    const kadro = page.locator('#shBody .stabs.match-tabs > [data-mt]', { hasText: 'Kadro' });
    // Kayan sekmenin kopyası (.sk-tab-ghost) ve kapalı ekranda kalan öğeler sayılmaz: yalnız ekranda gerçekten görünen bağlantıya tıklanır.
    // Kadrosu yayımlanmayan maçta (ör. Türkiye Kupası) oyuncu, Özet sekmesindeki golcülerden açılır.
    const PLAYER = '#shBody [data-player-profile]:not(.sk-tab-ghost *):visible', TEAM = '#shBody [data-team]:not(.sk-tab-ghost *):visible', settled = () => page.waitForFunction(() => !document.querySelector('.sk-tab-ghost'), null, { timeout: 5000 }).catch(() => {});
    if (await kadro.count()) { await kadro.first().click().catch(() => {}); await page.waitForTimeout(400); await settled(); await page.locator(PLAYER).first().waitFor({ timeout: 12000 }).catch(() => {}); }
    if (!(await page.locator(PLAYER).count())) { await page.locator('#shBody .stabs.match-tabs > [data-mt]', { hasText: 'Özet' }).first().click().catch(() => {}); await page.waitForTimeout(400); await settled(); await page.locator(PLAYER).first().waitFor({ timeout: 5000 }).catch(() => {}); }
    if (await page.locator(PLAYER).count()) {
      await step('player', 'açılış', '#shBody', click(PLAYER));
      steps[steps.length - 1].title = await page.$eval('#shTitle', e => e.innerText).catch(() => '');
      await eachTab('player', '#shBody .stabs.player-reference-tabs > div', '#shBody', '#shBody .chips > *, #shBody .px-chips > button, #shBody .px-seg > button');
      // Oyuncu karşılaştırma laboratuvarı: açılış ve ikinci oyuncu araması
      if (await page.locator('#shBody [data-compare-player]').count()) {
        await step('compare', 'oyuncu açılış', '.sk-ai-module-overlay', click('#shBody [data-compare-player]'));
        await step('compare', 'oyuncu ara: arda güler', '.sk-ai-module-overlay', async () => { await page.locator('#skAiCompareQuery').fill('arda güler'); await page.locator('#skAiCompareFind').click(); });
        await page.evaluate(() => { try { window.SkorHaneModules && window.SkorHaneModules.close(); } catch (_) {} }).catch(() => {});
      }
      await back();
    } else steps.push({ run: label, screen: 'player', tab: 'açılış', skipped: true, note: 'maçta görünür oyuncu bağlantısı bulunamadı' });
    // Oyuncudan geri dönüş maç ekranını kapatmış olabilir: takım bağlantısı yoksa maçı yeniden aç.
    if (!(await page.locator(TEAM).count())) {
      if (!(await page.locator('#sheet:not([hidden])').count())) await page.locator(`#list .m[data-m="${ft}"]`).first().click().catch(() => {});
      await page.locator(TEAM).first().waitFor({ timeout: 15000 }).catch(() => {});
    }
    if (await page.locator(TEAM).count()) {
      await step('team', 'açılış', '#shBody', click(TEAM));
      steps[steps.length - 1].title = await page.$eval('#shTitle', e => e.innerText).catch(() => '');
      await eachTab('team', '#shBody .stabs.team-reference-tabs > div', '#shBody', '#shBody .chips > *, #shBody .px-chips > button, #shBody .px-seg > button');
      if (await page.locator('#shBody [data-compare-team]').count()) {
        await step('compare', 'takım açılış', '.sk-ai-module-overlay', click('#shBody [data-compare-team]'));
        await step('compare', 'takım ara: fenerbahçe', '.sk-ai-module-overlay', async () => { await page.locator('#skAiCompareQuery').fill('fenerbahçe'); await page.locator('#skAiCompareFind').click(); });
        await page.evaluate(() => { try { window.SkorHaneModules && window.SkorHaneModules.close(); } catch (_) {} }).catch(() => {});
      }
    } else steps.push({ run: label, screen: 'team', tab: 'açılış', skipped: true, note: 'maç ekranında takım bağlantısı bulunamadı' });
    await closeAll();
  }

  // 4) LİG EKRANI
  const lg = await page.$eval('#list .lgh[data-lg="tur.1"], #list .lgh[data-lg]', e => e.dataset.lg).catch(() => '');
  if (lg) {
    await step('league', 'açılış ' + lg, '#shBody', click(`#list .lgh[data-lg="${lg}"]`));
    await eachTab('league', '#shBody .stabs.league-main-tabs > div', '#shBody', '#shBody .chips > *, #shBody .ds-seg > button');
    await closeAll();
  }

  // 5) YARIN: başlamamış maç
  if (today) {
    await page.locator(`#dates [data-d="${shift(today, 1)}"]`).click().catch(() => {});
    await page.waitForFunction(() => document.querySelectorAll('#list .m').length > 0, null, { timeout: 20000 }).catch(() => {});
    await matchScreen('başlamamış', await pickMatch('NS'));
    await page.locator(`#dates [data-d="${today}"]`).click().catch(() => {});
  }

  // 6) ARAMA: Türkçe karakter, kısmi ad, soyadı, yazım hatası
  if (!ONLY.length || ONLY.includes('search')) {
    await step('search', 'açılış', '#shBody', click('#searchBtn'));
    for (const q of ['galatasaray', 'arda güler', 'İcardi', 'fenerbahce', 'okan buruk', 'cüneyt çakır', 'osimhn']) {
      await step('search', 'ara: ' + q, '#shBody', async () => { const input = page.locator('#shBody input[type="search"], #shBody input').first(); await input.fill(''); await input.type(q, { delay: 15 }); });
    }
    await closeAll();
  }

  // 7) FUTBOL MERKEZİ
  for (const hub of ['home', 'fifa', 'uefa', 'nt', 'awards', 'records', 'media']) {
    await step('hub', hub, '#shBody', async () => { await page.evaluate(h => openHub(h), hub); });
    if (hub === 'records' || hub === 'uefa') await eachTab('hub', '#shBody .stabs.hub-tabs > *', '#shBody', null);
    await closeAll();
  }

  // 8) YAN MENÜ ve menüden açılan ekranlar: profil, ayarlar, bildirimler, veri kaynakları, sistem durumu, simülatör (1 Oca'dan beri tam ekran sayfa);
  // oyuncu keşif merkezi, keşfet, oyunlar, SkorHane AI (kendi katmanlarında).
  await step('menu', 'açılış', '#drawerContent', click('#menuBtn'));
  const drawerItem = (action, via) => async () => {
    if (!(await page.locator('#drawerBackdrop:not([hidden])').count())) { await page.locator('#menuBtn').click(); await page.waitForTimeout(300); }
    await page.locator(`[data-drawer-action="${via || action}"]`).first().click();
    if (via) { await page.waitForTimeout(350); await page.locator(`[data-page-open="${action}"]`).first().click(); }
  };
  for (const [action, via] of [['profile'], ['settings'], ['notifications', 'settings'], ['sources', 'settings'], ['syshealth', 'settings'], ['simulate']]) {
    await step('menu', action, '#shBody', drawerItem(action, via));
    await closeAll();
    await page.waitForTimeout(350);
  }
  await page.evaluate(() => { try { closeDrawer(); } catch (_) {} }).catch(() => {});
  await page.waitForTimeout(400); // çekmece kapanma animasyonu (290 ms) bitmeden yeniden açılırsa tıklama boşa düşer
  // Transferler (2 Oca 2027): söylentiler, lig ve takım seçimi, ayrıntı, resmî transferler
  await step('transfers', 'söylentiler', '#shBody', drawerItem('transfers'), { quietMax: 15000 });
  await step('transfers', 'lig ve takım', '#shBody .tf-lay', click('#shBody .tf-f[data-k="scope"]')); await page.keyboard.press('Escape').catch(() => {});
  if (await page.$('#shBody .tf-c')) { await step('transfers', 'ayrıntı', '#shBody', click('#shBody .tf-c'), { quietMax: 15000 }); await page.locator('#shBack').click().catch(() => {}); await page.waitForTimeout(350); }
  await step('transfers', 'resmî', '#shBody', click('#shBody .tf-tabs [data-v="resmi"]'), { quietMax: 15000 });
  await closeAll();
  await page.waitForTimeout(350);
  for (const [action, scope] of [['scouting', '#shBody'], ['discover', '#skDisc'], ['games', '#skGames'], ['skai', '#skAiOverlay']]) {
    await step(action === 'skai' ? 'ai' : action, 'açılış', scope, drawerItem(action), { quietMax: 15000 });
    for (let i = 0; i < 4; i++) { await page.keyboard.press('Escape').catch(() => {}); await page.waitForTimeout(120); }
    await page.evaluate(() => { for (const id of ['skDisc', 'skGames', 'skAiOverlay']) { const e = document.getElementById(id); if (e && !e.hidden && getComputedStyle(e).display !== 'none') { const b = e.querySelector('[data-close],.back,.sg-back,[aria-label="Kapat"]'); if (b) b.click(); } } }).catch(() => {});
    await closeAll();
  }

  // 11 Oluştur (2 Oca 2027): saha, oyuncu seçme, hazır kadro, takımlar
  await step('eleven', 'saha', '#shBody', drawerItem('xi'), { quietMax: 15000 });
  for (const [n, s] of [['oyuncu seç', '.el-n[data-loc="x10"]'], ['hazır kadro', '.el-dock [data-el="ready"]'], ['diziliş', '.el-dock [data-el="form"]'], ['forma', '.el-dock [data-el="kit"]'], ['takımlarım', '.el-top [data-el="teams"]']]) { await step('eleven', n, '#shBody .el-lay', click(s), { quietMax: 15000 }); await page.keyboard.press('Escape').catch(() => {}); await page.waitForTimeout(250); }
  await closeAll();

  // 9) BASKETBOL
  await step('basketball', 'liste', '#list', click('#sportSwitch [data-sport="basketball"]'));
  // Eski seçici ([data-bbm]) hiçbir satıra uymuyordu; maç ve takım adımları hiç çalışmıyordu (22 Ara).
  if (await page.$('#list .bb-row .bb-st')) {
    await step('basketball', 'maç', '#shBody', click('#list .bb-row .bb-st')); await closeAll();
    await step('basketball', 'takım', '#shBody', click('#list .bb-row .bb-tn')); await closeAll();
  }
  await page.locator('#sportSwitch [data-sport="football"]').click().catch(() => {});
  return steps;
}

function markdown(s) {
  const rows = s.steps.filter(Boolean);
  const fmt = v => v == null ? '—' : String(v);
  const lines = [`# Ekran denetimi — genişlik ${s.width}px, tema ${s.theme}, ağ ${s.net} (${s.at})`, '', 'Bilgisayar Chromium\'unda öykünme; gerçek Android cihaz testi değildir.', '',
    '| Tur | Ekran | Sekme | İlk görüntü ms | Veri ms | Son veri ms | İstek | Alt istek | Önbellek | Sorunlar |', '|---|---|---|---|---|---|---|---|---|---|'];
  for (const r of rows) {
    if (r.skipped) { lines.push(`| ${r.run} | ${r.screen} | ${r.tab} | atlandı | | | | | | ${r.note || ''} |`); continue; }
    const cache = [...new Set(r.requests.map(x => (x.cf === 'HIT' || x.cf === 'UPDATING' ? 'CF-' + x.cf : x.cache) || (x.failed ? 'HATA' : '?')))].join('/');
    const probs = [r.actionError && 'eylem: ' + r.actionError, r.issues && r.issues.bad && r.issues.bad.length && 'metin: ' + r.issues.bad.join(' ¦ '), r.issues && r.issues.overflow && r.issues.overflow.length && 'taşma: ' + r.issues.overflow.join(', '), r.issues && r.issues.brokenImg && r.issues.brokenImg.length && 'kırık görsel ' + r.issues.brokenImg.length, r.consoleErrors.length && 'konsol: ' + r.consoleErrors[0], r.netErrors.length && 'ağ: ' + r.netErrors[0], r.dataMs == null && r.issues && r.issues.loadingLeft && 'bitmedi: ' + r.issues.loadingLeft].filter(Boolean).join('; ').replace(/\|/g, '/');
    lines.push(`| ${r.run} | ${r.screen} | ${r.tab.replace(/\|/g, '/')} | ${fmt(r.firstMs)} | ${fmt(r.dataMs)} | ${fmt(r.lastMs)} | ${r.requests.length} | ${r.providerSubrequests} | ${cache} | ${probs} |`);
  }
  return lines.join('\n') + '\n';
}

// Bütçe dosyası: { "default": {"dataMs": 1500}, "rules": [{"screen":"home","tab":"açılış","run":"sıcak","dataMs":1000}, ...] }
function checkBudget(steps, budget) {
  const fails = [];
  const failOn = budget.failOn || [];
  for (const r of steps) {
    if (!r || r.skipped) continue;
    if (failOn.includes('jsErrors')) for (const e of r.consoleErrors || []) if (e.startsWith('JS: ')) fails.push(`${r.run} ${r.screen}/${r.tab}: yakalanmamış JS hatası: ${e}`);
    if (failOn.includes('badText') && r.issues && r.issues.bad && r.issues.bad.length) fails.push(`${r.run} ${r.screen}/${r.tab}: hatalı metin: ${r.issues.bad.join(' ¦ ')}`);
    const rule = (budget.rules || []).filter(x => x.screen === r.screen && (!x.tab || r.tab.startsWith(x.tab)) && (!x.run || x.run === r.run)).sort((a, b) => (b.tab || '').length + (b.run ? 1 : 0) - (a.tab || '').length - (a.run ? 1 : 0))[0] || budget.default || {};
    for (const k of ['firstMs', 'dataMs']) if (rule[k] != null && (r[k] == null || r[k] > rule[k])) fails.push(`${r.run} ${r.screen}/${r.tab}: ${k}=${r[k]} > ${rule[k]}`);
  }
  return fails;
}

main().catch(e => { console.error(e); process.exit(2); });
