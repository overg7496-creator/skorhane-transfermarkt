// 20 Ara: soğuk profil — kalıcı önbellek okuması ile anlık görüntü satırı aynı anda; R2 arşivi tek oyuncu için HEAD yoklaması.
// Supabase ve R2 sahte (simülasyon; gerçek canlı ölçüm değildir).
import fs from 'fs';
const src = fs.readFileSync(process.argv[2], 'utf8');
function grab(name) {
  const i = src.indexOf(name); if (i < 0) throw new Error('yok: ' + name);
  let d = 0, k = src.indexOf('{', src.indexOf(')', i)); for (;; k++) { if (src[k] == '{') d++; else if (src[k] == '}') { d--; if (!d) break; } }
  return src.slice(i, k + 1);
}
const line = s => src.slice(src.indexOf(s), src.indexOf('\n', src.indexOf(s)));
const sleep = ms => new Promise(r => setTimeout(r, ms));
const out = {};
// ---- 1) paralel okuma
{
  const log = [];
  let persistDelay = 300, persistBody = null;
  const ctx = {
    MEM: new Map(), PERSIST_MIN_TTL: 120, CUR_CTX: { waitUntil: () => {} }, caches: undefined,
    persistGet: async () => { log.push('persistGet'); await sleep(persistDelay); return persistBody ? { body: persistBody, remainingMs: 60000 } : null; },
    persistPut: async () => { log.push('persistPut'); },
    readPlayerSnapshotRow: async (env, id) => { log.push('row:' + id); await sleep(300); return { payload: { player: { tm_id: id } }, refreshed_at: 'x' }; },
    profileBodyFromSnapshot: async (env, id) => ({ id, profileReady: true }),
    enqueuePlayerSnapshots: async () => ({}), pendingPlayerProfile: id => ({ id, profileReady: false }),
    attachNationalCareer: async (env, id, b) => b, profileEdgeKey: () => 'k',
    profileHttpResponse: (b, s) => ({ b, s, headers: { set() {} } }), PROFILE_EDGE_STALE_MS: 1, PROFILE_EDGE_FRESH_MS: 1
  };
  const body = 'let PROFILE_TIMING=null;const profileMark=(k,s0)=>{if(PROFILE_TIMING)PROFILE_TIMING[k]=(PROFILE_TIMING[k]||0)+(Date.now()-s0)};\n' +
    grab('function backgroundTask(') + line('const keepGood') + '\n' + grab('async function cachedPersist(') + grab('async function loadPreparedPlayerProfile(') + grab('async function getPlayerProfileWithEdgeCache(') +
    ';return getPlayerProfileWithEdgeCache;';
  const keys = Object.keys(ctx).filter(k => k !== 'CUR_CTX');
  const f = new Function(...keys, 'let CUR_CTX=arguments[' + keys.length + '];' + body)(...keys.map(k => ctx[k]), ctx.CUR_CTX);
  let t = Date.now(); const miss = await f('u', {}, '111', { waitUntil() {} }); const missMs = Date.now() - t;
  out.miss = { ms: missMs, parallel: missMs < 500, ready: miss.b.profileReady, rowReads: log.filter(x => x.startsWith('row')).length };
  // aynı isolate'te bellekte taze kayıt: satır okuması hiç başlamaz
  log.length = 0; t = Date.now(); await f('u', {}, '111', { waitUntil() {} });
  out.memHit = { ms: Date.now() - t, rowReads: log.filter(x => x.startsWith('row')).length, persistGets: log.filter(x => x === 'persistGet').length };
  // kalıcı kayıt var (başka bölge oluşturmuş): kayıttaki gövde döner, satır okuması boşa gider ama sonucu kullanılmaz
  log.length = 0; persistBody = { id: '222', profileReady: true, fromPersist: true };
  const hit = await f('u', {}, '222', { waitUntil() {} });
  out.persistHit = { fromPersist: !!hit.b.fromPersist };
}
// ---- 2) R2 aday yoklaması
{
  const objs = new Set(), gets = [], heads = [];
  const leaguesLine = line('const R2_ARCHIVE_LEAGUES');
  const R2 = {
    head: async k => { heads.push(k); return objs.has(k) ? { key: k } : null; },
    get: async k => { gets.push(k); if (!objs.has(k)) return null; const id = (k.match(/players\/(\d+)/) || [])[1]; return { json: async () => k.endsWith('players-index.json') ? { players: [...objs].filter(x => x.startsWith(k.replace('players-index.json', 'players/')) && x.endsWith('/profile.json') || x.startsWith(k.replace('players-index.json', 'players/')) && x.endsWith('/stats.json')).map(x => ({ id: x.split('/')[4], name: 'P' + x.split('/')[4], clubId: '9', clubName: 'Club' })).filter((v, i, a) => a.findIndex(y => y.id === v.id) === i) } : { id } }; }
  };
  const env = { R2_ARCHIVE: R2 };
  const mk = new Function('let CUR_CTX=null;' + grab('function backgroundTask(') + leaguesLine + '\n' + grab('async function r2ArchiveJson(') + '\n' + line('const R2_MAP_MEM') + '\n' + line('const R2_IDS_KEY') + '\n' + grab('async function r2IdsLoad(') + grab('async function r2IdsEnsure(') + grab('async function r2ArchivePlayerMap(') + grab('async function r2ArchiveCandidates(') + ';return {r2ArchiveCandidates,r2ArchivePlayerMap,R2_MAP_MEM,R2_IDS_MEM};');
  let M = mk();
  const P = (l, id, f) => 'transfermarkt-full/v2/' + l + '/players/' + id + '/' + f;
  objs.add(P('DK1', '500', 'profile.json')); objs.add(P('DK1', '500', 'stats.json'));
  objs.add(P('AUS1', '600', 'profile.json')); objs.add(P('GR1', '600', 'profile.json'));
  objs.add(P('PL1', '700', 'stats.json'));
  for (const l of ['DK1', 'AUS1', 'GR1', 'PL1']) objs.add('transfermarkt-full/v2/' + l + '/players-index.json');
  const indexReads = () => gets.filter(k => k.endsWith('players-index.json')).length;
  const none = await M.r2ArchiveCandidates(env, '999');
  out.notInArchive = { n: none.length, heads: heads.length, indexReads: indexReads() };
  heads.length = 0;
  const one = await M.r2ArchiveCandidates(env, '500');
  out.single = { leagues: one.map(x => x.l), indexReads: indexReads() };
  const two = await M.r2ArchiveCandidates(env, '600');
  out.multi = { leagues: two.map(x => x.l).sort(), named: two.every(x => x.n === 'P600' && x.cn === 'Club'), indexReads: indexReads() };
  // harita artık bellekte: yoklama yapılmaz, yeniden okunmaz
  heads.length = 0; const before = indexReads();
  const st = await M.r2ArchiveCandidates(env, '700');
  out.fromMemory = { leagues: st.map(x => x.l), heads: heads.length, extraIndexReads: indexReads() - before };
  // yeni isolate: yalnız stats.json olan oyuncu → harita (ad/kulüp için) yüklenir; eşzamanlı istekler tek yükleme bekler
  M = mk(); gets.length = 0;
  const [a, b] = await Promise.all([M.r2ArchiveCandidates(env, '700'), M.r2ArchivePlayerMap(env)]);
  out.statsOnly = { leagues: a.map(x => x.l), named: a[0] && a[0].n === 'P700', indexReads: indexReads(), mapSize: Object.keys(b).length };
  // R2 geçici hatası: boş harita saklanmaz
  M = mk(); const bad = { R2_ARCHIVE: { head: async () => { throw new Error('r2'); }, get: async () => { throw new Error('r2'); } } };
  const e = await M.r2ArchiveCandidates(bad, '500');
  out.r2Error = { n: e.length, cached: !!M.R2_MAP_MEM.map };
  // KV kimlik listesi: ilk isolate listeyi kurar ve bir kez yazar; sonrakiler R2'ye yalnız aday ligde gider
  const kv = new Map(); let kvPuts = 0, kvGets = 0;
  const KV = { get: async (k, t) => { kvGets++; return kv.has(k) ? JSON.parse(kv.get(k)) : null; }, put: async (k, v) => { kvPuts++; kv.set(k, v); } };
  const envKV = { R2_ARCHIVE: R2, SKORHANE_KV: KV };
  M = mk(); heads.length = 0; gets.length = 0;
  const first = await M.r2ArchiveCandidates(envKV, '999');       // liste yok: eski yoklama + arka planda kurulum
  await sleep(20);
  const firstHeads = heads.length;
  M = mk(); heads.length = 0; gets.length = 0;                     // yeni isolate
  const miss = await M.r2ArchiveCandidates(envKV, '999');
  const missHeads = heads.length;
  const hitOne = await M.r2ArchiveCandidates(envKV, '500');
  const hitHeads = heads.length - missHeads;
  const hitMulti = await M.r2ArchiveCandidates(envKV, '600');
  out.kvIndex = { first: first.length, firstHeads, written: kvPuts, stored: kv.has('r2:ids:v1'), missN: miss.length, missHeads, single: hitOne.map(x => x.l), singleHeads: hitHeads, multi: hitMulti.map(x => x.l).sort(), indexReadsAfter: indexReads(), kvGets };
  M = mk(); await M.r2ArchivePlayerMap(envKV); await sleep(20);
  out.kvIndex.writesAfterNewMap = kvPuts;
}
console.log(JSON.stringify(out));
