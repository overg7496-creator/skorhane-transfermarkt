// 25 Ara: boş yanıt iyi kaydı ezmez. /records?key=apps canlıda "tablo okunamadı" yanıtını iyi listenin yerine kalıcı depoya yazmıştı.
// Gerçek fetch uç noktası; Wikipedia ve Supabase sahte (simülasyon). Kullanım: node keep_good.mjs WORKER_YOLU
import fs from 'fs'; import os from 'os'; import path from 'path';
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'skkg-')), f = path.join(tmp, 'w.mjs');
fs.writeFileSync(f, fs.readFileSync(process.argv[2], 'utf8') + '\nexport { cachedPersist, cachedPersistSWR, MEM };\n');
const store = new Map(), puts = [], J = b => new Response(JSON.stringify(b), { status: 200, headers: { 'content-type': 'application/json' } });
globalThis.fetch = async (u, init) => {
  const s = String(u), b = init && init.body ? JSON.parse(init.body) : {};
  if (/rpc\/sk_cache_get/.test(s)) { const v = store.get(b.p_key); return J(v ? { body: v.body, expires_at: new Date(v.exp).toISOString(), updated_at: new Date(v.exp - 864e5).toISOString() } : null); }
  if (/rpc\/sk_cache_put/.test(s)) { puts.push([b.p_key, b.p_body.available, b.p_ttl_seconds]); store.set(b.p_key, { body: b.p_body, exp: Date.now() + b.p_ttl_seconds * 1000 }); return J(true); }
  return J({});
};
const w = await import(f), env = { PLAYER_PROFILE_SUPABASE_URL: 'https://db.test', PLAYER_PROFILE_SUPABASE_SERVICE_ROLE_KEY: 'k' }, out = {};
const good = { available: true, rows: [1, 2] }, bad = { available: false, message: 'okunamadı' };
const old = (k, body) => { store.set(k, { body, exp: Date.now() - 60e3 }); w.MEM.clear(); };
// 1) süresi dolmuş iyi kayıt + okunamayan kaynak → iyi kayıt döner ve depoda kalır (kısa süreyle; yakında yeniden denenir)
old('a', good); let r = await w.cachedPersist(env, 'a', async () => ({ body: bad, ttl: 1800 })); out.kept = [r.body.available, r.body.rows, Math.round(r.left / 1000), store.get('a').body.available, puts.at(-1)];
// 2) kaynak düzelince yeni liste yazılır
old('a', good); r = await w.cachedPersist(env, 'a', async () => ({ body: { available: true, rows: [3] }, ttl: 1800 })); out.fresh = [r.body.rows, store.get('a').body.rows];
// 3) iyi kayıt hiç yoksa ya da kayıt zaten boşsa yanıt olduğu gibi döner (uydurma veri yok)
w.MEM.clear(); r = await w.cachedPersist(env, 'b', async () => ({ body: bad, ttl: 1800 })); out.none = [r.body.available, r.body.message]; old('b', bad); r = await w.cachedPersist(env, 'b', async () => ({ body: bad, ttl: 1800 })); out.none2 = r.body.available;
// 4) "eskiyi göster, arkada yenile" yolu da iyi kaydı korur
const wait = []; old('c', good); r = await w.cachedPersistSWR(env, 'c', async () => { wait.push(1); return { body: bad, ttl: 1800 }; }); for (let i = 0; i < 50 && !puts.some(p => p[0] === 'c'); i++) await new Promise(z => setTimeout(z, 10)); out.swr = [r.body.available, wait.length, store.get('c').body.available];
// 5) "available" alanı olmayan yanıtlar etkilenmez
old('d', { rows: [1] }); r = await w.cachedPersist(env, 'd', async () => ({ body: { rows: [] }, ttl: 1800 })); out.other = r.body.rows.length;
console.log(JSON.stringify(out));
