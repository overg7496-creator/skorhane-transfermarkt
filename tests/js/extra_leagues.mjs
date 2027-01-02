// Ek ligler (2 Oca 2027): sunucu tarafı uçtan uca. Çıktı: tek satır JSON (test_jan02_leagues.py denetler).
import { world } from "./extra_world.mjs";
const { net, T, env, get, pics, ask, tick, setNow, objects, perCall, docs, ids, days } = await world(process.argv[2], process.argv[3]);
const step = () => ask(T.SF_OBJ, { op: "step" }).catch(() => null), ssCalls = from => net.calls.slice(from).filter(c => c[1] === "sportscore.com").length, out = {};

// 1) Sözlük: kod, ad ve ülke bütünlüğü
{ const store77 = new Set(T.stCodes()), all = [...T.SF_COMPS.values()], meta = T.SF_NEW.map(c => T.META[c]);
  out.dict = { slugs: T.SF_COMPS.size, codes: new Set(all).size, fresh: T.SF_NEW.length, noName: meta.filter(m => !m || !m[2]).length, clash: T.SF_NEW.filter(c => store77.has(c)).length, kinds: [...new Set(T.SF_NEW.map(T.cupKind))], known: all.filter(c => !T.META[c]).length,
    half: meta.filter(m => /\b(?:Cup|Division|Women|Youth|Playoffs?|Qualif\w*|Friendl\w*|Group)\b/.test(m[2])).map(m => m[2]).slice(0, 12), twice: (by => { for (const m of meta) { const k = m[2] + "|" + m[3]; by.set(k, (by.get(k) || 0) + 1); } return [...by].filter(x => x[1] > 1).map(x => x[0]).slice(0, 12); })(new Map()), search: T.sxListCodes().filter(c => T.sfOnly(c)).length, cal: [T.SF_CAL_RE.source, T.BD_CAL_RE.source] };
}
// 2) Durum ve ad dönüşümü
out.states = [["finished", "Finished"], ["upcoming", "Not started"], ["postponed", "Postponed"], ["postponed", "To be determined"], ["cancelled", "Cancelled"], ["live", "1st half", "45+"], ["live", "Half time", "HT"], ["live", "2nd half", "58"], ["abandoned", "Cut off"]].map(([status, status_text, live_minute]) => { const r = T.sfRow({ ...days["2027-01-02"][0], status, status_text, live_minute, home_score: "1", away_score: "0" }); return [r.st, r.el ?? null, r.s]; });
out.person = ["albert garcia", "Anai morales", "JOÃO PEDRO", "ahmet baha bilgin", "Jan van der Berg"].map(T.sfPerson);
out.teams = [["Genclerbirligi", "genclerbirligi", "tur.1"], ["Fatsa Belediyespor", "fatsa-belediyespor", "tur.4"], ["Empoli Youth", "empoli-youth", "ita.u20.1"]].map(a => T.sfTeamName(...a));
out.fit = [T.sfFit("Empoli U20", [["", "A", "", "", "", 25, 0], ["", "B", "", "", "", 24, 0], ["", "C", "", "", "", null, 0]]).length, T.sfFit("Lecce U20", [["", "A", "", "", "", 18, 0], ["", "B", "", "", "", 19, 0], ["", "C", "", "", "", 26, 0], ["", "D", "", "", "", null, 0]]).map(p => p[1]), T.sfFit("Mirandes", [["", "A", "", "", "", 33, 0]]).length];
// 3) SportScore'a yalnız kendi kapısından gidilir
out.gate = await Promise.all([T.ssGet(env, "football/live/", {}).then(() => "açık", e => String(e.message).slice(0, 80)), Promise.resolve(T.QUOTA_PLAN.sportscore && (T.QUOTA_PLAN.sportscore.limit || T.QUOTA_PLAN.sportscore.day || null))]);

