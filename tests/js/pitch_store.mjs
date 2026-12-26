// Madde 7 (22 Ara): 77 ligin maç deposu — Worker'ın gerçek kodu, gerçek 6 maçın PitchAPI yanıtları, node:sqlite ile sahte DO depolaması.
import { DatabaseSync } from 'node:sqlite';
import fs from 'fs'; import os from 'os'; import path from 'path'; import zlib from 'zlib';
const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'skstore-')), file = path.join(dir, 'w.mjs');
fs.writeFileSync(file, fs.readFileSync(process.argv[2], 'utf8') + '\nexport const __t = { stCodes, stActiveYears, stMatchRow, stSlotRole, stLineRate, skRate, stRead, stStatMap, SL, SP, ST_SI, ST_TI, ST_TEAM_KEYS, ST_METRICS, storePump, storeAsk, storeCall, pitchDb, probableXIData, pitchStorePlayerMatches, QUOTA, QUOTA_PLAN, QUOTA_PLATFORM, quotaUsed, MEM, seasonStartYear, SUBREQ, pitchNorm, ST_DAY_REQUESTS, ST_PACE, PITCH_BREAKER };');
process.on('exit', () => fs.rmSync(dir, { recursive: true, force: true }));
const FX = JSON.parse(zlib.gunzipSync(fs.readFileSync(new URL('../fixtures/pitch_store_matches.json.gz', import.meta.url))).toString());
const LEAGUES = [['eng.1', 'l_eng', 'Premier League', 'ENG'], ['bra.1', 'l_bra', 'Serie A', 'BRA'], ['tur.1', 'l_tur', 'Super Lig', 'TUR'], ['lva.1', 'l_lva', 'Virsliga', 'LVA'], ['tur.2', 'l_tu2', '1. Lig', 'TUR']];
const J = (b, s = 200) => new Response(JSON.stringify(b), { status: s, headers: { 'content-type': 'application/json' } });
// Ağ: PitchAPI (gerçek yanıt biçimi) ve Supabase RPC'leri
const net = { pitch: 0, calls: [], rpc: [], missing: new Set(), fail: new Set(), lists: {}, meta: '', official: {}, old: {}, perCall: 0 };
for (const [code] of LEAGUES) net.lists[code] = { seasons: { '2026': FX[code].matches.slice() }, data: { ...FX[code].data } };
const seasonName = (code, y) => /\//.test(FX[code].season) ? y + '/' + (Number(y) + 1) : String(y);
globalThis.fetch = async (url, opt) => {
  const u = new URL(String(url && url.url || url)); net.calls.push(u.pathname + u.search);
  if (u.hostname === 'api.pitchapi.dev') {
    net.pitch++; net.perCall++;
    if (u.pathname === '/v1/leagues') return J({ data: { leagues: LEAGUES.map(([code, id, name, cc]) => ({ id, name, country_code: cc, seasons: Object.keys(net.lists[code].seasons).map(y => seasonName(code, y)) })) } });
    let m = /^\/v1\/leagues\/([^/]+)\/matches$/.exec(u.pathname);
    if (m) { const code = LEAGUES.find(l => l[1] === m[1])[0]; return J({ data: { matches: net.lists[code].seasons[String(u.searchParams.get('season')).slice(0, 4)] || [] } }); }
    m = /^\/v1\/matches\/([^/]+)(.*)$/.exec(u.pathname);
    if (m) {
      if (net.fail.has(m[1])) return J({ error: { code: 'INTERNAL', message: 'x' } }, 500);
      if (net.limit > 0 && --net.limit === 0) { net.limited = (net.limited || 0) + 1; return new Response(JSON.stringify({ error: { code: 'RATE_LIMIT_EXCEEDED', message: 'x' } }), { status: 429, headers: { 'content-type': 'application/json', 'Retry-After': '20' } }); }
      const base = m[1].split('~')[0], hit = LEAGUES.map(([c]) => net.lists[c].data[base]).find(Boolean), body = hit && hit[m[2]];
      if (!body || net.missing.has(m[1]) && m[2]) return J({ error: { code: 'ANALYTICS_UNAVAILABLE', message: 'yok' } }, 404);
      return J({ data: body });
    }
    return J({}, 404);
  }
  const rpc = /\/rest\/v1\/rpc\/(\w+)/.exec(u.pathname);
  if (rpc) { const a = opt && opt.body ? JSON.parse(opt.body) : {}; net.rpc.push([rpc[1], a]); if (rpc[1] === 'sk_pitch_scout_meta') return J(net.meta); if (rpc[1] === 'sk_pitch_official') return J(net.official[a.p_code] || {}); if (rpc[1] in net.old) return J(net.old[rpc[1]]); return J(null); }
  if (u.pathname.includes('/rest/v1/')) return J([]);
  return J({}, 404);
};
// Sabit saat: depo kuralları maçın yaşına bakar (ör. maçtan 30 saat sonraki tek düzeltme okuması). Gerçek saatle test, takvim ilerledikçe
// kendiliğinden bozuluyordu (22 Ara 12.45'ten sonra 21 Aralık maçının düzeltme okuması 8. adıma denk geldi).
const RealDate = Date, realNow = RealDate.now, T0 = RealDate.parse('2026-12-22T09:00:00Z'), started = realNow(); let shift = 0;
globalThis.Date = class extends RealDate { constructor(...a) { if (a.length) super(...a); else super(T0 + realNow() - started + shift); } static now() { return T0 + realNow() - started + shift; } };
const M = await import(file), { SkHub, __t: T } = M, { SL, SP, ST_SI, ST_TI } = T;
const sqlStats = { read: 0, written: 0 };
const makeStorage = () => {
  const db = new DatabaseSync(':memory:');
  return { db, sql: { databaseSize: 4096, exec(q, ...b) { const st = db.prepare(q), read = /^\s*(select|with)/i.test(q); const rows = read ? st.all(...b).map(r => ({ ...r })) : []; let w = 0; if (!read) w = Number(st.run(...b).changes) || 0; sqlStats.read += rows.length; sqlStats.written += w; return { toArray: () => rows, rowsRead: rows.length, rowsWritten: w }; } } };
};
const stores = {}, objects = {}, tasks = [], perCall = [];
const base = { SUPABASE_URL: 'https://db.example.supabase.co', SUPABASE_SERVICE_ROLE_KEY: 'k', PITCH_API_KEY: 'pk' };
const ns = { idFromName: n => n, get: id => ({ fetch: async (r, init) => {
  stores[id] ||= makeStorage(); objects[id] ||= new SkHub({ storage: stores[id], waitUntil: p => tasks.push(p) }, { ...base, SK_HUB: ns });
  const before = net.pitch; const res = await objects[id].fetch(r instanceof Request ? r : new Request(r, init)); perCall.push(net.pitch - before); return res;
} }) };
const env = { ...base, SK_HUB: ns }, restart = () => { for (const k in objects) delete objects[k]; };
T.stCodes.memo = ['tur.1', 'eng.1', 'tur.2', 'bra.1', 'lva.1'];
const Y = T.seasonStartYear(), out = { year: Y, codes: 0 };
const call = (q, y = Y) => T.storeCall(env, y, q), rows = (y, q, ...b) => stores['pitch-' + y].db.prepare(q).all(...b);
T.ST_PACE.gapMs = 0; // testte çağrılar arasında beklenmez (aralık 13. adımda ölçülür)
const pumpAll = async (max = 40) => { const log = []; for (let i = 0; i < max; i++) { const l = await T.storePump(env); log.push(...l); const last = l[l.length - 1]; if (!last || last[0] === 'hata' || !l.some(x => x[1] && x[1].more)) break; } return log; };

