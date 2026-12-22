// ESPN tarih aralığını reddederse (22 Ara 2026): liste, sezon fikstürü ve kadro yedeği yine dolmalı.
import { readFileSync } from "node:fs";
const src = readFileSync(process.argv[2], "utf8").replace(/\nexport \{ SkHub \};\s*\nexport default WORKER_DEF;\s*$/, "\nreturn { espnUsDay, seasonMonths, dayList, leagueFixtures, espnMatchSpecificLineups, bdWikiRows };\n").replace(/^import .*$/gm, "");
const urls = [], ev = (id, date, h, a, st = "STATUS_FULL_TIME") => ({ id: String(id), uid: "s:600~l:760~e:" + id, date, name: h + " " + a, season: { slug: "regular-season", year: 2026 }, status: { type: { name: st, state: "post", completed: true, shortDetail: "FT" }, displayClock: "90'" }, competitions: [{ id: String(id), date, status: { type: { name: st, state: "post", completed: true, shortDetail: "FT" }, displayClock: "90'" }, competitors: [{ homeAway: "home", score: "2", team: { id: "1" + id, displayName: h, name: h } }, { homeAway: "away", score: "1", team: { id: "2" + id, displayName: a, name: a } }] }] });
const DAYS = { "20261219": [ev(1, "2026-12-20T01:00Z", "Club América", "Toluca"), ev(2, "2026-12-19T19:00Z", "Önceki", "Gün")], "20261220": [ev(3, "2026-12-20T18:00Z", "Pachuca", "León"), ev(4, "2026-12-21T02:00Z", "Ertesi", "Gece")], "202612": [ev(3, "2026-12-20T18:00Z", "Pachuca", "León"), ev(5, "2026-12-05T18:00Z", "Puebla", "Atlas")], "202608": [ev(6, "2026-08-05T18:00Z", "Atlas", "Puebla")] };
globalThis.fetch = async u => { u = String(u && u.url || u); urls.push(u); const d = /[?&]dates=([^&]+)/.exec(u); if (!d) return new Response("{}", { status: 404 }); if (d[1].includes("-")) return new Response('{"code":400,"message":"Failed to get events endpoint."}', { status: 400 }); return new Response(JSON.stringify({ events: DAYS[d[1]] || [] }), { status: 200 }); };
const caches0 = { default: { match: async () => undefined, put: async () => {} } }; globalThis.caches = globalThis.caches || caches0;
const W = new Function("DurableObject", src)(class { constructor(s, e) { this.ctx = s; this.env = e; } });
const out = { us: ["2026-12-20T04:59:00Z", "2026-12-20T05:00:00Z", "2026-07-20T03:59:00Z", "2026-07-20T04:00:00Z", "2026-03-08T06:59:00Z", "2026-03-08T07:00:00Z", "2026-11-01T05:59:00Z", "2026-11-01T06:00:00Z"].map(x => W.espnUsDay(Date.parse(x))), months: W.seasonMonths(2026) };
const ids = l => l.map(m => m.fixture.id.split(":").pop());
out.list = ids((await W.dayList({}, "2026-12-20", "x", 1, [["mex.1", null, "Liga MX", "Meksika"]])).filter(m => m && m.fixture));
const u1 = urls.length; out.listUrls = urls.slice(0, u1).map(u => /dates=([^&]+)/.exec(u)?.[1]);
out.eu = ids((await W.dayList({}, "2026-12-20", "y", 1, [["ger.1", null, "Bundesliga", "Almanya"]])).filter(m => m && m.fixture)); out.euUrls = urls.slice(u1).map(u => /dates=([^&]+)/.exec(u)?.[1]);
const u2 = urls.length; out.season = ids(await W.leagueFixtures({}, "mex.1", 2026)); out.seasonUrls = urls.slice(u2).filter(u => u.includes("espn")).map(u => /dates=([^&]+)/.exec(u)?.[1]);
const u3 = urls.length; await W.espnMatchSpecificLineups("mex.1", "Club América", "Toluca", "2026-12-20T01:00:00Z"); out.lineUrls = urls.slice(u3).map(u => /dates=([^&]+)/.exec(u)?.[1] || (/event=(\d+)/.exec(u) || [])[1]);
out.ranges = urls.filter(u => /dates=\d+-\d+/.test(u)).length;
out.cup = W.bdWikiRows(readFileSync(process.argv[3], "utf8"), "cze.cup", "2026–27 Czech Cup", "Europe/Prague", 2026).map(r => [r.d, r.h, r.sc && r.sc.join("-"), r.a, r.et, r.pn && r.pn.join("-"), r.l.join("/"), r.r, r.u]);
console.log(JSON.stringify(out));
