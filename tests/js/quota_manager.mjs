// Madde 1.b/1.c: merkezî kota yöneticisi — sahte ağ (gerçek sağlayıcıya istek yok; simülasyon).
import fs from 'fs';
const src = fs.readFileSync(process.argv[2], 'utf8');
const block = src.slice(src.indexOf('// QUOTA-BEGIN'), src.indexOf('// QUOTA-END'));
function grab(name) {
  const i = src.indexOf(name); if (i < 0) throw new Error('yok: ' + name);
  let d = 0, k = src.indexOf('{', src.indexOf(')', i)); for (;; k++) { if (src[k] == '{') d++; else if (src[k] == '}') { d--; if (!d) break; } }
  return src.slice(i, k + 1);
}
const pendingToday = /\nconst monPendingToday = \(\) => \{[\s\S]*?\n\};/.exec(src)[0];
const make = (extra = '') => new Function('ctx', `
  const { MON, SS_Q, AF_Q, OP_Q, profileDbRows, sleep } = ctx;
  const monMaybeFlush = () => null, skTimeout = () => undefined; const monRecord = (...a) => ctx.mon.push(a);
  // Merkez nesnesinin işlevleri bu testte yok sayılır (tests/js/hub.mjs onları gerçek kodla dener).
  const hubQuotaMonth = () => ({ from: null, totals: {}, days: {} }), hubStatus = () => ({ active: false }), hubQuotaSave = () => {};
  ${pendingToday}
  ${block}
  ${extra}
  return { QUOTA, QUOTA_PLAN, QUOTA_PLATFORM, quotaFetch, quotaUsed, quotaMode, quotaSavingList, quotaStatus, quotaWrapEnv, quotaRefresh, quotaMarkStale, quotaTtl, quotaProviderOf,
    ${extra ? 'ssGet, ssDailyUsed, SS_CAP,' : ''} };`);