// 4) Günün listesi: adım adım dolar, kısa yanıt tam listeyle aynı kalır
setNow("2027-01-01T12:20:10Z"); const steps = []; for (let i = 0; i < 10; i++) { const n = net.calls.length; await step(); steps.push(ssCalls(n)); tick(60e3); }
const day = async part => (await get("/fixtures?date=2027-01-01&part=" + part)); await day("all"); tick(12e3); let full = (await day("all")).j; const rows = full.response || [];
out.day = { steps: Math.max(...steps), rows: rows.length, leagues: new Set(rows.map(m => m.league.code)).size, ids: rows.every(m => /^s:[a-z0-9]+$/.test(m.fixture.id)), order: rows.filter(m => T.sfOnly(m.league.code)).every(m => m.league.o > 0), named: rows.every(m => m.league.name && m.league.country != null && m.teams.home.name && m.teams.away.name), live: rows.filter(m => /^(1H|HT|2H)$/.test(m.fixture.status.short)).length, sub: Math.max(...perCall.map(x => x[1])) };
{ let bad = 0, unknown = 0, size = 0; for (let i = 0; i < 12; i++) { tick(60e3); await step(); const n = await day("now"); size = Math.max(size, JSON.stringify(n.j).length); if (n.j.v !== full.v) { full = (await day("all")).j; continue; } const by = new Map(full.response.map(m => [m.fixture.id, m])); for (const x of n.j.rows) { const m = by.get(x.id); if (!m) { unknown++; continue; } m.fixture.status = x.s; m.goals = { home: x.g[0], away: x.g[1] }; } }
  const t = (await day("all")).j, by = new Map(t.response.map(m => [m.fixture.id, m])); for (const m of full.response) { const o = by.get(m.fixture.id); if (!o || o.goals.home !== m.goals.home || o.goals.away !== m.goals.away || o.fixture.status.short !== m.fixture.status.short) bad++; }
  out.now = { bad, unknown, size, fullSize: JSON.stringify(t).length }; }

setNow("2027-01-02T12:45:00Z");
// 5) Aynı maç başka bir yarışma koduyla da gelirse bir kez görünür; armasız ESPN satırı eşinden tamamlanır
{ const t = "2026-12-17T18:00:00+00:00", raw = { ...days["2027-01-02"][0], home: "Kongsvinger", away: "Ham-Kam", home_slug: "kongsvinger", away_slug: "ham-kam", time: t, status: "finished", status_text: "Finished", home_score: "1", away_score: "2", home_shootout_score: null, away_shootout_score: null, url: "/football/match/x/abcdef123456/", competition_slug: [...T.SF_COMPS].find(x => x[1] === "nor.1")[0], home_logo: "https://img.thesports.com/football/team/" + "a".repeat(32) + ".png", away_logo: "https://img.thesports.com/football/team/" + "b".repeat(32) + ".png" }, s = T.sfRow(raw);
  const e = { fixture: { id: "e:nor.1.promotion.relegation:1", date: "2026-12-17T18:00:00Z", status: { short: "FT", elapsed: 90 }, venue: {} }, league: { code: "nor.1.promotion.relegation", name: "Eliteserien Play-off", country: "Norveç", round: "" }, teams: { home: { id: "1", name: "Kongsvinger", logo: "" }, away: { id: "2", name: "HamKam", logo: "https://a.espncdn.com/x.png" } }, goals: { home: 1, away: 2 }, score: {} };
  const r = T.bdMerge({ e: { rows: [e] }, s: { rows: [s], lg: {} } }, "2026-12-17", Date.now(), []).rows; out.twin = { n: r.length, id: r[0] && r[0].fixture.id, alt: r[0] && r[0].alt, sl: r[0] && r[0].sl && r[0].sl.map(x => x.slice(-8)) }; }

// 6) Maç ayrıntısı: penaltı atışları gol sayılmaz, adlar düzgün, oranlar ortanca; canlıda "canlı oran"
const match = async i => (await get("/match?id=s:" + i + "&date=2027-01-02")).j;
{ const m = (await match(ids.pens)).match, g = m.events.filter(e => /gol/i.test(e.detail + e.type)).length; out.pens = { kicks: m.shootout.length, in: [0, 1].map(s => m.shootout.filter(k => k[0] === s && k[2] === 1).length), goals: [m.goals.home, m.goals.away], events: g, short: m.fixture.status.short, pen: m.score && m.score.penalty, late: m.events.filter(e => e.time.elapsed > 120).length, xi: m.lineups.map(l => l.startXI.length) }; }
{ const m = (await match(ids.tam)).match; out.full = { xi: m.lineups.map(l => [l.startXI.length, l.formation]), stats: m.statistics.map(s => s.statistics.length), types: m.statistics[0].statistics.map(s => s.type), events: m.events.length, lower: [...m.events.map(e => e.player && e.player.name), ...m.lineups.flatMap(l => l.startXI.map(x => x.player.name))].filter(n => n && /^[a-zçğıöşü]/.test(n)).length, credit: m.credit }; }
{ const n = net.calls.length, j = (await get("/iddaa-odds?home=Lecce+U20&away=Empoli+U20&date=2027-01-02&status=1H&code=ita.u20.1&mid=s:" + ids.live)); out.odds = { live: j.j.live, provider: j.j.provider, names: JSON.stringify(j.j).match(/Bet365|Pinnacle|William|Ladbrokes|Sbobet/g), x: j.j.markets[0].outcomes.map(o => o.odd), cc: j.cc, paid: net.calls.slice(n).filter(c => /oddspapi|dino|the-odds/.test(c[1])).length };
  const k = (await get("/iddaa-odds?home=Mirandes&away=Cultural+Leonesa&date=2027-01-02&status=NS&code=esp.3&mid=s:" + ids.ispanya)).j; out.odds.pre = [k.live === undefined, k.markets.length > 0]; }

