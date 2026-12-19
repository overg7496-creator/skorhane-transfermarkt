// Madde 47 (19 Ara): basketbol takım/oyuncu profili ve maç detayı. Ağ sahte (Wikidata, Wikipedia, SportScore biçimleri canlı
// yanıtlardan örneklenmiştir: SportScore widget/team ve widget/match, sport=basketball, 18 Aralık 2026). Gerçek canlı test değildir.
// Doğrulananlar: sponsor adlı takım (Galatasaray MCT Technic) doğru kayda gider; ülke tutmazsa eşleşme yok; kadın takımı ve eşit
// puanlı iki aday elenir; oyuncu kulüp ya da uyruk+boy ile doğrulanır, yanlış kişi açılmaz; maç detayı başka maç dönerse gösterilmez.
import fs from 'fs'; import os from 'os'; import path from 'path';
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'skr-bb-')); const f = path.join(tmp, 'w.mjs');
fs.writeFileSync(f, fs.readFileSync(process.argv[2], 'utf8') + '\nexport { basketballTeamProfile, basketballPlayerProfile, basketballMatchDetail, wikidataBasketballPlayerSearch, bbNameScore };\n');
const c = (id, q = {}) => ({ mainsnak: { datavalue: { value: { id } } }, ...(Object.keys(q).length ? { qualifiers: q } : {}) });
const t = (time, precision = 11) => [{ datavalue: { value: { time, precision } } }];
const team = (id, en, tr, country, extra = {}) => ({ id, labels: { en: { value: en }, ...(tr ? { tr: { value: tr } } : {}) }, aliases: extra.aliases || {}, claims: { P31: [c('Q13393265')], P17: [c(country)], ...(extra.claims || {}) }, sitelinks: extra.sitelinks || {} });
const ENT = {
  // Galatasaray erkek basketbol (doğru kayıt) ve aynı ülkeden kadın takımı (elenmeli)
  Q100: team('Q100', 'Galatasaray Basketball', 'Galatasaray Basketbol', 'Q43', { aliases: { en: [{ value: 'Galatasaray MCT Technic' }] }, sitelinks: { enwiki: { title: 'Galatasaray S.K. (men\'s basketball)' }, trwiki: { title: 'Galatasaray (basketbol)' } },
    claims: { P115: [c('Q500')], P118: [c('Q501')], P286: [c('Q502', { P580: t('+2021-06-01T00:00:00Z') }), c('Q503', { P580: t('+2015-01-01T00:00:00Z'), P582: t('+2016-01-01T00:00:00Z') })], P571: [{ mainsnak: { datavalue: { value: { time: '+1911-00-00T00:00:00Z', precision: 9 } } } }], P159: [c('Q504')] } }),
  Q101: team('Q101', 'Galatasaray Women\'s Basketball', 'Galatasaray Kadın Basketbol', 'Q43'),
  // İtalya'dan aynı adlı takım (ülke tutmamalı)
  Q102: team('Q102', 'Galatasaray Roma', '', 'Q38'),
  // Eşit puanlı iki "Partizan" kaydı (ikisi de etiket, ikisinde enwiki) → belirsiz
  Q110: team('Q110', 'KK Partizan', '', 'Q403', { sitelinks: { enwiki: { title: 'KK Partizan' } } }),
  Q111: team('Q111', 'Partizan', '', 'Q403', { sitelinks: { enwiki: { title: 'Partizan Belgrade basketball' } } }),
  // 19 Ara canlı bulgu: "Real Madrid" ana takım ile B takımı eşit puan aldı → B takımı elenmeli
  Q120: team('Q120', 'Real Madrid Baloncesto', '', 'Q29', { sitelinks: { enwiki: { title: 'Real Madrid Baloncesto' }, eswiki: {}, frwiki: {} } }),
  Q121: team('Q121', 'Real Madrid Baloncesto B', '', 'Q29', { sitelinks: { enwiki: { title: 'Real Madrid Baloncesto B' }, eswiki: {} } }),
  // Dil bağlantısı farkıyla eşitlik bozma (ana kayıt 2 katından fazla bağlantılı)
  Q130: team('Q130', 'Maccabi Tel Aviv', '', 'Q801', { sitelinks: { enwiki: { title: 'Maccabi Tel Aviv B.C.' }, hewiki: {}, eswiki: {}, frwiki: {}, itwiki: {}, ruwiki: {} } }),
  Q131: team('Q131', 'Maccabi Tel Aviv', '', 'Q801', { sitelinks: { enwiki: { title: 'Maccabi Tel Aviv (other)' } } }),
  // SportScore ülkeyi sıfat olarak veriyor ("Canadian"); NBA sayfasında Honours yok, şampiyonluk bilgi kutusunda
  Q140: team('Q140', 'Toronto Raptors', '', 'Q16', { sitelinks: { enwiki: { title: 'Toronto Raptors' } } }),
  Q29: { id: 'Q29', labels: { en: { value: 'Spain' } } }, Q801: { id: 'Q801', labels: { en: { value: 'Israel' } } }, Q16: { id: 'Q16', labels: { en: { value: 'Canada' } } },
  Q43: { id: 'Q43', labels: { en: { value: 'Turkey' }, tr: { value: 'Türkiye' } } }, Q38: { id: 'Q38', labels: { en: { value: 'Italy' } } }, Q403: { id: 'Q403', labels: { en: { value: 'Serbia' } } }, Q30: { id: 'Q30', labels: { en: { value: 'United States' } } },
  Q500: { id: 'Q500', labels: { en: { value: 'Sinan Erdem Dome' } } }, Q501: { id: 'Q501', labels: { tr: { value: 'Basketbol Süper Ligi' } } }, Q502: { id: 'Q502', labels: { en: { value: 'Yakup Sekizkök' } } }, Q503: { id: 'Q503', labels: { en: { value: 'Eski Koç' } } }, Q504: { id: 'Q504', labels: { tr: { value: 'İstanbul' } } },
  // Oyuncular: aynı adlı iki basketbolcu (biri Galatasaray'da), bir futbolcu
  Q200: { id: 'Q200', labels: { en: { value: 'John Smith' } }, claims: { P106: [c('Q3665646')], P54: [c('Q100', { P580: t('+2024-07-01T00:00:00Z') }), c('Q600', { P580: t('+2019-01-01T00:00:00Z', 9), P582: t('+2024-01-01T00:00:00Z', 9) })], P27: [c('Q30')], P2048: [{ mainsnak: { datavalue: { value: { amount: '+198', unit: 'http://www.wikidata.org/entity/Q174728' } } } }], P569: t('+1995-03-04T00:00:00Z').map(x => ({ mainsnak: x })), P413: [c('Q601')], P166: [c('Q602', { P585: t('+2023-01-01T00:00:00Z', 9) })] }, sitelinks: { enwiki: { title: 'John Smith (basketball, born 1995)' } } },
  Q201: { id: 'Q201', labels: { en: { value: 'John Smith' } }, claims: { P106: [c('Q3665646')], P54: [c('Q610')], P27: [c('Q30')], P2048: [{ mainsnak: { datavalue: { value: { amount: '+2.06', unit: 'http://www.wikidata.org/entity/Q11573' } } } }] }, sitelinks: {} },
  Q202: { id: 'Q202', labels: { en: { value: 'John Smith' } }, claims: { P106: [c('Q937857')] }, sitelinks: {} },
  Q210: { id: 'Q210', labels: { en: { value: 'P. J. Dozier' } }, claims: { P106: [c('Q3665646')], P27: [c('Q30')], P2048: [{ mainsnak: { datavalue: { value: { amount: '+198', unit: 'http://www.wikidata.org/entity/Q174728' } } } }] }, sitelinks: {} },
  Q600: { id: 'Q600', labels: { en: { value: 'Old Club' } } }, Q601: { id: 'Q601', labels: { tr: { value: 'Şutör guard' } } }, Q602: { id: 'Q602', labels: { en: { value: 'EuroLeague MVP' } } }, Q610: { id: 'Q610', labels: { en: { value: 'Other Club' } } }
};
const SEARCH = [[/real madrid/i, ['Q120', 'Q121']], [/maccabi/i, ['Q130', 'Q131']], [/toronto|raptors/i, ['Q140']], [/partizan/i, ['Q110', 'Q111']], [/galatasaray/i, ['Q100', 'Q101', 'Q102']], [/john smith/i, ['Q200', 'Q201', 'Q202']], [/dozier/i, ['Q210']]];
const SS = {
  'widget/team/:galatasaray-sk': { team: { name: 'Galatasaray MCT Technic', country: 'Turkey', logo: 'https://img/gs.png' }, squad: [{ name: 'John Smith', slug: 'john-smith', position: 'G', country: 'United States', height_cm: 198 }, { name: 'Pj Dozier', slug: 'pj-dozier', position: 'G', country: 'United States', height_cm: 198 }] },
  'widget/team/:toronto-raptors': { team: { name: 'Toronto Raptors', country: 'Canadian' }, squad: [] },
  'widget/team/:partizan': { team: { name: 'Partizan Mozzart Bet Beograd', country: 'Serbia' }, squad: [] },
  'widget/team/:galatasaray-roma': { team: { name: 'Galatasaray MCT Technic', country: 'Spain' }, squad: [] },
  'widget/match/:medical-park-trabzonspor-vs-galatasaray-sk': { match: { home: 'Medical Park Trabzonspor', away: 'Galatasaray MCT Technic', home_score: '80', away_score: '78', status: 'finished', status_text: 'Finished', time: '2026-12-18T16:00:00+00:00', venue: 'Hayri Gür Spor Salonu', venue_city: 'Trabzon', home_slug: 'medical-park-trabzonspor', away_slug: 'galatasaray-sk',
    periods: [{ label: 'Q1', home: 22, away: 23 }, { label: 'Q2', home: 18, away: 13 }, { label: 'Q3', home: 14, away: 23 }, { label: 'Q4', home: 26, away: 19 }],
    stats: [{ label: 'Points', home: '80', away: '78' }, { label: 'Rebounds', home: '30', away: '23' }], box_score: { home: [{ name: 'Shaquille Harrison', pts: 7, reb: 7, ast: 6, min: '32' }], away: [] } } },
  'widget/match/:a-vs-b': { match: { home: 'A', away: 'B', status: 'finished', time: '2025-01-01T16:00:00+00:00', periods: [{ label: 'Q1', home: 1, away: 2 }] } }
};
const seen = [];
globalThis.fetch = async (u) => {
  u = String(u); seen.push(u); const url = new URL(u);
  if (url.hostname === 'www.wikidata.org') {
    const a = url.searchParams.get('action');
    if (a === 'query') { const q = url.searchParams.get('srsearch'); const hit = SEARCH.find(([re]) => re.test(q)); return new Response(JSON.stringify({ query: { search: (hit ? hit[1] : []).map(title => ({ title })) } })); }
    if (a === 'wbsearchentities') return new Response(JSON.stringify({ search: [] }));
    if (a === 'wbgetentities') { const ids = url.searchParams.get('ids').split('|'); return new Response(JSON.stringify({ entities: Object.fromEntries(ids.map(i => [i, ENT[i] || { id: i, missing: '' }])) })); }
  }
  if (/wikipedia\.org\/api\/rest_v1\/page\/summary/.test(u)) return new Response(JSON.stringify({ extract: 'Galatasaray Basketbol, İstanbul merkezli basketbol takımıdır. '.repeat(3), content_urls: { mobile: { page: 'https://tr.m.wikipedia.org/wiki/x' } } }));
  if (/en\.wikipedia\.org\/w\/api\.php/.test(u) && /prop=sections/.test(u) && /Toronto_Raptors/.test(u)) return new Response(JSON.stringify({ parse: { sections: [{ line: 'History', index: '1' }, { line: 'Players', index: '2' }] } }));
  if (/en\.wikipedia\.org\/w\/api\.php/.test(u) && /Toronto_Raptors/.test(u) && /section=0/.test(u)) return new Response(JSON.stringify({ parse: { text: { '*': '<table class="infobox vcard"><tr><th>Conference</th><td>Eastern</td></tr><tr><th class="infobox-label">Championships</th><td class="infobox-data"><b>1</b> (<a>2019</a>)</td></tr><tr><th>Conference titles</th><td>1 (2019)</td></tr><tr><th>Division titles</th><td>7 (2007, 2014, 2015, 2016, 2018, 2019, 2020)</td></tr></table>' } } }));
  if (/en\.wikipedia\.org\/w\/api\.php/.test(u) && /prop=sections/.test(u)) return new Response(JSON.stringify({ parse: { sections: [{ line: 'History', index: '1' }, { line: 'Honours', index: '5' }] } }));
  if (/en\.wikipedia\.org\/w\/api\.php/.test(u) && /section=5/.test(u)) return new Response(JSON.stringify({ parse: { text: { '*': '<h3>Domestic competitions</h3><ul><li><b>Turkish Super League</b><ul><li><b>Winners (5):</b> 1968–69, 1984–85, 1989–90, 2012–13</li><li><b>Runners-up (3):</b> 1970–71</li></ul></li></ul>' } } }));
  if (/sportscore\.com\/api\//.test(u)) { const key = url.pathname.replace('/api/', '') + ':' + url.searchParams.get('slug'); if (SS[key]) return new Response(JSON.stringify(SS[key])); return new Response('{}', { status: 404 }); }
  if (/supabase|sk_provider_stats|persist/.test(u)) return new Response('[]');
  return new Response('{}', { status: 404 });
};
const w = await import(f);
const env = {};
const out = {};
const gs = await w.basketballTeamProfile(env, { slug: 'galatasaray-sk' });
out.gs = { ok: gs.available, qid: gs.qid, venue: gs.venue, coach: gs.coach, founded: gs.founded, city: gs.city, leagues: gs.leagues, squad: gs.squad.length, honours: gs.honours && gs.honours.groups && gs.honours.groups[0].items.map(i => [i.title, i.count]), aboutLang: gs.aboutLang };
out.wrongCountry = (await w.basketballTeamProfile(env, { slug: 'galatasaray-roma' })).available;
const pz = await w.basketballTeamProfile(env, { slug: 'partizan' });
out.ambiguous = { ok: pz.available, msg: /birden fazla/.test(pz.message) };
out.women = (await w.basketballTeamProfile(env, { name: 'Galatasaray W', country: 'Turkey' })).available;
const rm = await w.basketballTeamProfile(env, { name: 'Real Madrid', country: 'Spain' });
out.realMadrid = { ok: rm.available, qid: rm.qid };
out.realMadridB = (await w.basketballTeamProfile(env, { name: 'Real Madrid B', country: 'Spain' })).qid || null;
out.maccabi = (await w.basketballTeamProfile(env, { name: 'Maccabi Tel Aviv', country: 'Israel' })).qid || null;
const tor = await w.basketballTeamProfile(env, { slug: 'toronto-raptors' });
out.toronto = { ok: tor.available, qid: tor.qid, honours: tor.honours && tor.honours.available ? tor.honours.groups[0].items.map(i => [i.title, i.count, i.years.join(',')]) : tor.honours };
out.noCountry = (await w.basketballTeamProfile(env, { name: 'Galatasaray MCT Technic' })).available;
out.score = [w.bbNameScore('Galatasaray MCT Technic', ['Galatasaray Basketball']), w.bbNameScore('Anadolu Efes Istanbul', ['Anadolu Efes S.K.']), w.bbNameScore('Bayern Munchen', ['FC Bayern Munich']), w.bbNameScore('Real Madrid', ['Madrid Basket']), w.bbNameScore('Valencia Basket', ['Valencia Basket Club']), w.bbNameScore('Real Madrid', ['Real Madrid Baloncesto'])];
// Oyuncu: kulüple doğrulama → Q200; kulüp yok, uyruk+boy → Q200 (198 cm) değil Q201 (206 cm)
const p1 = await w.basketballPlayerProfile(env, { name: 'John Smith', teamQid: 'Q100', country: 'United States', height: 198 });
out.p1 = { ok: p1.available, qid: p1.qid, by: p1.verifiedBy, h: p1.heightCm, clubs: p1.clubs.map(x => [x.team, x.from, x.to]), awards: p1.awards.map(a => [a.title, a.years]), pos: p1.positions, born: p1.born };
const p2 = await w.basketballPlayerProfile(env, { name: 'John Smith', country: 'United States', height: 206 });
out.p2 = { ok: p2.available, qid: p2.qid, by: p2.verifiedBy };
out.p3 = (await w.basketballPlayerProfile(env, { name: 'John Smith', country: 'United States', height: 190 })).available;
out.p4 = (await w.basketballPlayerProfile(env, { name: 'John Smith' })).available;
const pj = await w.basketballPlayerProfile(env, { name: 'Pj Dozier', country: 'United States', height: 198 });
out.pj = { ok: pj.available, qid: pj.qid };
out.notBasketball = (await w.basketballPlayerProfile(env, { qid: 'Q202' })).available;
out.search = (await w.wikidataBasketballPlayerSearch('john smith')).map(x => [x.qid, x.name, x.team, x.country]);
const m = await w.basketballMatchDetail(env, { slug: 'medical-park-trabzonspor-vs-galatasaray-sk', home: 'Medical Park Trabzonspor', away: 'Galatasaray MCT Technic', date: '2026-12-18' });
out.match = { ok: m.available, periods: m.periods.map(p => p.label + ':' + p.home + '-' + p.away), stats: m.stats.map(s => s.label), score: [m.home.score, m.away.score], venue: m.venue, top: m.box.home[0].name, status: m.status };
out.otherMatch = (await w.basketballMatchDetail(env, { slug: 'a-vs-b', home: 'A', away: 'B', date: '2026-12-18' })).available;
out.ssCalls = seen.filter(u => /sportscore\.com/.test(u)).every(u => /sport=basketball/.test(u));
out.noAF = !seen.some(u => /api-sports/.test(u));
console.log(JSON.stringify(out));
