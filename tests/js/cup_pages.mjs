// Kupalar ve PitchAPI'nin kapsamadığı ligler (23 Ara): sezonun bütün maçları, tur adları, penaltılar, rövanşlar, grup tabloları.
// Worker'ın gerçek kodu; 23 Ara 2026'da kaydedilen gerçek ESPN, Wikipedia ve OpenLigaDB yanıtları (tests/fixtures/cup_pages.json.gz); sahte Durable Object'ler.
// node cup_pages.mjs <worker yolu>
import { DatabaseSync } from 'node:sqlite';
import fs from 'fs'; import os from 'os'; import path from 'path'; import zlib from 'zlib'; import { pathToFileURL } from 'url';
const RD = Date; let clock = RD.parse('2026-12-23T09:00:00Z'); globalThis.Date = class extends RD { constructor(...a) { super(...(a.length ? a : [clock])); } static now() { return clock; } };
const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'skcup-')), file = path.join(dir, 'w.mjs'); process.on('exit', () => fs.rmSync(dir, { recursive: true, force: true }));
fs.writeFileSync(file, fs.readFileSync(process.argv[2], 'utf8') + '\nexport const __t = { cupKind, cupCodes, cupRound, cupGroup, cupSeat, cupLabel, cupTtl, cupLive, ofCodes, ofNext, bdWikiRows, bdWikiTeam, bdSlowRun, bdSlow, bdSlowRows, boardPump, stCodes, META, MEM, AR_OBJ, BD_SRC, AR_LEAGUES, BD_ESPN, BD_GUARD, hubCreate, hubWake };');
const FX = JSON.parse(zlib.gunzipSync(fs.readFileSync(new URL('../fixtures/cup_pages.json.gz', import.meta.url))).toString());
const J = (b, s = 200) => new Response(JSON.stringify(b), { status: s, headers: { 'content-type': 'application/json' } }), net = { calls: [], down: new Set(), live: null };
const xml = l => '<mediawiki xmlns="http://www.mediawiki.org/xml/export-0.11/">' + l.map(t => '<page><title>' + t + '</title><ns>0</ns><revision><timestamp>2026-12-23T08:00:00Z</timestamp><text xml:space="preserve">' + FX.wiki[t].replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;') + '</text></revision></page>').join('') + '</mediawiki>';
globalThis.fetch = async (url, init) => {
  const u = new URL(String(url && url.url || url)); net.calls.push(u.hostname + u.pathname + u.search); for (const d of net.down) if (u.hostname.includes(d)) return J({}, 503);
  if (u.hostname === 'site.api.espn.com') {
    const code = u.pathname.split('/soccer/')[1].split('/')[0], y = (u.searchParams.get('dates') || u.searchParams.get('season') || '').slice(0, 4);
    if (code === 'all') return J({ events: net.live ? [net.live] : [] });
    if (u.pathname.endsWith('/scoreboard')) return code === 'uefa.euro' ? J(FX.euro) : FX.espn[code + ':' + y] ? J(FX.espn[code + ':' + y]) : FX.espn[code + ':2026'] ? J({ leagues: FX.espn[code + ':2026'].leagues, events: [] }) : J({}, 400);
    if (u.pathname.endsWith('/standings')) return FX.tab[code + ':' + y] && !u.searchParams.get('seasontype') ? J(FX.tab[code + ':' + y]) : J({}, 400);
    return J({}, 404);
  }
  if (u.hostname === 'en.wikipedia.org') {
    const raw = String(u.searchParams.get('title') || '').replace(/_/g, ' '); if (u.searchParams.get('action') === 'raw') return FX.wiki[raw] ? new Response(FX.wiki[raw]) : new Response('yok', { status: 404 });
    const b = new URLSearchParams(init && init.body || ''), want = (b.get('titles') || b.get('pages') || u.searchParams.get('titles') || '').split(/[|\n]/).filter(Boolean).filter(t => FX.wiki[t]);
    return b.get('pages') != null ? new Response(xml(want)) : J({ query: { pages: want.map(t => ({ title: t, revisions: [{ timestamp: '2026-12-23T08:00:00Z', slots: { main: { content: FX.wiki[t] } } }] })) } });
  }
  if (u.hostname === 'api.openligadb.de') { const m = /getmatchdata\/(\w+)\//.exec(u.pathname); return J(FX.oldb[m[1]] || []); }
  if (u.hostname.endsWith('.supabase.co')) return J(u.pathname.includes('/rpc/') ? null : []);
  return J({ error: { code: 'NOT_FOUND', message: 'x' } }, 404);
};
const M = await import(pathToFileURL(file).href), T = M.__t, out = {};
const stores = {}, objects = {}, tasks = [], B = { SUPABASE_URL: 'https://db.example.supabase.co', SUPABASE_SERVICE_ROLE_KEY: 'k', PLAYER_PROFILE_SUPABASE_URL: 'https://db.example.supabase.co', PLAYER_PROFILE_SUPABASE_KEY: 'k', PITCH_API_KEY: 'pk' };
const store = () => { const db = new DatabaseSync(':memory:'); return { db, sql: { databaseSize: 4096, exec(q, ...b) { const st = db.prepare(q), read = /^\s*(select|with)/i.test(q), rows = read ? st.all(...b).map(r => ({ ...r })) : []; let w = 0; if (!read) w = Number(st.run(...b).changes); return { toArray: () => rows, rowsRead: rows.length, rowsWritten: w }; } }, setAlarm: async () => {}, getAlarm: async () => null }; };
const ns = { idFromName: n => n, get: id => ({ fetch: async (r, init) => { stores[id] ||= store(); objects[id] ||= new M.SkHub({ storage: stores[id], waitUntil: p => tasks.push(p) }, { ...B, SK_HUB: ns }); return objects[id].fetch(r instanceof Request ? r : new Request(r, init)); } }) };
const env = { ...B, SK_HUB: ns }, ctx = { waitUntil: p => tasks.push(p) }, settle = async () => { for (let i = 0; i < tasks.length; i++) await Promise.resolve(tasks[i]).catch(() => {}); tasks.length = 0; };
const get = async p => { const r = await M.default.fetch(new Request('https://skor.example' + p), env, ctx), t = await r.text(); let j = null; try { j = JSON.parse(t); } catch (_) {} await settle(); return { status: r.status, j, t, cc: r.headers.get('cache-control') || '' }; }, forget = () => { T.MEM.clear(); for (const k in objects) delete objects[k]; };
const fx = async (code, season = 2026) => { const r = await get('/pitch-fixtures?code=' + code + '&season=' + season), j = r.j || {}, l = j.fixtures || [], by = {}; for (const m of l) by[m.league.round || '-'] = (by[m.league.round || '-'] || 0) + 1; return { status: r.status, j, l, by, name: m => m.teams.home.name + ' - ' + m.teams.away.name, cc: r.cc }; };
const word = /\b(?:winner|loser|round|stage|group|phase|league|quarterfinals?|semifinals?|leg|place|tbd|east|west|preliminary|qualifying|playoffs)\b/i;

// ---------- 1) Kapsam ve tur adları ----------
{ const K = {}; for (const c of Object.keys(T.META)) { const k = T.cupKind(c) || (T.stCodes().includes(c) ? 'depo' : 'yok'); (K[k] ||= []).push(c); } out.kinds = Object.fromEntries(Object.entries(K).map(([k, v]) => [k, v.length])); out.none = K.yok; out.order = [T.ofCodes().slice(0, 77).join() === T.stCodes().join(), T.ofCodes().length, new Set(T.ofCodes()).size];
  const tr = FX.slugs.map(s => [s, T.cupRound(s)]); out.rounds = { n: tr.length, foreign: tr.filter(([, r]) => word.test(r)), empty: tr.filter(([, r]) => !r).map(x => x[0]), sample: Object.fromEntries(['first-round', 'round-of-16', 'quarterfinals', 'semifinals', 'final', '3rd-place-match', 'clausura---quarterfinals', 'torneo-apertura', 'first-round-qualifying', 'knockout-round-playoffs', 'taca-guanabara---final', '2026-27-english-national-league'].map(s => [s, T.cupRound(s)])) };
  out.groups = ['AFC Champions League Elite, Group West', "Women's Nations League, League B, Group 2", 'Copa Colombia, Copa Colombia - Phase 1A - Group B', 'EFL Trophy, Round of 32', 'East Region'].map(T.cupGroup);
  out.seats = ['TBD Home', 'Group C Winner', 'Group D 2nd Place', '3rd Place Group A', 'Quarterfinal 1 Winner', 'Round of 16 3 Winner', 'Winner FC', 'Real Potosí'].map(T.cupSeat); }

// ---------- 2) FA Cup: turlar, penaltılar, ocak ayındaki sonraki tur; teknik metin yok ----------
{ const a = net.calls.length, r = await fx('eng.fa'), n = net.calls.length - a, pen = r.l.filter(m => m.score && m.score.penalty); const again = net.calls.length; clock += 61e3; const r2 = await fx('eng.fa');
  out.fa = { status: r.status, by: r.by, rounds: r.j.rounds, season: r.j.season, kind: r.j.kind, source: r.j.source, pen: pen.map(m => [r.name(m), m.goals.home + '-' + m.goals.away, m.score.penalty.home + '-' + m.score.penalty.away, m.fixture.status.short]), next: r.l.filter(m => m.league.round === '3. Tur').every(m => m.fixture.date >= '2027-01-08' && m.fixture.status.short === 'NS'), requests: n, again: net.calls.length - again, same: r2.l.length === r.l.length, ids: new Set(r.l.map(m => m.fixture.id)).size === r.l.length && r.l.every(m => /^e:eng\.fa:\d+$/.test(m.fixture.id)), logo: r.l.filter(m => m.teams.home.logo).length, sorted: r.l.every((m, i) => !i || r.l[i - 1].fixture.date <= m.fixture.date) };
  const lg = await get('/league?code=eng.fa&season=2026'), ts = await get('/pitch-team-standings?code=eng.fa&season=2026'), st = await get('/standings?league=eng.fa&season=2026'); out.faOld = { league: [lg.status, lg.j.fixtures.length, lg.j.season, lg.j.errors, lg.j.tables.length], tech: /HTTP \d{3}|API-Football|Worker|secret/i.test(lg.t + ts.t + st.t + JSON.stringify(r.j)), table: [ts.status, ts.j.tableType, ts.j.message, ts.j.found], std: [st.status, st.j.message] }; }

// ---------- 3) Libertadores: iki maçlı turlar, gruplar ve grup tabloları ----------
{ const r = await fx('conmebol.libertadores'), t = (await get('/pitch-team-standings?code=conmebol.libertadores&season=2026')).j, q = r.l.filter(m => m.league.round === 'Çeyrek Final'), A = t.tables[0], raw = FX.tab['conmebol.libertadores:2026'].children;
  const same = t.tables.every((x, i) => x.rows.every(z => { const e = raw[i].standings.entries.find(e => e.team.id === z.team.id), v = k => e.stats.find(s => s.name === k).value; return e && z.played === v('gamesPlayed') && z.points === v('points') && z.goalsFor === v('pointsFor') && z.rank === v('rank') && z.h[0] + z.a[0] === z.played; }));
  out.lib = { by: r.by, legs: q.map(m => m.leg), groups: [...new Set(r.l.map(m => m.league.group).filter(Boolean))].length, season: r.j.season, tables: t.tables.length, type: t.tableType, names: t.tables.map(x => x.name), top: [A.rows[0].team.name, A.rows[0].points], same, official: t.official, winInGroup: r.l.filter(m => m.league.group && m.win).length }; }

// ---------- 4) Uluslar Ligi ve Asya Kupası: takvimi sonraki yıla taşan sezon, henüz belli olmayan rakipler ----------
{ const r = await fx('uefa.nations'), t = (await get('/pitch-team-standings?code=uefa.nations&season=2026')).j; out.unl = { by: r.by, season: r.j.season, tables: t.tables.length, names: [t.tables[0].name, t.tables[13].name] };
  const a = await fx('afc.asian.cup', 2027); out.asia = { by: a.by, season: a.j.season, foreign: a.l.filter(m => word.test(a.name(m))).map(a.name), seats: a.l.filter(m => /birincisi|ikincisi|üçüncüsü|galibi|Belli/.test(a.name(m))).map(a.name).slice(0, 4), ids: a.l.filter(m => /birincisi|galibi|Belli/.test(m.teams.home.name)).every(m => m.teams.home.id === '') };
  const e = await fx('uefa.euro'); out.euro = { status: e.status, n: e.l.length, latest: e.j.latest, pending: !!e.j.pending };
  const s = await fx('sco.2'), sl = (await get('/pitch-team-standings?code=sco.2&season=2026')).j; out.sco2 = { by: s.by, kind: s.j.kind, rows: sl.tables[0].rows.length, top: [sl.tables[0].rows[0].team.name, sl.tables[0].rows[0].points], form: sl.tables[0].rows[0].f.length }; }

// ---------- 5) Wikipedia kupaları ve OpenLigaDB: yavaş kaynak nesnesinin satırları ----------
{ for (let i = 0; i < 30; i++) { await T.boardPump(env); await settle(); clock += 60e3; } forget();
  const r = await fx('tur.cup'), n = r.l.find(m => m.score && m.score.penalty); out.tur = { status: r.status, by: r.by, rounds: r.j.rounds, season: r.j.season, credit: r.j.credit && r.j.credit.text, pen: n && [r.name(n), n.score.penalty, n.fixture.status.short], ids: r.l.every(m => /^w:tur\.cup:2026:/.test(m.fixture.id)), old: (await fx('tur.cup', 2020)).j.latest };
  const s = await fx('sui.cup'), day = await get('/fixtures?date=2026-10-16&part=all'); out.sui = { by: s.by, undated: s.j.undated.length, sample: s.j.undated.slice(0, 2).map(m => [m.teams.home.name, m.goals.home, m.goals.away, m.teams.away.name, m.league.round, m.fixture.date, m.fixture.status.short]), marks: [...s.l, ...s.j.undated].filter(m => /\((?:SL|ChL|PL|2I|\d)\)/.test(s.name(m))).length, home: (day.j.response || []).filter(m => m.league.code === 'sui.cup').length };
  const z = await fx('cze.cup'); out.cze = { n: z.l.length, by: z.by, home: (await get('/fixtures?date=2026-07-25&part=all')).j.response.filter(m => m.league.code === 'cze.cup').length };
  const w = await fx('ger.w.1'), t = (await get('/pitch-team-standings?code=ger.w.1&season=2026')).j; out.frauen = { n: w.l.length, kind: w.j.kind, rounds: [w.j.rounds.length, w.j.rounds[0], w.j.rounds[w.j.rounds.length - 1]], credit: w.j.credit.name, found: t.found, source: t.source, rows: t.tables.length && t.tables[0].rows.length, top: t.tables.length && [t.tables[0].rows[0].team.name, t.tables[0].rows[0].played, t.tables[0].rows[0].points], sum: t.tables.length && t.tables[0].rows.every(x => x.played === x.win + x.draw + x.lose && x.h[0] + x.a[0] === x.played), notice: t.notice || '', official: t.official || '' };
  if (FX.wiki['2026–27 Nemzeti Bajnokság I']) { const h = await fx('hun.1'), q = (await get('/pitch-team-standings?code=hun.1&season=2026')).j; out.hun = { found: q.found, rows: q.tables[0].rows.length, top: [q.tables[0].rows[0].team.name, q.tables[0].rows[0].played, q.tables[0].rows[0].points], undated: (h.j.undated || []).length, dated: h.l.length, season: h.j.season, credit: h.j.credit && h.j.credit.text, league: (await get('/league?code=hun.1&season=2026')).j.errors }; } }

// ---------- 6) Canlı skor günün listesinden; kaynak kapalıyken eldeki defter ----------
{ const e = FX.espn['eng.fa:2027'].events.find(x => x.date === '2027-01-08T19:30Z'), uid = Object.keys(T.BD_ESPN).find(k => T.BD_ESPN[k] === 'eng.fa'); clock = RD.parse('2027-01-08T20:10:00Z'); forget();
  const status = { displayClock: "40'", type: { name: 'STATUS_FIRST_HALF', state: 'in', completed: false } }; net.live = { ...e, uid: 's:600~l:' + uid + '~e:' + e.id, status, competitions: [{ ...e.competitions[0], competitors: e.competitions[0].competitors.map((c, i) => ({ ...c, score: i ? '1' : '2' })), status }] };
  await get('/fixtures?date=2027-01-08&part=all'); const r = await fx('eng.fa'), m = r.l.find(x => x.fixture.id === 'e:eng.fa:' + e.id); out.live = [m.fixture.status.short, m.goals.home, m.goals.away, r.cc];
  net.live = null; net.down.add('espn.com'); clock += 13 * 36e5; forget(); const d = await fx('eng.fa'); out.down = [d.status, d.l.length]; const c = await fx('esp.copa_del_rey'); out.cold = [c.status, c.l.length, !!c.j.pending, c.cc]; net.down.clear(); }

// ---------- 7) Yenileme düzeni ve tazelik ----------
{ const now = Date.now(); out.next = { none: Math.round((T.ofNext({ none: 1, M: [] }, now, true) - now) / 864e5), ttl: [T.cupTtl({ pending: true, fixtures: [] }), T.cupTtl({ fixtures: [] }), T.cupTtl({ fixtures: [{ fixture: { date: new RD(now - 30 * 6e4).toISOString(), status: { short: 'NS' } } }] }), T.cupTtl({ fixtures: [{ fixture: { date: new RD(now + 3 * 6e4).toISOString(), status: { short: 'NS' } } }] })] }; }
console.log(JSON.stringify(out)); process.exit(0);