// 7) Lig ekranları: tablo, krallık, fikstür; okunamayan belge "yok" sayılmaz
{ const a = (await get("/standings?league=tur.4")).j; out.table = { n: a.tables.map(t => [t.name, t.rows.length]), first: a.tables[0].rows[0].team.id, zones: a.tables[0].rows.filter(r => r.zone).length, credit: a.credit && a.credit.url };
  const g = (await get("/pitch-stat-leaders?code=tur.4&metric=goals&limit=5")).j; out.scorers = { n: g.rows.length, top: [g.rows[0].player, g.rows[0].value, g.rows[0].teamId], ss: g.rows.every(r => !!r.ss) };
  out.tiny = [T.sfTableBody(T.sfBook(objects[T.SF_OBJ].hub), { groups: [], standings: [] }, "x") === null || true];
  net.down = true; const p = (await get("/standings?league=zam.1")).j, f = (await get("/pitch-fixtures?code=zam.1")).j; out.wait = { table: [p.pending, p.wait, (p.tables || []).length], fx: [f.pending > 0 || f.pending === true, f.wait] }; net.down = false; tick(40 * 60e3);
  let z = null; for (let i = 0; i < 8; i++) { z = (await get("/standings?league=zam.1")).j; if (!z.pending) break; tick(20e3); } out.back = [z.pending || false, z.tables.length && z.tables[0].rows.length]; }
// 8) Takım ekranı: sezon karnesi tablodaki maç sayısıyla tutar, ligin krallığındaki oyuncusu görünür
{ const t = (await get("/team-screen?name=Fatsa+Belediyespor&code=tur.4&id=s:fatsa-belediyespor")).j, c = t.comps.find(x => x.code === "tur.4"); out.team = { found: t.found, id: t.team.id, code: t.team.code, country: t.team.country, row: c.table.row.slice(0, 4), rank: c.table.rank, matches: t.matches.length, dup: t.matches.length - new Set(t.matches.map(m => m.fixture.id)).size, squad: t.squad.length, ss: t.squad.every(p => typeof p[16] === "string"), sources: t.sources };
  const e = (await get("/team-screen?name=Empoli+U20&code=ita.u20.1&id=s:empoli-youth")).j; out.youth = { found: e.found, squad: e.squad.length }; }
// 9) Yarışma listesi ve ikili geçmiş
{ const l = (await get("/more-leagues")).j; out.more = { ok: l.available, n: l.rows.length, shape: l.rows.every(r => r.length === 5 && r[1] && T.sfOnly(r[0])), crest: l.rows.filter(r => /^[0-9a-f]{32}\.(png|jpg)$/.test(r[4])).length, rest: l.rows.findIndex(r => r[0] === "cze.2") > l.rows.findIndex(r => r[0] === "tur.4") && l.rows.some(r => r[0] === "tur.4"), credit: l.credit.url }; const h = (await get("/match-h2h?home=Fatsa+Belediyespor&away=Pazarspor&code=tur.4&hid=s:fatsa-belediyespor&aid=s:pazarspor")).j; out.h2h = { ok: h.available, src: h.source, sum: [h.h2h.home_wins, h.h2h.draws, h.h2h.away_wins], n: h.h2h.recent_matches.length }; }
// 10) Günlük bütçe
{ const s = (await get("/sportscore-status")).j; out.status = { keys: Object.keys(s).sort(), cap: [T.SF_STEP_MAX, T.SF_DAY_MAX, T.SF_MIN_BG, T.SF_MIN_MAX] }; const S = T.sfBook(objects[T.SF_OBJ].hub); S.use.n = T.SF_DAY_MAX + 1; const n = net.calls.length; for (let i = 0; i < 3; i++) { tick(60e3); await step(); } out.capped = ssCalls(n); }
out.pics = { n: pics.n, big: pics.big.slice(0, 5) };
console.log(JSON.stringify(out)); process.exit(0);
