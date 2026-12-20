// Madde 8 (20 Ara): ikili rekabet için Wikipedia/Wikidata yedeği. Ağ sahte: Wikidata (arama, wbsearchentities, wbgetentities),
// İngilizce Wikipedia (arama, pageprops, bölüm listesi, revizyon, ham bölüm metni) ve Supabase kalıcı önbellek taklit edilir.
// Tablo metinleri canlı maddelerin (20 Ara 2026) yapısını izler: Intercontinental Derby "Head to head" (bölüm 20),
// El Clásico "Matches summary" (bölüm 12, iki satırlı başlık + RMA/BAR kısaltmaları + boşluk sütunu), Liverpool–Man United
// "Head-to-head" (bölüm 21, maç ve gol sütunu yok), Beşiktaş–Galatasaray "Head-to-head" (bölüm 10; Wikidata'da P1923 yok).
import fs from 'fs'; import os from 'os'; import path from 'path';
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'skh-')); const f = path.join(tmp, 'w.mjs'); fs.copyFileSync(process.argv[2], f);
const J = (b, status = 200) => new Response(JSON.stringify(b), { status, headers: { 'content-type': 'application/json' } });
const fold = s => String(s || '').toLocaleLowerCase('tr').normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/ı/g, 'i').replace(/[^a-z0-9 ]+/g, ' ').replace(/\s+/g, ' ').trim();
const claim = (p, ...ids) => ({ [p]: ids.map(id => ({ mainsnak: { snaktype: 'value', datavalue: { value: { id } } }, rank: 'normal' })) });
const E = {};
const club = (id, en, tr, p31, country, enwiki, aliases = []) => { E[id] = { id, labels: { en: { value: en }, tr: { value: tr } }, aliases: { en: aliases.map(value => ({ value })) }, claims: { ...claim('P31', ...p31), ...claim('P17', country), ...claim('P641', 'Q2736') }, sitelinks: { enwiki: { title: enwiki } } }; };
club('Q6601875', 'Fenerbahçe S.K.', 'Fenerbahçe', ['Q476028'], 'Q43', 'Fenerbahçe S.K. (football)');
club('Q495299', 'Galatasaray S.K.', 'Galatasaray', ['Q476028'], 'Q43', 'Galatasaray S.K. (football)');
club('Q190000', 'Galatasaray Sports Club', 'Galatasaray SK', ['Q847017'], 'Q43', 'Galatasaray S.K.');           // çok branşlı kulüp (tuzak)
club('Q172567', 'Beşiktaş J.K.', 'Beşiktaş', ['Q476028'], 'Q43', 'Beşiktaş J.K.');
club('Q8682', 'Real Madrid CF', 'Real Madrid', ['Q476028'], 'Q29', 'Real Madrid CF');
club('Q7156', 'FC Barcelona', 'FC Barcelona', ['Q103229495', 'Q20639856', 'Q10651067'], 'Q29', 'FC Barcelona');   // canlı: Q476028 değil
club('Q1130849', 'Liverpool F.C.', 'Liverpool FC', ['Q476028'], 'Q145', 'Liverpool F.C.');
club('Q18656', 'Manchester United F.C.', 'Manchester United', ['Q476028', 'Q4830453'], 'Q145', 'Manchester United F.C.');
// Canlı (20 Ara, Wikidata yanıtı): "Manchester United" adıyla aynı ülke ve türde ikinci kayıt Q54818167 = Manchester United W.F.C.
// (kadın takımı; P31 Q476028 + Q28140340 "women's association football team", 29 Wikipedia dili). Erkek kulübü Q18656: 138 dil.
// 138 < 5 × 29 olduğu için dil sayısı eşitlik bozması tek başına yetmiyordu; kadın takımı süzgeci gerekir.
club('Q54818167', 'Manchester United', 'Manchester United W.F.C.', ['Q476028', 'Q28140340'], 'Q145', 'Manchester United W.F.C.');
const LANGS = Array.from({ length: 140 }, (_, i) => 'l' + i);
for (const k of LANGS.slice(0, 137)) E.Q18656.sitelinks[k + 'wiki'] = { title: 'Manchester United F.C.' };   // + enwiki = 138
for (const k of LANGS.slice(0, 28)) E.Q54818167.sitelinks[k + 'wiki'] = { title: 'Manchester United W.F.C.' };   // + enwiki = 29
// Kadın takımı sorgusu: kadın takımı yine bulunabilmeli (süzgeç yalnız erkek takımı adlarında uygulanır).
club('Q99000001', 'Arsenal W.F.C.', 'Arsenal Women', ['Q476028', 'Q28140340'], 'Q145', 'Arsenal W.F.C.');
club('Q1047080', 'Kasımpaşa S.K.', 'Kasımpaşa', ['Q476028'], 'Q43', 'Kasımpaşa S.K.');
club('Q1520420', 'Gaziantep F.K.', 'Gaziantep FK', ['Q476028'], 'Q43', 'Gaziantep F.K.');
// Varsayımsal biçim (test için): üst düzey ülkesi (P17) girilmemiş, ülkesi yalnız merkez konumu (P159) niteleyicisinde olan kulüp kaydı.
delete E.Q1520420.claims.P17; E.Q1520420.claims.P159 = [{ mainsnak: { snaktype: 'value', datavalue: { value: { id: 'Q83286' } } }, rank: 'normal', qualifiers: { P17: [{ snaktype: 'value', datavalue: { value: { id: 'Q43' } } }] } }];
for (const [id, tr] of [['Q43', 'Türkiye'], ['Q29', 'İspanya'], ['Q145', 'Birleşik Krallık']]) E[id] = { id, labels: { tr: { value: tr }, en: { value: tr } }, claims: {} };
const riv = (id, title, p31, teams) => { E[id] = { id, labels: { en: { value: title } }, claims: { ...claim('P31', ...p31), ...claim('P641', 'Q2736'), ...(teams ? claim('P1923', ...teams) : {}) }, sitelinks: { enwiki: { title } } }; };
riv('Q912417', 'The Intercontinental Derby (football)', ['Q3246109'], ['Q6601875', 'Q495299']);
riv('Q484736', 'El Clásico', ['Q3246109', 'Q40434727', 'Q13406554', 'Q63981919'], ['Q8682', 'Q7156']);
riv('Q543576', 'Liverpool F.C.–Manchester United F.C. rivalry', ['Q40434727', 'Q63981919'], ['Q1130849', 'Q18656']);
riv('Q2900591', 'Beşiktaş–Galatasaray rivalry', ['Q40434727'], null);
// Sezon kaydı: iki kulüp P1923'te ama tür rekabet değil (canlı aramada ilk sayfayı dolduran kayıtlar)
E.Q30032467 = { id: 'Q30032467', labels: { en: { value: '2016–17 Süper Lig' } }, claims: { ...claim('P31', 'Q27020041'), ...claim('P1923', 'Q6601875', 'Q495299', 'Q8682', 'Q7156') }, sitelinks: { enwiki: { title: '2016–17 Süper Lig' } } };
const PAGES = {
  'The Intercontinental Derby (football)': { qid: 'Q912417', rev: '2026-12-10T19:22:11Z', sections: ['History', 'Honours', 'Head-to-head ranking in Süper Lig', 'Biggest wins', 'Matches', 'Head to head', 'Biggest wins (5+ goals)'], raw: { 6: `===Head to head===
''As of 26 October 2026, Fenerbahçe leads the head-to-head record.''
{| class="wikitable" style="text-align: center"
!
!Matches
!Wins<br />Fenerbahçe
!Draws
!Wins<br />Galatasaray
!Goals<br />Fenerbahçe
!Goals<br />Galatasaray
|-
|align="left"|[[Süper Lig]]
|139||53||46||40||166||139
|-
|align="left"|[[Turkish Cup]]<ref>TFF</ref>
|27||3||10||14||29||44
|-
|align="left"|[[Turkish Super Cup]]
|8||2||2||4||7||12
|-
!Total Süper Lig & Cup matches
!174!!58!!58!!58!!202!!195
|-
|align="left"|[[Istanbul Football League]]
|82||33||24||25||134||118
|-
|align="left"|[[Prime Minister's Cup (Turkey)|Prime Minister's Cup]]
|3||2||1||0||5||3
|-
!Total official matches
!285!!102!!93!!90!!375!!351
|-
|align="left"|[[Exhibition game#Association football|Exhibition games]]
|122||48||32||42||172||159
|- bgcolor="E9E9E9"
|'''Total'''||'''407'''||'''150'''||'''125'''||'''132'''||'''547'''||'''510'''
|}` } },
  'El Clásico': { qid: 'Q484736', rev: '2026-11-20T01:36:13Z', sections: ['Rivalry', 'History', 'Statistics', 'Matches summary', 'Head-to-head ranking in La Liga (1929–2026)'], raw: { 4: `===Matches summary===
{{Main|List of El Clásico matches}}
{{updated|25 October 2026}}
{| class="wikitable" style="font-size:85%; width: 99%; text-align: center;"
|-
! rowspan="2" |Competition
! rowspan="2" |Matches
! colspan="2" |Wins
! rowspan="2" |Draws
! colspan="2" |Goals
| rowspan="11" style="background:#fff" |
! colspan="2" |Home wins
! colspan="2" |Home draws
! colspan="2" |Away wins
! colspan="2" |Other venue wins
|-
! style="background:#fff" |RMA
! style="background:#a50044;color:#fff" |BAR
! style="background:#fff" |RMA
! style="background:#a50044;color:#fff" |BAR
! style="background:#fff" |RMA
! style="background:#a50044;color:#fff" |BAR
! style="background:#fff" |RMA
! style="background:#a50044;color:#fff" |BAR
! style="background:#fff" |RMA
! style="background:#a50044;color:#fff" |BAR
! style="background:#fff" |RMA
! style="background:#a50044;color:#fff" |BAR
|-
! scope="row" |[[La Liga]]
| 193|| 81|| 77|| 35|| 311|| 313|| 57|| 53|| 15|| 20|| 24|| 24|| 0|| 0
|-
! scope="row" |[[Copa del Rey]]
| 38|| 13|| 17|| 8|| 71|| 71{{efn|One match abandoned.}}|| 5|| 7|| 5|| 3|| 4|| 6|| 4|| 4
|-
! scope="row" |[[UEFA Champions League]]
| 8|| 3|| 2|| 3|| 13|| 10|| 1|| 1|| 2|| 1|| 2|| 1|| 0|| 0
|-
! scope="row" |All competitions
| 265|| 107|| 106|| 52|| 446|| 442|| 69|| 66|| 25|| 27|| 32|| 32|| 6|| 8
|-
! scope="row" |Exhibition games
| 43|| 6|| 25|| 12|| 56|| 106|| 4|| 12|| 5|| 7|| 0|| 6|| 2|| 7
|-
! scope="row" |All matches
| 308|| 113|| 131|| 64|| 502|| 548|| 73|| 78|| 30|| 34|| 32|| 38|| 8|| 15
|}
{{notelist}}` } },
  'Liverpool F.C.–Manchester United F.C. rivalry': { qid: 'Q543576', rev: '2026-11-24T08:59:55Z', sections: ['Inter-city rivals', 'Honours, head to head, and statistics', 'Honours', 'Head-to-head', 'All-time results'], raw: { 4: `===Head-to-head===
{{updated|22 November 2026}}<ref>LFChistory</ref>
The below table demonstrates the competitive results between the two sides (not indicative of titles won).
{| class="wikitable" style="width:95%;text-align:center"
! style="width:25%" |Competition
! style="width:25%" |Liverpool wins
! style="width:25%" |Draws
! style="width:25%" |Manchester United wins
|-
|League||63||53||'''71'''
|-
|FA Cup||4||4||'''11'''
|-
|League Cup||'''3'''||0||2
|-
|Europa League||'''1'''||1||0
|-
|Charity Shield||1||'''3'''||1
|-
|Play-offs||'''1'''||0||0
|-
!Total
!73!!61!!85
|}` } },
  'Beşiktaş–Galatasaray rivalry': { qid: 'Q2900591', rev: '2026-12-01T00:49:10Z', sections: ['History', 'Head-to-head ranking in Süper Lig', 'Statistics', 'Head-to-head', 'Biggest wins (5+ goals)'], raw: { 4: `===Head-to-head===
''As of 30 November 2026''
{| class="wikitable" style="text-align:center"
!Tournament!!Matches!!Wins Beşiktaş!!Draws!!Wins Galatasaray!!Goals Beşiktaş!!Goals Galatasaray
|-
|align="left"|[[Süper Lig]]||137||40||45||52||145||168
|-
|align="left"|[[Turkish Cup]]||15||1||8||6||11||18
|-
|align="left"|[[Turkish Super Cup]]||9||4||1||4||12||10
|- bgcolor="E9E9E9"
|'''Total Süper Lig & Cup'''||'''161'''||'''45'''||'''54'''||'''62'''||'''168'''||'''196'''
|-
|align="left"|[[Istanbul Football League]]||62||29||11||22||119||103
|- bgcolor="E9E9E9"
|'''Total official matches'''||'''251'''||'''83'''||'''74'''||'''94'''||'''326'''||'''344'''
|-
|align="left"|Friendly / Other||107||30||40||37||143||165
|- bgcolor="E9E9E9"
|'''Total'''||'''361'''||'''116'''||'''116'''||'''129'''||'''473'''||'''502'''
|}`, 3: 'Statistics intro (bu bölüm okunmamalı)' } }
};
const calls = []; const store = new Map(); let wikiDown = false;
globalThis.fetch = async (u, init) => {
  const s = String(u && u.url || u); const url = new URL(s); const P = url.searchParams; calls.push(s);
  if (/rest\/v1\/rpc\/sk_cache_get/.test(s)) { const b = JSON.parse(init && init.body || '{}'); const v = store.get(b.p_key); return J(v ? { body: v, expires_at: new Date(Date.now() + 86400e3).toISOString(), updated_at: new Date().toISOString() } : null); }
  if (/rest\/v1\/rpc\/sk_cache_put/.test(s)) { const b = JSON.parse(init && init.body || '{}'); store.set(b.p_key, b.p_body); return J(null); }
  if (/rest\/v1\//.test(s)) return J([]);
  if ((/wikipedia\.org|wikidata\.org/.test(s)) && wikiDown) return new Response('busy', { status: 503 });
  if (url.hostname === 'www.wikidata.org') {
    const action = P.get('action');
    if (action === 'wbsearchentities') { const q = fold(P.get('search')); return J({ search: Object.values(E).filter(e => e.claims.P17 && [e.labels.en.value, e.labels.tr && e.labels.tr.value].some(l => fold(l).includes(q) || q.includes(fold(l)))).map(e => ({ id: e.id })) }); }
    if (action === 'wbgetentities') {   // canlı API gibi: sitefilter verilirse yalnız o sitelerin bağlantıları döner
      const sf = P.get('sitefilter'); const keep = sf ? new Set(sf.split('|')) : null;
      return J({ entities: Object.fromEntries(P.get('ids').split('|').filter(id => E[id]).map(id => [id, keep && E[id].sitelinks ? { ...E[id], sitelinks: Object.fromEntries(Object.entries(E[id].sitelinks).filter(([k]) => keep.has(k))) } : E[id]])) });
    }
    if (action === 'query') {
      const q = P.get('srsearch'); const lim = Number(P.get('srlimit') || 10);
      const has = [...q.matchAll(/haswbstatement:([^\s]+)/g)].map(m => m[1].split('|').map(x => x.split('=')));
      const text = fold(q.replace(/haswbstatement:\S+/g, ''));
      const hit = Object.values(E).filter(e => has.every(alts => alts.some(([p, v]) => (e.claims[p] || []).some(c => c.mainsnak.datavalue.value.id === v)))
        && (!text || [e.labels.en.value, e.labels.tr && e.labels.tr.value].some(l => fold(l).includes(text) || text.includes(fold(l)))));
      hit.sort((a, b) => (b.id === 'Q30032467') - (a.id === 'Q30032467'));       // sezon kaydı önce gelir (canlı sıralama)
      return J({ query: { search: hit.slice(0, lim).map(e => ({ title: e.id })) } });
    }
  }
  if (url.hostname === 'en.wikipedia.org') {
    if (url.pathname === '/w/index.php' && P.get('action') === 'raw') { const pg = PAGES[P.get('title').replace(/_/g, ' ')]; const t = pg && pg.raw[P.get('section')]; return t ? new Response(t, { status: 200 }) : new Response('', { status: 404 }); }
    const action = P.get('action');
    if (action === 'parse') { const pg = PAGES[P.get('page').replace(/_/g, ' ')]; return J(pg ? { parse: { title: P.get('page'), sections: pg.sections.map((line, i) => ({ index: String(i + 1), line, anchor: line.replace(/ /g, '_') })) } } : { error: { code: 'missingtitle' } }); }
    if (action === 'query' && P.get('list') === 'search') {
      const q = fold(P.get('srsearch')); const out = Object.keys(PAGES).filter(t => { const ft = fold(t); return q.split(' ').filter(w => w.length > 3 && w !== 'rivalry').every(w => ft.includes(w.slice(0, 5))); });
      return J({ query: { search: out.map(title => ({ title })).concat([{ title: 'Galatasaray S.K. (football)' }]) } });
    }
    if (action === 'query' && P.get('prop') === 'pageprops') { const pages = {}; for (const t of P.get('titles').split('|')) { const pg = PAGES[t]; const c = Object.values(E).find(e => e.sitelinks && e.sitelinks.enwiki && e.sitelinks.enwiki.title === t); pages[t] = { title: t, pageprops: { wikibase_item: pg ? pg.qid : c ? c.id : '' } }; } return J({ query: { pages } }); }
    if (action === 'query' && P.get('prop') === 'revisions') { const t = P.get('titles'); const pg = PAGES[t]; return J({ query: { pages: { 1: { title: t, revisions: pg ? [{ timestamp: pg.rev, revid: 123 }] : [] } } } }); }
  }
  return J({});
};
const w = (await import(f)).default;
const env = { SUPABASE_URL: 'https://x.supabase.co', SUPABASE_SERVICE_ROLE_KEY: 'k', SKORHANE_KV: { async get() { return null; }, async put() {} } };
const pending = []; const ctx = { waitUntil(p) { pending.push(p); }, passThroughOnException() {} };
const get = async qs => { const r = await w.fetch(new Request('https://w.dev/h2h-wiki?' + qs), env, ctx); const b = await r.json(); await Promise.allSettled(pending.splice(0)); return { ...b, _cc: r.headers.get('Cache-Control') }; };
const pick = b => ({ available: b.available, reason: b.reason || '', title: b.title || '', section: b.section || '', asOf: b.asOf || '', lastEdited: b.lastEdited || '', validation: b.validation || '', url: b.url || '',
  total: b.total, official: b.official, comps: (b.competitions || []).map(r => [r.label, r.played, r.homeWins, r.draws, r.awayWins, r.homeGoals, r.awayGoals]), message: b.message || '', cc: b._cc });
const out = {};
const wikiCalls = () => calls.filter(c => /wikipedia|wikidata/.test(c)).length;
out.fbgs = pick(await get('home=Fenerbahce&away=Galatasaray&code=tur.1'));
out.rawRead = calls.filter(c => /action=raw/.test(c)).map(c => new URL(c).searchParams.get('section'));
let before = wikiCalls();
out.gsfb = pick(await get('home=Galatasaray&away=Fenerbah%C3%A7e&code=tur.1'));     // ters sıra: taraflar çevrilir, ağ yok
out.gsfbNetwork = wikiCalls() - before;
out.bjkgs = pick(await get('home=Besiktas&away=Galatasaray&code=tur.1'));
out.bjkRaw = calls.filter(c => /action=raw/.test(c) && /Be%C5%9Fikta%C5%9F/.test(c)).map(c => new URL(c).searchParams.get('section'));
out.rmbar = pick(await get('home=Real%20Madrid&away=Barcelona&code=esp.1'));
out.mulfc = pick(await get('home=Manchester%20United&away=Liverpool&code=eng.1'));
out.small = pick(await get('home=Kasimpasa&away=Gaziantep%20FK&code=tur.1'));
// Kadın takımı adıyla aranırsa kadın takımı kaydı bulunur (erkek kulübü süzgeci onu dışlamaz); rekabet maddesi yok.
{ const b = await get('home=Arsenal%20Women&away=Liverpool&code=eng.1'); out.arsW = { available: b.available, reason: b.reason || '', home: b.teams && b.teams.home || '' }; }
{ const b = await get('home=Manchester%20United%20W.F.C.&away=Liverpool&code=eng.1'); out.muW = { available: b.available, reason: b.reason || '', home: b.teams && b.teams.home || '' }; }
out.unknown = pick(await get('home=Uydurma%20Spor&away=Galatasaray&code=tur.1'));
out.bad = await w.fetch(new Request('https://w.dev/h2h-wiki?home=Galatasaray'), env, ctx).then(r => r.status);
// Wikipedia geçici olarak yanıt vermezse: doğru veri yoksa uydurulmaz, kısa önbellek; önceki doğru kayıt varsa ezilmez.
wikiDown = true;
const w2 = (await import(f + '?2')).default;
const r2 = await w2.fetch(new Request('https://w.dev/h2h-wiki?home=Real%20Madrid&away=Barcelona&code=esp.1'), env, ctx); out.downKnown = pick({ ...(await r2.json()), _cc: r2.headers.get('Cache-Control') });
const r3 = await w2.fetch(new Request('https://w.dev/h2h-wiki?home=Trabzonspor&away=Rizespor&code=tur.1'), env, ctx); out.downNew = pick({ ...(await r3.json()), _cc: r3.headers.get('Cache-Control') });
await Promise.allSettled(pending.splice(0));
out.persistKeys = [...store.keys()].filter(k => /^h2h-wiki:|^wd-club:/.test(k)).sort();
console.log(JSON.stringify(out));
