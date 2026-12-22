// Tek maç açılışının alt istekleri (22 Ara): ağ sahte, Worker kodu ve PitchAPI yanıtları gerçek. Ücretsiz planda çağrı başına 50 alt istek hakkı var.
import fs from 'fs'; import zlib from 'zlib'; import os from 'os'; import path from 'path';
const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'skreq-')), file = path.join(dir, 'w.mjs');
fs.writeFileSync(file, fs.readFileSync(process.argv[2], 'utf8') + '\nexport const __t={WORKER_DEF,MEM};');
process.on('exit', () => fs.rmSync(dir, { recursive: true, force: true }));
const FX = JSON.parse(zlib.gunzipSync(fs.readFileSync(new URL('../fixtures/pitch_store_matches.json.gz', import.meta.url))).toString());
const LEAGUE = { 'eng.1': ['Premier League', 'ENG'], 'bra.1': ['Serie A', 'BRA'], 'tur.1': ['Super Lig', 'TUR'], 'lva.1': ['Virsliga', 'LVA'], 'tur.2': ['1. Lig', 'TUR'] };
const J = (b, s = 200) => new Response(JSON.stringify(b), { status: s, headers: { 'content-type': 'application/json' } });
let code = 'eng.1', calls = [], noRows = false; const profile = 'https://cdn.pitchapi.dev/images/players/' + 'c'.repeat(64) + '.webp';
globalThis.fetch = async (url, opt) => {
  const u = new URL(String(url && url.url || url)); calls.push(u.hostname + u.pathname);
  const m = FX[code].matches[0], d = FX[code].data[m.id];
  if (u.hostname === 'api.pitchapi.dev') {
    if (u.pathname === '/v1/leagues') return J({ data: { leagues: [{ id: 'l_x', name: LEAGUE[code][0], country_code: LEAGUE[code][1], seasons: [FX[code].season] }] } });
    if (/\/leagues\/.*\/matches/.test(u.pathname)) return J({ data: { matches: FX[code].matches } });
    if (/^\/v1\/players\//.test(u.pathname)) return J({ data: { image_url: profile } });
    const mm = /^\/v1\/matches\/([^/]+)(.*)$/.exec(u.pathname);
    if (mm) { const b = noRows && /players$/.test(mm[2]) ? null : d[mm[2]]; return b ? J({ data: b }) : J({ error: { code: 'ANALYTICS_UNAVAILABLE' } }, 404); }
    return J({}, 404);
  }
  if (/\/rest\/v1\/rpc\//.test(u.pathname)) return J(null);
  return u.pathname.includes('/rest/v1/') ? J([]) : J({}, 404);
};
const { __t: T } = await import(file), photo = p => String(p.logo || p.photo || p.image_url || '');
const key = 'd'.repeat(64); let asked = 0;
const open = async (c, store) => {
  code = c; calls = []; T.MEM.clear(); asked = 0;
  const env = { SUPABASE_URL: 'https://db.example.supabase.co', SUPABASE_SERVICE_ROLE_KEY: 'k', PITCH_API_KEY: 'pk' }, tasks = [], m = FX[c].matches[0];
  if (store) env.SK_HUB = { idFromName: n => n, get: id => ({ fetch: async (r, init) => { if (!/__store/.test(String(r && r.url || r))) throw new Error('yok'); const q = JSON.parse(init.body); asked++; return J({ data: q.op === 'photos' ? store : null, stats: [] }); } }) };
  const p = new URLSearchParams({ code: c, date: m.time_utc.slice(0, 10), home: m.home_team.name, away: m.away_team.name, id: m.id, kickoff: m.time_utc });
  const r = await T.WORKER_DEF.fetch(new Request('https://x.test/pitch-match-data?' + p), env, { waitUntil: t => tasks.push(t) }), j = await r.json();
  for (let i = 0; i < tasks.length; i++) await Promise.resolve(tasks[i]).catch(() => {});
  const L = j.match && j.match.lineups || [], st = L.flatMap(s => s.startXI || []).map(e => e.player || e), sb = L.flatMap(s => s.substitutes || []).map(e => e.player || e), ev = (j.match && j.match.events || []).flatMap(e => [e.player, e.assist]).filter(x => x && x.name);
  return { status: r.status, n: calls.length, espn: calls.filter(x => /espn/.test(x)).length, profiles: calls.filter(x => /\/v1\/players\//.test(x)).length, rosterScan: calls.filter(x => /\/v1\/matches\/[^/]+\/players$/.test(x)).length, db: calls.filter(x => /tm_players|tm_profile/.test(x)).length,
    starters: st.length, startersPhoto: st.filter(photo).length, subs: sb.length, subsPhoto: sb.filter(photo).length, events: ev.length, eventsPhoto: ev.filter(photo).length, asked, ids: [...st, ...sb].filter(x => !photo(x)).map(x => String(x.pitchId || x.id || '')), fromStore: [...st, ...sb, ...ev].filter(x => photo(x).includes(key)).length };
};
const out = {};
for (const c of Object.keys(LEAGUE)) out[c] = await open(c);
// Maç deposu fotoğraf anahtarını biliyorsa eksik oyuncu kimliğiyle tamamlanır (ad eşleştirmesi yok)
const want = out['lva.1'].ids.slice(0, 5); out.store = await open('lva.1', Object.fromEntries(want.map(id => [id, key]))); out.storeWant = want.length;
// Oyuncu satırı hiç gelmeyen maçta ilk 11'in profili sorulur, sınır aşılmaz
noRows = true; out.noRows = await open('lva.1');
for (const k in out) if (out[k] && out[k].ids) out[k].ids = out[k].ids.length;
process.stdout.write(JSON.stringify(out)); process.exit(0);
