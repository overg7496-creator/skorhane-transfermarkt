// Madde 22 (23 Ara): hakem defteri. Worker'ın gerçek kodu; 3 gerçek maçın PitchAPI yanıtlarından üretilen lig listeleri; sahte Durable Object'ler (node:sqlite). Ağ yok.
// Beklenen sayılar (kart, penaltı, sonuç) maç planından, Worker'ın kodundan bağımsız hesaplanır.
import { DatabaseSync } from 'node:sqlite';
import fs from 'fs'; import os from 'os'; import path from 'path'; import zlib from 'zlib';
const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'skref-')), file = path.join(dir, 'w.mjs');
fs.writeFileSync(file, fs.readFileSync(process.argv[2], 'utf8') + '\nexport const __t = { stCodes, storePump, storeCall, boardAsk, RF_OBJ, RF_EVERY, MEM, seasonStartYear, ST_PACE, PITCH_BREAKER, rfPart, rfTypo, rfKin, rfLand, rfName, quotaCount, QUOTA, STORE_KEEP, PITCH_EXTRA_LEAGUE_ALIASES };');
process.on('exit', () => fs.rmSync(dir, { recursive: true, force: true }));
const FX = JSON.parse(zlib.gunzipSync(fs.readFileSync(new URL('../fixtures/pitch_store_matches.json.gz', import.meta.url))).toString());
const LEAGUES = [['eng.1', 'l_eng', 'Premier League', 'ENG'], ['tur.1', 'l_tur', 'Super Lig', 'TUR'], ['esp.1', 'l_esp', 'LaLiga', 'ESP'], ['ksa.1', 'l_ksa', 'Saudi Pro League', 'KSA'], ['uefa.champions', 'l_ucl', 'Champions League', 'INT']];
const J = (b, s = 200) => new Response(JSON.stringify(b), { status: s, headers: { 'content-type': 'application/json' } });
const BASE = ['eng.1', 'tur.1', 'bra.1'].map(c => ({ m: FX[c].matches[0], d: FX[c].data[FX[c].matches[0].id] }));
// ---- Maç planı: [lig, yıl, hakem, sarı, kırmızı, verilen penaltı, atılan penaltı, ev golü, deplasman golü, olay listesi var mı, oyuncu ayrıntısı var mı]
const plan = {}, days = {}; let no = 0;
const add = (code, y, ref, yel, red, pk, pg, hs, as, ev = 1, det = 1, day = '') => { const id = 'm_' + String(++no).padStart(6, '0'), k = code + ':' + y; days[k] = (days[k] || 0) + 1; plan[id] = { id, code, y, ref, yel, red, pk, pg, hs, as, ev, det, day: day || new Date(Date.UTC(y, 7, 1) + days[k] * 3 * 864e5).toISOString().slice(0, 10) }; return id; };
const Y = 2026;
for (let i = 0; i < 7; i++) add('eng.1', Y, 'Michael Oliver', 3 + i % 3, i % 4 === 0 ? 1 : 0, i % 3 === 0 ? 1 : 0, i === 0 ? 1 : 0, i % 3, 1); // i=3 ve 6: kaçan penaltı
const late = add('eng.1', Y, 'Michael Oliver', 9, 0, 2, 2, 2, 2, 0); // olay listesi yok: kart bilinmiyor; penaltı oyuncu satırından bilinir
const thin = add('eng.1', Y, 'Michael Oliver', 4, 0, 1, 0, 0, 1, 1, 0); // oyuncu ayrıntısı yok: penaltı bilinmiyor
for (let i = 0; i < 3; i++) add('eng.1', Y, 'Anthony Taylor', 5, 0, 0, 0, 1, 0);
for (let i = 0; i < 6; i++) add('eng.1', 2025, 'Michael Oliver', 4, 0, i % 2, i % 2, 2, i % 2 ? 3 : 1);
for (let i = 0; i < 4; i++) add('tur.1', Y, 'Halil Umut Meler', 6, 1, 1, 1, 3, 1);
add('tur.1', Y, 'Fernando Hernández', 2, 0, 0, 0, 1, 1); add('tur.1', Y, 'Fernando Hernández', 2, 0, 0, 0, 1, 1); // adaş: iki ayrı ülke, yakın sayıda maç
for (let i = 0; i < 3; i++) add('esp.1', Y, 'Fernando Hernández', 7, 0, 0, 0, 0, 0);
for (let i = 0; i < 4; i++) add('esp.1', Y, 'José María Sánchez Martínez', 5, 0, 0, 0, 0, 2); for (let i = 0; i < 2; i++) add('esp.1', 2025, 'Jose Maria Sanchez', 3, 0, 1, 1, 1, 0); // iki yazım, tek kişi
const wrong = add('esp.1', Y, 'Yanlış Ad', 1, 0, 0, 0, 0, 0); add('esp.1', Y, '', 1, 0, 0, 0, 0, 0); // sonradan düzeltilen ad ve hakemi yayımlanmamış maç
add('ksa.1', Y, 'Michael Oliver', 8, 2, 0, 0, 1, 0); // konuk hakem: aynı kişi olduğu kanıtlanamaz, toplama girmez
for (const d of ['2026-09-16', '2026-10-21']) add('uefa.champions', Y, 'Michael Oliver', 4, 0, 1, 1, 2, 0, 1, 1, d); add('uefa.champions', Y, 'Slavko Vinčić', 3, 0, 0, 0, 1, 1, 1, 1, '2026-09-17'); add('uefa.champions', Y, 'Fernando Hernandez', 1, 0, 0, 0, 1, 1, 1, 1, '2026-09-18');
add('uefa.champions', Y, 'Anthony Taylor', 2, 0, 0, 0, 1, 1, 1, 1, Object.values(plan).find(p => p.ref === 'Anthony Taylor').day); // aynı gün iki maç: aynı kişi olamaz, toplama girmez
// ---- PitchAPI yanıtları: gerçek maçın yanıtı, planın hakem/kart/penaltı/skoruyla
const PEN = /^(conceded_penalties|penalties_won|missed_penalty|saved_penalties)$/, net = { calls: [], fail: new Set(), old: false };
const teamOf = (id, side) => { const p = plan[id], b = BASE[Object.keys(plan).indexOf(id) % 3].m; return side ? b.away_team : b.home_team; };
const bodyOf = (id, part) => {
  const p = plan[id], b = BASE[Object.keys(plan).indexOf(id) % 3], j = structuredClone(b.d[part] ?? null), home = b.m.home_team.id, away = b.m.away_team.id;
  if (part === '') { j.match.id = id; j.match.referee = p.ref || null; }
  if (part === '/events') {
    if (!p.ev) return null; const goal = j.events.find(e => e.event_type === 'goal'), card = j.events.find(e => /card/.test(e.event_type));
    j.events = [...j.events.filter(e => e.event_type === 'substitution'), ...Array.from({ length: p.hs + p.as }, (_, i) => ({ ...goal, minute: 10 + i, team_id: i < p.hs ? home : away, is_own_goal: false, is_penalty: i < p.pg })), ...Array.from({ length: p.yel + p.red }, (_, i) => ({ ...card, event_type: i < p.yel ? 'yellowcard' : 'redcard', minute: 60 + i, team_id: i % 2 ? home : away, player: { ...card.player, id: 'p_c' + i, name: 'Oyuncu ' + i } }))];
  }
  if (part === '/players') {
    for (const r of j.players) for (const g of r.stats || []) for (const k of Object.keys(g.stats || {})) if (PEN.test(g.stats[k].key || k) || !p.det && /ShotsOnTarget|shots_on_target/.test(g.stats[k].key || k)) delete g.stats[k];
    const put = (i, key, value) => { const r = j.players.filter(x => (x.stats || []).length)[i]; r.stats[0].stats = { ...r.stats[0].stats, [key]: { key, stat: { value, type: 'integer' } } }; };
    if (p.pk) { put(3, 'conceded_penalties', p.pk); put(4, 'penalties_won', p.pk); if (p.pk > p.pg) put(5, 'missed_penalty', p.pk - p.pg); }
  }
  return j;
};
globalThis.fetch = async url => {
  const u = new URL(String(url && url.url || url)); net.calls.push(u.pathname + u.search);
  if (u.hostname === 'api.pitchapi.dev') {
    if (u.pathname === '/v1/leagues') return J({ data: { leagues: LEAGUES.map(([c, id, name, cc]) => ({ id, name, country_code: cc, seasons: [...new Set(Object.values(plan).filter(p => p.code === c).map(p => p.y + '/' + (p.y + 1)))] })) } });
    let m = /^\/v1\/leagues\/([^/]+)\/matches$/.exec(u.pathname);
    if (m) { const c = LEAGUES.find(l => l[1] === m[1])[0], y = Number(String(u.searchParams.get('season')).slice(0, 4)); return J({ data: { matches: Object.values(plan).filter(p => p.code === c && p.y === y).map(p => ({ id: p.id, date: p.day, time_utc: p.day + 'T19:00:00Z', status: 'finished', matchday: '1', score_home: p.hs, score_away: p.as, home_team: teamOf(p.id, 0), away_team: teamOf(p.id, 1) })) } }); }
    m = /^\/v1\/matches\/([^/]+)(.*)$/.exec(u.pathname);
    if (m && plan[m[1]]) { if (net.fail.has(m[1]) && m[2] === '/players') return J({ error: { code: 'INTERNAL', message: 'x' } }, 500); const b = bodyOf(m[1], m[2]); return b ? J({ data: b }) : J({ error: { code: 'ANALYTICS_UNAVAILABLE', message: 'yok' } }, 404); }
    return J({}, 404);
  }
  if (/\/rest\/v1\/rpc\//.test(u.pathname)) return J(null); if (u.pathname.includes('/rest/v1/')) return J([]);
  if (/wikidata\.org$/.test(u.hostname)) return J(u.searchParams.get('action') === 'wbsearchentities' ? { search: [{ id: 'Q1' }] } : u.searchParams.get('action') === 'query' ? { query: { search: [{ title: 'Q1' }] } } : { entities: { Q1: { id: 'Q1', labels: { en: { value: 'Michael Oliver' } }, claims: { P106: [{ mainsnak: { datavalue: { value: { id: 'Q859528' } } } }], P27: [{ mainsnak: { datavalue: { value: { id: 'Q145' } } } }] } }, Q145: { id: 'Q145', labels: { tr: { value: 'Birleşik Krallık' } }, claims: {} } } });
  return J({}, 404);
};
const RealDate = Date, T0 = RealDate.parse('2026-12-22T09:00:00Z'), started = RealDate.now(); let shift = 0;
globalThis.Date = class extends RealDate { constructor(...a) { if (a.length) super(...a); else super(T0 + RealDate.now() - started + shift); } static now() { return T0 + RealDate.now() - started + shift; } };
const M = await import(file), { SkHub, __t: T } = M, sql = { read: 0, written: 0 };
const makeStorage = () => { const db = new DatabaseSync(':memory:'); return { db, sql: { databaseSize: 4096, exec(q, ...b) { const st = db.prepare(q), read = /^\s*(select|with)/i.test(q), rows = read ? st.all(...b).map(r => ({ ...r })) : []; let w = 0; if (!read) { const r = st.run(...b); w = /^\s*(insert|update|delete)/i.test(q) ? Number(r.changes) || 0 : 0; } sql.read += rows.length; sql.written += w; return { toArray: () => rows, rowsRead: rows.length, rowsWritten: w }; } } }; };
const stores = {}, objects = {}, tasks = [], base = { SUPABASE_URL: 'https://db.example.supabase.co', SUPABASE_SERVICE_ROLE_KEY: 'k', PITCH_API_KEY: 'pk' }; let asks = 0;
const ns = { idFromName: n => n, get: id => ({ fetch: async (r, init) => { asks++; stores[id] ||= makeStorage(); objects[id] ||= new SkHub({ storage: stores[id], waitUntil: p => tasks.push(p) }, { ...base, SK_HUB: ns }); return objects[id].fetch(r instanceof Request ? r : new Request(r, init)); } }) };
const env = { ...base, SK_HUB: ns }, restart = () => { for (const k in objects) delete objects[k]; T.MEM.clear(); }; // bellekteki hazır yanıtlar da düşer
T.stCodes.memo = LEAGUES.map(l => l[0]); T.ST_PACE.gapMs = 0;
const pump = async (max = 60) => { const log = []; for (let i = 0; i < max; i++) { const l = await T.storePump(env); log.push(...l); if (l.some(x => x[0] === 'hata') || !l.some(x => x[1] && x[1].more)) break; } return log; };
const step = async () => { const { text, ...m } = await T.boardAsk(env, T.RF_OBJ, { op: 'step' }, 30e3); return m; }, steps = async (n = 30) => { const log = []; for (let i = 0; i < n; i++) { const m = await step(); log.push(m); if (m.next > Date.now()) break; } return log; };
const get = async p => { restart(); const r = await M.default.fetch(new Request('https://x.dev' + p), env, { waitUntil: x => tasks.push(x) }); return { status: r.status, body: await r.json().catch(() => null) }; };
const q = o => '/referee-stats?' + new URLSearchParams(o), out = {};
// Beklenen değerler: plandan, bağımsız hesap
const expect = pick => { const L = Object.values(plan).filter(pick), c = L.filter(p => p.ev), k = L.filter(p => p.det); return { matches: L.length, cardMatches: c.length, yellow: c.reduce((s, p) => s + p.yel, 0), red: c.reduce((s, p) => s + p.red, 0), penaltyMatches: k.length, penalties: k.reduce((s, p) => s + p.pk, 0), home: L.filter(p => p.hs > p.as).length, draw: L.filter(p => p.hs === p.as).length, away: L.filter(p => p.hs < p.as).length }; };
const seen = b => { const t = b.total; return { matches: t[0], cardMatches: t[1], yellow: t[2], red: t[3], penaltyMatches: t[4], penalties: t[5], home: t[10], draw: t[11], away: t[12] }; };
const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);

