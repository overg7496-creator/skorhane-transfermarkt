// Madde 10 (20 Ara): basketbol için ek ücretsiz canlı kaynaklar. Ağ sahte: SportScore (basketbol listesi), ESPN basketbol skor
// tablosu (NBA, G League, WNBA, NCAA erkekler), API-Basketball (api-sports.io) ve Supabase (kalıcı önbellek + izleme tablosu).
// Senaryolar: (A) SportScore çalışıyor → ESPN skorları SportScore satırına yazılır, ESPN'e özgü maç eklenir, API-Basketball
// çağrılmaz; (B) SportScore kotası dolu, kayıt yok → ESPN + API-Basketball, aynı maç tek satır; ikinci istek ağa çıkmaz;
// (C) SportScore kotası dolu, eski kayıt var → kayıt korunur, skorlar ek kaynaktan güncellenir; (D) API-Basketball merkezî
// bütçesi (90) dolu → istek ağa çıkmaz; (E) API-Basketball "errors" alanı → gün boyu yeniden denenmez; (F) belirsiz eşleşme.
import fs from 'fs'; import os from 'os'; import path from 'path';
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'skh-')); const f = path.join(tmp, 'w.mjs'); fs.copyFileSync(process.argv[2], f);
const J = (b, status = 200, h = {}) => new Response(JSON.stringify(b), { status, headers: { 'content-type': 'application/json', ...h } });
const D = '2026-12-18';
// SportScore satırları (canlı biçim: competition, country, home, away, url, status, time)
const ss = (id, comp, country, home, away, time, status = 'notstarted', hs = null, as = null, tx = '') => ({ id, competition: comp, country, home, away, home_slug: home.toLowerCase().replace(/\W+/g, '-'), away_slug: away.toLowerCase().replace(/\W+/g, '-'), url: `/basketball/match/${home.toLowerCase().replace(/\W+/g, '-')}-${away.toLowerCase().replace(/\W+/g, '-')}/${id}/`, status, status_text: tx, time, home_score: hs, away_score: as });
const SS_ROWS = [
  ss(1, 'NBA', 'USA', 'Los Angeles Lakers', 'Boston Celtics', '2026-12-18T03:30:00+00:00', 'live', 60, 58, '3rd quarter'),   // SportScore'da donmuş canlı skor
  ss(2, "NCAA Division I Men's Basketball", 'United States', 'Duke Blue Devils', 'Grambling Tigers', '2026-12-18T01:00:00+00:00'),
  ss(3, 'EuroLeague', '', 'Anadolu Efes Istanbul', 'Olimpia Milano', '2026-12-18T17:30:00+00:00'),
  ss(4, 'Basketbol Super Ligi', 'Turkey', 'Medical Park Trabzonspor', 'Galatasaray MCT Technic', '2026-12-18T16:00:00+00:00', 'finished', 81, 88),
  ss(5, 'NBA', 'USA', 'Miami Heat', 'Orlando Magic', '2026-12-18T00:00:00+00:00'),
];
const espnEv = (id, date, home, away, state, name, period = 0, clock = '', hs = '0', as = '0') => ({ id: String(id), date, status: { period, displayClock: clock, type: { name, state } },
  competitions: [{ competitors: [{ homeAway: 'home', score: hs, team: { displayName: home, logo: 'https://a.espncdn.com/' + id + 'h.png' } }, { homeAway: 'away', score: as, team: { displayName: away, logo: 'https://a.espncdn.com/' + id + 'a.png' } }] }] });
