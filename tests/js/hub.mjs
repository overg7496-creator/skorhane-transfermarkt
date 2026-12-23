// Madde 1-kota (22 Ara): merkez nesnesi (Durable Object) — Worker'ın gerçek kodu, sahte ağ, node:sqlite ile sahte DO depolaması.
import { DatabaseSync } from 'node:sqlite';
import fs from 'fs';
import os from 'os';
import path from 'path';
// İç işlevlere erişmek için kaynağın geçici kopyasına bir dışa aktarma satırı eklenir (yayınlanan dosya değişmez).
const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'skhub-')), file = path.join(dir, 'w.mjs');
fs.writeFileSync(file, fs.readFileSync(process.argv[2], 'utf8') + '\nexport const __t = { persistGet, persistPut, MEM, MEM_MAX_BYTES, SkMem, approxBytes, hubCacheGet, hubCachePut, hubSweep, hubStatus, quotaStatus, QUOTA, QUOTA_PLAN, QUOTA_PLATFORM, quotaCount, HUB_GUARD, HUB_PART_CHARS };\n');
process.on('exit', () => fs.rmSync(dir, { recursive: true, force: true }));
const J = (b, s = 200, h = {}) => new Response(JSON.stringify(b), { status: s, headers: { 'content-type': 'application/json', ...h } });
const net = { calls: [], db: {}, stats: [], put: [], delay: 0, down: false };
globalThis.fetch = async (url, opt) => {
  const u = decodeURIComponent(String(url && url.url || url)); net.calls.push(u);
  if (net.delay) await new Promise(r => setTimeout(r, net.delay));
  if (u.includes('/scoreboard')) return J({ events: [] });
  if (u.includes('/rpc/sk_cache_get')) { const k = JSON.parse(opt.body).p_key, r = net.db[k]; return J(r ? { body: r, expires_at: new Date(Date.now() + 864e5).toISOString(), updated_at: new Date().toISOString() } : null); }
  if (u.includes('/rpc/sk_cache_put')) { const b = JSON.parse(opt.body); net.db[b.p_key] = b.p_body; net.put.push(b.p_key); return J(null); }
  if (u.includes('/rest/v1/sk_provider_stats')) return J(net.stats.filter(r => u.includes('gte.' + r.day)).map(({ day, ...r }) => r));
  if (u.includes('/rest/v1/')) return J([]);
  if (u.includes('cdn-cgi/trace')) return new Response('fl=1\ncolo=FRA\n');
  return J({}, 404);
};
const M = await import(file), W = M.default, { SkHub, __t: T } = M;
// node:sqlite → ctx.storage.sql (aynı arayüz: exec(...).toArray(), rowsRead, rowsWritten)
const makeStorage = () => {
  const db = new DatabaseSync(':memory:');
  return { sql: { databaseSize: 4096, exec(q, ...b) { const st = db.prepare(q); const read = /^\s*(select|with)/i.test(q); const rows = read ? st.all(...b).map(r => ({ ...r })) : []; let w = 0; if (!read) w = Number(st.run(...b).changes) || 0; return { toArray: () => rows, rowsRead: rows.length, rowsWritten: w }; } } };
};
const stores = {}, objects = {}, seen = [];
const mode = { fail: false };
const base = { SUPABASE_URL: 'https://db.example.supabase.co', SUPABASE_SERVICE_ROLE_KEY: 'k', PITCH_API_KEY: 'pk' };
const tasks = [];
const restart = name => { delete objects[name]; };
const ns = {
  idFromName: n => n,
  get: (id, opt) => ({ fetch: async (r, init) => {
    seen.push([id, opt && opt.locationHint, typeof r === 'string' ? r : r.url]);
    if (mode.fail) throw new Error('Durable Object reset');
    stores[id] ||= makeStorage();
    objects[id] ||= new SkHub({ storage: stores[id], waitUntil: p => tasks.push(p) }, { ...base, SK_HUB: ns });
    return objects[id].fetch(r instanceof Request ? r : new Request(r, init));
  } }),
};
const env = { ...base, SK_HUB: ns };
const ctx = { waitUntil: p => tasks.push(p) };
const get = async (path, e = env, headers = {}, method = 'GET') => { const n = net.calls.length, r = await W.fetch(new Request('https://x.dev' + path, { headers, method }), e, ctx); const text = await r.text(); return { status: r.status, hub: r.headers.get('X-Hub'), cc: r.headers.get('Cache-Control'), net: net.calls.length - n, text, json: () => JSON.parse(text) }; };
const slim = r => ({ status: r.status, hub: r.hub, net: r.net });
const out = {};
const day = new Date(Date.now() - 2 * 864e5).toISOString().slice(0, 10);
// 1) Yönlendirme, hazır yanıt, aynı anda gelen aynı istek
{
  const a = await get('/fixtures?date=' + day + '&part=0&size=5'), b = await get('/fixtures?date=' + day + '&part=0&size=5');
  net.delay = 30;
  const many = await Promise.all([1, 2, 3, 4].map(() => W.fetch(new Request('https://x.dev/fixtures?date=' + day + '&part=1&size=5'), env, ctx)));
  net.delay = 0;
  const bodies = await Promise.all(many.map(r => r.text()));
  const calls = net.calls.filter(u => u.includes('/scoreboard')), dup = calls.length - new Set(calls).size;
  out.forward = { first: slim(a), second: slim(b), sameBody: a.text === b.text, joined: many.map(r => r.headers.get('X-Hub')).sort(), joinedSame: new Set(bodies).size, dup, place: seen[0].slice(0, 2) };
}
// 2) Merkeze gitmeyen yollar ve paylaşılmayan istekler
{
  const n = seen.length; const v = await get('/version'); const st = await get('/pitch-match-live-stream?id=x'); const p = await get('/fixtures?date=' + day, env, {}, 'POST');
  out.local = { version: v.status, hub: [v.hub, st.hub, p.hub], forwarded: seen.length - n };
  const q = '/fixtures?date=' + day + '&part=2&size=5';
  await get(q); const priv = await get(q, env, { authorization: 'Bearer x' }), fresh = await get(q + '&refresh=1'), fresh2 = await get(q + '&refresh=1');
  out.notShared = [priv.hub, fresh.hub, fresh2.hub];
}
// 3) Kalıcı önbellek: kısa ömürlü kayıt yalnız SQLite'ta, uzun ömürlü iki yerde; nesne yeniden başlayınca ağa çıkmadan okunur;
//    büyük kayıt parçalı saklanır; görev anahtarları her zaman ortak depodan; süresi dolan kayıt 7 gün son doğru kopya olarak kalır
{
  const e = () => objects['hub-v1'].env, n = net.put.length, big = { rows: Array.from({ length: 30000 }, (_, i) => ({ i, ad: 'Şampiyon Ğüneş ' + i })) };
  await T.persistPut(e(), 'kisa:1', { a: 1 }, 30); await T.persistPut(e(), 'uzun:1', { a: 'ü' }, 7200); await T.persistPut(e(), 'uzun:buyuk', big, 90000);
  await T.persistPut(e(), 'pitch:cron-state:v2', { s: 1 }, 600); await T.persistPut(e(), 'diag:result:v1', { s: 2 }, 600);
  const wrote = net.put.slice(n);
  restart('hub-v1'); await get('/fixtures?date=' + day + '&part=7&size=5'); // nesne aynı depolamayla yeniden kurulur
  const c0 = net.calls.length;
  const k = await T.persistGet(e(), 'kisa:1'), u = await T.persistGet(e(), 'uzun:1'), b = await T.persistGet(e(), 'uzun:buyuk'), readCalls = net.calls.length - c0;
  const parts = stores['hub-v1'].sql.exec("SELECT count(*) n FROM c WHERE k='uzun:buyuk'").toArray()[0].n;
  await T.persistPut(e(), 'uzun:buyuk', { rows: [] }, 90000);
  const partsAfter = stores['hub-v1'].sql.exec("SELECT count(*) n FROM c WHERE k='uzun:buyuk'").toArray()[0].n;
  const c1 = net.calls.length; net.db['pitch:cron-state:v2'] = { s: 9 }; const shared = await T.persistGet(e(), 'pitch:cron-state:v2'); const sharedCalls = net.calls.length - c1;
  const c2 = net.calls.length; const none = [await T.persistGet(e(), 'yok:1'), await T.persistGet(e(), 'yok:1')], absentCalls = net.calls.length - c2;
  net.db['yalniz-db'] = { v: 5 }; const c3 = net.calls.length; const d1 = await T.persistGet(e(), 'yalniz-db'), d2 = await T.persistGet(e(), 'yalniz-db'), dbCalls = net.calls.length - c3;
  const sql = stores['hub-v1'].sql, H = objects['hub-v1'].hub, now = Date.now();
  sql.exec("UPDATE c SET exp=? WHERE k='kisa:1'", now - 2 * 864e5); sql.exec("UPDATE c SET exp=? WHERE k='uzun:1'", now - 8 * 864e5);
  H.sweptAt = null; sql.exec("DELETE FROM meta"); const swept = T.hubSweep(H, now), again = T.hubSweep(H, now + 1000);
  const stale = await T.persistGet(e(), 'kisa:1');
  out.persist = { wrote, k: k && k.body, u: u && u.body, bigSame: JSON.stringify(b && b.body) === JSON.stringify(big), readCalls, parts, partsAfter, shared: shared.body, sharedCalls, none, absentCalls, d: [d1.body, d2.body], dbCalls,
    swept, again, stale: [stale.body, stale.remainingMs < 0], gone: sql.exec("SELECT count(*) n FROM c WHERE k='uzun:1'").toArray()[0].n, sqlError: H.sqlError || '' };
}
// 4) Zamanlanmış görev ayrı nesnede; üst üste binmez; hata olursa Worker yapar
{
  const wait = []; const c2 = { waitUntil: p => wait.push(p) }; const n = seen.length;
  await W.scheduled({ scheduledTime: Date.parse('2026-12-22T06:50:00Z') }, env, c2); await Promise.all(wait);
  const first = seen.slice(n).map(x => x.slice(0, 2));
  const state = net.put.filter(k => k.startsWith('pitch:cron')).length;
  net.delay = 20; const w2 = [], w3 = [];
  const p1 = W.scheduled({ scheduledTime: Date.parse('2026-12-22T06:51:00Z') }, env, { waitUntil: p => w2.push(p) });
  await p1; await new Promise(r => setTimeout(r, 5));
  const cron = async t => { const r = await (await ns.get('jobs-v1').fetch('https://hub.internal/__cron?t=' + t, { method: 'POST', body: JSON.stringify({ iso: 'baska', quota: {} }) })).json(); return r; };
  const busy = await cron(1);
  net.delay = 0; await Promise.all(w2);
  const after = await cron(Date.parse('2026-12-22T06:53:00Z'));
  mode.fail = true; const k = net.calls.length; const err = console.error; const logs = []; console.error = (...a) => logs.push(a.join(' '));
  await W.scheduled({ scheduledTime: Date.parse('2026-12-22T06:54:00Z') }, env, { waitUntil: p => w3.push(p) });
  for (let i = 0; i < w3.length; i++) await w3[i];
  const localCalls = net.calls.length - k;
  // 5) Merkez çökünce kullanıcı isteği yerelde karşılanır; ardışık hatada kısa süre denenmez
  const s0 = seen.length; const r1 = await get('/fixtures?date=' + day + '&part=3&size=5'); const r2 = await get('/fixtures?date=' + day + '&part=4&size=5'); const r3 = await get('/fixtures?date=' + day + '&part=5&size=5');
  console.error = err;
  out.cron = { first, state: state > 0, busy, after, localCalls: localCalls > 0 };
  out.fallback = { status: [r1.status, r2.status, r3.status], hub: [r1.hub, r2.hub, r3.hub], tried: seen.length - s0, logged: logs.length > 0, leak: /pk\b|service/i.test(logs.join(' ')) };
  mode.fail = false;
}
// 6) /quota-status: her kaynak için günlük ve aylık kullanım; listede olmayan adres "other"; merkez bilgisi; geçmiş günler tablodan bir kez
{
  T.HUB_GUARD.downUntil = 0; T.HUB_GUARD.fails = 0; restart('hub-v1');
  const today = new Date().toISOString().slice(0, 10), d1 = new Date(Date.now() - 864e5).toISOString().slice(0, 10);
  net.stats = [{ day: d1, provider: 'q:espn', ok: 400, fail: 0 }, { day: d1, provider: 'q:sportscore', ok: 50, fail: 0 }];
  T.QUOTA.loadedAt = 0; T.QUOTA.base = {}; T.QUOTA.local = {};
  const n = net.calls.length, a = (await get('/quota-status?a=1')).json(), histCalls = net.calls.slice(n).filter(u => u.includes('sk_provider_stats')).length;
  const m = net.calls.length, b = (await get('/quota-status?a=2')).json(), histCalls2 = net.calls.slice(m).filter(u => u.includes('sk_provider_stats')).length;
  const row = id => a.providers.concat(a.platform).find(r => r.id === id), sameMonth = d1.slice(0, 7) === today.slice(0, 7);
  out.quota = { ids: a.providers.map(r => r.id), platform: a.platform.map(r => r.id), every: a.providers.concat(a.platform).every(r => typeof r.usedToday === 'number' && typeof r.usedThisMonth === 'number'),
    espn: [row('espn').usedToday, row('espn').usedThisMonth], sameMonth, hub: a.hub.active, colo: a.hub.colo, histCalls, histCalls2, doReq: row('do-request').used > 0, rowWrite: row('do-row-write').used > 0, secretLike: /apiKey=|Bearer|eyJ|X-API-KEY/i.test(JSON.stringify(a)), other: row('other').budget };
}
// 7) Bütçe dolunca merkez kendini devreden çıkarır; istek yerelde yanıtlanır ve 10 dakika merkeze gidilmez
{
  T.QUOTA.base['do-request'] = 90000; const err = console.error; console.error = () => {};
  const s0 = seen.length, a = await get('/fixtures?date=' + day + '&part=2&size=6'), b = await get('/fixtures?date=' + day + '&part=2&size=6');
  console.error = err; T.QUOTA.base['do-request'] = 0;
  out.budget = { status: [a.status, b.status], hub: [a.hub, b.hub], tried: seen.length - s0, pausedMin: Math.round((T.HUB_GUARD.downUntil - Date.now()) / 60e3) };
}
// 8) Bellek önbelleği boyutla da sınırlı: en eski kayıtlar düşer, sayaç doğru kalır
{
  const m = new T.SkMem(); const body = () => ({ rows: Array.from({ length: 3000 }, (_, i) => ({ id: i, ad: 'x'.repeat(200) })) });
  for (let i = 0; i < 80; i++) m.set('k' + i, { body: body(), exp: 1 });
  const bytes = m.bytes, size = m.size, last = m.has('k79'), first = m.has('k0');
  m.set('k79', { body: {}, exp: 1 }); const dropped = m.bytes < bytes; for (const k of [...m.keys()]) m.delete(k);
  const real = JSON.stringify(body()).length, est = T.approxBytes(body());
  out.mem = { ok: bytes <= T.MEM_MAX_BYTES, size, last, first, dropped, zero: m.bytes === 0 && m.size === 0, ratio: est / real };
}
// 9) Bağlama yoksa (yerel çalıştırma / testler) eski yol aynen çalışır
{ const r = await get('/fixtures?date=' + day + '&part=1&size=7', base); out.noBinding = slim(r); }
console.log(JSON.stringify(out));