// 1) Satır üretici: gerçek maçlarda oyuncu toplamları sağlayıcının takım toplamlarına eşit
{
  const res = {};
  for (const [code] of LEAGUES) for (const m of FX[code].matches) {
    const d = FX[code].data[m.id], b = { info: d[''], players: d['/players'], adv: d['/advanced/players'], lineups: d['/lineups'], events: d['/events'], stats: d['/stats'], advTeam: d['/advanced'] };
    const r = T.stMatchRow([m.id, m.time_utc, m.matchday, m.home_team.id, m.away_team.id, m.score_home, m.score_away, 2], b, null), L = r.lines;
    const sum = (side, col) => L.filter(l => l[SL.app] === 1 && l[2] === (side ? m.away_team.id : m.home_team.id)).reduce((s, l) => s + (l[SL[col]] || 0), 0);
    const diff = {}; for (const [c, tk, tol] of [['sh', 'sh', 0], ['xg', 'xg', .06], ['tk', 'tk', 0], ['int', 'int', 0], ['clr', 'clr', 0], ['pas', 'pas', 0], ['pasOk', 'pasOk', 0], ['fl', 'fl', 0], ['sv', 'sv', 0], ['r', 'r', 0], ['box', 'box', 0]]) { const d2 = [0, 1].map(s => Math.abs(sum(s, c) - r.ts[s][ST_TI[tk]])); if (Math.max(...d2) > tol) diff[c] = d2; }
    res[code + ':' + m.id] = { diff, goals: [sum(0, 'g') + 0, sum(1, 'g') + 0], score: [m.score_home, m.score_away], starters: L.filter(l => l[SL.st] === 1).length, gk: [0, 1].map(s => L.filter(l => l[SL.st] === 1 && l[SL.gk] === 1 && l[2] === (s ? m.away_team.id : m.home_team.id)).length), minutes: [sum(0, 'min'), sum(1, 'min')], ref: r.ref, ven: r.ven, n: r.n, noRole: L.filter(l => l[SL.st] === 1 && !l[SL.pos]).length };
  }
  const md = FX['eng.1'].matches[1], d = FX['eng.1'].data[md.id], r = T.stMatchRow([md.id, md.time_utc, '1', md.home_team.id, md.away_team.id, md.score_home, md.score_away, 2], { info: d[''], players: d['/players'], adv: d['/advanced/players'], lineups: d['/lineups'], events: d['/events'], stats: d['/stats'], advTeam: d['/advanced'] }, null);
  const gomes = r.lines.find(l => l[1] === 'João Gomes'), lva = (() => { const m = FX['lva.1'].matches[0], x = FX['lva.1'].data[m.id]; return T.stMatchRow([m.id, m.time_utc, '1', m.home_team.id, m.away_team.id, m.score_home, m.score_away, 2], { info: x[''], players: x['/players'], adv: x['/advanced/players'], lineups: x['/lineups'], events: x['/events'], stats: x['/stats'], advTeam: x['/advanced'] }, null); })();
  // Kaynakta olmayan değer sıfır yazılmaz: Letonya'da isabetli şut anahtarı hiç yok → null
  out.rows = { res, secondYellow: gomes && [gomes[SL.y], gomes[SL.r], gomes[SL.min]], lvaSot: [...new Set(lva.lines.filter(l => l[SL.app] === 1).map(l => l[SL.sot] ?? null))], lvaShots: lva.lines.filter(l => l[SL.app] === 1 && l[SL.sh] == null).length };
}
// 2) Kendi kalesine gol ve penaltı: gol yiyen takımın oyuncusuna yazılır, gol sayısına girmez
{
  const m = FX['tur.1'].matches[0], d = FX['tur.1'].data[m.id], away = m.away_team.id, home = m.home_team.id, ev = JSON.parse(JSON.stringify(d['/events'].events));
  const goal = ev.find(e => e.event_type === 'goal' && e.team_id === home), def = d['/lineups'].away.starters[3];
  goal.is_own_goal = true; goal.player = { id: '', name: def.name };
  const pen = ev.filter(e => e.event_type === 'goal' && e.team_id === home)[1]; pen.is_penalty = true;
  const r = T.stMatchRow([m.id, m.time_utc, '1', home, away, m.score_home, m.score_away, 2], { info: d[''], players: d['/players'], adv: d['/advanced/players'], lineups: d['/lineups'], events: { events: ev }, stats: d['/stats'], advTeam: d['/advanced'] }, null);
  const og = r.lines.filter(l => l[SL.og]), p = r.lines.filter(l => l[SL.pen]);
  out.own = { og: og.map(l => [l[1] === def.name, l[2] === away, l[SL.og]]), pen: p.map(l => [l[1] === pen.player.name, l[2] === home]), kinds: r.ev.filter(e => /[gpo]/.test(e[0])).map(e => e[0]).join('') };
}
// 3) Doldurma: her maç bir kez, çağrı başına 50 alt istek sınırının altında, toplam = çift sayım yok
{
  // Her ligde 9 kopya maç: farklı kimlik, iki gün arayla (aynı iki takımın 36 saat içindeki iki kaydı mükerrer sayılır)
  for (const [code] of LEAGUES) { const l = net.lists[code], b = FX[code].matches[0]; for (let i = 1; i <= 8; i++) l.seasons['2026'].push({ ...b, id: b.id + '~' + i, time_utc: '2026-07-' + String(2 * i - 1).padStart(2, '0') + 'T19:00:00Z', date: '2026-07-' + String(2 * i - 1).padStart(2, '0') }); l.seasons['2026'].push({ ...b, id: b.id + '~next', time_utc: '2027-03-01T19:00:00Z', date: '2027-03-01', status: 'not_started', score_home: null, score_away: null }); }
  net.meta = ''; const eng = FX['eng.1'].matches[0], sx = FX['eng.1'].data[eng.id]['/lineups'].home.starters;
  net.meta = ['p_x|1|2000-01-01|1|CF|Türkiye|right|180', ...sx.map((s, i) => [s.player_id || s.id, 1000 + i, '200' + (i % 8) + '-05-05', 1e6 * (i + 1), i === 9 ? 'CF' : 'CM', 'İngiltere', 'right', 180].join('|'))].join('\n');
  net.official = { 'tur.1': { [FX['tur.1'].matches[0].id]: { [FX['tur.1'].data[FX['tur.1'].matches[0].id]['/lineups'].home.starters[0].player_id]: 9.1 } } };
  perCall.length = 0; const first = await T.storePump(env), st0 = await call({ op: 'status', full: true });
  const log = [...first, ...await pumpAll()], st = await call({ op: 'status', full: true });
  const dup = rows(Y, 'SELECT count(*) AS n, count(DISTINCT mid) AS d, sum(n>0) AS s FROM pm')[0];
  out.fill = { firstCalls: first.length, partial: [st0.sum.stored, st0.sum.completed], maxSubrequests: Math.max(...perCall), sum: st.sum, dup, states: st.leagues.map(l => [l.code, l.state, l.completed, l.stored, l.season]), errors: log.filter(x => x[0] === 'hata' || x[1] && x[1].error).slice(0, 3), order: [...new Set(log.filter(x => x[1] && x[1].code).map(x => x[1].code))] };
}
// 4) Boşta: iş yokken ağ isteği ve satır okuması yok denecek kadar az
{
  const n = net.pitch; sqlStats.read = 0; sqlStats.written = 0; const l = await T.storePump(env), idle = l.filter(x => x[0] === Y);
  out.idle = { calls: idle.length, idle: idle.every(x => x[1].idle), net: net.pitch - n, read: sqlStats.read, written: sqlStats.written };
}
// 5) Toplamlar: 10 maçlık eng.1 (9 kopya + 1 farklı maç) → bir oyuncunun golü = maç golü × kopya
{
  restart();
  const lead = await T.storeAsk(env, Y, { op: 'leaders', code: 'eng.1', metric: 'goals', top: 5 }), saka = lead.data.rows.find(r => /Saka/.test(r.player));
  const rate = await call({ op: 'leaders', code: 'eng.1', metric: 'rating', top: 100 }), saves = await call({ op: 'leaders', code: 'lva.1', metric: 'saves', top: 100 }), sot = await call({ op: 'leaders', code: 'lva.1', metric: 'shotsOnTarget', top: 5 });
  const off = await call({ op: 'leaders', code: 'tur.1', metric: 'rating', top: 200 });
  out.leaders = { ready: lead.ready, matches: lead.data.matches, ext: lead.data.matchesWithExtendedStats, keys: Object.keys(lead.data.rows[0]).sort(), saka: saka && [saka.value, saka.appearances, saka.team], sorted: rate.rows.every((r, i, a) => !i || a[i - 1].value >= r.value), rateRange: [Math.min(...rate.rows.map(r => r.value)), Math.max(...rate.rows.map(r => r.value))], savesPlayers: saves.rows.length, sotRows: sot.rows.length, official: off.rows.filter(r => r.officialMatches > 0).map(r => [r.officialMatches, r.estimatedMatches]) };
  const table = await call({ op: 'teamTable', code: 'eng.1' }), ars = table.find(t => t.name === 'Arsenal'), season = await call({ op: 'teamSeason', code: 'eng.1', team: 'Arsenal' }), tp = await call({ op: 'teamPlayers', code: 'eng.1', team: 'Arsenal' });
  out.team = { ars: ars && [ars.matches, ars.goals_pm, ars.conceded_pm, ars.points_pm, ars.clean_sheet_pct, ars.shots_pm, ars.xg_pm, ars.xga_pm, ars.pass_acc, ars.possession, ars.ppda != null], season: [season.matches, season.wins, season.draws, season.losses, season.goalsFor, season.goalsAgainst, season.points, season.home.matches, season.away.matches, season.form.join('')], keys: Object.keys(season).sort(), players: [tp.totalMatches, tp.leagueMatchCount, tp.players.length, tp.team.form.length], pkeys: Object.keys(tp.players[0]).sort(), sumGoals: tp.players.reduce((s, p) => s + p.goals, 0) };
  const pid = FX['eng.1'].data[FX['eng.1'].matches[0].id]['/players'].players.find(p => /Saka/.test(p.player.name)).player.id;
  const any = await call({ op: 'playerAny', pid, name: '', limit: 4 }), byName = await call({ op: 'playerAny', pid: '', name: 'bukayo saka', limit: 60 }), car = await call({ op: 'career', pid }), week = await call({ op: 'week', code: 'eng.1', dates: ['2026-07-03'] }), last = await call({ op: 'lastLines', code: 'eng.1', team: 'Arsenal', before: '2026-07-08', limit: 3 }), roster = await call({ op: 'teamRoster', team: 'Arsenal' }), names = await call({ op: 'teamNames', code: 'eng.1' }), refs = await call({ op: 'refs', code: 'eng.1' }), fx = await call({ op: 'fixtures', code: 'eng.1' });
  out.read = { any: any.map(r => r.played_at), anyKeys: Object.keys(any[0]).sort(), est: any[0].line[7] > 0 && any[0].line[6] == null, byName: byName.length, career: car.map(c => [c.code, c.apps, c.totals.g, c.totals.min]), week: [week.length, week[0].lines.length > 20, week[0].home.name, week[0].score], last: last.map(r => r.played_at), roster: [roster.team, roster.matches, roster.players.length > 15, roster.players.every(p => p.apps <= 9)], names: names.length, refs: refs.map(r => [r[0], r[1]]).sort(), fixtures: [fx.m.length, fx.m.filter(m => m[7] === 0).length, fx.season] };
}
// 6) Keşif sorgusu: 5 lig tek istekte; süzgeçler; hepsi hazır
{
  const all = await call({ op: 'scout', metric: 'goals', limit: 50 }), young = await call({ op: 'scout', metric: 'minutes', ageMin: 20, ageMax: 22 }), mv = await call({ op: 'scout', metric: 'minutes', mvMin: 5e6, mvMax: 7e6 }), gk = await call({ op: 'scout', metric: 'rating', pos: ['GK'] }), name = await call({ op: 'scout', metric: 'minutes', q: 'sak' }), one = await call({ op: 'scout', metric: 'goals', codes: ['lva.1'] }), p90 = await call({ op: 'scout', metric: 'goals', per: 'p90', codes: ['tur.1'] }), page = await call({ op: 'scout', metric: 'goals', limit: 5, offset: 5 });
  out.scout = { cover: all.coverage, total: all.total, first: all.rows[0], leaguesInRows: new Set(all.rows.map(r => r.code)).size, sorted: all.rows.every((r, i, a) => !i || a[i - 1].value >= r.value), young: young.rows.map(r => r.age), mv: mv.rows.map(r => r.marketValue), gk: [...new Set(gk.rows.map(r => r.pos))], name: name.rows.map(r => r.name), one: [...new Set(one.rows.map(r => r.code))], p90: p90.rows[0] && p90.rows[0].value, page: page.rows.map(r => r.rank), same: JSON.stringify(all.rows.slice(5, 10).map(r => r.id)) === JSON.stringify(page.rows.map(r => r.id)), bytes: JSON.stringify(all).length };
}
// 6b) Madde 9: /league-stats tek yanıtındaki HER sıralama, o ölçü tek başına sorulduğunda gelen sıralamayla birebir aynı; takım satırları elle hesapla aynı
{
  const res = {}, KINDS = T.ST_METRICS;
  for (const [code] of LEAGUES) {
    const d = await call({ op: 'leagueStats', code }), bad = []; let lists = 0, rowsSeen = 0;
    for (const metric of Object.keys(KINDS)) for (const per of KINDS[metric][1] === 0 ? ['total', 'p90'] : ['total']) {
      const s = await call({ op: 'scout', metric, per, codes: [code], limit: 10 }), m = d.M[metric], n = m ? per === 'p90' ? m[2] : m[0] : 0, l = m ? per === 'p90' ? m[3] : m[1] : []; lists++; rowsSeen += l.length;
      const a = JSON.stringify([s.total, s.rows.map(r => [r.id, r.name, r.value, r.team, r.apps, r.minutes || 0, r.ratingMatches, r.ratingOfficial])]), b = JSON.stringify([n, l.map(([i, v]) => { const p = d.P[i]; return [p[0], p[1], v, (d.T[p[2]] || [])[1], p[5], p[6], p[7], p[8]]; })]); if (a !== b) bad.push([metric, per, a.slice(0, 160), b.slice(0, 160)]);
    }
    // Takım satırları: fikstür listesinden bağımsız hesap
    const fx = (await call({ op: 'fixtures', code })).m.filter(m => m[7] === 2).sort((x, y) => x[1] < y[1] ? -1 : 1), hand = {}; for (const m of fx) for (const [t, o, home] of [[m[3], [m[5], m[6]], 1], [m[4], [m[6], m[5]], 0]]) (hand[t] ||= []).push([...o, home]);
    const longest = (l, ok) => Math.max(0, ...l.map(ok).map(v => v ? 1 : 0).join('').split('0').map(x => x.length)), tail = (l, ok) => /1*$/.exec(l.map(ok).map(v => v ? 1 : 0).join(''))[0].length, r2 = v => Math.round(v * 100) / 100, wrong = [];
    for (const [ti, ...v] of d.R) {
      const o = Object.fromEntries(d.K.map((k, i) => [k, v[i]])), l = hand[d.T[ti][0]], w = l.filter(x => x[0] > x[1]).length, e = l.filter(x => x[0] === x[1]).length, gf = l.reduce((s, x) => s + x[0], 0), ga = l.reduce((s, x) => s + x[1], 0);
      const want = { matches: l.length, wins: w, draws: e, losses: l.length - w - e, goals: gf, conceded: ga, goal_diff: gf - ga, points_pm: r2((3 * w + e) / l.length), goals_pm: r2(gf / l.length), conceded_pm: r2(ga / l.length), home_wins: l.filter(x => x[2] && x[0] > x[1]).length, away_wins: l.filter(x => !x[2] && x[0] > x[1]).length, clean_sheets: l.filter(x => !x[1]).length, failed_to_score: l.filter(x => !x[0]).length, run_wins: tail(l, x => x[0] > x[1]), run_unbeaten: tail(l, x => x[0] >= x[1]), run_scored: tail(l, x => x[0] > 0), run_clean: tail(l, x => !x[1]), best_wins: longest(l, x => x[0] > x[1]), best_unbeaten: longest(l, x => x[0] >= x[1]), best_scored: longest(l, x => x[0] > 0), best_clean: longest(l, x => !x[1]) };
      for (const k in want) if (o[k] !== want[k]) wrong.push([d.T[ti][1], k, o[k], want[k]]);
    }
    const table = await call({ op: 'teamTable', code }), adv = d.R.every(([ti, ...v]) => { const t = table.find(x => x.id === d.T[ti][0]); return !t || ['xg_pm', 'shots_pm', 'possession', 'pass_acc', 'ppda'].every(k => (t[k] ?? null) === (v[d.K.indexOf(k)] ?? null)); });
    res[code] = { state: d.state, done: d.done, lists, rows: rowsSeen, bad: bad.slice(0, 3), teams: d.R.length, hand: Object.keys(hand).length, wrong: wrong.slice(0, 3), adv, S: d.S && [d.S.n, d.S.goals, fx.reduce((s, m) => s + m[5] + m[6], 0)], metrics: Object.keys(d.M).length, sot: 'shotsOnTarget' in d.M, bytes: JSON.stringify(d).length, crest: d.T.every(t => t[1]), photo: d.P.filter(p => p[3]).length };
  }
  const none = await T.storeCall(env, 2022, { op: 'leagueStats', code: 'eng.1' }), first = await T.storeCall(env, 2031, { op: 'leagueStats', code: 'eng.1' }), get = async p => { const r = await M.default.fetch(new Request('https://x.dev' + p), env, { waitUntil: x => tasks.push(x) }); return { status: r.status, body: await r.json().catch(() => null) }; };
  const a = await get('/league-stats?code=eng.1&season=' + Y); await Promise.allSettled(tasks.splice(0)); const sum = await get('/league-stats?code=eng.1'), old = await get('/league-stats?code=eng.1&season=2015'), bad = await get('/league-stats?code=yok.9'), badYear = await get('/league-stats?code=eng.1&season=1900');
  out.oneAnswer = { res, none: [none, first].map(x => [x.state, x.T.length, Object.keys(x.M).length, x.S]), http: [a.status, a.body.source, a.body.state, a.body.P.length > 0, 'stages' in a.body], again: JSON.stringify(sum.body.M) === JSON.stringify(a.body.M), old: [old.status, old.body.state], bad: bad.status, badYear: badYear.status };
}
// 7) HTTP uçları: /pitch-scout ve /pitch-store-status
{
  const get = async p => { const r = await M.default.fetch(new Request('https://x.dev' + p), env, { waitUntil: x => tasks.push(x) }); return { status: r.status, body: await r.json().catch(() => null) }; };
  const a = await get('/pitch-scout?season=' + Y + '&metric=goals&codes=all&limit=10'), bad = await get('/pitch-scout?metric=yok'), badCode = await get('/pitch-scout?codes=xx.9'), st = await get('/pitch-store-status');
  // 23 Ara: eksik kapsamla saklanmış eski yanıt "bayat ama hazır" diye gösterilmez (depo dolduktan sonra ilk açılışta eski uyarı çıkıyordu); tam kapsamlısı hemen gösterilir
  const old = c => ({ body: { rows: [], total: 0, leagues: [], coverage: { leagues: 5, ready: 5 - c, filling: c, waiting: 0 }, eski: 1 }, expires_at: new Date(Date.now() - 36e5).toISOString(), updated_at: new Date(Date.now() - 72e5).toISOString() });
  const stale = async (c, metric) => { net.old = { sk_cache_get: old(c) }; T.MEM.clear(); const r = await get('/pitch-scout?season=' + Y + '&metric=' + metric + '&codes=all&limit=5'); net.old = {}; return [r.body.eski || 0, r.body.coverage.filling, r.body.rows.length]; };
  out.stale = { partial: await stale(3, 'assists'), full: await stale(0, 'shots') };
  out.http = { scout: [a.status, a.body.rows.length, a.body.coverage.ready, a.body.leagues.length, a.body.leagues[0]], bad: bad.status, badCode: badCode.status, status: [st.status, st.body.store[Y].sum.ready, Object.keys(st.body.store).length] };
}
// 8) Yeni maç: liste yenilenince yalnız yeni maç alınır; istatistiği yoksa "tam" sayılmaz, sonra kendiliğinden gelir
{
  shift += 13 * 3600e3; const l = net.lists['tur.1'].seasons['2026'], b = FX['tur.1'].matches[0], day = new Date(Date.now() - 3 * 3600e3).toISOString().replace(/\.\d+/, ''), id = b.id + '~yeni';
  l.push({ ...b, id, time_utc: day, date: day.slice(0, 10) }); net.missing.add(id);
  const before = net.calls.length; const log1 = await pumpAll(); const st1 = (await call({ op: 'status', full: true })).leagues.find(x => x.code === 'tur.1'), half = await call({ op: 'leagueStats', code: 'tur.1' });
  const asked = net.calls.slice(before).filter(u => u.includes('/matches/')), old = asked.filter(u => !u.includes(encodeURIComponent(id)) && !u.includes(id));
  net.missing.delete(id); shift += 40 * 60e3; await pumpAll(); const st2 = (await call({ op: 'status', full: true })).leagues.find(x => x.code === 'tur.1');
  const refetch = net.calls.length; shift += 31 * 3600e3; await pumpAll(); const again = net.calls.slice(refetch).filter(u => u.includes(id) || u.includes(encodeURIComponent(id))).length;
  const r2 = net.calls.length; shift += 13 * 3600e3; await pumpAll(); const third = net.calls.slice(r2).filter(u => u.includes('/v1/matches/')).length;
  out.fresh = { half: [half.state, half.missing, half.done - half.stored, half.S.n === half.done, half.M.goals[0] > 0], st1: [st1.state, st1.missing], st2: [st2.state, st2.missing], oldAsked: old.length, again, third, count: rows(Y, "SELECT count(*) AS n FROM pm WHERE code='tur.1'")[0].n };
}
// 9) Koruma: kısa ya da boş liste, hatalı maç, eksik oyuncu listesi iyi kaydı bozmaz
{
  const l = net.lists['eng.1'], keep = l.seasons['2026']; const n0 = rows(Y, "SELECT count(*) AS n FROM pm WHERE code='eng.1'")[0].n;
  l.seasons['2026'] = keep.slice(0, 2); shift += 13 * 3600e3; await pumpAll(); const s1 = (await call({ op: 'status', full: true })).leagues.find(x => x.code === 'eng.1');
  l.seasons['2026'] = []; shift += 2 * 3600e3; await pumpAll(); const s2 = (await call({ op: 'status', full: true })).leagues.find(x => x.code === 'eng.1');
  l.seasons['2026'] = keep; shift += 2 * 3600e3; await pumpAll(); const s3 = (await call({ op: 'status', full: true })).leagues.find(x => x.code === 'eng.1');
  out.guard = { n0, n1: rows(Y, "SELECT count(*) AS n FROM pm WHERE code='eng.1'")[0].n, s1: [s1.completed, s1.stored, s1.state], s2: [s2.completed, s2.stored], s3: [s3.completed, s3.stored, s3.state] };
}
// 10) Kota: doldurma payı dolunca durur; nesne bütçesi %60'ı (yazılan satırda %45'i) geçince geçmiş sezonlar durur, güncel sezon %90'a kadar sürer; okuma sürer
{
  shift += 13 * 3600e3; T.quotaUsed('pitchapi'); T.QUOTA.base.pitchapi = T.ST_DAY_REQUESTS + 1; const a = await call({ op: 'fill' }); T.QUOTA.base.pitchapi = 0; T.QUOTA.local.pitchapi = 0;
  const at = (k, share) => { T.QUOTA.base[k] = T.QUOTA_PLATFORM[k].budget * share; T.QUOTA.local[k] = 0; }, fill = async y => (await T.storeCall(env, y, { op: 'fill' })).paused || '';
  at('do-row-read', .7); const now70 = await fill(Y), past70 = await fill(Y - 1); at('do-row-read', .92); const b = await call({ op: 'fill' }); const c = await call({ op: 'leaders', code: 'eng.1', metric: 'goals', top: 3 }); at('do-row-read', 0);
  at('do-row-write', .5); const write = [await fill(Y), await fill(Y - 1)]; at('do-row-write', 0);
  out.quota = { pitch: a.paused, now70, past70, write, rows: b.paused, read: c.rows.length, plan: [T.QUOTA_PLAN.pitchapi.budget, T.ST_DAY_REQUESTS] };
}
// 11) Eski okuyucular: lig hazırsa yeni depo, değilse eski hesap; 49 lig dışında yalnız yeni depo
{
  const rpc0 = net.rpc.length, a = await T.pitchDb(env, 'sk_pitch_leaders', { p_code: 'eng.1', p_year: Y, p_metric: 'goals', p_top: 5 }), usedOld = net.rpc.slice(rpc0).filter(x => x[0] === 'sk_pitch_leaders').length;
  net.old = { sk_pitch_leaders: { matches: 500, rows: [{ rank: 1, player: 'Eski' }] } };
  const l = net.lists['eng.1'].seasons['2026']; for (let i = 0; i < 30; i++) l.push({ ...FX['eng.1'].matches[0], id: 'm_none~' + i, time_utc: new Date(Date.UTC(2026, 9, 1 + 2 * i, 19)).toISOString(), date: new Date(Date.UTC(2026, 9, 1 + 2 * i)).toISOString().slice(0, 10) });
  shift += 13 * 3600e3; await call({ op: 'fill' }); // yalnız listeler
  const b = await T.pitchDb(env, 'sk_pitch_leaders', { p_code: 'eng.1', p_year: Y, p_metric: 'goals', p_top: 5 }), c = await T.pitchDb(env, 'sk_pitch_leaders', { p_code: 'lva.1', p_year: Y, p_metric: 'goals', p_top: 5 });
  const pm = await T.pitchStorePlayerMatches(env, FX['eng.1'].data[FX['eng.1'].matches[0].id]['/players'].players.find(p => /Saka/.test(p.player.name)).player.id, 'Bukayo Saka', 'eng.1', Y, 5);
  const noHub = await T.pitchDb({ ...base }, 'sk_pitch_leaders', { p_code: 'eng.1', p_year: Y, p_metric: 'goals', p_top: 5 });
  out.route = { usedOld, a: a.rows[0].player, b: b.rows[0].player, c: c.rows.length > 0, noHub: noHub.rows[0].player, recent: [pm.matches.length, pm.matches[0].skorHaneRating > 0, pm.matches[0].goals, pm.matches[0].team] };
  net.old = {};
}
// 12) Arşiv: güncel sezonda iş kalmayınca 2025 → 2021 sırayla dolar
{
  net.lists['eng.1'].seasons['2026'] = net.lists['eng.1'].seasons['2026'].filter(m => !m.id.startsWith('m_none'));
  for (const y of ['2025', '2024']) net.lists['tur.1'].seasons[y] = FX['tur.1'].matches.map(m => ({ ...m, id: m.id + '~' + y, time_utc: y + '-09-01T19:00:00Z', date: y + '-09-01' }));
  // Önceki adımlarda arşiv "sezon yok" diye geçilmişti: 2025 ve 2024 nesneleri temiz başlar
  for (const y of ['pitch-2025', 'pitch-2024']) { delete stores[y]; delete objects[y]; }
  T.MEM.clear(); const box = []; for (let i = 0; i < 14; i++) { shift += 11 * 60e3; const l = await T.storePump(env); box.push(...l.map(x => x[0])); }
  const s25 = await T.storeCall(env, 2025, { op: 'status' }), s24 = await T.storeCall(env, 2024, { op: 'status' }), s21 = await T.storeCall(env, 2021, { op: 'status' }), next = await call({ op: 'archive' });
  out.archive = { years: [...new Set(box)], s25: s25.sum, s24: s24.sum.stored, s21: s21.sum, next };
}
// 13) Sağlayıcı hız sınırı (429): doldurma durur, maç "başarısız" sayılmaz, süre dolunca kaldığı yerden biter. Çağrılar arasında aralık vardır.
{
  const l = net.lists['bra.1'].seasons['2026'], b = FX['bra.1'].matches[0]; for (let i = 0; i < 9; i++) l.push({ ...b, id: b.id + '~hiz' + i, time_utc: '2026-11-' + String(2 * i + 1).padStart(2, '0') + 'T19:00:00Z', date: '2026-11-' + String(2 * i + 1).padStart(2, '0') });
  shift += 13 * 3600e3; T.PITCH_BREAKER.until = 0; T.MEM.clear(); await call({ op: 'fill' }); // önce listeler okunur
  for (let i = 0; i < 6 && (await call({ op: 'status', full: true })).leagues.find(x => x.code === 'bra.1').missing < 9; i++) await call({ op: 'fill' });
  net.limit = 10; const n = net.pitch, a = await T.storePump(env), mine = a.filter(x => x[0] === Y), mid = (await call({ op: 'status', full: true })).leagues.find(x => x.code === 'bra.1'), used = net.pitch - n;
  const fails = Object.keys(JSON.parse(rows(Y, "SELECT fail FROM pl WHERE code='bra.1'")[0].fail)).length, again = await T.storePump(env), during = net.pitch - n - used; // devre kesici açıkken yeni istek yok
  net.limit = 0; shift += 61e3; T.ST_PACE.gapMs = 40; const t0 = realNow(), log = await pumpAll(), took = realNow() - t0; T.ST_PACE.gapMs = 0;
  const end = (await call({ op: 'status', full: true })).leagues.find(x => x.code === 'bra.1');
  out.rate = { limited: net.limited, stopped: mine[mine.length - 1][1].more === false && !mine[mine.length - 1][1].idle, used, mid: mid.missing, fails, during, end: [end.state, end.missing], calls: log.filter(x => x[0] === Y).length, paced: took >= 40, quiet: again.length > 0 };
}
// 14) Aynı ligde kulüp değiştiren oyuncu (26 Ara): kariyer satırları kulüp kulüp ayrılır, toplamı lig toplamına eşittir; yalnız kadrosuna girilen kulüp satır açmaz
{
  restart(); T.MEM.clear();
  const pid = FX['eng.1'].data[FX['eng.1'].matches[0].id]['/players'].players.find(p => /Saka/.test(p.player.name)).player.id, db = stores['pitch-' + Y].db;
  const mine = rows(Y, "SELECT mid,h,a,lines FROM pm WHERE code='eng.1' AND n>0 ORDER BY dt").filter(r => JSON.parse(r.lines).some(l => l[SL.pid] === pid && l[SL.app] === 1)), short = l => l.map(c => [c.teams.map(t => t.name).join('+'), c.apps, c.starts, c.totals.min, c.totals.g, c.ratingMatches, c.full]);
  const change = async (r, f) => { const L = JSON.parse(r.lines), l = L.find(x => x[SL.pid] === pid), h = JSON.parse(r.h)[0], a = JSON.parse(r.a)[0]; f(l, l[SL.team] === h ? a : h); db.prepare("UPDATE pm SET lines=? WHERE code='eng.1' AND mid=?").run(JSON.stringify(L), r.mid); db.exec("UPDATE pl SET ver=ver+1 WHERE code='eng.1'"); shift += 11 * 60e3; restart(); await call({ op: 'leaders', code: 'eng.1', metric: 'goals', top: 1 }); };
  const before = short(await call({ op: 'career', pid })), last = mine[mine.length - 1];
  await change(last, (l, other) => { l[SL.team] = other; l[SL.app] = 0; }); const bench = short(await call({ op: 'career', pid }));
  await change(last, l => { l[SL.app] = 1; }); await change(mine[mine.length - 2], (l, other) => { l[SL.team] = other; }); const moved = short(await call({ op: 'career', pid }));
  out.split = { before, bench, moved };
}
T.stCodes.memo = null; out.codes = T.stCodes().length;
globalThis.Date = RealDate;
console.log(JSON.stringify(out));