const ESPN = {
  'nba|20261217': [
    espnEv(401, '2026-12-18T03:30Z', 'Los Angeles Lakers', 'Boston Celtics', 'in', 'STATUS_IN_PROGRESS', 4, '5:21', '98', '95'),
    espnEv(402, '2026-12-18T00:00Z', 'Miami Heat', 'Orlando Magic', 'post', 'STATUS_FINAL', 5, '0.0', '112', '110'),
    espnEv(403, '2026-12-18T02:00Z', 'Utah Jazz', 'Denver Nuggets', 'in', 'STATUS_HALFTIME', 2, '0.0', '50', '61'),
    espnEv(404, '2026-12-17T15:00Z', 'Golden State Warriors', 'Phoenix Suns', 'post', 'STATUS_FINAL', 4, '0.0', '100', '99'), // TSİ 17 Ara → listeye girmez
  ],
  'nba|20261218': [espnEv(405, '2026-12-19T00:30Z', 'New York Knicks', 'Chicago Bulls', 'pre', 'STATUS_SCHEDULED', 0, '', '0', '0')],  // TSİ 19 Ara 03:30 → girmez
  'mens-college-basketball|20261217': [espnEv(501, '2026-12-18T01:00Z', 'Duke Blue Devils', 'Grambling Tigers', 'post', 'STATUS_FINAL', 2, '0.0', '91', '55')],
  'nba-development|20261218': [espnEv(601, '2026-12-18T19:00Z', 'Rip City Remix', 'Stockton Kings', 'pre', 'STATUS_SCHEDULED')],
};
const ABK = [
  { id: 9001, date: '2026-12-18T20:30:00+03:00', status: { short: 'Q2', timer: '4' }, league: { name: 'Euroleague', logo: 'l.png' }, country: { name: 'Europe' }, teams: { home: { name: 'Anadolu Efes', logo: 'e.png' }, away: { name: 'Olimpia Milano', logo: 'm.png' } }, scores: { home: { total: 41 }, away: { total: 38 } } },
  { id: 9002, date: '2026-12-18T06:30:00+03:00', status: { short: 'Q4', timer: '2' }, league: { name: 'NBA', logo: '' }, country: { name: 'USA' }, teams: { home: { name: 'Los Angeles Lakers', logo: '' }, away: { name: 'Boston Celtics', logo: '' } }, scores: { home: { total: 97 }, away: { total: 95 } } },
  { id: 9003, date: '2026-12-18T19:00:00+03:00', status: { short: 'FT', timer: null }, league: { name: 'Super Ligi', logo: '' }, country: { name: 'Turkey' }, teams: { home: { name: 'Trabzonspor', logo: '' }, away: { name: 'Galatasaray', logo: '' } }, scores: { home: { total: 81 }, away: { total: 88 } } },
  { id: 9004, date: '2026-12-18T21:00:00+03:00', status: { short: 'NS', timer: null }, league: { name: 'LNB', logo: '' }, country: { name: 'France' }, teams: { home: { name: 'Paris Basketball', logo: '' }, away: { name: 'ASVEL', logo: '' } }, scores: { home: { total: null }, away: { total: null } } },
];
let SS_USED = 100, ABK_USED = 0, abkMode = 'ok', ssRows = SS_ROWS;
const calls = []; const store = new Map();
globalThis.fetch = async (u, init) => {
  const s = String(u && u.url || u); const url = new URL(s); const P = url.searchParams; calls.push(s);
  if (/rest\/v1\/rpc\/sk_cache_get/.test(s)) { const b = JSON.parse(init && init.body || '{}'); const v = store.get(b.p_key); return J(v ? { body: v.body, expires_at: v.exp, updated_at: new Date().toISOString() } : null); }
  if (/rest\/v1\/rpc\/sk_cache_put/.test(s)) { const b = JSON.parse(init && init.body || '{}'); store.set(b.p_key, { body: b.p_body, exp: new Date(Date.now() + 3600e3).toISOString() }); return J(null); }
  if (/sk_provider_stats\?select=ok,fail&provider=eq\.sportscore/.test(s)) return J([{ ok: SS_USED, fail: 0 }]);
  if (/sk_provider_stats\?select=provider,ok,fail&provider=like\.q/.test(s)) return J(ABK_USED ? [{ provider: 'q:api-basketball', ok: ABK_USED, fail: 0 }] : []);
  if (/rest\/v1\//.test(s)) return J([]);
  if (url.hostname === 'sportscore.com') return J(ssRows);
  if (url.hostname === 'site.api.espn.com') { const lg = url.pathname.split('/')[6]; return J({ events: ESPN[lg + '|' + P.get('dates')] || [] }); }
  if (url.hostname === 'v1.basketball.api-sports.io') {
    if (!init || !init.headers || !init.headers['x-apisports-key']) return J({ errors: { token: 'missing' } });
    if (abkMode === 'plan') return J({ errors: { plan: 'Free plans do not have access to this date' }, response: [] }, 200, { 'x-ratelimit-requests-remaining': '77', 'x-ratelimit-requests-limit': '100' });
    return J({ errors: [], results: ABK.length, response: P.get('date') === D ? ABK : [] }, 200, { 'x-ratelimit-requests-remaining': '83', 'x-ratelimit-requests-limit': '100' });
  }
  return J({});
};
const env = { SUPABASE_URL: 'https://x.supabase.co', SUPABASE_SERVICE_ROLE_KEY: 'k', API_FOOTBALL_KEY: 'test-key', SKORHANE_KV: { async get() { return null; }, async put() {} } };
const pending = []; const ctx = { waitUntil(p) { pending.push(p); }, passThroughOnException() {} };
// Her senaryo ayrı süreçte çalışır (modül, globalThis.fetch sarmalayıcısını süreç başına bir kez kurar; kota durumu modüle özgü).
const S = process.argv[3] || 'A';
const w = (await import(f)).default;
const get = async qs => { const r = await w.fetch(new Request('https://w.dev/basketball?' + qs), env, ctx); const b = await r.json(); await Promise.allSettled(pending.splice(0)); return { b, cc: r.headers.get('Cache-Control') }; };
const quota = async () => { const r = await w.fetch(new Request('https://w.dev/quota-status'), env, ctx); const j = await r.json(); await Promise.allSettled(pending.splice(0)); return j; };
const rowOf = (b, home) => (b.items || []).filter(i => i.home.name === home || i.away.name === home).map(i => ({ id: i.id, slug: i.slug, src: i.src, status: i.status, statusText: i.statusText, h: i.home.score, a: i.away.score, league: i.league.name, home: i.home.name, away: i.away.name }));
const cnt = re => calls.filter(c => re.test(c)).length;
const abkRow = j => { const all = JSON.stringify(j); const m = (j.providers || []).find(p => [p.id, p.provider, p.key].includes('api-basketball')); return m ? { used: m.used, budget: m.budget, limit: m.limit, mode: m.mode || m.state } : all.slice(0, 200); };
const out = { S };
if (S === 'A') {           // SportScore çalışıyor
  const { b, cc } = await get('date=' + D);
  out.r = { count: b.count, source: b.source, notice: b.notice, sources: b.sources, cc, abkCalls: cnt(/api-sports/), ssCalls: cnt(/sportscore\.com/), espnCalls: cnt(/espn\.com/),
    lakers: rowOf(b, 'Los Angeles Lakers'), heat: rowOf(b, 'Miami Heat'), duke: rowOf(b, 'Duke Blue Devils'), jazz: rowOf(b, 'Utah Jazz'), efes: rowOf(b, 'Anadolu Efes Istanbul'), gs: rowOf(b, 'Golden State Warriors'), nyk: rowOf(b, 'New York Knicks'), remix: rowOf(b, 'Rip City Remix'), leagues: [...new Set((b.items || []).map(i => i.league.name))].sort() };
} else if (S === 'B') {    // SportScore kotası dolu, kayıt yok
  SS_USED = 8400;
  const { b } = await get('date=' + D);
  out.r = { count: b.count, source: b.source, notice: b.notice, quotaLimited: !!b.quotaLimited, sources: b.sources, abkCalls: cnt(/api-sports/), ssCalls: cnt(/sportscore\.com/),
    lakers: rowOf(b, 'Los Angeles Lakers'), efes: rowOf(b, 'Anadolu Efes'), ts: rowOf(b, 'Trabzonspor'), paris: rowOf(b, 'Paris Basketball'), jazz: rowOf(b, 'Utah Jazz'), ids: (b.items || []).map(i => i.id).sort() };
  calls.length = 0;
  const second = await get('date=' + D);
  out.r2 = { abkCalls: cnt(/api-sports/), count: second.b.count };
  out.quota = abkRow(await quota());
  out.persistKeys = [...store.keys()].filter(k => /^bb-abk|^basketball/.test(k)).sort();
} else if (S === 'C') {    // SportScore kotası dolu, eski (süresi geçmiş) kayıt var
  const items = [{ id: 'anadolu-efes-istanbul-olimpia-milano:3', slug: 'anadolu-efes-istanbul-olimpia-milano', time: '2026-12-18T17:30:00+00:00', status: 'NS', statusText: '', league: { name: 'EuroLeague', country: '', logo: '', popular: true }, home: { name: 'Anadolu Efes Istanbul', slug: 'anadolu-efes', logo: 'x', score: null }, away: { name: 'Olimpia Milano', slug: 'olimpia', logo: 'y', score: null } },
    { id: 'medical-park-trabzonspor-galatasaray-mct-technic:4', slug: 'medical-park-trabzonspor-galatasaray-mct-technic', time: '2026-12-18T16:00:00+00:00', status: 'FT', statusText: '', league: { name: 'Basketbol Super Ligi', country: 'Turkey', logo: '', popular: false }, home: { name: 'Medical Park Trabzonspor', slug: 'ts', logo: '', score: 81 }, away: { name: 'Galatasaray MCT Technic', slug: 'gs', logo: '', score: 88 } },
    { id: 'los-angeles-lakers-boston-celtics:1', slug: 'los-angeles-lakers-boston-celtics', time: '2026-12-18T03:30:00+00:00', status: 'LIVE', statusText: '3rd quarter', league: { name: 'NBA', country: 'USA', logo: '', popular: true }, home: { name: 'Los Angeles Lakers', slug: 'lal', logo: '', score: 60 }, away: { name: 'Boston Celtics', slug: 'bos', logo: '', score: 58 } }];
  store.set('basketball:v2:' + D, { body: { date: D, source: 'SportScore', items, count: items.length }, exp: new Date(Date.now() - 60e3).toISOString() });
  SS_USED = 8400;
  const { b } = await get('date=' + D);
  out.r = { count: b.count, notice: b.notice, ssState: b.sources.SportScore.state, abkCalls: cnt(/api-sports/), ssCalls: cnt(/sportscore\.com/), efes: rowOf(b, 'Anadolu Efes Istanbul'), ts: rowOf(b, 'Medical Park Trabzonspor'), lakers: rowOf(b, 'Los Angeles Lakers'), ids: (b.items || []).map(i => i.id).sort() };
} else if (S === 'D') {    // API-Basketball merkezî bütçesi (90) dolu → istek ağa çıkmaz
  SS_USED = 8400; ABK_USED = 90;
  out.before = abkRow(await quota());
  const { b } = await get('date=' + D);
  out.r = { abkCalls: cnt(/api-sports/), count: b.count, abk: b.sources['API-Basketball'], espn: b.sources.ESPN };
} else if (S === 'E') {    // "errors" alanı (plan / tarih kısıtı) → o gün yeniden denenmez
  SS_USED = 8400; abkMode = 'plan';
  const first = await get('date=' + D); const firstCalls = cnt(/api-sports/);
  const second = await get('date=2026-12-17');
  out.r = { firstCalls, totalCalls: cnt(/api-sports/), err: first.b.sources['API-Basketball'].error, skipped: second.b.sources['API-Basketball'].skipped, count: first.b.count };
} else if (S === 'F') {    // belirsiz eşleşme: aynı adlı iki SportScore satırı → ESPN satırı hiçbirine yazılmaz, eklenmez
  ssRows = [ss(11, 'NBA', 'USA', 'Utah Jazz', 'Denver Nuggets', '2026-12-18T02:00:00+00:00'), ss(12, 'NBA', 'USA', 'Utah Jazz', 'Denver Nuggets', '2026-12-18T02:30:00+00:00')];
  const { b } = await get('date=' + D);
  out.r = { jazz: rowOf(b, 'Utah Jazz'), espn: b.sources.ESPN };
} else if (S === 'H') {    // canlı 20 Ara ad biçimleri: API-Basketball kısa okul adı ↔ ESPN "okul + takma ad"; kadın takımı erkeklerle eşleşmez
  SS_USED = 8400;
  const T = '2026-12-18T00:30:00Z';
  for (const k of Object.keys(ESPN)) delete ESPN[k];
  ESPN['mens-college-basketball|20261217'] = [
    espnEv(701, T, 'USC Trojans', 'Jacksonville Dolphins', 'post', 'STATUS_FINAL', 2, '0.0', '97', '52'),
    espnEv(702, T, 'Ole Miss Rebels', 'NC State Wolfpack', 'post', 'STATUS_FINAL', 2, '0.0', '84', '66'),
    espnEv(703, T, 'San Diego State Aztecs', 'BYU Cougars', 'post', 'STATUS_FINAL', 2, '0.0', '70', '69'),
    espnEv(704, T, 'UT Rio Grande Valley Vaqueros', 'Stephen F. Austin Lumberjacks', 'post', 'STATUS_FINAL', 2, '0.0', '74', '70'),
    espnEv(705, T, 'Louisiana Tech Bulldogs', 'App State Mountaineers', 'post', 'STATUS_FINAL', 2, '0.0', '47', '51'),
    espnEv(706, T, 'Duke Blue Devils', 'Texas Longhorns', 'in', 'STATUS_IN_PROGRESS', 2, '3:00', '40', '38'),
    espnEv(707, T, 'Washington Huskies', 'Baylor Bears', 'post', 'STATUS_FINAL', 2, '0.0', '70', '79'),
    espnEv(708, T, 'Washington State Cougars', 'Seattle U Redhawks', 'post', 'STATUS_FINAL', 2, '0.0', '48', '78')];
  const g = (id, h, a, hs, as, st = 'FT', league = 'NCAA') => ({ id, date: '2026-12-18T03:30:00+03:00', status: { short: st, timer: null }, league: { name: league, logo: '' }, country: { name: 'USA' }, teams: { home: { name: h, logo: '' }, away: { name: a, logo: '' } }, scores: { home: { total: hs }, away: { total: as } } });
  ABK.length = 0;
  ABK.push(g(1, 'USC', 'Jacksonville Dolphins', 97, 52), g(2, 'Ole Miss', 'NC State', 84, 66), g(3, 'San Diego State', 'Brigham Young', 70, 69), g(4, 'UTRGV', 'Stephen F. Austin', 74, 70),
    g(5, 'Louisiana Tech', 'Appalachian State', 47, 51), g(6, 'Duke W', 'Texas Longhorns W', 80, 84, 'FT', 'NCAA Women'), g(7, 'Washington', 'Baylor', 70, 79), g(8, 'Seattle', 'Washington State', 78, 48));
  const { b } = await get('date=' + D);
  out.r = { count: b.count, abk: b.sources['API-Basketball'], rows: (b.items || []).map(i => [i.id, i.src, i.home.name, i.away.name, i.home.score, i.away.score]) };
} else if (S === 'G') {    // üç kaynak da kapalı → veri uydurulmaz, kota notu döner
  SS_USED = 8400; ABK_USED = 90;
  const orig = globalThis.fetch; globalThis.fetch = async (u, i) => /espn\.com/.test(String(u && u.url || u)) ? new Response('x', { status: 503 }) : orig(u, i);
  await quota();
  const { b, cc } = await get('date=' + D); out.r = { count: b.count || 0, items: (b.items || []).length, quotaLimited: !!b.quotaLimited, message: b.message || '', cc, abkCalls: cnt(/api-sports/) };
}
console.log(JSON.stringify(out));
