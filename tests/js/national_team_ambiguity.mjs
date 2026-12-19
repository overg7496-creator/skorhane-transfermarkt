// Madde 28 (19 Ara canlı): Brezilya/Arjantin/Japonya profili "Birden fazla millî takım kaydı eşleşti" diyordu; adaylar arasında
// "history of the … national football team" maddesi ve yıl kadroları vardı (canlı aday listesi). Ağ sahte.
import fs from 'fs'; import os from 'os'; import path from 'path';
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'skn2-')); const f = path.join(tmp, 'w.mjs');
fs.writeFileSync(f, fs.readFileSync(process.argv[2], 'utf8') + '\nexport { nationalTeamProfile };\n');
const nt = (id, en, tr, p31 = 'Q6979593', country = 'Q155') => ({ id, labels: { en: { value: en }, tr: { value: tr } }, claims: { P31: [{ mainsnak: { datavalue: { value: { id: p31 } } } }], P17: [{ mainsnak: { datavalue: { value: { id: country } } } }] }, sitelinks: { enwiki: { title: en.replace(/^./, c => c.toUpperCase()) } } });
const ENT = { Q1: nt('Q1', 'Brazil national football team', 'Brezilya millî futbol takımı'), Q4: nt('Q4', 'history of the Brazil national football team', 'Brezilya millî futbol takımı tarihi', 'Q17524420'),
  Q5: nt('Q5', '1970 Brazil national football team', '1970 Brezilya millî futbol takımı'), Q6: nt('Q6', 'Brazil women\'s national football team', 'Brezilya kadın millî futbol takımı'),
  Q155: { id: 'Q155', labels: { tr: { value: 'Brezilya' }, en: { value: 'Brazil' } } } };
let ids = ['Q1', 'Q4', 'Q5', 'Q6'];
globalThis.fetch = async (u) => { u = String(u); const url = new URL(u);
  if (url.hostname === 'www.wikidata.org') { const a = url.searchParams.get('action');
    if (a === 'query') return new Response(JSON.stringify({ query: { search: ids.map(title => ({ title })) } }));
    if (a === 'wbsearchentities') return new Response(JSON.stringify({ search: [] }));
    if (a === 'wbgetentities') { const want = url.searchParams.get('ids').split('|'); return new Response(JSON.stringify({ entities: Object.fromEntries(want.map(i => [i, ENT[i] || { id: i }])) })); } }
  if (url.hostname === 'en.wikipedia.org' && /action=parse/.test(u)) return new Response(JSON.stringify({ parse: { text: { '*': '<table class="infobox"><tr><th>Association</th><td>CBF</td></tr></table>' } } }));
  if (/rest_v1\/page\/summary/.test(u)) return new Response(JSON.stringify({ extract: 'Brazil national football team.', content_urls: { mobile: { page: 'x' } } }));
  if (/FIFA_World_Rankings/.test(u)) return new Response('', { status: 404 });
  return new Response('{}', { status: 404 }); };
const w = await import(f);
const out = {};
const p = await w.nationalTeamProfile('Brazil'); out.brazil = { ok: p.available, qid: p.qid, msg: p.message || '' };
// Gerçekten iki A takımı kaydı varsa (ör. aynı ülke için iki P31 kaydı) yine seçim yapılmaz
ENT.Q7 = nt('Q7', 'Brazil national football team (1914)', 'Brezilya millî futbol takımı (1914)'); ids = ['Q1', 'Q7'];
ENT.Q7.sitelinks.enwiki.title = 'Brazil national football team (1914)';
const q = await w.nationalTeamProfile('Brazil'); out.twoReal = { ok: q.available, qid: q.qid || '' };
console.log(JSON.stringify(out));
