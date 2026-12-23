// Haftanın takımı (23 Ara): uygulamanın gerçek isteği gerçek Worker'a verilir. Kök nedenler: (1) ekran hafta anahtarına sıra no ekliyor, sunucu 400
// dönüyordu; (2) seçim takvim haftasına göreydi, pazartesi maçı olan haftaya komşu hafta da giriyordu; (3) resmî puanı olmayan maçlar hiç sayılmıyordu.
import fs from 'fs'; import os from 'os'; import path from 'path';
const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'skweek-')), file = path.join(dir, 'w.mjs'); process.on('exit', () => fs.rmSync(dir, { recursive: true, force: true }));
fs.copyFileSync(process.argv[2], file); const html = fs.readFileSync(process.argv[3], 'utf8');
const RealDate = Date, T0 = RealDate.parse('2026-12-23T12:00:00Z'); globalThis.Date = class extends RealDate { constructor(...a) { if (a.length) super(...a); else super(T0); } static now() { return T0; } };
const J = (b, s = 200) => new Response(JSON.stringify(b), { status: s, headers: { 'content-type': 'application/json' } });
// 6 takım, 5 hafta; her haftanın pazartesi maçı var. 1. haftanın bir maçı ertelenip 3. haftanın pazar günü oynandı.
const teams = ['Aslan', 'Boğa', 'Ceylan', 'Doğan', 'Efe', 'Fırtına'].map((name, i) => ({ id: 't_' + i, name })), rounds = [[[0, 1], [2, 3], [4, 5]], [[1, 2], [3, 4], [5, 0]], [[0, 2], [1, 4], [3, 5]], [[2, 5], [0, 3], [4, 1].reverse()], [[5, 1], [4, 0], [3, 2].reverse()]];
const days = [['2026-11-20T17:00:00Z', '2026-11-22T13:00:00Z', '2026-11-23T17:00:00Z'], ['2026-11-27T17:00:00Z', '2026-11-29T13:00:00Z', '2026-11-30T17:00:00Z'], ['2026-12-04T17:00:00Z', '2026-12-06T13:00:00Z', '2026-12-07T17:00:00Z'], ['2026-12-11T17:00:00Z', '2026-12-13T13:00:00Z', '2026-12-14T17:00:00Z'], ['2026-12-18T17:00:00Z', '2026-12-20T13:00:00Z', '2026-12-21T17:00:00Z']];
const list = rounds.flatMap((r, ri) => r.map(([h, a], i) => ({ id: 'm_r' + ri + 'x' + i + 'abc', date: days[ri][i], status: 'finished', home_team: teams[h], away_team: teams[a], score_home: 2, score_away: 1, round: ri })));
const late = list[1]; late.date = '2026-12-06T16:00:00Z';
const roles = ['GK', 'DF', 'DF', 'DF', 'DF', 'MF', 'MF', 'MF', 'FW', 'FW', 'FW'];
const lines = m => [m.home_team, m.away_team].flatMap((t, s) => roles.map((role, i) => { const l = Array(66).fill(null); l[0] = 'p_' + m.id.slice(2) + s + i; l[1] = m.id + ' ' + role + s + i; l[2] = t.id; l[3] = role; l[5] = 90; l[27] = 1; l[8] = 0; l[9] = 0; const v = 6 + ((m.round * 7 + i * 3 + s) % 30) / 10; if (m.round < 4) l[6] = v; else l[7] = v; return l; }));
const asked = [];
globalThis.fetch = async (url, opt) => {
  const u = new URL(String(url && url.url || url));
  if (u.hostname === 'api.pitchapi.dev') { if (u.pathname === '/v1/leagues') return J({ data: { leagues: [{ id: 'l_tur', name: 'Super Lig', country_code: 'TUR', seasons: ['2026/2027'] }] } }); if (/\/matches$/.test(u.pathname)) return J({ data: { matches: list } }); return J({}, 404); }
  if (/sk_pitch_week$/.test(u.pathname)) { const a = JSON.parse(opt.body); asked.push(a.p_dates.length); return J(list.filter(m => a.p_dates.includes(m.date.slice(0, 10))).map(m => ({ match_id: m.id, lines: lines(m) }))); }
  return J(/\/rpc\//.test(u.pathname) ? null : [], u.hostname.endsWith('.co') ? 200 : 404);
};
const w = (await import(file)).default, env = { SUPABASE_URL: 'https://x.supabase.co', SUPABASE_SERVICE_ROLE_KEY: 'k', PITCH_API_KEY: 'p' };
const get = async p => { const r = await w.fetch(new Request('https://w.dev' + p), env, { waitUntil() {}, passThroughOnException() {} }), j = await r.json(); return { status: r.status, matches: j.matchCount, eleven: (j.bestEleven || []).length, rounds: [...new Set((j.bestEleven || []).map(p => p.name.slice(3, 4)))].sort().join(''), late: (j.players || []).some(p => p.name.startsWith(late.id)), source: [...new Set((j.bestEleven || []).map(p => p.ratingSource))].join(), formation: j.formation, message: j.message, error: j.error }; };
// Uygulamanın kendi kodu: hafta modeli ve istek
const cut = (a, b) => { const i = html.indexOf(a), j = html.indexOf(b, i + a.length); if (i < 0 || j < 0) throw new Error('bulunamadı: ' + a); return html.slice(i, j) + '\n'; };
const part = "const TR_TZ='Europe/Istanbul',lsFx=my=>my.pitchFixtures||[],pitchClientTeamKey=x=>String(x||'').toLowerCase();" + cut('const TR_DAYKEY_FMT=', '\n') + cut('function fixtureRoundValue(m){', '// Ülke adı (Türkçe/İngilizce) → ISO-3166 kodu') + cut('const lgStore=', '// Açılışta gösterilecek tur');
const paths = [], my = { kind: 'league', code: 'tur.1', season: 2026, pitchFixtures: list.map(m => ({ fixture: { id: 'p:' + m.id, date: m.date, status: { short: 'FT' } }, league: { round: '' }, teams: { home: m.home_team, away: m.away_team }, goals: { home: 2, away: 1 } })) };
const app = new Function('cur', 'api', 'renderLeague', 'stat', 'DONE', 'currentTeamSeason', 'clearPitchStatsRefreshIfIdle', part + ';return {rounds:my=>lgModel(my).rounds,loadPitchWeekTeam}')(my, async p => { paths.push(p); return { bestEleven: [], failedMatches: 0 }; }, () => {}, m => m.fixture.status.short, ['FT'], () => 2026, () => {});
const model = { options: app.rounds(my) }, out = { weeks: model.options.length, app: [] };
for (const o of model.options) { await app.loadPitchWeekTeam(my, o.key); out.app.push(await get(paths[paths.length - 1])); }
out.key = model.options[2].key; out.path = paths[2];
out.old = await get('/pitch-week-team?code=tur.1&season=2026&week=' + encodeURIComponent(model.options[3].key)); // telefonda kurulu eski sürüm: kimlik yollamaz
out.bad = await get('/pitch-week-team?code=tur.1&season=2026&week=' + encodeURIComponent('week:bozuk'));
console.log(JSON.stringify(out)); process.exit(0);
