// Madde 17 (25 Ara): oyuncu merkezi. Worker'ın gerçek kodu; kadrolar, ESPN, Wikidata ve Wikipedia yanıtları burada kurulan küçük bir dünyadan gelir. Ağ yok.
// Her oyuncu bir kimlik kuralını sınar: kimin eşleşmesi, kimin eşleşmemesi gerektiği dünya kurulurken yazılır, Worker'ın kodundan okunmaz.
import { DatabaseSync } from 'node:sqlite';
import fs from 'fs'; import os from 'os'; import path from 'path';
const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'skpl-')), file = path.join(dir, 'w.mjs');
// Arama dizininin günlük adımı burada kapalıdır (find_book.mjs ayrıca sınar); açık kalsa bu testin istek ve yazma sayıları karışırdı.
fs.writeFileSync(file, fs.readFileSync(process.argv[2], 'utf8').replace('async function sxStep(hub, env, now) {', '$& hub.sxNext = 9e15; return 0;') + '\nexport const __t = { stCodes, boardAsk, PL_OBJ, AR_OBJ, PL_KEEP, MEM, quotaCount, playerMatchMerge, arLk, pitchFillRoleMap, atNation, plSameClub, plClubKeys };\n');
process.on('exit', () => fs.rmSync(dir, { recursive: true, force: true }));
const J = (b, s = 200, h = {}) => new Response(typeof b === 'string' ? b : JSON.stringify(b), { status: s, headers: { 'content-type': 'application/json', ...h } });
const RealDate = Date, T0 = RealDate.parse('2026-12-25T10:00:00Z'), started = RealDate.now(); let shift = 0;
globalThis.Date = class extends RealDate { constructor(...a) { if (a.length) super(...a); else super(T0 + RealDate.now() - started + shift); } static now() { return T0 + RealDate.now() - started + shift; } };
// ---------- Dünya ----------
// Depodaki kadrolar: lig → { kulüp: [ad, [[kimlik, ad, forma no, mevki, maç, son maç, fotoğraf, [aktarılmış kimlik, doğum]?], …]] }
const LOGO = 'a'.repeat(64), PH = 'b'.repeat(64);
const SQ = {
  'tur.1': {
    t_gs: ['Galatasaray', [
      ['p_kadro', 'Mauro Icardi', 9, 'CF', 14, '2026-12-19', PH], // kulüp maddesinin kadrosunda + ESPN doğum tarihi aynı
      ['p_gun', 'Ilkay Gundogan', 20, 'CM', 15, '2026-12-19', ''], // ad kadroda yok; doğum günüyle bulunur
      ['p_saat', 'Leroy Sane', 10, 'LW', 13, '2026-12-19', ''], // ESPN'in tarihi saat dilimi yüzünden bir gün kaymış
      ['p_ters', 'Zak Jules', 5, 'CB', 7, '2026-12-12', ''], // gün ile ay yer değiştirmiş; kulüp de tutuyor
      ['p_farkli', 'Ali Kol', 66, 'CB', 2, '2026-10-01', ''], // kadrodaki bağlantı aynı adlı eski futbolcuya gidiyor: doğum tarihi tutmaz
      ['p_cift', 'Cift Kayit', 17, 'RB', 4, '2026-11-01', ''], // Wikidata'da aynı kişi iki kez
      ['p_kiralik', 'Kiralik Giden', 30, 'GK', 1, '2026-08-20', ''], // yalnız "Out on loan" listesinde
      ['p_aktar', 'Aktarilan Oyuncu', 7, 'RW', 9, '2026-12-19', '', ['777', '1999-03-03']], // ESPN'de yok; aktarılmış kayıtta doğum tarihi var
    ]],
    t_ka: ['Kasimpasa', [
      ['p_adas', 'Emre Can', 8, 'CM', 12, '2026-12-19', ''], // iki adaş futbolcu; yalnız biri bu kulüpte
      ['p_iki', 'Ahmet Yılmaz', 11, 'LW', 10, '2026-12-19', ''], // iki adaş, ikisinin de bu kulüpte kaydı var: seçim yapılmaz
      ['p_yok', 'Hiç Bulunmayan', 21, 'CB', 3, '2026-12-19', ''],
      ['p_baska', 'Serdar Gürler', 7, 'RW', 16, '2026-12-19', ''], // aynı adlı oyuncunun kulübü başka
      ['p_uyruk', 'Carlos Silva', 4, 'CB', 9, '2026-12-19', ''], // kulüp tutuyor ama uyruğu başka: geri alınır
      ['p_wd', 'Maddesiz Oyuncu', 14, 'DM', 9, '2026-12-19', ''], // Wikipedia maddesi yok; Wikidata'da kulüpleri var
      ['p_giden', 'Žan Žužek', 6, 'CB', 11, '2026-09-20', ''], // sezon içinde ayrıldı: maddede kulüp satırı kapanmış
    ]],
    t_ye: ['Yeni Kulup', [['p_y1', 'Birinci Oyuncu', 1, 'GK', 9, '2026-12-19', ''], ['p_y2', 'Ikinci Oyuncu', 2, 'RB', 9, '2026-12-19', ''], ['p_y3', 'Ucuncu Oyuncu', 3, 'LB', 9, '2026-12-19', '']]],
  },
  'eng.1': {
    t_ar: ['Arsenal', [['p_tasinan', 'Transfer Oyuncu', 23, 'CM', 3, '2026-08-30', ''], ['p_saka', 'Bukayo Saka', 7, 'RW', 17, '2026-12-20', PH], ['p_rice', 'Declan Rice', 41, 'CM', 17, '2026-12-20', ''], ['p_raya', 'David Raya', 1, 'GK', 17, '2026-12-20', '']]],
    t_fo: ['Nottingham Forest', [['p_tasinan', 'Transfer Oyuncu', 40, 'CM', 11, '2026-12-20', '']]],
  },
  'uefa.champions': { t_ar: ['Arsenal', [['p_saka', 'Bukayo Saka', 7, 'RW', 6, '2026-12-09', PH]]], t_gs: ['Galatasaray', []] },
  'fifa.world': { t_tur: ['Turkiye', [['p_milli', 'Millî Oyuncu', 24, 'CF', 3, '2026-07-01', ''], ['p_kadro', 'Mauro Icardi', 9, 'CF', 1, '2026-07-01', PH]]] },
};
const BOOK = { 'tur.1': [{ n: 'Galatasaray', l: 'Galatasaray S.K. (football)', e: '432', p: 't_gs', g: LOGO }, { n: 'Kasımpaşa', l: 'Kasımpaşa S.K.', e: '', p: '', g: '' }], 'eng.1': [{ n: 'Arsenal', l: 'Arsenal F.C.', e: '359', p: 't_ar', g: LOGO }, { n: 'Nottingham Forest', l: 'Nottingham Forest F.C.', e: '393', p: 't_fo', g: LOGO }] };
const ESPN = { 432: [['Mauro Icardi', '1993-02-19T08:00Z', 71, 'Argentina', '9', 'F'], ['İlkay Gündoğan', '1990-10-24T07:00Z', 71, 'Germany', '20', 'M'], ['Leroy Sané', '1996-01-10T23:00Z', 72, 'Germany', '10', 'F'], ['Zak Jules', '1997-02-07T08:00Z', 75, 'Scotland', '5', 'D'], ['Ali Kol', '2005-04-04T07:00Z', 74, 'Turkey', '66', 'D'], ['Çift Kayıt', '2001-01-01T08:00Z', 70, 'Türkiye', '17', 'D']], 359: [['Bukayo Saka', '2001-09-05T07:00Z', 70, 'England', '7', 'F']], 393: [['Transfer Oyuncu', '2000-02-02T08:00Z', 70, 'Curacao', '40', 'M']] };
const player = (no, nat, pos, name, more = '') => `{{Fs player|no=${no}|nat=${nat}|pos=${pos}|name=${name}${more}}}`;
const box = ({ n, b, bp = '[[Istanbul]], Turkey', cc = '', C = [], N = [], Y = [], h = '1.80 m', im = '' }) => `{{Infobox football biography\n| name = ${n}\n| image = ${im}\n${b ? `| birth_date = {{birth date and age|${b.split('-').map(Number).join('|')}|df=y}}\n` : ''}| birth_place = ${bp}\n| height = ${h}\n| position = [[Forward (association football)|Forward]]\n| current_club = ${cc}\n${Y.map(([a, t], i) => `| youthyears${i + 1} = ${a}\n| youthclubs${i + 1} = ${t}\n`).join('')}${C.map(([a, t, m, g], i) => `| years${i + 1} = ${a}\n| clubs${i + 1} = ${t}\n| caps${i + 1} = ${m}\n| goals${i + 1} = ${g}\n`).join('')}${N.map(([a, t, m, g], i) => `| nationalyears${i + 1} = ${a}\n| nationalteam${i + 1} = ${t}\n| nationalcaps${i + 1} = ${m}\n| nationalgoals${i + 1} = ${g}\n`).join('')}| club-update = 20 December 2026\n| nationalteam-update = 18 November 2026\n}}\n'''${n}''' is a professional footballer.\n`;
const GS = '[[Galatasaray S.K. (football)|Galatasaray]]', KA = '[[Kasımpaşa S.K.|Kasımpaşa]]', PAGES = {
  'Galatasaray S.K. (football)': { q: 'Q1', text: `{{Infobox football club}}\n==Players==\n===Current squad===\n{{Fs start}}\n${player(9, 'ARG', 'FW', '[[Mauro Icardi]]')}\n${player(5, 'SCO', 'DF', '[[Zak Jules]]')}\n${player(66, 'TUR', 'DF', '[[Ali Kol]]')}\n${player(10, 'GER', 'FW', '[[Leroy Sané]]')}\n{{Fs end}}\n===Out on loan===\n{{Fs start}}\n${player(30, 'TUR', 'GK', '[[Kiralik Giden]]', '|other=at [[Eyüpspor]]')}\n{{Fs end}}\n` },
  'Kasımpaşa S.K.': { q: 'Q2', text: 'Bu maddede kadro listesi yok.\n==History==\n' },
  'Yeni Kulüp F.K.': { q: 'Q3', text: `==Current squad==\n{{Fs start}}\n${player(1, 'TUR', 'GK', '[[Birinci Oyuncu]]')}\n${player(2, 'TUR', 'DF', '[[İkinci Oyuncu]]')}\n${player(3, 'TUR', 'DF', 'Üçüncü Oyuncu')}\n{{Fs end}}\n` },
  'Yeni Kulüp (Ankara)': { q: 'Q4', text: `==Current squad==\n{{Fs start}}\n${player(1, 'TUR', 'GK', '[[Bambaşka Biri]]')}\n${player(9, 'TUR', 'FW', '[[Başka Futbolcu]]')}\n{{Fs end}}\n` },
  'Arsenal F.C.': { q: 'Q5', text: `==Players==\n===First-team squad===\n{{Fs start}}\n${player(7, 'ENG', 'FW', '[[Bukayo Saka]]')}\n${player(41, 'ENG', 'MF', '[[Declan Rice]]')}\n${player(1, 'ESP', 'GK', '[[David Raya]]')}\n{{Fs end}}\n` }, 'Nottingham Forest F.C.': { q: 'Q6', text: `==Players==\n===First-team squad===\n{{Fs start}}\n${player(40, 'CUW', 'MF', '[[Transfer Oyuncu]]')}\n{{Fs end}}\n` },
  '2026 FIFA World Cup squads': { q: 'Q7', text: `==Group D==\n===Turkey===\n{{nat fs g start}}\n{{nat fs g player|no=24|pos=FW|name=[[Millî Oyuncu]]|age={{birth date and age2|2026|6|11|1998|8|8}}|caps=5|goals=1|club=[[Al-Hilal SFC|Al Hilal]]|clubnat=KSA}}\n{{nat fs end}}\n===Paraguay===\n{{nat fs g player|no=24|pos=FW|name=[[Milli Oyuncu (Paraguayan footballer)]]|age={{birth date and age2|2026|6|11|1990|1|1}}|caps=5|goals=1}}\n` },
  'Mauro Icardi': { q: 'Q100', text: box({ n: 'Mauro Icardi', b: '1993-02-19', bp: '[[Rosario, Santa Fe|Rosario]], Argentina', cc: GS, im: 'Icardi 2025.jpg', Y: [['2002–2008', '[[UD Vecindario|Vecindario]]'], ['2008–2011', '[[FC Barcelona Atlètic|Barcelona]]']], C: [['2011–2013', '[[UC Sampdoria|Sampdoria]]', 33, 11], ['2013–2020', '[[Inter Milan]]', 188, 111], ['2019–2020', '→ [[Paris Saint-Germain F.C.|Paris Saint-Germain]] (loan)', 20, 12], ['2020–2023', '[[Paris Saint-Germain F.C.|Paris Saint-Germain]]', 44, 11], ['2022–2023', '→ [[Galatasaray S.K. (football)|Galatasaray]] (loan)', 24, 22], ['2023–', GS, 80, 0]], N: [['2013–2018', '[[Argentina national football team|Argentina]]', 8, 1]] }) + '==Career statistics==\n===Club===\n{{updated|20 December 2026}}\n{| class="wikitable"\n! rowspan="2" | Club !! rowspan="2" | Season !! colspan="3" | League !! colspan="2" | Cup !! colspan="2" | Total\n|-\n! Division !! Apps !! Goals !! Apps !! Goals !! Apps !! Goals\n|-\n| [[UC Sampdoria|Sampdoria]] || [[2012–13 UC Sampdoria season|2012–13]] || [[2012–13 Serie A|Serie A]] || 31 || 10 || 0 || 0 || 31 || 10\n|-\n| rowspan="2" | [[Inter Milan]] || [[2013–14 Inter Milan season|2013–14]] || rowspan="2" | [[Serie A]] || 22 || 9 || 1 || — || 23 || 9\n|-\n| [[2014–15 Inter Milan season|2014–15]] || 36 || 22 || 1 || 1 || 37 || 23\n|}\n==Honours==\n\'\'\'Paris Saint-Germain\'\'\'\n* [[Ligue 1]]: [[2019–20 Ligue 1|2019–20]], [[2021–22 Ligue 1|2021–22]]\n\'\'\'Galatasaray\'\'\'\n* [[Süper Lig]]: [[2022–23 Süper Lig|2022–23]]\n\'\'\'Individual\'\'\'\n* [[Capocannoniere]]: 2014–15\n' },
  'İlkay Gündoğan': { q: 'Q101', text: box({ n: 'İlkay Gündoğan', b: '1990-10-24', bp: '[[Gelsenkirchen]], Germany', cc: GS, C: [['2011–2016', '[[Borussia Dortmund]]', 105, 10], ['2025–', GS, 30, 2]], N: [['2011–2024', '[[Germany national football team|Germany]]', 82, 19]] }) },
  'Leroy Sané': { q: 'Q102', text: box({ n: 'Leroy Sané', b: '1996-01-11', bp: '[[Essen]], Germany', cc: GS, C: [['2025–', GS, 40, 12]] }) },
  'Zak Jules': { q: 'Q103', text: box({ n: 'Zak Jules', b: '1997-07-02', bp: '[[Islington]], England', cc: GS, C: [['2026–', GS, 7, 0]] }) },
  'Ali Kol': { q: 'Q104', text: box({ n: 'Ali Kol', b: '1981-05-05', cc: '', C: [['2000–2010', '[[Antalyaspor]]', 90, 4]] }) },
  'Çift Kayıt': { q: 'Q105', text: box({ n: 'Çift Kayıt', b: '2001-01-01', cc: GS, C: [['2024–', GS, 9, 0]] }) },
  'Aktarılan Oyuncu': { q: 'Q107', text: box({ n: 'Aktarılan Oyuncu', b: '1999-03-03', cc: GS, C: [['2026–', GS, 9, 1]] }) },
  'Emre Can': { q: 'Q110', text: box({ n: 'Emre Can', b: '1994-01-12', cc: '[[Borussia Dortmund]]', C: [['2020–', '[[Borussia Dortmund]]', 150, 10]], N: [['2015–', '[[Germany national football team|Germany]]', 48, 1]] }) },
  'Emre Can (footballer, born 1999)': { q: 'Q111', text: box({ n: 'Emre Can', b: '1999-06-06', cc: KA, C: [['2019–2024', '[[Bursaspor]]', 60, 2], ['2024–', KA, 40, 3]] }) },
  'Ahmet Yılmaz (footballer, born 1998)': { q: 'Q112', text: box({ n: 'Ahmet Yılmaz', b: '1998-01-01', cc: KA, C: [['2024–', KA, 10, 1]] }) }, 'Ahmet Yılmaz (footballer, born 2001)': { q: 'Q113', text: box({ n: 'Ahmet Yılmaz', b: '2001-01-02', cc: KA, C: [['2025–', KA, 10, 1]] }) },
  'Serdar Gürler': { q: 'Q114', text: box({ n: 'Serdar Gürler', b: '1991-09-14', cc: '[[Çorum F.K.]]', C: [['2025–', '[[Çorum F.K.]]', 40, 9]] }) },
  'Carlos Silva (footballer)': { q: 'Q115', text: box({ n: 'Carlos Silva', b: '1997-03-03', bp: '[[Porto]], Portugal', cc: KA, C: [['2025–', KA, 20, 1]], N: [['2016', '[[Portugal national under-19 football team|Portugal U19]]', 3, 0]] }) },
  'Žan Žužek': { q: 'Q116', text: box({ n: 'Žan Žužek', b: '1997-01-26', bp: '[[Ljubljana]], Slovenia', cc: '[[NK Celje|Celje]]', C: [['2024–2026', KA, 70, 3], ['2026–', '[[NK Celje|Celje]]', 1, 0]] }) },
  'Birinci Oyuncu': { q: 'Q120', text: box({ n: 'Birinci Oyuncu', b: '2000-01-01', cc: '[[Yeni Kulüp F.K.|Yeni Kulüp]]', C: [['2024–', '[[Yeni Kulüp F.K.|Yeni Kulüp]]', 9, 0]] }) }, 'İkinci Oyuncu': { q: 'Q121', text: box({ n: 'İkinci Oyuncu', b: '2001-01-05', cc: '[[Yeni Kulüp F.K.|Yeni Kulüp]]', C: [['2024–', '[[Yeni Kulüp F.K.|Yeni Kulüp]]', 9, 0]] }) },
  'Bukayo Saka': { q: 'Q130', text: box({ n: 'Bukayo Saka', b: '2001-09-05', bp: '[[Ealing]], England', cc: '[[Arsenal F.C.|Arsenal]]', C: [['2018–', '[[Arsenal F.C.|Arsenal]]', 250, 60]], N: [['2020–', '[[England national football team|England]]', 50, 12]] }) },
  'Declan Rice': { q: 'Q132', text: box({ n: 'Declan Rice', b: '1999-01-14', bp: '[[London]], England', cc: '[[Arsenal F.C.|Arsenal]]', C: [['2023–', '[[Arsenal F.C.|Arsenal]]', 120, 15]] }) }, 'David Raya': { q: 'Q133', text: box({ n: 'David Raya', b: '1995-09-15', bp: '[[Barcelona]], Spain', cc: '[[Arsenal F.C.|Arsenal]]', C: [['2024–', '[[Arsenal F.C.|Arsenal]]', 100, 0]] }) },
  'Transfer Oyuncu': { q: 'Q131', text: box({ n: 'Transfer Oyuncu', b: '2000-02-02', bp: '[[Willemstad]], Curaçao', cc: '[[Nottingham Forest F.C.|Nottingham Forest]]', C: [['2024–2026', '[[Arsenal F.C.|Arsenal]]', 12, 0], ['2026–', '[[Nottingham Forest F.C.|Nottingham Forest]]', 11, 1]] }) },
  'Millî Oyuncu': { q: 'Q140', text: box({ n: 'Millî Oyuncu', b: '1998-08-08', cc: '[[Al-Hilal SFC|Al Hilal]]', C: [['2025–', '[[Al-Hilal SFC|Al Hilal]]', 20, 9]], N: [['2020–', '[[Turkey national football team|Turkey]]', 5, 1]] }) },
  'Eski Yıldız': { q: 'Q150', text: box({ n: 'Eski Yıldız', b: '1980-05-05', C: [['1998–2010', '[[Bursaspor]]', 200, 40]] }) },
};
// Wikidata: [kimlik, doğum, İngilizce madde, Türkçe madde, fotoğraf, adlar, kulüpler (madde yoksa) [[kulüp, başlangıç, bitiş, maç, gol, kiralık]], ayak]
const WD = [['Q100', '1993-02-19', 'Mauro Icardi', 'Mauro Icardi', 'Icardi 2025.jpg', ['Mauro Icardi'], [], 'R'], ['Q101', '1990-10-24', 'İlkay Gündoğan', '', 'Gundogan.jpg', ['İlkay Gündoğan'], [], 'R'], ['Q9101', '1990-10-24', 'Danilo Pereira X', '', '', ['Danilo Pereira X']], ['Q105', '2001-01-01', 'Çift Kayıt', '', '', ['Çift Kayıt']], ['Q9105', '2001-01-01', '', '', '', ['Çift Kayıt']], ['Q107', '1999-03-03', 'Aktarılan Oyuncu', '', '', ['Aktarılan Oyuncu', 'Aktarilan Oyuncu']],
  ['Q110', '1994-01-12', 'Emre Can', '', '', ['Emre Can']], ['Q111', '1999-06-06', 'Emre Can (footballer, born 1999)', '', '', ['Emre Can']], ['Q112', '1998-01-01', 'Ahmet Yılmaz (footballer, born 1998)', '', '', ['Ahmet Yılmaz']], ['Q113', '2001-01-02', 'Ahmet Yılmaz (footballer, born 2001)', '', '', ['Ahmet Yılmaz']], ['Q114', '1991-09-14', 'Serdar Gürler', '', '', ['Serdar Gürler']], ['Q115', '1997-03-03', 'Carlos Silva (footballer)', '', '', ['Carlos Silva']], ['Q117', '1996-06-06', '', '', 'Maddesiz.jpg', ['Maddesiz Oyuncu'], [['Bursaspor', '2015', '2019', '30', '2'], ['Kasımpaşa S.K.', '2022', '', '55', '1'], ['Eyüpspor', '2020', '', '', '', 'Q2914547'], ['Türkiye national under-19 football team', '2014', '2015', '4', '0']], 'L'], ['Q116', '1997-01-26', 'Žan Žužek', '', '', ['Žan Žužek']], ['Q150', '1980-05-05', 'Eski Yıldız', '', 'Eski.jpg', ['Eski Yıldız']], ['Q151', '1980-05-05', '', '', '', ['Bambaşka Ad']]];