const baseCtx = () => ({ MON: { buckets: new Map() }, SS_Q: { day: '', base: 0, local: 0, at: 0 }, AF_Q: { day: '', remaining: null, limit: null }, OP_Q: { month: '', m: 0 }, mon: [], profileDbRows: async () => [], sleep: async () => {} });
const out = {};
const URLS = {
  sportscore: 'https://sportscore.com/api/v1/fixtures/?sport=basketball', espn: 'https://site.api.espn.com/apis/site/v2/sports/soccer/eng.1/scoreboard',
  pitchapi: 'https://api.pitchapi.dev/v1/leagues', thesportsdb: 'https://www.thesportsdb.com/api/v1/json/3/searchteams.php?t=x',
  'football-data': 'https://api.football-data.org/v4/matches/1', wikipedia: 'https://en.wikipedia.org/w/api.php?action=parse', wikidata: 'https://query.wikidata.org/sparql?query=x',
  youtube: 'https://www.youtube.com/feeds/videos.xml?channel_id=UC1', oddspapi: 'https://api.oddspapi.io/v4/odds?fixtureId=1', 'api-football': 'https://v3.football.api-sports.io/injuries?team=1',
};
// 1) Her sağlayıcı: bütçe dolunca ağa istek çıkmaz; altında çıkar ve sayılır.
{
  const res = {};
  for (const [p, url] of Object.entries(URLS)) {
    const ctx = baseCtx(), Q = make()(ctx);
    let calls = 0; const orig = async () => { calls++; return { ok: true }; };
    Q.QUOTA.day = new Date().toISOString().slice(0, 10);
    const plan = Q.QUOTA_PLAN[p];
    if (p === 'oddspapi') { ctx.OP_Q.month = Q.QUOTA.day.slice(0, 7); ctx.OP_Q.m = plan.budget - 1; } else Q.QUOTA.base[p] = plan.budget - 1;
    await Q.quotaFetch(orig, null, [url]);
    const below = calls, counted = Q.QUOTA.local[p] || 0;
    if (p === 'oddspapi') ctx.OP_Q.m = plan.budget; else Q.QUOTA.base[p] = plan.budget;
    if (p === 'api-football') { ctx.AF_Q.day = Q.QUOTA.day; ctx.AF_Q.limit = 100; ctx.AF_Q.remaining = 0; }
    let err = null; try { await Q.quotaFetch(orig, null, [url]); } catch (e) { err = e; }
    res[p] = { provider: Q.quotaProviderOf(url), below, counted, afterCalls: calls, blocked: !!(err && err.quota), message: err ? err.message : '' };
  }
  out.providers = res;
}
// 2) OddsPapi'nin kotaya sayılmayan /v4/account yolu sınırda da çalışır; %80'de koruma modu.
{
  const ctx = baseCtx(), Q = make()(ctx); let calls = 0; const orig = async () => { calls++; return {}; };
  Q.QUOTA.day = new Date().toISOString().slice(0, 10); ctx.OP_Q.month = Q.QUOTA.day.slice(0, 7); ctx.OP_Q.m = 240;
  await Q.quotaFetch(orig, null, ['https://api.oddspapi.io/v4/account?apiKey=x']);
  out.oddsFree = calls;
  const m = {}; for (const [n, v] of [['79', 6799], ['80', 6800], ['100', 8500]]) { Q.QUOTA.base.sportscore = v; m[n] = Q.quotaMode('sportscore'); }
  out.modes = m; Q.QUOTA.base.sportscore = 6800; out.saving = Q.quotaSavingList(); out.ttl = [Q.quotaTtl('sportscore', 90), Q.quotaTtl('espn', 7)];
  out.unknownHost = Q.quotaProviderOf('https://example.org/x');
}
// 3) KV: yazma bütçesinde put reddedilir; okumalar engellenmez ama sayılır. Ortam nesnesinin diğer bağlamaları korunur.
{
  const ctx = baseCtx(), Q = make()(ctx); const log = [];
  const kv = { get: async k => { log.push('get:' + k); return null; }, put: async k => { log.push('put:' + k); }, delete: async () => {}, list: async () => ({}), getWithMetadata: async () => ({}) };
  const env = { SKORHANE_KV: kv, ASSETS: { tag: 'assets' }, BUILD_SHA: 'abc' };
  const w = Q.quotaWrapEnv(env);
  Q.QUOTA.day = new Date().toISOString().slice(0, 10);
  await w.SKORHANE_KV.get('a'); await w.SKORHANE_KV.put('b', '1');
  Q.QUOTA.base['kv-write'] = 900; let err = null; try { await w.SKORHANE_KV.put('c', '1'); } catch (e) { err = e; }
  Q.QUOTA.base['kv-read'] = 200000; await w.SKORHANE_KV.get('d');
  out.kv = { log, blocked: !!(err && err.quota), reads: Q.QUOTA.local['kv-read'], writes: Q.QUOTA.local['kv-write'], same: Q.quotaWrapEnv(env) === w, assets: w.ASSETS.tag, sha: w.BUILD_SHA, twice: Q.quotaWrapEnv(w) === w };
}
// 4) Tüm isolate'lerin toplamı izleme tablosundan okunur (saatlik "q:" kovaları); sayaç satırı saatlik kovaya yazılır.
{
  const ctx = baseCtx(); let reads = 0;
  ctx.profileDbRows = async (env, q) => { reads++; ctx.lastQuery = q; return [{ provider: 'q:espn', ok: 100, fail: 2 }, { provider: 'q:espn', ok: 50, fail: 0 }, { provider: 'q:sportscore', ok: 7000, fail: 0 }]; };
  const Q = make()(ctx);
  // Tabloya henüz yazılmamış sayımlar tazelemede kaybolmaz (o günün kovasında 3 bekleyen istek; dünkü kova sayılmaz).
  const bucket = new Date(Math.floor(Date.now() / 3600e3) * 3600e3).toISOString();
  ctx.MON.buckets.set(bucket + '|q:wikidata', { bucket, provider: 'q:wikidata', ok: 3, fail: 0 }); ctx.MON.buckets.set('2020-01-01T00:00:00.000Z|q:wikidata', { bucket: '2020-01-01T00:00:00.000Z', provider: 'q:wikidata', ok: 9, fail: 0 });
  await Q.quotaRefresh({}); await Q.quotaRefresh({});
  const pending = Q.quotaUsed('wikidata'); ctx.MON.buckets.clear();
  await Q.quotaFetch(async () => ({}), null, [URLS.espn]);
  const row = [...ctx.MON.buckets.values()][0];
  out.refresh = { pending, reads, espn: Q.quotaUsed('espn'), ss: Q.quotaUsed('sportscore'), query: ctx.lastQuery, row: row && { provider: row.provider, ok: row.ok, hourly: /T\d\d:00:00\.000Z$/.test(row.bucket) } };
}
// 5) Durum çıktısı: tüm sağlayıcılar, gizli bilgi yok; kota notu son veriyi değiştirmez.
{
  const ctx = baseCtx(), Q = make()(ctx); const st = Q.quotaStatus(); const txt = JSON.stringify(st);
  out.status = { providers: st.providers.map(p => p.id), platform: st.platform.map(p => p.id), secretLike: /apiKey=|Bearer|eyJ|X-API-KEY/i.test(txt), ssBudget: st.providers.find(p => p.id === 'sportscore').budget, ssLimit: st.providers.find(p => p.id === 'sportscore').providerLimit };
  const e = Object.assign(new Error('kota'), { quota: true });
  out.mark = [Q.quotaMarkStale({ items: [1] }, e), Q.quotaMarkStale({ items: [1] }, new Error('x')), Q.quotaMarkStale([1], e)];
}
// 6) SportScore yalnız basketbol: futbol isteği ve sınırdaki basketbol isteği ağa çıkmaz.
{
  const extra = 'const SS = "https://sportscore.com/api/";\n' + src.slice(src.indexOf('const SS_CAP ='), src.indexOf('\n', src.indexOf('const SS_CAP ='))) + '\n' + 'async ' + grab('function ssDailyUsed(') + '\n' + grab('async function ssGet(');
  const ctx = baseCtx(); let calls = 0;
  ctx.profileDbRows = async () => [{ ok: 100, fail: 0 }];
  globalThis.fetch = async () => { calls++; return { ok: true, status: 200, json: async () => ({ matches: [] }) }; };
  const Q = make(extra)(ctx);
  let ef = null; try { await Q.ssGet({}, 'v1/fixtures/', { sport: 'football', date: '2026-12-21' }); } catch (e) { ef = e; }
  await Q.ssGet({}, 'v1/fixtures/', { sport: 'basketball', date: '2026-12-21' });
  const okCalls = calls;
  ctx.SS_Q.base = 8300; ctx.SS_Q.at = Date.now();
  let eb = null; try { await Q.ssGet({}, 'v1/fixtures/', { sport: 'basketball', date: '2026-12-21' }); } catch (e) { eb = e; }
  out.ss = { footballPolicy: !!(ef && ef.policy), basketballCalls: okCalls, afterCap: calls, capQuota: !!(eb && eb.quota), cap: Q.SS_CAP, footballKey: 'football' in Q.SS_CAP };
}
console.log(JSON.stringify(out));
