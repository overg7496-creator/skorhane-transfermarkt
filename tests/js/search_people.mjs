// Arama denetimi (20 Ara): Worker /search yolu taklit ağla çalıştırılır.
// - "okan buruk" Tümü'nde bulunamıyordu: teknik direktör (Wikipedia) ve hakem (Wikidata) bölümleri eklendi.
// - Teknik direktör araması API-Football'u hiçbir geçişte çağırmaz (100 istek yalnız sakatlık verisine ayrıldı).
// - Wikidata geçici 429 verdiğinde hakem araması 5 dk "bulunamadı" diye önbellekte kalıyordu: artık hata (allFailed) olarak
//   kısa tutulur, bellek önbelleğine girmez; kaynak düzelince aynı terim bulunur. Gerçekten boş sonuç allFailed sayılmaz.
import fs from 'fs'; import os from 'os'; import path from 'path';
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'skp-')); const f = path.join(tmp, 'w.mjs'); fs.copyFileSync(process.argv[2], f);
const calls = []; let wdDown = false;
const J = (b, status = 200) => new Response(JSON.stringify(b), { status, headers: { 'content-type': 'application/json' } });
const REF = { id: 'Q321572', labels: { tr: { value: 'Cüneyt Çakır' } }, claims: {
  P106: [{ mainsnak: { datavalue: { value: { id: 'Q859528' } } } }], P27: [{ mainsnak: { datavalue: { value: { id: 'Q43' } } } }],
  P569: [{ mainsnak: { datavalue: { value: { time: '+1976-11-23T00:00:00Z', precision: 11 } } } }] } };
globalThis.fetch = async (u) => {
  const s = String(u && u.url || u); calls.push(s); const d = decodeURIComponent(s.replace(/\+/g, ' '));
  if (/sk_cache_get/.test(s)) return J(null);
  if (/rest\/v1\/rpc\//.test(s)) return J(null);
  if (/wikidata\.org/.test(s)) {
    if (wdDown) return new Response('You are making too many requests to the API.', { status: 429 });
    if (/action=wbgetentities/.test(s)) return J({ entities: /ids=Q43\b/.test(d) && !/Q321572/.test(d) ? { Q43: { id: 'Q43', labels: { tr: { value: 'Türkiye' } } } } : { Q321572: REF } });
    const cakir = /[çc]ak[ıi]r|c[üu]neyt/i.test(d);
    if (/list=search/.test(s)) return J({ query: { search: cakir ? [{ title: 'Q321572' }] : [] } });
    if (/wbsearchentities/.test(s)) return J({ search: cakir ? [{ id: 'Q321572' }] : [] });
    return J({});
  }
  if (/wikipedia\.org/.test(s)) {
    if (/generator=search/.test(s) && /okan buruk football manager/i.test(d))
      return J({ query: { pages: { 1: { index: 1, title: 'Okan Buruk', description: 'Turkish football manager (born 1973)' } } } });
    return J({ query: { pages: {} } });
  }
  if (/api-sports|api-football|v3\.football/.test(s)) return J({ response: [] });
  if (/espn/.test(s)) return J({ items: [], results: [], sports: [] });
  if (/thesportsdb/.test(s)) return J({ player: null, teams: null, leagues: null });
  if (/sportscore/.test(s)) return J({ players: [], teams: [] });
  if (/rest\/v1\/tm_players/.test(s)) return J([]);
  return J({});
};
const w = (await import(f)).default;
const env = { SUPABASE_URL: 'https://x.supabase.co', SUPABASE_SERVICE_ROLE_KEY: 'k', API_FOOTBALL_KEY: 'k', R2_ARCHIVE: { async get() { return null; } } };
const pending = []; const ctx = { waitUntil(p) { pending.push(p); }, passThroughOnException() {} };
const get = async (qs) => { const r = await w.fetch(new Request('https://w.dev/search?' + qs), env, ctx); const b = await r.json(); await Promise.allSettled(pending.splice(0)); return { cc: r.headers.get('cache-control') || '', b }; };
const out = {};
const all = await get('q=' + encodeURIComponent('okan buruk') + '&type=all');
out.allSections = Object.keys(all.b.sections || {});
out.allCoach = (all.b.sections.coach || []).map(x => x.name + ' | ' + x.team);
const coach = await get('q=' + encodeURIComponent('okan buruk') + '&type=coach&fast=1');
out.coachFast = (coach.b.items || []).map(x => x.name);
const coachFull = await get('q=' + encodeURIComponent('okan buruk') + '&type=coach');
out.coachFull = (coachFull.b.items || []).map(x => x.name);
out.coachAfSource = String(coachFull.b.sources && coachFull.b.sources.api_football || '');
out.apiFootballCalls = calls.filter(s => /api-sports|api-football|v3\.football/.test(s)).length;
wdDown = true;
const down = await get('q=' + encodeURIComponent('cüneyt çakır') + '&type=referee');
out.downItems = (down.b.items || []).length; out.downAllFailed = down.b.allFailed; out.downCC = down.cc;
wdDown = false;
// Aynı terim "Tümü"nde (ayrı önbellek anahtarı) aranınca hata bellek önbelleğinden dönmemeli: kaynak düzelince bulunur.
const allRef = await get('q=' + encodeURIComponent('cüneyt çakır') + '&type=all');
out.allReferee = (allRef.b.sections.referee || []).map(x => x.name + ' | ' + x.country + ' | ' + x.born);
const ok = await get('q=cakir&type=referee');
out.okItems = (ok.b.items || []).map(x => x.name); out.okAllFailed = ok.b.allFailed;
const none = await get('q=' + encodeURIComponent('xyzq hakem') + '&type=referee');
out.noneItems = (none.b.items || []).length; out.noneAllFailed = none.b.allFailed;
console.log(JSON.stringify(out));
process.exit(0);