// 1) Depo dolar, defter kurulur; İngiliz hakem: Premier Lig (iki sezon) + Şampiyonlar Ligi; Suudi Arabistan'daki tek maç ayrı bildirilir
{
  const l1 = await pump(); out.empty = (await get(q({ name: 'Michael Oliver', code: 'eng.1' }))).body.available; await T.storeCall(env, Y, { op: 'archive' }); const l2 = await pump(); const s = await steps();
  const a = (await get(q({ name: 'Michael Oliver', code: 'eng.1' }))).body, ex = expect(p => p.ref === 'Michael Oliver' && /^(eng|uefa)/.test(p.code));
  out.one = { ok: same(seen(a), ex), got: seen(a), ex, name: a.name, country: a.country, others: a.others, sample: a.sample, per: [a.yellowPerMatch, a.redPerMatch, a.penaltiesPerMatch], leagues: a.rows.map(r => [r[0], r[1], r[2][0], r[3]]), last: a.last.length, lastSorted: a.last.every((m, i, x) => !i || x[i - 1][3] >= m[3]), teams: a.last.every(m => a.teams[m[4]] && a.teams[m[5]]), pending: a.pending, dates: [a.total[13], a.total[14]], err: [...l1, ...l2].filter(x => x[0] === 'hata' || x[1] && x[1].error).slice(0, 2), stepErr: s.filter(x => x.error).length };
  out.unknown = { noEvents: a.last.concat().find(m => m[2] === late)?.slice(8, 12) ?? 'yok', noDetail: a.last.find(m => m[2] === thin)?.slice(8, 12) ?? 'yok' };
}
// 2) Kimlik kuralları
{
  const by = async o => { const b = (await get(q(o))).body; return b.available ? [b.country, b.matches, b.others.map(x => x.slice(0, 2))] : [b.choices || b.message.slice(0, 40), (b.others || []).map(x => x.slice(0, 2))]; };
  out.id = { wikidata: await by({ name: 'Michael Oliver', country: 'Birleşik Krallık' }), guest: await by({ name: 'Michael Oliver', code: 'ksa.1' }), ucl: await by({ name: 'Michael Oliver', code: 'uefa.champions' }), twin: await by({ name: 'Fernando Hernández' }), twinTur: await by({ name: 'Fernando Hernández', code: 'tur.1' }), twinEsp: await by({ name: 'Fernando Hernández', country: 'İspanya' }), abroad: await by({ name: 'Slavko Vinčić', country: 'Slovenya' }), other: await by({ name: 'Anthony Taylor', country: 'İtalya' }), sameDay: await by({ name: 'Anthony Taylor', country: 'İngiltere' }), long: await by({ name: 'José María Sánchez Martínez', code: 'esp.1' }), short: await by({ name: 'José María Sánchez', country: 'İspanya' }), typo: await by({ name: 'Anthony Tayler', country: 'İngiltere' }), alt: await by({ name: 'M. Oliver', alt: 'Michael Oliver', country: 'İngiltere' }), none: await by({ name: 'Hiç Olmayan', code: 'eng.1' }) };
  const L = ['jose sanchez lopez', 'jose sanchez perez', 'jose sanchez', 'ali can', 'ali veli can'];
  out.rules = { part: [T.rfPart('jose sanchez', 'jose maria sanchez'), T.rfPart('juan sanchez', 'jose maria sanchez'), T.rfPart('oliver', 'michael oliver')], ambiguous: T.rfKin(L, 'jose sanchez'), kin: T.rfKin(L, 'ali can'), typo: [T.rfTypo('orel grinfeld', 'orel grinfeeld'), T.rfTypo('robert jones', 'robert jonas'), T.rfTypo('ali kaya', 'ali kava'), T.rfTypo('robert jones', 'roberto jonas')], land: ['Türkiye', 'Amerika Birleşik Devletleri', 'Suudi Arabistan', 'Slovenya', '', 'Birleşik Krallık'].map(T.rfLand), names: [T.rfName('-'), T.rfName('TBD'), T.rfName('Þorvaldur Árnason')] };
}
// 3) Eski maçlar: penaltı alanı yokken okunmuş kayıtlar maç başına tek istekle tamamlanır; bir kez hata veren yeniden denenir, ayrıntısı olmayan sorulmaz
{
  const db = stores['pitch-' + Y].db; db.exec("DELETE FROM pk"); db.exec("UPDATE pl SET pv=0"); db.exec("UPDATE meta SET v='0' WHERE k='idle'"); stores['board-ref'].db.exec("DELETE FROM meta WHERE k='rf:next'"); restart(); await steps();
  const before = (await get(q({ name: 'Michael Oliver', code: 'eng.1' }))).body, bad = Object.values(plan).find(p => p.code === 'tur.1').id; net.fail.add(bad); net.calls.length = 0; restart();
  await pump(); const calls = net.calls.filter(c => /\/v1\/matches\//.test(c)), first = calls.length, perMatch = Math.max(...Object.values(calls.reduce((o, c) => (o[c] = (o[c] || 0) + 1, o), {}))); net.fail.clear(); const cut = await (async () => { const d = stores['pitch-' + Y].db, all = d.prepare('SELECT code,b FROM pk').all(); d.exec("DELETE FROM pk"); d.exec("UPDATE pl SET pv=0"); d.exec("UPDATE meta SET v='0' WHERE k='idle'"); restart(); for (const id in plan) net.fail.add(id); const l = await pump(2), left = d.prepare('SELECT b FROM pk').all().flatMap(r => Object.entries(JSON.parse(r.b))).filter(([k]) => k !== thin).length; net.fail.clear(); d.exec("DELETE FROM pk"); for (const r of all) d.prepare('INSERT INTO pk(code,b) VALUES(?,?)').run(r.code, r.b); d.exec("UPDATE pl SET pv=1"); T.PITCH_BREAKER && Object.assign(T.PITCH_BREAKER, { fails: 0, until: 0 }); return { more: l.at(-1)[1]?.more ?? null, closed: left }; })();
  shift += 11 * 60e3; restart(); await steps(); const after = (await get(q({ name: 'Michael Oliver', code: 'eng.1' }))).body, tr = (await get(q({ name: 'Halil Umut Meler', code: 'tur.1' }))).body;
  out.scan = { known: [before.total[4], after.total[4]], ok: same(seen(after), out.one.ex), goals: before.total[6], first, stored: Object.values(plan).filter(p => p.y === Y).length, thin: calls.some(c => c.includes(thin)), perMatch, tur: [tr.total[4], tr.total[5]], onlyPlayers: calls.every(c => /\/players$/.test(c)), cut };
}
// 4) Boşta iş yok; değişen tek ligde yalnız değişen hakem yazılır; düzeltilen ad eskisinde kalmaz
{
  await steps(); shift += 6 * 60e3; await T.boardAsk(env, T.RF_OBJ, { op: 'status' }); sql.read = sql.written = 0; asks = 0; const idle = await step(); out.idle = { leagues: idle.leagues, wrote: idle.wrote, written: sql.written, asks };
  const at = Date.now(), again = await step(); out.sleep = { next: again.next > at, year: again.year ?? null };
  const p = plan[wrong]; p.ref = 'José María Sánchez Martínez'; const db = stores['pitch-' + Y].db; db.prepare("UPDATE pm SET ref=? WHERE mid=?").run(p.ref, wrong); db.prepare("UPDATE pl SET ver=ver+1 WHERE code='esp.1'").run(); shift += 6 * 60e3; restart(); const w = await steps(3);
  const old = (await get(q({ name: 'Yanlış Ad', code: 'esp.1' }))).body, now = (await get(q({ name: 'José María Sánchez Martínez', code: 'esp.1' }))).body;
  out.fix = { wrote: w.map(x => x.wrote).filter(Boolean), old: old.available, matches: now.matches };
}
// 5) Arama ve denetim uçları
{
  const s = await get('/search?type=referee&q=oliver'), h = await get('/search?type=referee&q=sanch'), st = await get('/referee-status?full=1');
  out.search = { oliver: (s.body.items || s.body.response || []).map(x => [x.name, x.qid || '', x.country, x.matches ?? null, x.source]), sanch: (h.body.items || h.body.response || []).map(x => [x.name, x.country, x.matches ?? null, x.source]) };
  out.status = { status: st.status, referees: st.body.referees, leagues: st.body.leagues.map(l => l.slice(0, 4)).sort((a, b) => a[0] < b[0] ? -1 : 1), multi: st.body.multi.map(x => x[0]).sort(), same: st.body.same, kin: st.body.kin.map(x => x.slice(1, 3)) };
  out.bad = [(await get('/referee-stats')).status, (await get(q({ name: 'A B', code: 'eng.1;x' }))).status];
}
out.size = Math.round(stores['board-ref'].db.prepare('SELECT sum(length(b)) AS n FROM rf').get().n / Object.values(plan).filter(p => p.ref).length);
console.log(JSON.stringify(out));
