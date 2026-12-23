// Madde 25 (19 Ara tarama düzeltmeleri): Wikidata önce ve yeniden denemeli; takvim yılı liglerinde Transfermarkt sezon kayması
// (kanıtla); Wikidata şampiyonu Transfermarkt kimliği (P7223) ile aynı kulübe bağlanır; farklı şampiyon açıkça işaretlenir.
// Veriler yapay ama biçim gerçek WDQS / Supabase yanıtlarıyla aynı. Ağ sahte; canlı test değildir.
import fs from 'fs'; import os from 'os'; import path from 'path';
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'skr-lh-')); const f = path.join(tmp, 'w.mjs');
fs.writeFileSync(f, fs.readFileSync(process.argv[2], 'utf8') + '\nexport { leagueHistoryData, leagueHistorySameName, MEM };\n');
const RealDate = Date; const fixed = new RealDate('2026-12-19T12:00:00Z').getTime();
globalThis.Date = class extends RealDate { constructor(...a) { super(...(a.length ? a : [fixed])); } static now() { return fixed; } };
const sb = { 'bra.1': [[2024, 614, 'CR Flamengo'], [2023, 537, 'Botafogo de Futebol e Regatas'], [2022, 1023, 'Sociedade Esportiva Palmeiras'], [2021, 1023, 'Sociedade Esportiva Palmeiras'], [2020, 330, 'Clube Atlético Mineiro']],
  'aut.1': [[2013, 409, 'Red Bull Salzburg'], [2012, 140, 'Austria Vienna']], 'kor.1': [],
  // 19 Ara ikinci tarama: aynı kulüp farklı dilde adla (Münih/Munich, Internazionale/Inter Milan) çelişki sayılıyordu.
  'ger.1': [[2025, 27, 'FC Bayern Munich'], [2023, 15, 'Bayer 04 Leverkusen'], [2022, 27, 'FC Bayern Munich'], [2021, 27, 'FC Bayern Munich']] };
const b = (y, champ, tm, extra = {}) => ({ s: { value: 'http://www.wikidata.org/entity/S' + y + champ.length }, sLabel: { value: extra.label || (y + ' season') }, w: { value: 'http://www.wikidata.org/entity/W' + champ.replace(/\W/g, '') }, wLabel: { value: champ }, rank: { value: '1' }, ...(extra.pit ? { pit: { value: extra.pit } } : { start: { value: y + '-03-01T00:00:00Z' } }), ...(tm ? { tm: { value: String(tm) } } : {}) });
const wdq = { 'Q155223': [b(2019, 'Clube de Regatas do Flamengo', 614), b(2020, 'Clube de Regatas do Flamengo', 614), b(2021, 'Atlético Mineiro', 330), b(2022, 'SE Palmeiras', 1023), b(2023, 'SE Palmeiras', 1023), b(2024, 'Botafogo FR', 537), b(2025, 'Clube de Regatas do Flamengo', 614)],
  'Q697': [b(2012, 'FK Austria Wien', ''), b(2013, 'SK Rapid Wien', 170), b(1990, 'FC Tirol Innsbruck', '', { label: '1989–90 Austrian Football Bundesliga', pit: '1990-05-30T00:00:00Z' })],
  // Kulüp sezonu öğesi (P7223 yok) → kulübün kimliği ?tm2 (P5138/P7223) ile gelir; gerçek farklı şampiyon (2021) yine işaretlenir.
  'Q82595': [b(2025, 'FC Bayern Münih', 27), { ...b(2022, 'FC Bayern München', ''), tm2: { value: '27' } }, b(2023, 'Bayer 04 Leverkusen', 15), b(2021, 'Borussia Dortmund', 16)],
  'Q2386334': [b(2024, 'Ulsan HD FC', 3535), b(2023, 'Ulsan HD FC', 3535), b(2022, 'Ulsan Hyundai', 3535)] };
const qids = { 'Campeonato Brasileiro Série A': 'Q155223', 'Austrian Football Bundesliga': 'Q697', 'K League 1': 'Q2386334', 'Bundesliga': 'Q82595', 'Besta deild karla': 'Q210836' };
// Wikidata API yolu (WDQS 504): sezon varlıkları P1346 + P1352 niteleyicisi, kazanan varlıkları etiket + P7223
const qty = n => ({ amount: '+' + n, unit: '1' });
const claim = (id, quals = {}) => ({ rank: 'normal', mainsnak: { datavalue: { value: { id } } }, qualifiers: Object.fromEntries(Object.entries(quals).map(([k, v]) => [k, [{ datavalue: { value: v } }]])) });
const apiEnts = {
  Q901: { labels: { en: { value: '2024 Besta deild karla' } }, claims: { P580: [{ mainsnak: { datavalue: { value: { time: '+2024-04-06T00:00:00Z' } } } }], P1346: [claim('Q950', { P1352: qty(1) }), claim('Q951', { P1352: qty(2) })] } },
  Q902: { labels: { en: { value: '2023 Besta deild karla' } }, claims: { P580: [{ mainsnak: { datavalue: { value: { time: '+2023-04-10T00:00:00Z' } } } }], P1346: [claim('Q951', { P1352: qty(1) })] } },
  Q950: { labels: { en: { value: 'Breiðablik' } }, claims: { P7223: [{ mainsnak: { datavalue: { value: '7011' } } }] } },
  Q951: { labels: { en: { value: 'Víkingur Reykjavík' } }, claims: {} } };
