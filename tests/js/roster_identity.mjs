// Görev 3: ESPN kadrosu yalnız yanıttaki takım adı istenen takımla eşleşirse kullanılır (yanlış takım kadrosu gösterilmez).
// ESPN yanıtı sahte (simülasyon). /roster yalnız tamamen sayısal kimliği ESPN'e gönderir.
import fs from 'fs';
const src = fs.readFileSync(process.argv[2], 'utf8');
function grab(name) { const i = src.indexOf(name); let d = 0, k = src.indexOf('{', src.indexOf(')', i)); for (;; k++) { if (src[k] == '{') d++; else if (src[k] == '}') { d--; if (!d) break; } } return src.slice(i, k + 1); }
const norm = x => String(x || '').toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, '').replace(/[^a-z0-9]/g, '');
let resp = null;
const ctx = { getJSON: async () => resp, SITE: 'x/', wikiPhotos: async () => ({}), normalizeRosterPos: x => x,
  pitchTeamNameMatches: (a, b) => norm(a) === norm(b) || norm(b).includes(norm(a)), teamSearchKey: norm };
const rosterEspn = new Function(...Object.keys(ctx), grab('async function rosterEspn(') + ';return rosterEspn;')(...Object.values(ctx));
const out = {};
resp = { team: { displayName: 'Galatasaray' }, athletes: [{ displayName: 'Osimhen', jersey: '45', position: { abbreviation: 'F' } }] };
out.sameTeam = (await rosterEspn('tur.1', '432', 'Galatasaray')).length === 1;
resp = { team: { displayName: 'Kayserispor' }, athletes: [{ displayName: 'X' }] };
try { await rosterEspn('tur.1', '15', 'Galatasaray'); out.wrongTeamRejected = false; } catch (e) { out.wrongTeamRejected = /eşleşmedi/.test(e.message); }
resp = { team: { displayName: 'Fenerbahçe SK' }, athletes: [{ displayName: 'Y' }] };
out.diacriticsOk = (await rosterEspn('tur.1', '436', 'Fenerbahce')).length === 1;
const route = src.slice(src.indexOf('p === "/roster"'), src.indexOf('p === "/roster"') + 6000);
out.onlyNumericIdToEspn = /\/\^\\d\{1,9\}\$\/\.test\(rawId\)/.test(route);
out.afLookupInsideCache = route.indexOf('resolveApiFootballTeam') > route.indexOf('cached("roster:v11');
// 16 Ara: kaynaklar paralel ve süre sınırlı; Transfermarkt DB'de olmayan takımda PitchAPI maç kadrosu yedeği (ad doğrulamalı).
out.parallelSources = /Promise\.allSettled\(\[\s*within\(afTask, 8000\)/.test(route) && /within\(tsdbTeamRoster\(name, tsdb\), 7000\)/.test(route);
out.pitchFallbackChecked = route.includes('sk_pitch_team_roster') && route.includes('rosterTeamNameOk(pr.team, name)');
const okSrc = grab('function rosterTeamNameOk(');
const rosterTeamNameOk = new Function('teamSearchKey', okSrc + ';return rosterTeamNameOk;')(norm);
out.nameGuard = rosterTeamNameOk('Malmö FF', 'Malmo FF') && !rosterTeamNameOk('Arsenal Tula', 'Galatasaray');
// 16 Ara: TheSportsDB "Malmö FF" aramasında kadın takımı / kadın oyuncular kadroya girmez.
{
  let teams = [], players = [];
  const tctx = { cached: async (k, f) => f(), getJSON: async (u) => (/searchteams/.test(u) ? { teams } : { player: players }), TSDB: 'x/', teamSearchKey: norm, normalizeRosterPos: x => x };
  const tsdbTeamRoster = new Function(...Object.keys(tctx), grab('async function tsdbTeamRoster(') + ';return tsdbTeamRoster;')(...Object.values(tctx));
  teams = [{ idTeam: '1', strTeam: 'Malmö FF', strSport: 'Soccer', strGender: 'Female', strLeague: 'Damallsvenskan' }];
  players = [{ strPlayer: 'A', strGender: 'Female' }, { strPlayer: 'B', strGender: 'Female' }];
  out.tsdbWomenTeamRejected = (await tsdbTeamRoster('Malmö FF')).length === 0;
  teams = [{ idTeam: '2', strTeam: 'Malmö FF', strSport: 'Soccer', strGender: 'Male', strLeague: 'Swedish Allsvenskan' }];
  out.tsdbWomenRosterRejected = (await tsdbTeamRoster('Malmö FF')).length === 0;
  players = [{ strPlayer: 'Robin Olsen', strGender: 'Male' }, { strPlayer: 'X', strGender: 'Male' }];
  out.tsdbMenTeamOk = (await tsdbTeamRoster('Malmö FF')).length === 2;
}
out.tmDiacriticsBoth = src.includes('team_name.ilike.*" + asciiFold(term) + "*');
out.photoStepSkippedWhenPhotosExist = src.includes('if (withPhoto >= Math.ceil(players.length * 0.8)) return players;');
out.triedReported = src.includes('notFound.tried = tried;') && src.includes('tried: e && e.tried || undefined');
console.log(JSON.stringify(out));
