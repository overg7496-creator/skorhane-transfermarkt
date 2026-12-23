// Saati açıklanmamış maç (23 Ara): kaynak yalnız günü ya da 00.00 UTC yer tutucusunu verir; uygulama ve web sitesi "03:00" diye uydurma saat göstermemeli.
// Amerika kıtasında 00.00 UTC gerçek (akşam) başlama saatidir. node open_times.mjs <SkorHane-Worker.js>
import fs from 'fs'; import os from 'os'; import path from 'path';
const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'skopen-')), file = path.join(dir, 'w.mjs'); process.on('exit', () => fs.rmSync(dir, { recursive: true, force: true }));
fs.copyFileSync(process.argv[2], file);
const RealDate = Date, T0 = RealDate.parse('2026-12-23T12:00:00Z'); globalThis.Date = class extends RealDate { constructor(...a) { if (a.length) super(...a); else super(T0); } static now() { return T0; } };
const J = (b, s = 200) => new Response(JSON.stringify(b), { status: s, headers: { 'content-type': 'application/json' } }), team = n => ({ id: 't_' + n, name: 'Takım ' + n });
const row = (id, date, status, sh, sa) => ({ id: 'm_' + id, date, status, home_team: team(id + 'E'), away_team: team(id + 'K'), score_home: sh ?? null, score_away: sa ?? null });
const LISTS = {
  l_tur: [row('played', '2026-12-20T00:00:00Z', 'finished', 2, 1), row('known', '2027-01-15T17:00:00Z', 'notstarted'), row('midnight', '2027-01-29T00:00:00Z', 'notstarted'), row('dayonly', '2027-02-05', 'notstarted'), row('spaced', '2027-02-12T00:00:00+00:00', 'notstarted')],
  l_bra: [row('evening', '2027-01-29T00:00:00Z', 'notstarted')] };
const ev = (id, date, ok) => ({ id, date, season: { year: 2026, type: 1, slug: 'regular-season' }, status: { type: { name: 'STATUS_SCHEDULED', state: 'pre', completed: false } }, competitions: [{ id, date, timeValid: ok, status: { type: { name: 'STATUS_SCHEDULED', state: 'pre', completed: false } }, competitors: ['home', 'away'].map(s => ({ homeAway: s, score: '0', team: { id: id + s, displayName: s + id, shortDisplayName: s + id } })) }] });
globalThis.fetch = async url => {
  const u = new URL(String(url && url.url || url));
  if (u.hostname === 'api.pitchapi.dev') { if (u.pathname === '/v1/leagues') return J({ data: { leagues: [{ id: 'l_tur', name: 'Super Lig', country_code: 'TUR', seasons: ['2026/2027'] }, { id: 'l_bra', name: 'Serie A', country_code: 'BRA', seasons: ['2026', '2027'] }] } }); const l = /leagues\/(l_\w+)\/matches$/.exec(u.pathname); if (l) return J({ data: { matches: LISTS[l[1]] || [] } }); return J({}, 404); }
  if (u.hostname === 'site.api.espn.com' && /\/eng\.1\/scoreboard$/.test(u.pathname)) return J({ leagues: [{ season: { year: 2026, displayName: '2026-27' } }], events: [ev('801', '2027-01-16T15:00Z', true), ev('802', '2027-02-20T00:00Z', false)] });
  return J(/\/rpc\//.test(u.pathname) ? null : u.hostname.endsWith('.co') ? [] : {}, u.hostname.endsWith('.co') ? 200 : 404);
};
const w = (await import(file)).default, env = { PITCH_API_KEY: 'p', SUPABASE_URL: 'https://x.supabase.co', SUPABASE_SERVICE_ROLE_KEY: 'k' };
const get = async p => { const r = await w.fetch(new Request('https://w.dev' + p), env, { waitUntil() {}, passThroughOnException() {} }); return p.startsWith('/mac') ? r.text() : r.json(); };
const short = l => Object.fromEntries((l || []).map(m => [String(m.fixture.id).split('_').pop(), m.fixture.status.short])), out = {};
out.tur = short((await get('/pitch-fixtures?code=tur.1&season=2026')).fixtures); out.bra = short((await get('/pitch-fixtures?code=bra.1&season=2027')).fixtures);
out.espn = short(((await get('/fixtures?date=2027-02-20&part=0&size=20')).response || []).map(m => ({ fixture: { ...m.fixture, id: '_' + String(m.fixture.id).split(':').pop() } })));
const page = await get('/maclar/2027-02-20'), href = (/href="(\/mac\/[^"]+)"/.exec(page) || [])[1] || '', text = h => h.replace(/<style[\s\S]*?<\/style>|<script[\s\S]*?<\/script>|<[^>]+>/g, ' ').replace(/\s+/g, ' ');
const match = await get(href), ld = /"startDate":"([^"]+)"/.exec(match);
out.site = { list: /home802/.test(text(page)), clock: /\b0[03]:00\b/.test(text(page) + text(match)), says: /Saat belli değil/.test(text(match)), startDate: ld && ld[1] };
console.log(JSON.stringify(out)); process.exit(0);
