// Madde 17 ve 23 (26 Ara): teknik direktör kartı. Worker'ın gerçek kodu; sayfalar Wikipedia'daki gerçek bilgi kutuları ve tablolardır (tests/fixtures/coach_pages.json), kulüpler ve Wikidata yanıtları burada kurulan küçük dünyadan gelir. Ağ yok.
// Beklenen görevler ve sayılar Python testinde, sayfadaki tablolardan elle yazılıdır.
import { DatabaseSync } from 'node:sqlite';
import fs from 'fs'; import os from 'os'; import path from 'path';
const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'sktd-')), file = path.join(dir, 'w.mjs');
fs.writeFileSync(file, fs.readFileSync(process.argv[2], 'utf8') + '\nexport const __t = { stCodes, boardAsk, PL_OBJ, AR_OBJ, MEM, quotaCount, arLk, plCoachStats, plCoachJobs, plBox, plNations, plCoachOf };\n');
process.on('exit', () => fs.rmSync(dir, { recursive: true, force: true }));
const J = (b, s = 200, h = {}) => new Response(typeof b === 'string' ? b : JSON.stringify(b), { status: s, headers: { 'content-type': 'application/json', ...h } });
const RealDate = Date, T0 = RealDate.parse('2026-12-26T10:00:00Z'), started = RealDate.now(); let shift = 0;
globalThis.Date = class extends RealDate { constructor(...a) { if (a.length) super(...a); else super(T0 + RealDate.now() - started + shift); } static now() { return T0 + RealDate.now() - started + shift; } };
// ---------- Dünya ----------
const FIX = JSON.parse(fs.readFileSync(new URL('../fixtures/coach_pages.json', import.meta.url), 'utf8')).pages, real = (lang, t) => FIX.find(x => x.lang === lang && x.title === t).text, LOGO = 'a'.repeat(64);
const one = id => [[id, 'Bir Oyuncu ' + id, 9, 'CF', 14, '2026-12-19', '']], SQ = { 'tur.1': { t_gs: ['Galatasaray', one('p_a')], t_ts: ['Trabzonspor', one('p_b')], t_fb: ['Fenerbahçe', one('p_c')] }, 'eng.1': { t_ar: ['Arsenal', one('p_d')] }, 'esp.1': { t_vi: ['Villarreal', one('p_e')] } };
const BOOK = { 'tur.1': [['Galatasaray', 'Galatasaray S.K. (football)', 't_gs'], ['Trabzonspor', 'Trabzonspor', 't_ts'], ['Fenerbahçe', 'Fenerbahçe S.K. (football)', 't_fb']], 'eng.1': [['Arsenal', 'Arsenal F.C.', 't_ar']], 'esp.1': [['Villarreal', 'Villarreal CF', 't_vi']] };
const club = (n, m) => `{{Infobox football club\n| clubname = ${n}\n| ground = [[Some Stadium]]\n| manager = ${m}\n| league = [[Süper Lig]]\n}}\n'''${n}''' is a football club.\n==Players==\n===Current squad===\n{{Fs start}}\n{{Fs player|no=9|nat=TUR|pos=FW|name=[[Bir Oyuncu]]}}\n{{Fs end}}\n`;
const namesake = (n, jobs, first = 'is a Spanish football manager.') => `{{Infobox football biography\n| name = ${n}\n| birth_date = {{birth date and age|1970|1|2|df=y}}\n${jobs.map(([y, c], i) => `| manageryears${i + 1} = ${y}\n| managerclubs${i + 1} = ${c}\n`).join('')}}}\n'''${n}''' ${first}\n`;
const PAGES = {
  en: { 'Galatasaray S.K. (football)': club('Galatasaray', '{{nowrap|[[Okan Buruk]]}}'), Trabzonspor: club('Trabzonspor', '[[Thomas Reis]]'), 'Fenerbahçe S.K. (football)': club('Fenerbahçe', "''Vacant''"), 'Arsenal F.C.': club('Arsenal', '{{flagicon|ESP}} [[Mikel Arteta]]'), 'Villarreal CF': club('Villarreal', '[[Yeni Hoca|Y. Hoca]]'),
    ...Object.fromEntries(FIX.filter(x => x.lang === 'en').map(x => [x.title, x.text])),
    'Fatih Terim': namesake('Fatih Terim', [['2011–2013', '[[Galatasaray S.K. (football)|Galatasaray]]']], 'is a Turkish [[Manager (association football)|football manager]].'), // Trabzonspor'da çalışmamış: aynı ön ad yetmez
    'Marcelino (footballer, born 1970)': namesake('Marcelino', [['2010–2012', '[[Real Murcia CF|Murcia]]']]), // Villarreal'da çalışmamış adaş
    'Yeni Hoca': namesake('Yeni Hoca', [['2024–2026', '[[Some Town FC]]'], ['2026–', '[[Villarreal CF|Villarreal]]'], ['2022–2024', '[[Villarreal CF|Villarreal]] (assistant)']], 'is an Italian-Argentine professional football manager.') },
  tr: Object.fromEntries(FIX.filter(x => x.lang === 'tr').map(x => [x.title, x.text])),
};
PAGES.tr['Yerel Hoca'] = '{{Futbolcu bilgi kutusu\n| ad = Yerel Hoca\n| doğumtarihi = {{doğum tarihi ve yaşı|1980|3|4}}\n| çalıştığıyıl1 = 2024–\n| çalıştığıkulüp1 = [[Trabzonspor]]\n}}\n\'\'\'Yerel Hoca\'\'\', Türk teknik direktördür.\n';
// Wikidata: [kimlik, doğum, İngilizce madde, Türkçe madde, fotoğraf, adlar, ülke, teknik direktör mü]
const WD = [['Q1', '1973-10-19', 'Okan Buruk', 'Okan Buruk', 'Okan.jpg', ['Okan Buruk'], 'TUR', 1], ['Q2', '1965-08-14', 'Marcelino García Toral', '', 'M.jpg', ['Marcelino García Toral', 'Marcelino'], 'ESP', 1], ['Q3', '1970-01-02', 'Marcelino (footballer, born 1970)', '', '', ['Marcelino'], 'ESP', 1], ['Q4', '1977-09-09', 'Fatih Tekke', '', 'F.jpg', ['Fatih Tekke'], 'TUR', 1], ['Q5', '1953-09-04', 'Fatih Terim', '', '', ['Fatih Terim'], 'TUR', 1], ['Q6', '1971-01-18', 'Pep Guardiola', '', '', ['Pep Guardiola', 'Josep Guardiola'], 'ESP', 1], ['Q7', '1980-03-04', '', 'Yerel Hoca', '', ['Yerel Hoca'], 'TUR', 1], ['Q8', '1961-06-15', 'İsmail Kartal', '', '', ['İsmail Kartal'], 'TUR', 1], ['Q9', '1990-01-01', '', '', '', ['Maddesiz Hoca'], 'TUR', 1]];
// ---------- Ağ ----------
const net = { wd: [], wp: [], other: [] }, fail = { wd: false, wp: 0 }, clear = () => { for (const k in net) net[k].length = 0; }, cv = v => /[",\n]/.test(v) ? '"' + String(v).replace(/"/g, '""') + '"' : String(v), csv = (h, rows) => [h, ...rows.map(r => r.map(cv).join(','))].join('\r\n') + '\r\n';
globalThis.fetch = async (url, init) => {
  const u = new URL(String(url && url.url || url)), body = String(init && init.body || '');
  if (u.hostname === 'query.wikidata.org') {
    const q = new URLSearchParams(body).get('query') || ''; net.wd.push(q.slice(0, 40)); if (fail.wd) return J('busy', 502); const out = l => J(csv('q,b,e,t,i,n', l.map(w => [w[0], w[1] + 'T00:00:00Z', w[2], w[3], w[4] ? 'http://commons.wikimedia.org/wiki/Special:FilePath/' + w[4] : '', w[6]]))), str = [...q.matchAll(/"((?:[^"\\]|\\.)*)"@(\w+)/g)].map(m => [JSON.parse('"' + m[1] + '"'), m[2]]);
    if (/wd:Q628099/.test(q)) return out(WD.filter(w => w[7] && w[5].includes(str[0][0]))); if (/schema:name "/.test(q)) return out(WD.filter(w => str.some(([t, l]) => w[l === 'tr' ? 3 : 2] === t))); return J(csv('x', []));
  }
  if (/wikipedia\.org$/.test(u.hostname)) {
    const lang = u.hostname.slice(0, 2), p = new URLSearchParams(body || u.search), titles = (p.get('titles') || '').split('|').filter(Boolean), lead = p.get('rvsection') === '0'; net.wp.push([lang, u.pathname.startsWith('/api/rest') ? 'özet' : p.get('action') === 'parse' ? 'başarı' : p.get('generator') ? 'arama' : lead ? 'giriş' : 'madde', titles.join('|') || p.get('page') || decodeURIComponent(u.pathname.split('/').pop())]); if (fail.wp) return J('Too Many Requests', fail.wp, { 'Retry-After': '120' });
    if (u.pathname.startsWith('/api/rest')) { const t = decodeURIComponent(u.pathname.split('/').pop()).replace(/_/g, ' '); return PAGES[lang][t] ? J({ extract: lang === 'tr' ? t + ', Türk teknik direktör.' : t + ' is a manager.', originalimage: { source: 'https://upload.wikimedia.org/' + lang + '.jpg' } }) : J({}, 404); }
    if (p.get('action') === 'parse') return J({ parse: p.get('prop') === 'sections' ? { sections: lang === 'en' && p.get('page') === 'Okan_Buruk' ? [{ line: 'Honours', index: '7' }] : [] } : { text: { '*': '<p><b>Manager</b></p><p><b>Galatasaray</b></p><ul><li>Süper Lig: 2022–23, 2023–24</li></ul>' } } });
    if (p.get('generator')) return J({ query: { pages: {} } });
    return J({ query: { pages: titles.map(t => { const x = PAGES[lang][t]; if (!x) return { title: t, missing: true }; const i = x.search(/^==[^=]/m); return { title: t, pageprops: { wikibase_item: (WD.find(w => w[lang === 'tr' ? 3 : 2] === t) || ['Q99'])[0] }, revisions: [{ timestamp: '2026-12-24T10:00:00Z', slots: { main: { content: lead && i > 0 ? x.slice(0, i) : x } } }] }; }) } });
  }
  if (u.hostname === 'site.api.espn.com' || u.hostname === 'api.pitchapi.dev') return J({}, 404); if (/supabase/.test(u.hostname)) return J(null); net.other.push(u.hostname); return J({}, 404);
};
// ---------- Nesneler ----------
const M = await import(file), { __t: T } = M, stores = {}, objects = {}, tasks = [], base = { SUPABASE_URL: 'https://db.example.supabase.co', SUPABASE_SERVICE_ROLE_KEY: 'k', PITCH_API_KEY: 'pk', API_FOOTBALL_KEY: 'af' }; T.stCodes.memo = Object.keys(SQ);
const makeStorage = () => { const db = new DatabaseSync(':memory:'); return { db, sql: { databaseSize: 4096, exec(q, ...b) { const st = db.prepare(q), rows = /^\s*(select|with)/i.test(q) ? st.all(...b).map(r => ({ ...r })) : (st.run(...b), []); return { toArray: () => rows, rowsRead: rows.length, rowsWritten: 0 }; } } }; };
const store = (y, q) => { if (q.op === 'teams') return y === 2026 ? Object.fromEntries(q.codes.filter(c => SQ[c]).map(c => [c, Object.entries(SQ[c]).map(([id, t]) => [id, t[0], LOGO])])) : {}; if (q.op === 'squads' && y === 2026) return { teams: Object.fromEntries(q.teams.filter(t => SQ[q.code][t]).map(t => [t, SQ[q.code][t][1]])), meta: {} }; return null; };
const ns = { idFromName: n => n, get: id => ({ fetch: async (r, init) => {
  const u = new URL(r instanceof Request ? r.url : r); if (u.pathname === '/__store') return J({ data: store(Number(u.searchParams.get('y')), JSON.parse(init.body)), ms: 1 });
  if (u.pathname === '/__board' && id === T.AR_OBJ) { const q = JSON.parse(init.body); if (q.op === 'season') return J(JSON.stringify({ ms: 1 }) + '\n' + (q.y === 2026 && BOOK[q.code] ? JSON.stringify({ teams: BOOK[q.code].map(([n, l, p]) => ({ n, l, e: '', p, g: LOGO })) }) : '')); }
  stores[id] ||= makeStorage(); objects[id] ||= new M.SkHub({ storage: stores[id], waitUntil: p => tasks.push(p) }, { ...base, SK_HUB: ns }); return objects[id].fetch(r instanceof Request ? r : new Request(r, init)); } }) };
const env = { ...base, SK_HUB: ns }, restart = () => { for (const k in objects) delete objects[k]; T.MEM.clear(); };
const get = async p => { restart(); const r = await M.default.fetch(new Request('https://x.dev' + p), env, { waitUntil: x => tasks.push(x) }); return { status: r.status, cc: r.headers.get('cache-control') || '', body: await r.json().catch(() => null) }; };
const coach = async (name, team = '', code = '', more = '') => (await get('/coach?name=' + encodeURIComponent(name) + (team ? '&team=' + encodeURIComponent(team) : '') + (code ? '&code=' + code : '') + more)).body, out = {};
const jobs = c => c && c.career ? c.career.map(x => [x.from, x.open ? null : x.to, x.club + (x.level ? ' ' + x.level : ''), x.role || '', x.games, x.wins, x.draws, x.losses, x.start || '', x.end || '']) : c;
const forget = () => { if (stores[T.PL_OBJ]) stores[T.PL_OBJ].db.exec("DELETE FROM px WHERE k LIKE 'c|%'"); for (const id in stores) if (/^(?:hub|run)-/.test(id)) try { stores[id].db.exec('DELETE FROM c'); } catch (_) {} };

// 1) Okuyucular: sayfadaki görevler ve sayılar
out.pages = Object.fromEntries(FIX.map(x => { const s = T.plCoachStats(x.text), b = T.plBox(x.text); return [x.lang + ':' + x.title, { at: s && s.at, nat: T.plNations(x.text), born: b.b, bp: b.bp, jobs: T.plCoachJobs(b.m, s ? s.rows : []).map(j => [j[0], j[1], j[2], j[4], j[5], j[6], ...(j[7] || [])]) }]; }));
out.of = [club('A', '[[Okan Buruk]]'), club('A', '{{flagicon|ESP}} [[Marcelino García Toral|Marcelino]]'), club('A', "''Vacant''"), club('A', 'Bağlantısız Ad'), club('A', '[[Bir Kişi]] (interim)<br>[[Öbür Kişi]]')].map(T.plCoachOf);
// 2) Kimlik: kulübün maddesindeki teknik direktör. Oyuncu merkezi kulüp maddelerini okurken adı da saklar; ayrıca istek yapılmaz.
for (let i = 0; i < 12; i++) { const m = await T.boardAsk(env, T.PL_OBJ, { op: 'step' }, 60e3); if (m.next > Date.now() + 1000) break; }
{
  clear(); const a = await coach('Okan Buruk', 'Galatasaray', 'tur.1'); out.buruk = { ...a, career: jobs(a), logos: a.career.map(x => (x.logo || '').slice(0, 8)), sources: a.career.map(x => x.source || ''), fetchedAt: undefined }; out.cost = [net.wp.map(x => x.join(' ')), net.wd.length];
  clear(); await coach('Okan Buruk', 'Galatasaray', 'tur.1'); out.again = [net.wp.length, net.wd.length]; forget(); clear(); const b = await coach('O. Buruk', '', '', '&tid=t_gs'); out.byId = [b.name, b.verified, net.wp.map(x => x.join(' '))]; const c = await coach('', '', '', '&tid=t_ar'); out.noName = [c.name, c.verified, jobs(c)]; const v = await coach('', '', '', '&tid=t_fb'); out.vacant = [v.available, v.missing]; stores[T.PL_OBJ].db.exec("UPDATE meta SET v=json_remove(v,'$.T.t_gs[8]') WHERE k='pl:plan'"); forget(); clear(); const d = await coach('Okan Buruk', 'Galatasaray', 'tur.1'); out.reread = [d.verified, net.wp.map(x => x.join(' '))];
}
// 3) Kulübün bugünkü teknik direktörü olmayanlar: ad Wikidata'da aranır, kulüp bilgi kutusunda olmalıdır
{
  const p = async (...a) => { const c = await coach(...a); return [c.available ? c.name : null, c.available ? c.verified : c.missing || (c.wait ? 'bekle' : '')]; };
  out.who = { tekke: await p('Fatih Tekke', 'Trabzonspor', 'tur.1'), terimTs: await p('Fatih Terim', 'Trabzonspor', 'tur.1'), terim: await p('Fatih Terim', 'Galatasaray', 'tur.1'), marcelino: await p('Marcelino', 'Villarreal', 'esp.1'), marcelinoAlone: await p('Marcelino'), kartal: await p('İsmail Kartal', 'Fenerbahce', 'tur.1'), local: await p('Yerel Hoca', 'Trabzonspor', 'tur.1'), nobody: await p('Hiç Kimse', 'Trabzonspor', 'tur.1'), noPage: await p('Maddesiz Hoca', 'Trabzonspor', 'tur.1'), title: await p('Pep', '', '', '&wiki=' + encodeURIComponent('Pep Guardiola')) };
  const n = await coach('Y. Hoca', 'Villarreal', 'esp.1'); out.fresh = { bio: n.bio, club: n.club && { ...n.club, logo: undefined }, career: jobs(n) }; const g = await coach('Pep', '', '', '&wiki=' + encodeURIComponent('Pep Guardiola')); out.pep = [g.bio.nations, g.club, g.playing.length, g.national.map(x => [x.team, x.level || '', x.apps])]; const l = await coach('Yerel Hoca', 'Trabzonspor', 'tur.1'); out.local = [l.article.lang, jobs(l)];
}
// 4) Kaynak dinlenirken ve yanıt vermezken
{
  forget(); await coach('Okan Buruk', '', '', '&tid=t_gs'); shift += 3 * 864e5; restart(); fail.wp = 429; clear(); const a = await coach('Okan Buruk', '', '', '&tid=t_gs'); out.kept = [a.available, a.career && jobs(a).length, net.wp.length]; forget(); restart(); const r = await get('/coach?name=Mikel+Arteta&team=Arsenal&code=eng.1'); out.wait = [r.body.available, r.body.wait || false, /max-age=(\d+)/.exec(r.cc) ? Number(/max-age=(\d+)/.exec(r.cc)[1]) <= 60 : true]; fail.wp = 0; shift += 3600e3; restart(); const b = await coach('Mikel Arteta', 'Arsenal', 'eng.1'); out.back = [b.available, jobs(b)]; out.bad = [(await get('/coach')).status, (await get('/coach?name=ab')).status];
}
// 5) Eski uç: aynı kişi, bütün görevler, başarıların tarihi; API-Football'a istek yok
{
  forget(); clear(); const r = (await get('/player?part=all&role=coach&name=' + encodeURIComponent('Okan Buruk') + '&team=Galatasaray')).body; out.old = { rows: r.coach, bio: { b: r.bio['Doğum Tarihi'], u: r.bio['Uyruk'], c: r.bio['Şu Anki Takım'], h: r.bio['Boy'] }, about: r.about, lang: r.aboutLang, hon: r.honours && [r.honours.available, r.honours.date, r.honours.groups], other: net.other.slice(), photo: r.player.logo };
  const w = (await get('/player?part=all&role=coach&name=' + encodeURIComponent('Fatih Terim') + '&team=Trabzonspor')).body; out.oldWrong = [(w.coach || []).length, w.about || '', w.honours && w.honours.available || false];
}
console.log(JSON.stringify(out));
