// 22 Ara: işçi havuzu — Worker'ın gerçek kodu; her nesne AYRI modül kopyasıyla (ayrı isolate), nesne başına 50 alt istek ve 6 eşzamanlı
// bağlantı sınırı taklit edilerek (Cloudflare: nesnenin bütün eşzamanlı istekleri tek bağlamı paylaşır, sayaç her yeni istekte sıfırlanır).
import { DatabaseSync } from 'node:sqlite';
import { AsyncLocalStorage } from 'node:async_hooks';
import fs from 'fs';
import os from 'os';
import path from 'path';
const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'skpool-')), src = fs.readFileSync(process.argv[2], 'utf8')
  // Havuz, liste merkezinden (madde 1) önceki en ağır yükle sınanır: günlük liste merkezi kapalı sayılır, parçalar işçilere dağıtılır.
  .replace(/new Set\(\["\/quota-status", "\/fixtures"[^\]]*\]\)/, 'new Set(["/quota-status"])').replace('const BD_GUARD = { until: 0,', 'const BD_GUARD = { until: 1e15,').replace('if (env.__hub && !env.__hub.remote && !SITE_INTERNAL.has(request)) return', 'if (false) return'), OLD = process.argv[3] === 'old';
process.on('exit', () => fs.rmSync(dir, { recursive: true, force: true }));
const als = new AsyncLocalStorage(), J = (b, s = 200, h = {}) => new Response(JSON.stringify(b), { status: s, headers: { 'content-type': 'application/json', ...h } });
const EXPORTS = ['persistGet', 'persistPut', 'MON', 'QUOTA', 'quotaUsed', 'quotaTotals', 'hubStatus', 'PITCH_BREAKER', 'pitchApiJSON', 'LIVE_TRACK', 'FINAL_SEEN', 'liveTrackFixtures', 'applyFinalGuard', 'hubCacheGet', 'HUB_RUNNERS'].concat(OLD ? [] : ['liveShare', 'liveAdopt', 'monMerge', 'hubWake']).filter(n => new RegExp('(function|const|let) ' + n + '\\b').test(src));
// Modül kopyası: globalThis ve fetch kopyaya özeldir → sayaçlar, bellek önbelleği ve devre kesici de ayrıdır.
let seq = 0;
async function isolate(name) {
  const file = path.join(dir, 'w' + (++seq) + '.mjs');
  fs.writeFileSync(file, 'const globalThis = { fetch: (...a) => process.__net(' + JSON.stringify(name) + ', ...a) }; const fetch = (...a) => globalThis.fetch(...a);\n' + src + '\nexport const __t = { ' + EXPORTS.join(', ') + ' };\n');
  return import(file);
}
const net = { calls: [], delay: 8, failRun: false, db: {}, stats: [] };
process.__net = async (iso, url, opt) => {
  const u = decodeURIComponent(String(url && url.url || url)), ctx = als.getStore();
  if (ctx) {
    if (++ctx.n > 50) { net.limited = (net.limited || 0) + 1; throw new Error('Too many subrequests by single Worker invocation. To configure this limit, refer to https://developers.cloudflare.com/workers/wrangler/configuration/#limits'); }
    ctx.max = Math.max(ctx.max, ctx.n);
    while (ctx.open >= 6) await new Promise(r => ctx.wait.push(r));
    ctx.open++;
  }
  try {
    net.calls.push({ iso, obj: ctx && ctx.name, u, body: opt && opt.body });
    await new Promise(r => setTimeout(r, net.delay));
    if (u.includes('/scoreboard')) return J({ events: (net.events || (() => []))(u) });
    if (u.includes('/rpc/sk_cache_get')) { const r = net.db[JSON.parse(opt.body).p_key]; return J(r ? { body: r, expires_at: new Date(Date.now() + 864e5).toISOString(), updated_at: new Date().toISOString() } : null); }
    if (u.includes('/rpc/sk_cache_put')) { const b = JSON.parse(opt.body); net.db[b.p_key] = b.p_body; return J(null); }
    if (u.includes('/rpc/sk_monitor_record')) { net.stats.push(...JSON.parse(opt.body).p_stats); return J(null); }
    if (u.includes('/rest/v1/sk_provider_stats')) return J([]);
    if (u.includes('/rest/v1/')) return J([]);
    if (u.includes('pitchapi.dev')) return J({ data: [] });
    return J({}, 404);
  } finally { if (ctx) { ctx.open--; const w = ctx.wait.shift(); if (w) w(); } }
};
const makeStorage = () => { const db = new DatabaseSync(':memory:'); return { sql: { databaseSize: 4096, exec(q, ...b) { const st = db.prepare(q), read = /^\s*(select|with)/i.test(q), rows = read ? st.all(...b).map(r => ({ ...r })) : []; const w = read ? 0 : Number(st.run(...b).changes) || 0; return { toArray: () => rows, rowsRead: rows.length, rowsWritten: w }; } } }; };
const stores = {}, objs = {}, ctxs = {}, seen = [], tasks = [], modules = {};
const SHARED = new Set(); // aynı isolate'e düşen nesneler (hub-v1 ile aynı modül)
const base = { SUPABASE_URL: 'https://db.example.supabase.co', SUPABASE_SERVICE_ROLE_KEY: 'k', PITCH_API_KEY: 'pk' };
const ns = { idFromName: n => n, get: (id, opt) => ({ fetch: async (r, init) => {
  const req = r instanceof Request ? r : new Request(r, init); seen.push([id, opt && opt.locationHint, new URL(req.url).pathname, req.redirect]);
  if (net.failRun && net.failRun(id, req.url)) throw new Error('Durable Object reset');
  const mod = SHARED.has(id) ? 'hub-v1' : id;
  modules[mod] ||= isolate(mod); const M = await modules[mod];
  stores[id] ||= makeStorage(); ctxs[id] ||= { name: id, n: 0, max: 0, open: 0, wait: [] };
  ctxs[id].n = 0; // yeni istek nesnenin alt istek hakkını yeniler
  return als.run(ctxs[id], () => { objs[id] ||= new M.SkHub({ storage: stores[id], waitUntil: p => tasks.push(p) }, { ...base, SK_HUB: ns }); return objs[id].fetch(req); });
} }) };
const env = { ...base, SK_HUB: ns }, Front = await isolate('worker');
const get = async p => { const r = await Front.default.fetch(new Request('https://x.dev' + p), env, { waitUntil: p => tasks.push(p) }); const text = await r.text(); return { status: r.status, hub: r.headers.get('X-Hub'), inner: [...r.headers.keys()].filter(k => /^x-run|x-hub-local/.test(k)).length, text, json: () => JSON.parse(text) }; };
const settle = async () => { for (let i = 0; i < 400; i++) { const n = tasks.length; await Promise.all(tasks.splice(0)); await new Promise(r => setTimeout(r, 3)); if (!tasks.length && n === 0) break; } };
const external = () => net.calls.filter(c => c.obj && !/supabase/.test(c.u));
const T = async id => (await modules[SHARED.has(id) ? 'hub-v1' : id]).__t;
const out = {}, day = new Date(Date.now() - 2 * 864e5).toISOString().slice(0, 10);
// 1) Aynı anda gelen 8 ayrı ağır istek (parça başına 30 lig = 30+ alt istek)
const burst = async (d, n = 8) => Promise.all(Array.from({ length: n }, (_, i) => get('/fixtures?date=' + d + '&part=' + i % 4 + '&size=30&v=' + i)));
{
  const t0 = Date.now(), r = await burst(day); await settle();
  out.burst = { status: r.map(x => x.status), failed: r.map(x => { const b = x.json(); return Number(b.failedLeagues || 0); }), limited: net.limited || 0, ms: Date.now() - t0, maxPerObject: Math.max(...Object.values(ctxs).map(c => c.max)), leak: r.some(x => x.inner), objects: Object.keys(ctxs).length, hubs: r.map(x => x.hub) };
}
if (OLD) { console.log(JSON.stringify(out)); process.exit(0); }
const H = () => objs['hub-v1'].hub, pick = (o, ...k) => Object.fromEntries(k.map(x => [x, o[x]]));
// 2) Sayımlar: bütün nesnelerin sağlayıcı istekleri merkezde bir kez toplanır
{
  const t = await T('hub-v1'), espn = net.calls.filter(c => /espn\.com/.test(c.u)).length, st = t.hubStatus(objs['hub-v1'].env);
  out.count = { espn, hub: t.quotaUsed('espn'), left: (await Promise.all(Object.keys(objs).filter(k => k !== 'hub-v1').map(async k => [...(await T(k)).MON.buckets.values()].filter(r => r.provider === 'q:espn').length))).reduce((a, b) => a + b, 0),
    runners: st.runners, stats: st.responses, places: [...new Set(seen.filter(x => x[0].startsWith('run-')).map(x => x[1]))], redirect: [...new Set(seen.filter(x => x[2] === '/__run').map(x => x[3]))], free: H().pool.every(r => !r.busy && !r.hold), local: H().local, waiters: H().waiters.size };
}
// 3) İşçinin ürettiği kalıcı kayıt merkezdedir; başka işçi Supabase'e sormadan merkezden okur; bulunmayan anahtar bir kez sorulur
{
  const day2 = new Date(Date.now() - 5 * 864e5).toISOString().slice(0, 10), n0 = net.calls.length;
  await burst(day2, 4); await settle();
  const n1 = net.calls.length, sb1 = net.calls.slice(n0).filter(c => /scoreboard/.test(c.u)).length;
  for (const k of Object.keys(objs)) { const m = (await T(k)); m.QUOTA.viaHubAt = 0; delete objs[k]; } // bellekler boşaldı (hibernation), SQLite duruyor
  for (const k of Object.keys(modules)) delete modules[k];
  const r = await burst(day2, 4); await settle();
  const again = net.calls.slice(n1);
  out.shared = { firstFetched: sb1, againScoreboard: again.filter(c => /scoreboard/.test(c.u)).length, againCacheGet: again.filter(c => /sk_cache_get/.test(c.u)).length, ok: r.every(x => x.status === 200), cacheMsgs: seen.filter(x => x[2] === '/__cache').length > 0 };
}
// 4) Bellek boşalınca yazılmamış sayım kaybolmaz; aynı isolate yaşarken nesne yeniden kurulursa iki kez eklenmez
{
  const t = await T('hub-v1'), espn = net.calls.filter(c => /espn\.com/.test(c.u)).length, before = t.quotaUsed('espn');
  delete objs['hub-v1']; await get('/quota-status?x=1'); await settle(); // aynı modül, yeni nesne
  const sameIso = t.quotaUsed('espn');
  delete objs['hub-v1']; delete modules['hub-v1']; await get('/quota-status?x=2'); await settle();
  out.wake = { espn, before, sameIso, fresh: (await T('hub-v1')).quotaUsed('espn'), flushedOnce: net.stats.filter(r => r.provider === 'q:espn').reduce((a, r) => a + r.ok, 0) };
}
// 5) Aynı isolate'e düşen işçi: sayımlar iki kez eklenmez
{
  for (let i = 0; i < 24; i++) SHARED.add('run-v1-' + i);
  for (const k of Object.keys(objs)) if (k.startsWith('run-')) delete objs[k];
  const t = await T('hub-v1'), b0 = t.quotaUsed('espn'), n0 = net.calls.length, d = new Date(Date.now() - 7 * 864e5).toISOString().slice(0, 10);
  const r = await burst(d, 4); await settle();
  out.sameIso = { added: t.quotaUsed('espn') - b0, real: net.calls.slice(n0).filter(c => /espn\.com/.test(c.u)).length, ok: r.every(x => x.status === 200) };
  SHARED.clear(); for (const k of Object.keys(objs)) if (k.startsWith('run-')) delete objs[k];
}
// 6) İşçi yanıt vermezse başka işçi, o da olmazsa merkez yapar
{
  const err = console.error; console.error = () => {};
  const d = new Date(Date.now() - 9 * 864e5).toISOString().slice(0, 10), used = [];
  net.failRun = id => { if (id.startsWith('run-')) { used.push(id); return true; } return false; };
  const r = await burst(d, 2); await settle(); console.error = err; net.failRun = false;
  out.failover = { status: r.map(x => x.status), hub: r.map(x => x.hub).sort(), failed: r.map(x => Number(x.json().failedLeagues || 0)), tried: new Set(used).size, down: H().pool.filter(x => x.downUntil > Date.now()).length };
  for (const x of H().pool) { x.downUntil = 0; x.fails = 0; }
}
// 6b) Nesne isteği hakkı %80'i geçince işçi kullanılmaz: merkez doluyken istek Worker'ın kendisinde yanıtlanır
{
  const t = await T('hub-v1'), n = seen.length, d = new Date(Date.now() - 11 * 864e5).toISOString().slice(0, 10); t.QUOTA.base['do-request'] = 80000;
  const r = await burst(d, 3); await settle(); t.QUOTA.base['do-request'] = 0;
  out.saving = { runs: seen.slice(n).filter(x => x[2] === '/__run').length, hub: r.map(x => x.hub).sort(), failed: r.map(x => Number(x.json().failedLeagues || 0)) };
}
// 7) Hata yanıtı ve durum kodu işçiden aynen geçer; merkezin kendi yolu işçiye verilmez
{
  const hub = H(); hub.local++; // merkez meşgul → işçiye gider
  const n = seen.length, a = await get('/quota-status?x=3'), b = await get('/pitch-fixtures?code=yok&season=1200');
  hub.local--; await settle();
  out.route = { self: seen.slice(n).filter(x => x[2] === '/__run').length, bad: [b.status, b.hub, !!b.json().error], quota: a.status };
}
// 8) Devre kesici: alt istek sınırı ve kota bütçesi hatası sağlayıcı kesintisi sayılmaz; gerçek kesinti sayılır
{
  const M = await isolate('breaker'), t = M.__t, real = process.__net; let mode = 'limit', sent = 0;
  process.__net = async () => { sent++; if (mode === 'limit') throw new Error('Too many subrequests by single Worker invocation.'); if (mode === 'down') throw new Error('network'); return J({ data: [{ id: 'l_1' }] }); };
  const call = () => t.pitchApiJSON(base, '/v1/leagues').then(() => 'ok', e => e.code || (e.subreqLimit ? 'limit' : 'fail'));
  const limit = []; for (let i = 0; i < 8; i++) limit.push(await call());
  const open1 = t.PITCH_BREAKER.until > Date.now(), used = t.quotaUsed('pitchapi'); mode = 'ok'; const after = await call();
  mode = 'down'; const down = []; for (let i = 0; i < 7; i++) down.push(await call());
  const rows = [...t.MON.buckets.values()]; process.__net = real;
  out.breaker = { limit: [...new Set(limit)], open1, used, after, down, open2: t.PITCH_BREAKER.until > Date.now(), limitRow: rows.filter(r => r.provider === 'subrequest-limit').reduce((a, r) => a + r.fail, 0), pitchFail: rows.filter(r => r.provider === 'pitchapi').reduce((a, r) => a + r.fail, 0) };
}
// 9) "Veri gecikiyor" süresi ve biten maç bilgisi işçilerle paylaşılır
{
  const a = await isolate('canliA'), b = await isolate('canliB'), A = a.__t, B = b.__t, now = Date.now();
  const m = (st, h, w, id = '1') => ({ fixture: { id, status: { short: st, elapsed: st === 'FT' ? null : 60 } }, goals: { home: h, away: w }, league: { code: 'x' }, teams: { home: { name: 'A' }, away: { name: 'B' } } });
  A.liveTrackFixtures([m('2H', 1, 0)]); A.LIVE_TRACK.get('1').changedAt = now - 9 * 60e3;
  B.liveAdopt(JSON.parse(JSON.stringify(A.liveShare()))); const x = m('2H', 1, 0); B.liveTrackFixtures([x]);
  const y = m('2H', 2, 0); B.liveTrackFixtures([y]); // skor değişti → gecikme biter
  A.liveAdopt(JSON.parse(JSON.stringify(B.liveShare()))); const z = m('2H', 2, 0); A.liveTrackFixtures([z]);
  await new Promise(r => setTimeout(r, 3));
  const ft = [m('FT', 2, 1)]; B.applyFinalGuard(ft); B.liveTrackFixtures(ft); A.liveAdopt(JSON.parse(JSON.stringify(B.liveShare())));
  const late = m('2H', 2, 0); A.applyFinalGuard([late]);
  B.applyFinalGuard([m('FT', 0, 0, 'eski')]); // canlı izlenmemiş eski maç paylaşılmaz
  out.live = { stale: !!x.fixture.dataStale, cleared: !!y.fixture.dataStale, back: !!z.fixture.dataStale, final: [late.fixture.status.short, late.goals.home, late.goals.away], gone: A.LIVE_TRACK.has('1'), sharedFinals: B.liveShare().f.length };
}
console.log(JSON.stringify(out));
process.exit(0);
