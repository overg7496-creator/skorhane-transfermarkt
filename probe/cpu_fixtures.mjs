// /fixtures parçalarının CPU profili: gerçek ESPN/PitchAPI yok (anahtar yok) — ESPN gerçek, Supabase sahte (boş).
import { Session } from 'node:inspector/promises';
const realFetch = globalThis.fetch;
const netMs = { n: 0 };
globalThis.fetch = async (u, init) => {
  const s = String(u && u.url || u);
  if (/supabase\.co/.test(s)) return new Response('[]', { status: 200, headers: { 'content-type': 'application/json' } });
  if (/api\.pitchapi\.dev|api-sports\.io|sportscore\.com/.test(s)) return new Response('{}', { status: 404 });
  netMs.n++; return realFetch(u, init);
};
const mod = await import(process.argv[2]);
const W = mod.default;
const env = { SUPABASE_URL: 'https://x.supabase.co', SUPABASE_SERVICE_ROLE_KEY: 'x', PROFILE_SUPABASE_URL: 'https://x.supabase.co', PROFILE_SUPABASE_KEY: 'x' };
const ctx = { waitUntil: p => { Promise.resolve(p).catch(() => {}); }, passThroughOnException() {} };
const day = process.argv[3] || new Date(Date.now() + 3 * 3600e3).toISOString().slice(0, 10);
const session = new Session(); session.connect();
await session.post('Profiler.enable'); await session.post('Profiler.setSamplingInterval', { interval: 100 });
const rows = [];
async function one(path) {
  const c0 = process.cpuUsage(), t0 = Date.now();
  const r = await W.fetch(new Request('https://skor3.example' + path), env, ctx);
  const txt = await r.text();
  const c = process.cpuUsage(c0);
  rows.push({ path, cpuMs: Math.round((c.user + c.system) / 100) / 10, wallMs: Date.now() - t0, bytes: txt.length, x: r.headers.get('X-Cache') });
}
await session.post('Profiler.start');
for (let pass = 0; pass < 2; pass++) {
  for (let i = 0; i < 9; i++) await one(`/fixtures?date=${day}&part=${i}&size=20`);
  await one(`/fixtures?date=${day}&part=s`);
}
const { profile } = await session.post('Profiler.stop');
console.log('| yol | CPU ms (Node, ağ hariç) | duvar ms | bayt | önbellek |'); console.log('|---|---|---|---|---|');
for (const r of rows) console.log(`| ${r.path} | ${r.cpuMs} | ${r.wallMs} | ${r.bytes} | ${r.x} |`);
// fonksiyon bazında öz süre
const self = new Map(), byId = new Map(profile.nodes.map(n => [n.id, n]));
const dt = profile.timeDeltas; const counts = new Map();
profile.samples.forEach((id, i) => counts.set(id, (counts.get(id) || 0) + (dt[i] || 0)));
for (const [id, us] of counts) { const n = byId.get(id); const f = n.callFrame; const k = (f.functionName || '(anon)') + ' @' + (f.url.split('/').pop() || '') + ':' + (f.lineNumber + 1); self.set(k, (self.get(k) || 0) + us); }
const tot = [...self.values()].reduce((a, b) => a + b, 0);
console.log('\nöz süre (en çok 35):');
for (const [k, us] of [...self].sort((a, b) => b[1] - a[1]).slice(0, 35)) console.log(String(Math.round(us / 1000)).padStart(6) + ' ms ' + (100 * us / tot).toFixed(1).padStart(5) + '%  ' + k);
console.log('ağ istekleri:', netMs.n);
