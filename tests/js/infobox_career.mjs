// Madde 32 (19 Ara): Wikipedia bilgi kutusu "Senior career" ayrıştırması (gerçek sayfadan alıntı, kiralık satırlar dahil)
// ve Madde 13: millî takım arşivi (R2) bir kez okunur, işaret sonrası önbellek isabetinde tekrar okunmaz. Ağ yok.
import fs from 'fs'; import os from 'os'; import path from 'path';
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'skr-ibx-')); const f = path.join(tmp, 'w.mjs');
fs.writeFileSync(f, fs.readFileSync(process.argv[2], 'utf8') + '\nexport { wikiInfoboxSeniorCareer, attachNationalCareer, getPlayerProfileWithEdgeCache, MEM };\n');
globalThis.fetch = async () => new Response('{}', { status: 404 });
const w = await import(f);
const out = {};
const html = fs.readFileSync(path.join(path.dirname(process.argv[2]), 'tests/fixtures/infobox_senior_career_yusuf_yazici.html'), 'utf8');
out.career = w.wikiInfoboxSeniorCareer(html);
out.none = w.wikiInfoboxSeniorCareer('<table><tr><th>Born</th><td>1997</td></tr></table>');
let r2 = 0;
const env = { R2_ARCHIVE: { get: async () => { r2++; return null; } } };
const b1 = await w.attachNationalCareer(env, '12345', { profileReady: true, pitchCode: 'tur.1', name: 'X' });
out.first = { checked: b1.nationalChecked, national: b1.national || null, r2 };
w.MEM.clear();
const b2 = await w.attachNationalCareer(env, '12345', b1);
out.second = { same: b2 === b1, r2 };
// Kenar önbelleği isabeti: işaretli gövde R2'ye gitmez, Server-Timing başlığı gelir
w.MEM.clear(); r2 = 0;
globalThis.caches = { default: { match: async () => new Response(JSON.stringify(b1), { headers: { 'X-Profile-Cached-At': String(Date.now()) } }), put: async () => {} } };
const res = await w.getPlayerProfileWithEdgeCache('https://x.test/player-profile?id=12345', env, '12345', null);
out.edge = { r2, cache: res.headers.get('x-profile-cache'), timing: res.headers.get('server-timing') || '' };
console.log(JSON.stringify(out));