const CLUBS = { 'Yeni Kulup': ['Yeni Kulüp F.K.', 'Yeni Kulüp (Ankara)', 'Yeni Kulüp (women)'] };
const PITCH = { p_uyruk: ['BRA', 2], p_wd: ['TUR', 3], p_giden: ['SVN', 2], p_yok: ['TUR', 2, 'c'.repeat(64)], p_adas: ['TUR', 3], p_404: null };
// ---------- Ağ ----------
const net = { espn: [], wd: [], wp: [], pa: [], other: [] }, fail = { wd: false, wp: 0 }, clear = () => { for (const k in net) net[k].length = 0; }, iri = q => 'http://www.wikidata.org/entity/' + q, cv = v => /[",\n]/.test(v) ? '"' + String(v).replace(/"/g, '""') + '"' : String(v), csv = (h, rows) => [h, ...rows.map(r => r.map(cv).join(','))].join('\r\n') + '\r\n', im = f => f ? 'http://commons.wikimedia.org/wiki/Special:FilePath/' + encodeURIComponent(f) : '';
const FOOT = { R: 'Q1843233', L: 'Q2183543' }, valued = (q, re) => [...q.matchAll(re)].map(m => m[1]);
globalThis.fetch = async (url, init) => {
  const u = new URL(String(url && url.url || url)), body = String(init && init.body || '');
  if (u.hostname === 'site.api.espn.com') { net.espn.push(u.pathname); const id = /teams\/(\d+)\/roster/.exec(u.pathname); return ESPN[id && id[1]] ? J({ athletes: ESPN[id[1]].map(([n, b, h, c, no, p], i) => ({ id: id[1] + '0' + i, displayName: n, fullName: n, dateOfBirth: b, height: h, citizenship: c, jersey: no, position: { abbreviation: p } })) }) : J({}, 404); }
  if (u.hostname === 'query.wikidata.org') {
    const q = new URLSearchParams(body).get('query') || ''; net.wd.push(q.slice(0, 60)); if (fail.wd) return J('busy', 502); const has = l => WD.filter(w => l.includes(w[0]));
    if (/VALUES \?d \{/.test(q)) { if (/timePrecision 11/.test(q)) return J(csv('q,d,e,t,i,n', [])); const d = valued(q, /"(\d{4}-\d\d-\d\d)T/g); return J(csv('q,d,e,t,i,n', WD.filter(w => d.includes(w[1])).map(w => [w[0], w[1] + 'T00:00:00Z', w[2], w[3], im(w[4]), w[5].join('|')]))); }
    if (/wd:Q476028/.test(q)) { const n = new Set(valued(q, /\(("(?:[^"\\]|\\.)*")/g).map(x => JSON.parse(x))); return J(csv('x,en', Object.entries(CLUBS).filter(([k]) => n.has(k)).flatMap(([k, l]) => l.map(t => [k, t])))); }
    if (/VALUES \(\?x \?l\)/.test(q)) { const n = new Set(valued(q, /\(("(?:[^"\\]|\\.)*")/g).map(x => JSON.parse(x))); return J(csv('x,q,b,e,t,i', [...n].flatMap(x => WD.filter(w => w[5].includes(x)).map(w => [x, w[0], w[1] + 'T00:00:00Z', w[2], w[3], im(w[4])])))); }
    const ids = valued(q, /wd:(Q\d+)/g); if (/P8006/.test(q)) return J(csv('q,ft,h,i,e,t', has(ids).map(w => [w[0], w[7] ? iri(FOOT[w[7]]) : '', w[0] === 'Q117' ? '1.87' : '', im(w[4]), w[2], w[3]])));
    if (/p:P54/.test(q)) return J(csv('q,cq,n,a,b,m,g,k', has(ids).flatMap(w => (w[6] || []).map((c, i) => [w[0], 'Q5' + i, c[0], c[1] ? c[1] + '-01-01T00:00:00Z' : '', c[2] ? c[2] + '-01-01T00:00:00Z' : '', c[3] ?? '', c[4] ?? '', c[5] || '']))));
    return J(csv('x', []));
  }
  if (/wikipedia\.org$/.test(u.hostname)) {
    const p = new URLSearchParams(body || u.search), titles = (p.get('titles') || '').split('|').filter(Boolean), lead = p.get('rvsection') === '0'; net.wp.push([u.hostname.slice(0, 2), lead ? 'giriş' : 'madde', titles.length]); if (fail.wp) return J('Too Many Requests', fail.wp, { 'Retry-After': '120' });
    if (p.get('action') === 'parse') return u.hostname.startsWith('en') && p.get('page') === 'Mauro_Icardi' ? J({ parse: p.get('prop') === 'sections' ? { sections: [{ line: 'Career statistics', index: '3' }, { line: 'Honours', index: '5' }] } : { text: { '*': '<p><b>Paris Saint-Germain</b></p><ul><li><a>Ligue 1</a>: <a>2019–20</a>, 2021–22</li></ul><p><b>Galatasaray</b></p><ul><li>Süper Lig: 2022–23</li></ul><p><b>Individual</b></p><ul><li>Capocannoniere: 2014–15</li></ul>' } } }) : J({ parse: { sections: [] } });
    return J({ query: { pages: titles.map(t => { const g = u.hostname.startsWith('en') && PAGES[t]; if (!g) return { title: t, missing: true }; const i = g.text.search(/^==[^=]/m); return { title: t, pageprops: { wikibase_item: g.q }, revisions: [{ timestamp: '2026-12-20T10:00:00Z', slots: { main: { content: lead && i > 0 ? g.text.slice(0, i) : g.text } } }] }; }) } });
  }
  if (u.hostname === 'api.pitchapi.dev') { const id = u.pathname.split('/').pop(); net.pa.push(id); const x = PITCH[id]; return x === undefined ? J({ data: { id, country_code: null, position_id: null, shirt_number: null, image_url: null } }) : x ? J({ data: { id, country_code: x[0], position_id: x[1], shirt_number: 33, image_url: x[2] ? 'https://cdn.pitchapi.dev/images/players/' + x[2] + '.webp' : null } }) : J({}, 404); }
  if (/supabase/.test(u.hostname)) { net.other.push((init && init.method || 'GET') + ' ' + u.pathname); return J(null); } net.other.push(u.hostname); return J({}, 404);
};
// ---------- Nesneler ----------
const M = await import(file), { __t: T } = M, sql = { read: 0, written: 0 }, stores = {}, objects = {}, tasks = [], base = { SUPABASE_URL: 'https://db.example.supabase.co', SUPABASE_SERVICE_ROLE_KEY: 'k', PITCH_API_KEY: 'pk' }; T.stCodes.memo = Object.keys(SQ);
const makeStorage = () => { const db = new DatabaseSync(':memory:'); return { db, sql: { databaseSize: 4096, exec(q, ...b) { const st = db.prepare(q), read = /^\s*(select|with)/i.test(q), rows = read ? st.all(...b).map(r => ({ ...r })) : []; let w = 0; if (!read) { const r = st.run(...b); w = /^\s*(insert|update|delete)/i.test(q) ? Number(r.changes) || 0 : 0; } sql.read += rows.length; sql.written += w; return { toArray: () => rows, rowsRead: rows.length, rowsWritten: w }; } } }; };
let career = {}; const storeOps = [], peerOf = { p_kadro: { available: true, pid: 'p_kadro', code: 'tur.1', season: 2026, group: 'FWD', metrics: [] } }, downOp = {}, store = (y, q) => {
  storeOps.push(q.op); if (downOp[q.op]) throw new Error('depo yanıt vermiyor'); if (q.op === 'peer') return y === 2026 && peerOf[q.pid] || { available: false, reason: 'no_matches' }; if (q.op === 'career') return (career[q.pid] || {})[y] || []; if (y !== 2026) return q.op === 'teams' ? {} : null;
  if (q.op === 'teams') return Object.fromEntries(q.codes.filter(c => SQ[c]).map(c => [c, Object.entries(SQ[c]).map(([id, t]) => [id, t[0], LOGO])]));
  if (q.op === 'squads') { const teams = {}, meta = {}; for (const id of q.teams) if (SQ[q.code][id]) { teams[id] = SQ[q.code][id][1].map(p => p.slice(0, 7)); for (const p of SQ[q.code][id][1]) if (p[7]) meta[p[0]] = p[7]; } return { teams, meta }; } return null;
};
let arcReal = false; const ns = { idFromName: n => n, get: id => ({ fetch: async (r, init) => {
  const u = new URL(r instanceof Request ? r.url : r); if (u.pathname === '/__store') return J({ data: store(Number(u.searchParams.get('y')), JSON.parse(init.body)), ms: 1 });
  if (u.pathname === '/__board' && id === T.AR_OBJ && !arcReal) { const q = JSON.parse(init.body); return J(q.op === 'season' ? JSON.stringify({ ms: 1 }) + '\n' + (q.y === 2026 && BOOK[q.code] ? JSON.stringify({ teams: BOOK[q.code] }) : '') : JSON.stringify({ ms: 1 }) + '\n{}'); }
  stores[id] ||= makeStorage(); objects[id] ||= new M.SkHub({ storage: stores[id], waitUntil: p => tasks.push(p) }, { ...base, SK_HUB: ns }); return objects[id].fetch(r instanceof Request ? r : new Request(r, init)); } }) };
const env = { ...base, SK_HUB: ns }, restart = () => { for (const k in objects) delete objects[k]; T.MEM.clear(); };
const step = async () => { const { text, stats, live, ms, ...m } = await T.boardAsk(env, T.PL_OBJ, { op: 'step' }, 60e3); return m; }, steps = async (n = 20) => { const log = []; for (let i = 0; i < n; i++) { const m = await step(); log.push(m); if (m.paused || m.next > Date.now() + 1000) break; } return log; };
const get = async p => { restart(); const r = await M.default.fetch(new Request('https://x.dev' + p), env, { waitUntil: x => tasks.push(x) }); return { status: r.status, body: await r.json().catch(() => null) }; }, status = async c => (await get('/player-status?code=' + (c || ''))).body;
const row = t => JSON.parse((stores[T.PL_OBJ].db.prepare('SELECT j FROM pw WHERE team=?').get(t) || {}).j || '{}'), who = R => Object.fromEntries(Object.entries(R).map(([p, r]) => [p, r.w ? [r.w.v, r.w.t || r.w.tr || r.w.q] : ['', ...(r.x || [])]])), out = {};

// 1) İlk dolum: her oyuncunun kimliği
{
  out.firstLog = (await steps()).map(m => m.wiki ? [m.wiki.code, m.wiki.n] : m.clubs ? ['kulüpler', m.clubs] : m.fault ? ['hata', m.fault] : ['uyruk']);
  out.id = { gs: who(row('t_gs')), ka: who(row('t_ka')), ye: who(row('t_ye')), ar: who(row('t_ar')), fo: who(row('t_fo')), tur: who(row('t_tur')) };
  const s = await status('tur.1'); out.count = { tur: s.leagues['tur.1'], eng: s.leagues['eng.1'], world: s.leagues['fifa.world'], cup: s.leagues['uefa.champions'] || null, clubs: s.clubs, read: s.read, errors: s.errors, miss: s.miss.map(x => [x[0], x[4]]).sort(), title: s.teams.find(t => t[0] === 't_ye')[2] };
  out.fill = (await get('/player-status?fill=1')).body;
  out.cost = { espn: net.espn.length, wd: net.wd.length, wp: net.wp.length, pa: net.pa.length, twice: net.pa.length - new Set(net.pa).size, supabaseWrites: net.other.filter(x => /^(?:POST|PATCH|PUT|DELETE) /.test(x) && !/rpc\/(?:sk_pitch_scout_meta|sk_cache)/.test(x)).length };
}
// 2) Boştayken istek ve yazma yok; süresi dolan kulüp yeniden okunur; Wikidata yanıt vermezse eldeki kayıt silinmez; Wikipedia sınır koyarsa ara verilir
{
  clear(); sql.written = 0; const m = await step(); out.idle = { requests: net.espn.length + net.wd.length + net.wp.length + net.pa.length, written: sql.written, sleeps: m.next > Date.now() + 3600e3 };
  shift += T.PL_KEEP + 3 * 864e5; fail.wd = true; restart(); clear(); const before = who(row('t_ka')), l = await steps(); const after = who(row('t_ka')); out.soft = { same: JSON.stringify(before) === JSON.stringify(after), errors: l.filter(x => x.fault).length, left: (await status()).errors }; fail.wd = false;
  shift += T.PL_KEEP + 3 * 864e5; restart(); fail.wp = 429; clear(); const a = await step(), b = a.wiki || a.fault ? a : await step(), again = await step(); out.limit = { error: !!(a.fault || b.fault), requests: net.wp.length, waits: again.next > Date.now() + 60e3, kept: JSON.stringify(who(row('t_gs'))) === JSON.stringify(out.id.gs) }; fail.wp = 0;
  shift += 3 * 3600e3; restart(); await steps(); out.back = (await status()).errors;
  shift += T.PL_KEEP + 3 * 864e5; restart(); await T.boardAsk(env, T.PL_OBJ, { op: 'status' }); T.quotaCount('do-row-write', 82000); clear(); sql.written = 0; const p = await step(); out.pause = { paused: p.paused || '', requests: net.espn.length + net.wd.length + net.wp.length + net.pa.length }; T.quotaCount('do-row-write', -82000);
}
// 3) Oyuncu takım değiştirir: eski kulübün dizininden düşer, iki kez sayılmaz
{
  SQ['eng.1'].t_fo[1] = SQ['eng.1'].t_fo[1].filter(p => p[0] !== 'p_tasinan'); SQ['tur.1'].t_gs[1].push(['p_tasinan', 'Transfer Oyuncu', 77, 'CM', 1, '2027-02-01', '']); shift += T.PL_KEEP + 3 * 864e5; restart(); await steps();
  const ix = JSON.parse(stores[T.PL_OBJ].db.prepare("SELECT v FROM meta WHERE k='pl:ix'").get().v), owners = Object.entries(ix).filter(([, l]) => l.split(' ').includes('tasinan')).map(([t]) => t); out.move = { owners, club: (await get('/player-card?pid=p_tasinan')).body.club };
}
// 4) Uygulamanın uçları
{
  const c = (await get('/player-card?pid=p_kadro')).body; delete c.fetchedAt; out.card = c; out.moved = (await get('/player-card?pid=p_giden')).body.movedTo; out.wd = (await get('/player-card?pid=p_wd')).body; delete out.wd.fetchedAt; out.byTm = (await get('/player-card?tm=777')).body.pid;
  const miss = (await get('/player-card?pid=p_yok')).body; out.miss = [miss.available, miss.missing, miss.bio, miss.career.length, miss.transfers.length, miss.article, miss.photo];
  clear(); const old = (await get('/player-card?name=' + encodeURIComponent('Eski Yıldız') + '&born=1980-05-05')).body, asked = net.wd.length + net.wp.length; clear(); const o2 = (await get('/player-card?name=' + encodeURIComponent('Eski Yıldız') + '&born=1980-05-05')).body; out.open = { v: old.verified, title: old.article && old.article.title, club: old.club, asked: asked > 0, again: net.wd.length + net.wp.length, same: JSON.stringify(o2.article) === JSON.stringify(old.article), raw: old.article ? null : old };
  const lone = (await get('/player-card?name=' + encodeURIComponent('Emre Can') + '&team=' + encodeURIComponent('Bursaspor') + '&year=2021')).body, wrong = (await get('/player-card?name=' + encodeURIComponent('Emre Can') + '&team=' + encodeURIComponent('Bayern') + '&year=2021')).body; out.year = [lone.article && lone.article.title, wrong.article || null, wrong.missing]; out.nothing = (await get('/player-card?name=' + encodeURIComponent('Tek Ad'))).body;
  clear(); out.article = (await get('/player-article?pid=p_kadro')).body; const n1 = net.wp.length; clear(); await get('/player-article?pid=p_kadro'); out.articleCost = [n1, net.wp.length]; out.noArticle = (await get('/player-article?pid=p_yok')).body;
  career = { p_kadro: { 2026: [{ code: 'tur.1', name: 'Mauro Icardi', teams: [{ id: 't_gs', name: 'Galatasaray' }], pos: { CF: 12, LW: 2 }, apps: 14, starts: 12, last: '2026-12-19', rating: 7.4, ratingMatches: 13, ratingOfficial: 0, cleanSheets: null, full: 1, totals: { min: 1100, g: 9, a: null } }, { code: 'fifa.world', name: 'Mauro Icardi', teams: [], apps: 1, starts: 0, last: '2026-07-01', totals: { g: 0 } }], 2023: [{ code: 'uefa.champions', name: 'Mauro Icardi', teams: [], apps: 6, starts: 6, last: '2023-12-01', totals: {} }] } };
  out.seasons = (await get('/player-seasons?pid=p_kadro')).body; out.bad = [(await get('/player-seasons')).status, (await get('/player-card')).status, (await get('/player-screen')).status];
  // Ekran ucu: üç parça tek yanıtta ve ayrı uçlarla aynı; kimlik yalnız addan biliniyorsa karttan bulunur; bir parça düşerse ötekiler gelir ve yanıt kısa saklanır
  { const one = async p => { const r = (await get(p)).body, z = o => { if (o) delete o.fetchedAt; return o; }; if (r) { z(r.card || r); z(r.seasons); z(r.peer); } return r; }, S = await one('/player-screen?pid=p_kadro'), same = async (k, p) => JSON.stringify(S[k]) === JSON.stringify(await one(p));
    const byName = await one('/player-screen?name=' + encodeURIComponent('Mauro Icardi') + '&team=' + encodeURIComponent('Galatasaray') + '&born=1993-02-19'), byTm = await one('/player-screen?tm=777'), gone = await one('/player-screen?name=' + encodeURIComponent('Eski Yıldız') + '&born=1980-05-05'), none = await one('/player-screen?pid=p_hicyok');
    restart(); downOp.peer = true; const r = await M.default.fetch(new Request('https://x.dev/player-screen?pid=p_kadro'), env, { waitUntil: x => tasks.push(x) }), P = await r.json(); downOp.peer = false;
    out.screen = { same: [await same('card', '/player-card?pid=p_kadro'), await same('seasons', '/player-seasons?pid=p_kadro'), await same('peer', '/player-peer-profile?pid=p_kadro')], keys: Object.keys(S), byName: [byName.pid, !!byName.card, (byName.seasons || {}).rows && byName.seasons.rows.length, !!byName.peer], byTm: [byTm.pid, byTm.card && byTm.card.tm], gone: [gone.pid, gone.card && gone.card.name, gone.seasons, gone.peer], none: [none.pid, none.card, none.seasons, none.peer], down: [!!P.card, !!P.seasons, P.peer, P.partial, r.headers.get('cache-control')] }; }
  out.photos = (await get('/player-photos?list=' + encodeURIComponent('~Mauro Icardi~Galatasaray~p_kadro|~Maddesiz Oyuncu~Kasımpaşa~p_wd|~Hiç Bulunmayan~Kasımpaşa~p_yok'))).body;
  out.honours = (await get('/tm-player-achievements?pid=p_kadro&name=' + encodeURIComponent('Mauro Icardi'))).body; const none = (await get('/tm-player-achievements?pid=p_yok&name=' + encodeURIComponent('Hiç Bulunmayan'))).body; out.noHonours = [none.available, (none.trophies || []).length, none.message];
}
// 4b) Arma ve transfer ayrıntısı: arşivin gerçek kodu; kulüp ve transfer satırları elle yazılır
{
  arcReal = true; await T.boardAsk(env, T.AR_OBJ, { op: 'player', rows: [], youth: [], who: ['x', '', ''] }); const db = stores[T.AR_OBJ].db, E = 'e'.repeat(64), club = (cc, n, title, e, g) => { const k = T.arLk(title); db.prepare('INSERT INTO arc(cc,k,e,p,g) VALUES(?,?,?,?,?)').run(cc, k, e, '', g); db.prepare('INSERT INTO atn(t,cc,k,q,f) VALUES(?,?,?,NULL,NULL)').run(title, cc, k); return k; }, gs = club('tur', 'Galatasaray', 'Galatasaray S.K. (football)', '432', E), psg = club('fra', 'Paris Saint-Germain', 'Paris Saint-Germain F.C.', '160', 'E'); club('ita', 'Inter Milan', 'Inter Milan', '110', ''); club('ita', 'Sampdoria', 'UC Sampdoria', '', 'f'.repeat(64));
  const mv = (cc, y, k, r) => db.prepare('INSERT INTO atm(cc,y,k,pid,at,j) VALUES(?,?,?,?,?,?)').run(cc, y, k, 'sayfa', Date.now(), JSON.stringify({ r })); // [gelen 1 / giden 0, ad, madde, karşı kulüp, maddesi, mevki, tarih, tür, bedel, para birimi]
  mv('fra', 2020, psg, [[1, 'Mauro Icardi', '', 'Inter Milan', '', 'FV', '2020-05-31', 'b', 50e6, '€'], [1, 'Mauro Icardi (footballer, born 1970)', 'Mauro Icardi (footballer, born 1970)', 'Boca Juniors', '', 'FV', '2020-07-01', 's', 0, '']]); mv('tur', 2022, gs, [[1, 'Mauro Icardi', '', 'Paris Saint-Germain', '', 'FV', '2022-09-08', 'k', 0, '']]); mv('tur', 2023, gs, [[1, 'Mauro Ikardi', 'tr:Mauro Icardi', 'PSG', 'tr:Paris Saint-Germain FC', 'FV', '2023-07-29', 'b', 10e6, '€'], [1, 'Mauro İkardi', '', 'X', '', '', '2023-01-01', 's', 0, '']]);
  const c = (await get('/player-card?pid=p_kadro')).body; out.arc = { logos: c.career.map(x => (x.logo || '').replace(/^https?:\/\//, '').slice(0, 46)), club: (c.club.logo || '').slice(0, 60), moves: c.transfers.map(t => [t.year, t.to, t.kind, t.date || '', t.amount || 0, t.currency || '', t.season || 0]) }; arcReal = false;
}
// 5) Çift maç: gerçek yanıttan (25 Ara, Franculino): iki kaynak aynı maçı farklı kulüp adıyla yazıyor
{
  const P = (date, opponent, sh, sa, goals, more = {}) => ({ id: 'm' + date, date, opponent, scoreHome: sh, scoreAway: sa, goals, assists: 0, minutes: 90, rating: 7, statGroups: [1], ...more }), X = (date, opponent, sh, sa, goals, more = {}) => ({ date, opponent, scoreHome: sh, scoreAway: sa, goals, assists: 1, minutes: 88, rating: null, source: 'Transfermarkt', ...more });
  const l = T.playerMatchMerge([P('2026-10-26', 'Rizespor', 3, 4, 2), P('2026-10-19', 'Fenerbahçe', 1, 1, 0), P('2026-09-06', 'KuPS', 2, 0, 1), P('2026-08-16', 'AGF', 0, 0, null)], [X('2026-10-26', 'Caykur Rizespor', 3, 4, 2), X('2026-10-19', 'Fenerbahce Istanbul', 1, 1, 0), X('2026-09-07', 'Kuopion Palloseura', 2, 0, 1), X('2026-08-16', 'Aarhus GF', 0, 0, 0), X('2026-08-17', 'Başka Maç', 5, 1, 1), X('2026-05-01', 'Brøndby', 2, 2, 1)]);
  out.merge = { n: l.length, days: l.map(x => x.date), goals: l.reduce((s, x) => s + (x.goals || 0), 0), both: l.filter(x => x.source === 'Transfermarkt + PitchAPI').length, filled: l.find(x => x.date === '2026-08-16').goals };
}
// 6) Ülkeler: her kodun ve her İngilizce yazımın Türkçesi aynı; rekor sayfasındaki ülke şablonu ülke adına çevrilir
{
  const LANDS = JSON.parse(fs.readFileSync(new URL('../fixtures/fifa_countries.json', import.meta.url), 'utf8')); out.lands = LANDS.map(([k, names]) => [k, [...new Set([k, ...names].map(x => T.atNation(x)))]]); out.old = ['YUG', 'SCG', 'TCH', 'URS', 'GDR', 'ZAI'].map(k => T.atNation(k)); out.unknown = T.atNation('Uydurma Ülke');
}
// 6b) Mevki: sağlayıcı "position" metni değil 1–4 arası bir numara veriyor
{ const l = ['p_uyruk', 'p_wd', 'p_kadro'].map(id => ({ id, role: '' })), left = await T.pitchFillRoleMap(env, l, p => p.role, (p, v) => { p.role = v; }); out.roles = [l.map(p => p.role), left]; }
// 7) Kulüp kimliği: birbirine benzeyen adlar
{ const same = (a, b) => T.plSameClub(T.plClubKeys(['x', a, a], null), [b, '']); out.clubs = [['Arsenal F.C.', 'Arsenal'], ['FC Barcelona', 'Barcelona S.C.'], ['Paris FC', 'Paris Saint-Germain F.C.'], ['VfB Stuttgart', 'VfB Stuttgart II'], ['River Plate', 'Club Atlético Platense'], ['Botafogo FR', 'Botafogo FC (SP)'], ['1. FC Köln', 'FC Köln'], ['Fenerbahçe S.K. (football)', 'Fenerbahçe S.K. (women\'s football)']].map(([a, b]) => same(a, b)); }
console.log(JSON.stringify(out));
