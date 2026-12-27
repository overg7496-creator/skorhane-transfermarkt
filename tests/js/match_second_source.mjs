// Bitmiş maçın eksikleri ikinci kaynaktan (27 Ara): PitchAPI asisti yalnız canlı akışta yazıyor, maç bitince siliniyordu; aynı maçın ESPN kaydından yalnız kesin eşleşen gol doldurulur.
// Kullanım: node match_second_source.mjs SkorHane-Worker.js → JSON
import { readFileSync, writeFileSync, mkdtempSync } from 'node:fs';
import { join, dirname } from 'node:path';
import { tmpdir } from 'node:os';
import { gunzipSync } from 'node:zlib';
import { pathToFileURL, fileURLToPath } from 'node:url';
const f = join(mkdtempSync(join(tmpdir(), 'ikinci-')), 'w.mjs'), fx = n => JSON.parse(gunzipSync(readFileSync(join(dirname(fileURLToPath(import.meta.url)), '../fixtures/match_screen', n))));
writeFileSync(f, readFileSync(process.argv[2], 'utf8') + '\nexport { pitchSecondSource, pitchOtherId, pitchEventToApp, assistSame, hubFrame, pitchBuildAppMatch };\n');
const W = await import(pathToFileURL(f).href), espn = fx('espn.json.gz'), detail = fx('api.json.gz').finished.api['/pitch-match-detail'].match, asked = [];
let down = false;
globalThis.fetch = async u => { asked.push(String(u && u.url || u)); if (down) return new Response('{}', { status: 404 }); return new Response(JSON.stringify(espn), { headers: { 'content-type': 'application/json' } }); };
// PitchAPI'nin bitmiş maç kaydı: asist, seyirci ve şehir yok
const bare = () => { const m = JSON.parse(JSON.stringify(detail)); delete m.attendance; if (m.fixture.venue) { delete m.fixture.venue.city; delete m.fixture.venue.country; } for (const e of m.events) if (e.type === 'Goal') { e.assist = {}; delete e.assistSource; } return m; };
const goals = m => m.events.filter(e => e.type === 'Goal').map(e => [e.time.elapsed, e.player.name, e.assist && e.assist.name || '', e.assist && e.assist.id || '', e.assistSource || '']);
const run = async (change, alt = 'e:eng.1:401878732', env = {}) => { const m = bare(); change && change(m); const n = asked.length, k = await W.pitchSecondSource(env, m, 'm_393ypd', 'eng.1', alt); return { n: k, goals: goals(m), attendance: m.attendance ?? null, venue: m.fixture.venue || null, asked: asked.length - n }; };
const board = (row, seen) => ({ SK_HUB: { idFromName: n => n, get: n => ({ fetch: async (u, o) => { seen.push([n, JSON.parse(o.body)]); return new Response(W.hubFrame({ found: !!row }, [JSON.stringify(row)])); } }) } });
const out = {}, seen = [];
out.live = (await run(m => { m.fixture.status = { short: '2H', elapsed: 80 }; }));
out.score = (await run(m => { m.goals = { home: 2, away: 2 }; }));
out.other = (await run(m => { m.teams.home = { id: 'x', name: 'Everton', raw: 'Everton' }; }));
out.filled = await run();
out.again = await run(m => { m.events.filter(e => e.type === 'Goal')[0].assist = { id: 'p_x', name: 'Kaynağın Asisti' }; });
out.ownGoal = (await run(m => { m.events.filter(e => e.type === 'Goal')[0].is_own_goal = true; })).goals;
// Günün listesindeki ikinci kimlik: istemci göndermese de aynı maç bulunur
out.board = await run(null, '', board({ fixture: { id: 'p:m_393ypd' }, alt: ['e:eng.1:401878732'] }, seen)); out.seen = seen.map(([n, q]) => [n, q.op, q.id, q.date]);
out.none = await run(null, '', board(null, []));
out.same = [['Joško Gvardiol', 'Josko Gvardiol'], ['Pedro', 'João Pedro'], ['Bernardo Silva', 'Rafa Silva'], ['Bruno Fernandes', 'B. Fernandes'], ['', 'X']].map(x => W.assistSame(...x));
// Canlı akışın "own_goal" türü (ayrı bir bayrak yok) kendi kalesine gol sayılır
const T = { home: { id: 't_h', name: 'Ev' }, away: { id: 't_a', name: 'Konuk' } }, ev = (type, more = {}) => { const e = W.pitchEventToApp({ type, minute: 51, player: { id: 'p_1', name: 'Oyuncu' }, team_id: 't_h', ...more }, T); return [e.type, e.detail, !!e.is_own_goal]; };
out.own = [ev('own_goal'), ev('goal'), ev('penalty'), ev(undefined, { event_type: 'goal', is_own_goal: true })];
// Oyuncu istatistiği yayımlanmamış maçta ilk 11'e puan uydurulmaz
const raw = fx('api.json.gz').finished.api['/pitch-match-detail'].pitch, app = W.pitchBuildAppMatch({ id: 'm_393ypd', detail: { id: 'm_393ypd', status: 'finished', time_utc: '2026-12-26T20:00:00Z', home_team: raw.lineups.home_team, away_team: raw.lineups.away_team, score_home: 1, score_away: 2 }, lineups: raw.lineups, players: [], stats: null, events: [], live: null }, 'eng.1', 'Premier Lig', 2026);
out.invented = (app.lineups || []).flatMap(t => t.startXI.map(x => (x.player || x).rating)).filter(v => v != null); out.starters = (app.lineups || []).map(t => t.startXI.length);
console.log(JSON.stringify(out));
