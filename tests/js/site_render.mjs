// Web sitesi (Aşama 3) sunucu tarafı oluşturma testi: Worker'ın kendisi çalıştırılır; sitenin kullandığı API uçları
// kayıtlı canlı yanıtlarla (tests/fixtures/site) cevaplanır, ağa çıkılmaz. Her sayfanın durum kodu, önbellek başlığı,
// başlık/kanonik/JSON-LD ve içerik ölçütleri yazdırılır; isteğe bağlı olarak HTML'ler bir klasöre yazılır (tarayıcı testi için).
// Kullanım: node site_render.mjs <Worker.js> [çıkış klasörü]
import fs from 'fs'; import os from 'os'; import path from 'path'; import { fileURLToPath } from 'url';
const here = path.dirname(fileURLToPath(import.meta.url));
const FX = path.join(here, '..', 'fixtures', 'site');
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'skt-')); const f = path.join(tmp, 'w.mjs'); fs.copyFileSync(process.argv[2], f);
const outDir = process.argv[3] || '';
const read = n => JSON.parse(fs.readFileSync(path.join(FX, n), 'utf8'));
let netCalls = 0;
globalThis.fetch = async () => { netCalls++; return new Response('{}', { status: 503 }); };
const w = (await import(f)).default;
const orig = w.routeFetch.bind(w);
const apiCalls = [];
const ROUTES = [
  [/^\/fixtures\?date=2026-12-19/, 'fixtures-2026-12-19.json'], [/^\/standings\?league=tur\.1/, 'standings-tur1.json'],
  [/^\/pitch-fixtures\?code=tur\.1/, 'pitch-fixtures-tur1.json'], [/^\/pitch-stat-leaders\?code=tur\.1/, 'leaders-tur1.json'],
  [/^\/pitch-match-(data|detail)\?/, 'match-konya-eyup.json'], [/^\/tm-team-data\?code=tur\.1&name=Galatasaray/, 'team-galatasaray.json'],
  [/^\/player-profile\?tm=401923/, 'player-osimhen.json'], [/^\/referee-profile\?/, 'referee-meler.json'], [/^\/referee-stats\?name=Halil\+Umut\+Meler&country=/, 'referee-stats-meler.json'],
  [/^\/rankings\?kind=fifa/, 'rank-fifa.json'], [/^\/rankings\?kind=uefa/, 'rank-uefa.json'], [/^\/search\?q=galatasaray/, 'search-galatasaray.json'],
];
const STALE = new Set();
w.routeFetch = async (req, env, ctx) => {
  const u = new URL(req.url), pq = u.pathname + u.search;
  if (u.pathname === '/version' || /^\/(maclar|mac|lig|ligler|takim|oyuncu|hakem|merkez|ara|cevrimdisi|kvkk|gizlilik|kullanici-sozlesmesi|hesap-silme|sitemap\.xml|robots\.txt)(\/|$)/.test(u.pathname)) return orig(req, env, ctx);
  apiCalls.push(pq);
  const hit = ROUTES.find(([re]) => re.test(pq));
  if (!hit) return new Response(JSON.stringify({ error: 'yok' }), { status: 404, headers: { 'Content-Type': 'application/json', 'Cache-Control': 'no-store' } });
  const stale = [...STALE].some(s => pq.startsWith(s));
  return new Response(JSON.stringify(read(hit[1])), { status: 200, headers: { 'Content-Type': 'application/json', 'X-Cache': stale ? 'DB-STALE' : 'HIT', 'Cache-Control': stale ? 'no-store' : 'public, max-age=300' } });
};
const env = {}, ctx = { waitUntil() {}, passThroughOnException() {} };
const pages = {
  matches: '/maclar/2026-12-19', match: '/mac/super-lig/2026-12-19/konyaspor-eyupspor', league: '/lig/super-lig', leagues: '/ligler',
  team: '/takim/super-lig/galatasaray', player: '/oyuncu/victor-osimhen-401923', playerRedirect: '/oyuncu/osimhen-401923',
  referee: '/hakem/halil-umut-meler-q56745574', hub: '/merkez', fifa: '/merkez/fifa', uefa: '/merkez/uefa', search: '/ara?q=galatasaray',
  missingMatch: '/mac/super-lig/2026-12-19/yok-takim', missingLeague: '/lig/olmayan-lig', badDate: '/maclar/2026-13-45', offline: '/cevrimdisi',
  sitemap: '/sitemap.xml', robots: '/robots.txt',
};
const out = {};
for (const [k, p] of Object.entries(pages)) {
  apiCalls.length = 0;
  const r = await w.fetch(new Request('https://site.test' + p), env, ctx);
  const body = r.status >= 300 && r.status < 400 ? '' : await r.text();
  const g = re => { const m = body.match(re); return m ? m[1] : ''; };
  const ld = [...body.matchAll(/<script type="application\/ld\+json">([\s\S]*?)<\/script>/g)].map(m => { try { return JSON.parse(m[1])['@type']; } catch (_) { return 'BOZUK'; } });
  out[k] = { status: r.status, cc: r.headers.get('cache-control') || '', type: (r.headers.get('content-type') || '').split(';')[0], location: r.headers.get('location') || '',
    title: g(/<title>([^<]*)<\/title>/), h1: g(/<h1[^>]*>([\s\S]*?)<\/h1>/).replace(/<[^>]+>/g, '').replace(/\s+/g, ' ').trim(), canonical: g(/<link rel="canonical" href="([^"]*)"/),
    desc: g(/<meta name="description" content="([^"]*)"/).length, ld, rows: (body.match(/data-row/g) || []).length, links: (body.match(/<a /g) || []).length,
    bad: /\bundefined\b|\bNaN\b|\[object Object\]/.test(body.replace(/<script[\s\S]*?<\/script>/g, '')), noindex: /noindex/.test(body), live: /<body data-live/.test(body), bytes: body.length, api: apiCalls.slice() };
  if (outDir && body && /html/.test(out[k].type)) { fs.mkdirSync(outDir, { recursive: true }); fs.writeFileSync(path.join(outDir, k + '.html'), body); }
  if (k === 'sitemap') {
    out[k].urls = (body.match(/<loc>/g) || []).length;
    out[k].hasMatch = body.includes('/mac/super-lig/2026-12-19/konyaspor-eyupspor') || body.includes('/mac/');
    out[k].hasTeam = body.includes('/takim/super-lig/galatasaray');
    out[k].xml = body.startsWith('<?xml version="1.0" encoding="UTF-8"?>') &&
      body.includes('<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">') && body.includes('</urlset>');
  }
  if (k === 'robots') out[k].text = body;
  // Görünen takım adları uygulamadaki gibi Türkçeleşir (kaynak "Eyupspor", "Istanbul Basaksehir"); adresler özgün adla kalır.
  if (k === 'matches') out[k].names = { tr: body.includes('>Eyüpspor<') && body.includes('>İstanbul Başakşehir<'), raw: />Eyupspor<|>Istanbul Basaksehir</.test(body), url: body.includes('/mac/super-lig/2026-12-19/konyaspor-eyupspor') };
  if (k === 'referee') { const c = body.indexOf('<h2>Hakem istatistikleri</h2>'); out[k].stats = c < 0 ? '' : body.slice(c, body.indexOf('</section>', c)).replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim(); }
  if (k === 'match') out[k].has = { events: body.includes('Maç olayları'), lineups: body.includes('Kadrolar'), stats: body.includes('İstatistikler'), referee: body.includes('/hakem/yigit-arslan'), table: body.includes('puan durumu'), score: /class="big">1 - 0</.test(body), possession: body.includes('Topla oynama') };
  if (k === 'player') out[k].has = { nat: body.includes('Nijerya'), pos: body.includes('Santrfor'), seasons: body.includes('Sezonlar'), birth: body.includes('"birthDate":"1998-12-29"') };
  if (k === 'team') out[k].has = { squad: body.includes('Kadro'), playerLink: body.includes('/oyuncu/ugurcan-cakir-292199'), rank: body.includes('Sıra') };
}
// Bayat veri: önbellekten gelen bayat yanıtla üretilen sayfa işaretlenir ve paylaşılmaz.
STALE.add('/standings');
{ const r = await w.fetch(new Request('https://site.test/lig/super-lig'), env, ctx); const b = await r.text(); out.staleLeague = { cc: r.headers.get('cache-control'), marked: b.includes('güncelleniyor') }; }
// API uçları etkilenmez (site yönlendirmesi yalnız site yollarında çalışır).
{ const r = await w.fetch(new Request('https://site.test/version'), { BUILD_SHA: 'x' }, ctx); out.apiUntouched = r.status === 200 && (await r.json()).sha === 'x'; }
out.netCalls = netCalls;
console.log(JSON.stringify(out));
process.exit(0);