let wdqsCalls = 0, failFirstKor = true, espn = 0, apiCalls = 0;
globalThis.fetch = async (u) => {
  u = String(u);
  if (u.startsWith('https://sb.test/rest/v1/tm_competition_achievements')) { const code = decodeURIComponent(u.match(/competition_code=eq\.([^&]+)/)[1]); return new Response(JSON.stringify((sb[code] || []).map(([season_id, club_id, club_name]) => ({ season_id, club_id, club_name, logo_url: '', position: 1 })))); }
  if (u.includes('wikidata.org/w/api.php') && /list=search/.test(u)) { apiCalls++; const sr = new URL(u).searchParams.get('srsearch'); return new Response(JSON.stringify({ query: { search: sr === 'haswbstatement:P3450=Q210836' ? [{ title: 'Q901' }, { title: 'Q902' }] : [] } })); }
  if (u.includes('wikidata.org/w/api.php') && /action=wbgetentities/.test(u) && new URL(u).searchParams.get('ids')) { apiCalls++; const ids = new URL(u).searchParams.get('ids').split('|'); return new Response(JSON.stringify({ entities: Object.fromEntries(ids.filter(i => apiEnts[i]).map(i => [i, apiEnts[i]])) })); }
  if (u.includes('wikidata.org/w/api.php')) { const t = new URL(u).searchParams.get('titles'); return new Response(JSON.stringify({ entities: qids[t] ? { [qids[t]]: { id: qids[t] } } : { '-1': {} } })); }
  if (u.startsWith('https://query.wikidata.org/sparql')) { wdqsCalls++; const q = decodeURIComponent(u); const id = (q.match(/wd:(Q\d+)/) || [])[1]; if (id === 'Q210836') return new Response('timeout', { status: 504 }); if (id === 'Q2386334' && failFirstKor) { failFirstKor = false; return new Response('busy', { status: 429 }); } return new Response(JSON.stringify({ results: { bindings: wdq[id] || [] } })); }
  if (u.includes('espn.com')) espn++;
  // Tek tablolu puan durumu: Uruguay'da yıllık tablonun lideri şampiyon değildir (final oynanır), Japonya'da şampiyondur.
  { const t = u.match(/\/(uru|jpn)\.1\/standings\?season=(202[345])$/); if (t) return new Response(JSON.stringify({ children: [{ standings: { entries: ['Birinci', 'İkinci', 'Üçüncü'].map((n, i) => ({ team: { id: String(i + 1), displayName: n + ' ' + t[1] }, stats: [{ name: 'rank', value: i + 1 }, { name: 'points', value: 60 - i }] })) } }] })); }
  return new Response('{}', { status: 404 });
};
const w = await import(f);
const env = { SUPABASE_URL: 'https://sb.test', SUPABASE_SERVICE_ROLE_KEY: 'x' };
const pick = d => ({ shift: d.tmYearShift, added: d.wikidataAdded, conflicts: d.conflicts, err: d.wikidataError, rows: d.seasons.map(e => [e.year, e.season, e.champion && e.champion.name, e.champion && e.champion.source, e.champion && e.champion.conflict ? e.champion.conflict.name : null]) });
const out = {};
out.bra = pick(await w.leagueHistoryData(env, 'bra.1'));
out.espnBra = espn; espn = 0;
out.aut = pick(await w.leagueHistoryData(env, 'aut.1'));
out.kor = pick(await w.leagueHistoryData(env, 'kor.1'));
out.espnKor = espn;
out.wdqsCalls = wdqsCalls;
out.isl = pick(await w.leagueHistoryData(env, 'isl.1'));
out.apiCalls = apiCalls;
out.table = ['uru.1', 'jpn.1'].map(async c => pick(await w.leagueHistoryData(env, c)).rows.map(r => [r[0], r[2], r[3]])); out.table = await Promise.all(out.table);
out.ger = pick(await w.leagueHistoryData(env, 'ger.1'));
out.sparqlSelectsTm = /SELECT[^{]*\?tm \?tm2/.test(fs.readFileSync(process.argv[2], 'utf8'));
out.names = [['Wisla Kraków', 'Wisła Kraków'], ['1.FC Nuremberg', '1. FC Nürnberg (football)'], ['Maccabi Haifa', 'Maccabi Hayfa FC'], ['Hapoel Beer Sheva', "Hapoel Be'er Sheva FC"], ['FC Lugano', 'Grasshopper Club Zürich'], ['Racing Club de France', 'Stade de Reims'], ['FC Bayern Munich', 'FC Bayern Münih'], ['SK Slavia Prague', 'SK Slavia Prag']].map(([a, c]) => w.leagueHistorySameName(a, c));
console.log(JSON.stringify(out));
