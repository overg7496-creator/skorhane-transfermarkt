// Madde 22: adla açılan hakem profilinde özgeçmişin (Wikidata/Wikipedia) maç kaydındaki kişiye ait olduğu denetlenir. Ağ sahtedir.
import fs from 'fs'; import os from 'os'; import path from 'path';
const f = path.join(fs.mkdtempSync(path.join(os.tmpdir(), 'skp-')), 'w.mjs');
fs.writeFileSync(f, fs.readFileSync(process.argv[2], 'utf8') + '\nexport const __t = { refereeProfile, hubFrame };\n');
const LAND = { L1: 'Türkiye', L2: 'İspanya', L3: 'Birleşik Krallık', L4: 'Avustralya', L5: 'Danimarka Krallığı', L6: 'Slovenya' };
const P = { // kimlik: [ad, ülke, doğum yılı, özet]
  Q1: ['Ali Yılmaz', 'L1', 1985, 'Ali Yılmaz Türk futbol hakemidir.'], Q2: ['Ali Yılmaz', 'L1', 1931, 'Ali Yılmaz eski futbol hakemidir.'],
  Q3: ['Fernando Hernández', 'L2', 1988, 'Fernando Hernández is a Spanish football referee.'], Q4: ['Michael Oliver', 'L3', 1985, 'Michael Oliver is an English professional football referee who officiates in the Premier League.'],
  Q5: ['Jarred Gillett', 'L4', 1986, 'Jarred Gillett is an Australian professional football referee who officiates primarily in the Premier League.'],
  Q6: ['Kemal Kaya', 'L1', 1984, 'Kemal Kaya Türk futbol hakemidir.'], Q7: ['Kemal Kaya', 'L2', 1986, 'Kemal Kaya is a referee.'], Q8: ['Eski Hakem', 'L1', 1930, 'Eski Hakem Türk futbol hakemidir.'], Q9: ['Lars Hansen', 'L5', 1984, 'Lars Hansen is a Danish referee.'] };
const val = v => [{ mainsnak: { datavalue: { value: v } } }], J = b => new Response(JSON.stringify(b)), low = v => v.toLocaleLowerCase('tr').normalize('NFD').replace(/[\u0300-\u036f]/g, '');
const ent = id => P[id] ? { id, labels: { tr: { value: P[id][0] } }, claims: { P106: val({ id: 'Q859528' }), P1532: val({ id: 'Q9' + P[id][1].slice(1).padStart(3, '0') }), P569: val({ time: '+' + P[id][2] + '-08-01T00:00:00Z', precision: 11 }) }, sitelinks: { trwiki: { title: id } } }
  : { id, labels: { tr: { value: LAND['L' + Number(id.slice(2))] || '' } } };
globalThis.fetch = async u => { u = new URL(String(u && u.url || u)); if (u.hostname === 'www.wikidata.org') { const g = k => u.searchParams.get(k), find = q => Object.keys(P).filter(id => low(P[id][0]).includes(low(q).replace(/ haswbstatement.*/, ''))); if (g('action') === 'query') return J({ query: { search: find(g('srsearch')).map(title => ({ title })) } }); if (g('action') === 'wbsearchentities') return J({ search: [] }); return J({ entities: Object.fromEntries(g('ids').split('|').map(i => [i, ent(i)])) }); }
  const m = decodeURIComponent(u.pathname).match(/summary\/(Q\d)$/); return m ? J({ extract: P[m[1]][3], content_urls: { mobile: { page: 'https://tr.m.wikipedia.org/wiki/' + m[1] } } }) : new Response('{}', { status: 404 }); };
const { __t: T } = await import('file://' + f);
// Hakem defterinin ad → ülke sayıları
const BOOK = { 'Michael Oliver': { eng: 60, ksa: 1, uefa: 20 }, 'Fernando Hernández': { esp: 12, tur: 9 }, 'Jarred Gillett': { eng: 40 } }; let asked = 0;
const env = { SK_HUB: { idFromName: n => n, get: n => ({ fetch: async (u, i) => { asked++; const q = JSON.parse(i && i.body || '{}'); return new Response(T.hubFrame({}, [JSON.stringify(q.op === 'lands' ? BOOK[q.name] || {} : null)])); } }) } };
const by = async o => { const p = await T.refereeProfile(env, { qid: '', name: '', country: '', code: '', year: 0, ...o }); return p.available ? p.qid : (p.message || '').slice(0, 32); };
const out = {
  league: await by({ name: 'Ali Yılmaz', code: 'tur.1', year: 2026 }), noYear: await by({ name: 'Ali Yılmaz' }), old: await by({ name: 'Eski Hakem', code: 'tur.1', year: 2026 }), oldMatch: await by({ name: 'Eski Hakem', code: 'tur.1', year: 1970 }),
  twin: await by({ name: 'Fernando Hernández', code: 'tur.1', year: 2026 }), own: await by({ name: 'Fernando Hernández', country: 'İspanya', year: 2026 }), other: await by({ name: 'Fernando Hernández', country: 'Türkiye', year: 2026 }),
  guest: await by({ name: 'Michael Oliver', code: 'ksa.1', year: 2026 }), uk: await by({ name: 'Michael Oliver', code: 'eng.1', year: 2026 }), europe: await by({ name: 'Michael Oliver', code: 'uefa.champions', year: 2026 }), abroad: await by({ name: 'Jarred Gillett', country: 'İngiltere', year: 2026 }),
  tie: await by({ name: 'Kemal Kaya', country: 'Türkiye', year: 2026 }), tieCode: await by({ name: 'Kemal Kaya', code: 'esp.1', year: 2026 }), tieNone: await by({ name: 'Kemal Kaya' }), kingdom: await by({ name: 'Lars Hansen', code: 'den.1', year: 2026 }), qid: await by({ qid: 'Q3', name: 'Fernando Hernández', country: 'Türkiye' }),
  dated: /^\d{4}-\d{2}-\d{2}$/.test((await T.refereeProfile(env, { qid: 'Q1', name: '' })).at), asked
};
console.log(JSON.stringify(out));
