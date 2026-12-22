// Madde 11 (22 Ara): maç deposu özeti — eksik maç, bayat lig, depolama koruması ve görev yaşı; hata metinlerinde gizli bilgi yok.
import fs from 'fs'; import path from 'path'; import os from 'os';
const f = path.join(os.tmpdir(), 'w_store_' + process.pid + '.mjs');
fs.writeFileSync(f, fs.readFileSync(process.argv[2], 'utf8') + '\nexport { pitchStoreStatus as __s, pitchCronLeagueCodes as __c, cached as __cached };\n');
const w = await import(f); fs.unlinkSync(f);
const now = Date.parse('2026-12-22T00:10:00Z'), codes = w.__c();
const leagues = Object.fromEntries(codes.map(c => [c, { at: '2026-12-22T00:00:00Z', completed: 100, stored: 100, remaining: 0, failed: 0 }]));
leagues['eng.1'] = { at: '2026-12-22T00:00:00Z', completed: 160, stored: 158, remaining: 2, failed: 0, error: '' };
leagues['esp.1'] = { at: '2026-12-21T10:00:00Z', completed: null, stored: null, error: 'x'.repeat(500) };
leagues['bra.2'] = { at: '2026-12-01T00:00:00Z', completed: 999, stored: 0 };
const ok = w.__s({ leagues, dbBytes: 460601011 }, now - 60e3, now);
// Uç: önbellekten 200 döner, anahtar istemez.
const real = globalThis.fetch; const calls = [];
globalThis.fetch = async (u, o) => { calls.push(String(u)); if (String(u).includes('sk_cache_get')) return new Response(JSON.stringify({ body: { leagues, dbBytes: 1 }, updated_at: new Date().toISOString(), expires_at: new Date(Date.now() + 9e6).toISOString() }), { status: 200 }); return new Response('[]', { status: 200 }); };
const env = { SUPABASE_URL: 'https://x.supabase.co', SUPABASE_SERVICE_ROLE_KEY: 'k', PLAYER_PROFILE_SUPABASE_URL: 'https://x.supabase.co', PLAYER_PROFILE_SUPABASE_SERVICE_ROLE_KEY: 'k' };
const res = await w.default.fetch(new Request('https://skor3.x/pitch-store-status'), env, { waitUntil() {} });
const route = { status: res.status, cc: res.headers.get('Cache-Control'), body: await res.json() };
globalThis.fetch = real;
console.log(JSON.stringify({ count: codes.length, ok: { ...ok, leagues: undefined }, eng: ok.leagues.find(l => l.code === 'eng.1'), esp: ok.leagues.find(l => l.code === 'esp.1'), hasBra2: ok.leagues.some(l => l.code === 'bra.2'),
  guard: w.__s({ leagues, dbBytes: 490e6 }, now, now).storage, empty: { ...w.__s(null, null, now), leagues: undefined }, route: { status: route.status, cc: route.cc, n: route.body.leagues.length, age: route.body.tickAgeMin, text: JSON.stringify(route.body).includes('supabase') } }));
