// Madde 3 (21 Ara): /tm-player-achievements kök neden ve düzeltme. Senaryo argv[3] ile seçilir (her senaryo ayrı süreç).
import fs from 'fs'; import path from 'path'; import os from 'os';
const src = fs.readFileSync(process.argv[2], 'utf8'); const f = path.join(os.tmpdir(), 'w_n3_' + process.pid + '.mjs'); fs.writeFileSync(f, src);
const scen = process.argv[3] || 'A';
const J = (o, st = 200) => new Response(JSON.stringify(o), { status: st, headers: { 'content-type': 'application/json' } });
const calls = []; const store = new Map(); let wikiDown = false;
const PAGES = {
  'Kerem Aktürkoğlu': { born: '{{birth date and age|1998|10|21}}', honours: '<h3>Galatasaray</h3><ul><li>Süper Lig: 2022–23, 2023–24</li><li>Turkish Cup runner-up: 2023–24</li></ul><h3>Individual</h3><ul><li>Süper Lig Player of the Season: 2021–22</li></ul>' },
  'Efkan Bekiroğlu': { born: '{{birth date and age|1995|9|14}}', honours: null },
  'Ali Yılmaz (footballer)': { born: '{{birth date and age|1990|1|1}}', honours: '<h3>Kulüp</h3><ul><li>Süper Lig: 2010–11</li></ul>' },
  'Emirhan Topçu': { born: '{{birth date and age|2000|10|11}}', honours: null },
  'Ali Yılmaz (footballer, born 2001)': { born: '{{birth date and age|2001|3|4}}', honours: '<h3>Göztepe</h3><ul><li>TFF First League: 2023–24</li></ul>' }
};
const TR = { 'Emirhan Topçu': '<h3>Beşiktaş</h3><ul><li>Türkiye Kupası: 2023-24</li><li>Türkiye Süper Kupası ikinciliği: 2025</li></ul>' };
const wdE = (id, born, en, tr, img) => ({ id, claims: { P106: [{ mainsnak: { datavalue: { value: { id: 'Q937857' } } } }], P569: [{ mainsnak: { datavalue: { value: { time: '+' + born + 'T00:00:00Z', precision: 11 } } } }], ...(img ? { P18: [{ mainsnak: { datavalue: { value: img } } }] } : {}) }, sitelinks: { ...(en ? { enwiki: { title: en } } : {}), ...(tr ? { trwiki: { title: tr } } : {}) } });
const WD = { Q1: wdE('Q1', '1990-01-01', 'Ali Yılmaz (footballer)', ''), Q2: wdE('Q2', '2001-03-04', 'Ali Yılmaz (footballer, born 2001)', ''), Q3: wdE('Q3', '2000-10-11', 'Emirhan Topçu', 'Emirhan Topçu') };
globalThis.fetch = async (u, init) => {
  const s = String(u && u.url || u); const url = new URL(s); const P = url.searchParams; calls.push(s);
  if (/rest\/v1\/rpc\/sk_cache_get/.test(s)) { const b = JSON.parse(init && init.body || '{}'); const v = store.get(b.p_key); return J(v ? { body: v, expires_at: new Date(Date.now() + 86400e3).toISOString(), updated_at: new Date().toISOString() } : null); }
  if (/rest\/v1\/rpc\/sk_cache_put/.test(s)) { const b = JSON.parse(init && init.body || '{}'); store.set(b.p_key, b.p_body); return J(null); }
  if (/rest\/v1\//.test(s)) return J([]);
  if (/wikipedia\.org/.test(s) && wikiDown) return new Response('busy', { status: 503 });
  if (url.hostname === 'www.wikidata.org') {
    if (P.get('list') === 'search') return J({ query: { search: Object.keys(WD).filter(k => P.get('srsearch').startsWith((WD[k].sitelinks.enwiki.title).replace(/ \(.*/, ''))).map(title => ({ title })) } });
    if (P.get('action') === 'wbgetentities') return J({ entities: Object.fromEntries(P.get('ids').split('|').map(k => [k, WD[k]])) });
    return J({ search: [] });
  }
  if (url.hostname === 'tr.wikipedia.org') {
    const page = (P.get('page') || '').replace(/_/g, ' ');
    if (P.get('prop') === 'sections') return J({ parse: { sections: TR[page] ? [{ index: '4', line: 'Başarıları' }] : [] } });
    return J({ parse: { text: { '*': TR[page] || '' } } });
  }
  if (url.hostname === 'en.wikipedia.org') {
    if (P.get('generator') === 'search') { const q = P.get('gsrsearch').toLowerCase(); const hit = Object.keys(PAGES).filter(t => q.includes(t.toLowerCase().replace(/ \(.*/, '').split(' ')[0]));
      return J({ query: { pages: Object.fromEntries(hit.map((t, i) => [i + 1, { title: t, index: i + 1, description: 'Turkish footballer' }])) } }); }
    const page = (P.get('page') || '').replace(/_/g, ' ');
    if (P.get('action') === 'parse' && P.get('prop') === 'wikitext') return J({ parse: { wikitext: { '*': '{{Infobox football biography\n| birth_date = ' + (PAGES[page] ? PAGES[page].born : '') + '\n}}' } } });
    if (P.get('action') === 'parse' && P.get('prop') === 'sections') return J({ parse: { sections: PAGES[page] && PAGES[page].honours ? [{ index: '5', line: 'Honours' }] : [{ index: '1', line: 'Career' }] } });
    if (P.get('action') === 'parse' && /text/.test(P.get('prop') || '')) return J({ parse: { text: { '*': PAGES[page] && PAGES[page].honours || '' } } });
  }
  return J({});
};
const w = (await import(f)).default;
const env = { SUPABASE_URL: 'https://x.supabase.co', SUPABASE_SERVICE_ROLE_KEY: 'k', API_FOOTBALL_KEY: 'x', SKORHANE_KV: { async get() { return null; }, async put() {} } };
const pending = []; const ctx = { waitUntil(p) { pending.push(p); }, passThroughOnException() {} };
const get = async qs => { const r = await w.fetch(new Request('https://w.dev/tm-player-achievements?' + qs), env, ctx); const b = await r.json(); await Promise.allSettled(pending.splice(0)); return { status: r.status, cc: r.headers.get('Cache-Control'), ...b }; };
const out = {};
if (scen === 'A') {
  out.ok = await get('name=Kerem%20Akt%C3%BCrko%C4%9Flu&born=1998-10-21');
  out.mismatch = await get('name=Kerem%20Akt%C3%BCrko%C4%9Flu&born=1999-01-01');
  out.noborn = await get('name=Kerem%20Akt%C3%BCrko%C4%9Flu');
  out.none = await get('name=Efkan%20Bekiro%C4%9Flu&born=1995-09-14');
  out.trOnly = await get('name=Emirhan%20Top%C3%A7u&born=2000-10-11');
  out.namesake = await get('name=Ali%20Y%C4%B1lmaz&born=2001-03-04');
  out.afCalls = calls.filter(c => /api-sports|api-football/.test(c)).length;
  out.tmCalls = calls.filter(c => /transfermarkt/.test(c)).length;
  out.persistKeys = [...store.keys()].filter(k => /player-honours/.test(k)).sort();
} else if (scen === 'B') {
  wikiDown = true;
  out.down = await get('name=Kerem%20Akt%C3%BCrko%C4%9Flu&born=1998-10-21');
  out.persistKeys = [...store.keys()].filter(k => /player-honours/.test(k));
}
console.log(JSON.stringify(out));
