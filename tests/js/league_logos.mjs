// Lig amblemleri (22 Ara): /league-logos doğrulanmış sabit tablodan gelir; dış istek yapmaz, bekleyen lig kalmaz (20 Ara'daki pending
// döngüsü ve 28 lig × 2 ESPN alt isteği böylece kökten kalktı).
import fs from 'fs'; import os from 'os'; import path from 'path';
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'skt-')); const f = path.join(tmp, 'w.mjs');
fs.writeFileSync(f, fs.readFileSync(process.argv[2], 'utf8') + '\nexport const __t = { META, lgCrest };');
let calls = 0; globalThis.fetch = async () => { calls++; return new Response('{}', { status: 200, headers: { 'content-type': 'application/json' } }); };
const m = await import(f), env = {}, ctx = { waitUntil() {}, passThroughOnException() {} };
const r = await m.default.fetch(new Request('https://w.dev/league-logos?v=12'), env, ctx), b = await r.json(), all = Object.fromEntries(b.logos.map(x => [x.code, x.logo]));
const codes = Object.values(m.__t.META).filter(x => x[4] !== 'ss').map(x => x[0]); // 2 Oca: SportScore'un ek ligleri amblemini kendi listesinden (/more-leagues) alır
console.log(JSON.stringify({ status: r.status, cc: r.headers.get('cache-control'), pending: b.pending, calls, logos: b.logos.length, leagues: codes.length, missing: codes.filter(c => !all[c]).sort(),
  odd: b.logos.filter(x => !/^https:\/\/(a\.espncdn\.com\/i\/leaguelogos\/soccer\/500\/\d+|media\.api-sports\.io\/football\/leagues\/\d+|flagcdn\.com\/w40\/[a-z]{2}(-[a-z]{3})?)\.png$/.test(x.logo)).map(x => x.code),
  some: Object.fromEntries(['tur.1', 'tur.2', 'tur.3', 'tur.cup', 'eng.w.fa', 'irl.cup', 'gre.cup', 'afc.cup', 'ger.w.1'].map(c => [c, all[c]])) }));
process.exit(0);
