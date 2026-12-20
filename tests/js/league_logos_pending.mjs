// Lig logoları (20 Ara): ESPN'de olmayan ligler kayda yazılmadığı için pending 80'de takılı kalıyor, her uygulama açılışı 8 ek istek
// ve her biri 28 lig × 2 ESPN sunucusu (56 alt istek, sınır 50) yapıyordu. Test: kalıcı hata kaydedilir, geçici hata 3. denemede
// kaydedilir, pending sınırlı sayıda çağrıda 0'a iner ve hiçbir çağrı 50 alt istek sınırına yaklaşmaz.
import fs from 'fs'; import os from 'os'; import path from 'path';
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'skt-')); const f = path.join(tmp, 'w.mjs'); fs.copyFileSync(process.argv[2], f);
const J = (b, s = 200) => new Response(JSON.stringify(b), { status: s, headers: { 'content-type': 'application/json' } });
let store = null, espn = 0, other = 0;
globalThis.fetch = async (u, init) => {
  const s = String(u && u.url || u);
  if (/rpc\/sk_cache_get/.test(s)) { const k = JSON.parse(init.body).p_key; return J(k === 'espn-league-logos:v1' && store ? { body: store, expires_at: new Date(Date.now() + 864e5).toISOString() } : null); }
  if (/rpc\/sk_cache_put/.test(s)) { const b = JSON.parse(init.body); if (b.p_key === 'espn-league-logos:v1') store = b.p_body; return J(null); }
  if (/espn\.com/.test(s)) {
    espn++;
    const code = decodeURIComponent((s.match(/soccer\/([^/]+)\/scoreboard/) || [])[1] || '');
    const h = [...code].reduce((a, c) => a + c.charCodeAt(0), 0);
    if (h % 7 === 0) return J({}, 503);          // geçici hata: her seferinde 5xx
    if (h % 3 === 0) return J({}, 404);          // ESPN'de böyle lig yok
    return J({ leagues: [{ logos: [{ rel: ['default'], href: 'https://a.espncdn.com/x/' + code + '.png' }] }] });
  }
  other++; return J({});
};
const w = (await import(f)).default;
const env = { SUPABASE_URL: 'https://x.supabase.co', SUPABASE_SERVICE_ROLE_KEY: 'k' };
const ctx = { waitUntil() {}, passThroughOnException() {} };
const realNow = Date.now; let shift = 0; Date.now = () => realNow() + shift;
const rounds = []; let maxEspn = 0;
for (let i = 0; i < 20; i++) {
  const before = espn; shift += 10000; // bellek önbelleği (pending varken 5 sn) atlanır
  const r = await w.fetch(new Request('https://w.dev/league-logos?v=12'), env, ctx); const b = await r.json();
  maxEspn = Math.max(maxEspn, espn - before); rounds.push(b.pending);
  if (!b.pending) break;
}
const final = await (await w.fetch(new Request('https://w.dev/league-logos?v=12'), env, ctx)).json();
const bogus = (final.logos || []).filter(x => typeof x.logo !== 'string' || String(x.code).startsWith('!')).length;
console.log(JSON.stringify({ rounds, calls: rounds.length, maxEspn, pendingEnd: rounds[rounds.length - 1], bogus, logos: (final.logos || []).length, cc: null }));
process.exit(0);
