// Madde 1 (22 Ara): günün maç listesi merkezi. Worker'ın gerçek kodu, 20 ve 22 Aralık 2026'da kaydedilen gerçek ESPN, PitchAPI, Wikipedia
// (Türkiye Kupası sayfası) ve OpenLigaDB yanıtlarıyla sahte Durable Object'ler üzerinde uçtan uca çalıştırılır. Ağ yok, saat elle ilerletilir.
import { DatabaseSync } from "node:sqlite";
import { AsyncLocalStorage } from "node:async_hooks";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import zlib from "node:zlib";
import { pathToFileURL } from "node:url";

const [, , workerFile, fixtureFile] = process.argv;
const fx = JSON.parse(zlib.gunzipSync(fs.readFileSync(fixtureFile)));
const tmp = path.join(fs.mkdtempSync(path.join(os.tmpdir(), "board-")), "w.mjs");
fs.writeFileSync(tmp, fs.readFileSync(workerFile, "utf8") + `
export const __t = { boardPump, boardMatch, BD_GUARD, BD_CUPS, BD_ESPN, BOARD_LEAGUES, META, MEM, LEAGUES, PART_SIZE, bdName4, bdFillLogos, bdSlowRun, bdSlow, bdSlowRows, bdMerge, bdEspnRow, bdPlainRow, bdWikiRows,
  bdPitchRow, bdOldbRows, bdTtl, bdCupNext, bdRoundTR, hubCreate, hubWake, quotaTotals, QUOTA_PLAN, siteLeagues, listMatch, pitchNorm, PITCH_EXTRA_LEAGUE_ALIASES, PITCH_COUNTRY_CODES };
`);

// ---- saat ----
const RealDate = Date; let off = 0;
globalThis.Date = class extends RealDate { constructor(...a) { a.length ? super(...a) : super(RealDate.now() + off); } static now() { return RealDate.now() + off; } };
const setNow = iso => { off = RealDate.parse(iso) - RealDate.now(); }, tick = ms => { off += ms; };

// ---- ağ ----
const reply = (b, s = 200) => new Response(JSON.stringify(b), { status: s, headers: { "content-type": "application/json" } });
const net = { calls: [], down: new Set(), wiki: { ...fx.wiki }, wikiStatus: 200, live: false };
const REGION = { uefa: "UEFA", fifa: "WORLD", conmebol: "CONMEBOL", concacaf: "CONCACAF", caf: "CAF", afc: "AFC" };
const SHORT = { FT: "finished", AET: "finished", PEN: "finished", AWD: "awarded", PST: "postponed", CANC: "cancelled" };
// "live" açıkken ESPN satırları, saate göre o anda görüneceği durumda verilir (bitmiş maçlar canlı ya da başlamamış olur).
const espnNow = e => {
  if (!net.live) return e; const d = (Date.now() - Date.parse(e.date)) / 60e3, x = structuredClone(e);
  if (d < 0) x.status = { displayClock: "0'", type: { name: "STATUS_SCHEDULED", state: "pre", completed: false } };
  else if (d < 47) x.status = { displayClock: Math.floor(d) + "'", type: { name: "STATUS_FIRST_HALF", state: "in", completed: false } };
  else if (d < 62) x.status = { displayClock: "45'", type: { name: "STATUS_HALFTIME", state: "in", completed: false } };
  else if (d < 112) x.status = { displayClock: Math.floor(d - 17) + "'", type: { name: "STATUS_SECOND_HALF", state: "in", completed: false } };
  return x;
};
let W, T;
globalThis.fetch = async url => {
  const u = new URL(String(url && url.url || url)); net.calls.push(u.hostname + u.pathname + u.search); const own = scope.getStore(); if (own) own[1]++;
  if (net.slow) await new Promise(r => setTimeout(r, net.slow));
  for (const d of net.down) if (u.hostname.includes(d)) return reply({ error: "x" }, 503);
  if (/espn\.com$/.test(u.hostname) && u.pathname.endsWith("/all/scoreboard")) return reply({ events: (fx.espn[u.searchParams.get("dates")] || []).map(espnNow) });
  if (u.hostname === "api.pitchapi.dev") {
    if (u.pathname === "/v1/leagues") return reply({ data: { leagues: fx.catalog.map(l => ({ id: l.providerId, name: T.PITCH_EXTRA_LEAGUE_ALIASES[l.code][0], country_code: REGION[l.code.split(".")[0]] || T.PITCH_COUNTRY_CODES[T.pitchNorm(l.country)] || "", seasons: ["2026/2027"] })) } });
    const day = /^\/v1\/date\/(\d{4}-\d\d-\d\d)$/.exec(u.pathname), live = /^\/v1\/matches\/([^/]+)\/live$/.exec(u.pathname), pid = new Map(fx.catalog.map(l => [l.code, l.providerId]));
    if (day) return reply({ data: { date: day[1], matches: (fx.pitch[day[1]] || []).map(r => { const d = (Date.now() - Date.parse(r[2])) / 60e3, st = net.live && d < 0 ? "not_started" : net.live && d < 112 ? "started" : SHORT[r[7]] || "not_started"; return { id: r[1], league: { id: pid.get(r[0]), name: r[0] }, home_team: { id: r[8], name: r[3] }, away_team: { id: r[9], name: r[4] }, time_utc: r[2], status: st, score_home: r[5], score_away: r[6] }; }) } });
    if (live) return reply({ data: { match_id: live[1], status: "started", live: true, clock: { period: "2H", minute: 63, added: null }, score_home: 1, score_away: 1, stale: false } });
    return reply({ error: { code: "NOT_FOUND", message: "x" } }, 404);
  }
  if (u.hostname === "en.wikipedia.org") { const t = String(u.searchParams.get("title") || "").replace(/_/g, " "); return net.wikiStatus !== 200 ? new Response("x", { status: net.wikiStatus }) : net.wiki[t] ? new Response(net.wiki[t]) : new Response("yok", { status: 404 }); }
  if (u.hostname === "api.openligadb.de") { const m = /getmatchdata\/(\w+)\/(\d+)(?:\/(\d+))?/.exec(u.pathname); let l = fx.oldb[m[1]] || []; if (m[3]) l = l.filter(x => String(x.group.groupOrderID) === m[3]); return reply(l); }
  if (u.hostname.endsWith(".supabase.co")) return reply(u.pathname.includes("/rpc/") ? null : []);
  return reply({}, 404);
};
const mod = await import(pathToFileURL(tmp).href); W = mod.default; T = mod.__t;

// ---- sahte Durable Object'ler ----
// Alt istek sınırı nesne çağrısı başınadır: aynı dakikada paralel çalışan öbür nesnelerin istekleri bu çağrıya yazılmaz.
const scope = new AsyncLocalStorage(), stores = {}, objects = {}, tasks = [], perCall = []; let objectDown = null;
const store = () => { const db = new DatabaseSync(":memory:"); return { sql: { databaseSize: 4096, exec(q, ...b) { const st = db.prepare(q), read = /^\s*(select|with)/i.test(q), rows = read ? st.all(...b).map(r => ({ ...r })) : []; let w = 0; if (!read) w = Number(st.run(...b).changes); return { toArray: () => rows, rowsRead: rows.length, rowsWritten: w }; } } }; };
const base = { SUPABASE_URL: "https://db.example.supabase.co", SUPABASE_SERVICE_ROLE_KEY: "k", PLAYER_PROFILE_SUPABASE_URL: "https://db.example.supabase.co", PLAYER_PROFILE_SUPABASE_KEY: "k", PITCH_API_KEY: "pk" };
const ns = { idFromName: n => n, get: id => ({ fetch: async (r, init) => {
  if (objectDown && objectDown.test(id)) throw new Error("nesne yok");
  stores[id] ||= store(); objects[id] ||= new mod.SkHub({ storage: stores[id], waitUntil: p => tasks.push(p) }, { ...base, SK_HUB: ns });
  const own = [id, 0]; perCall.push(own); return scope.run(own, () => objects[id].fetch(r instanceof Request ? r : new Request(r, init)));
} }) };
const env = { ...base, SK_HUB: ns }, ctx = { waitUntil: p => tasks.push(p) };
const get = async p => { const r = await W.fetch(new Request("https://skor.example" + p), env, ctx), t = await r.text(); let j = null; try { j = JSON.parse(t); } catch (_) {} return { status: r.status, j, t, cc: r.headers.get("cache-control") || "" }; };
const settle = async () => { for (let i = 0; i < tasks.length; i++) await Promise.resolve(tasks[i]).catch(() => {}); tasks.length = 0; };
const sleepObjects = () => { for (const k in objects) delete objects[k]; T.MEM.clear(); };
const day = d => get("/fixtures?date=" + d + "&part=all");
const by = (rows, f) => rows.reduce((o, m) => { const k = f(m); o[k] = (o[k] || 0) + 1; return o; }, {});
const pair = m => T.pitchNorm(m.teams.home.name) + "|" + T.pitchNorm(m.teams.away.name) + "|" + m.fixture.date.slice(0, 10);
const out = {};

// 1) 20 Aralık 19:05 (TSİ), canlı akış: kaynak düşmesi, geri dönmesi, nesnenin uyuması; kimlikler değişmez
{ setNow("2026-12-20T16:05:00Z"); net.live = true; const D = "2026-12-20", r1 = await day(D), rows = r1.j.response, id0 = new Map(rows.map(m => [pair(m), m.fixture.id]));
  out.live = { n: rows.length, leagues: new Set(rows.map(m => m.league.code || m.league.name)).size, status: by(rows, m => m.fixture.status.short), cc: r1.cc, dup: rows.length - new Set(rows.map(pair)).size, incomplete: r1.j.incomplete, merged: rows.filter(m => m.alt).length,
    noName: rows.filter(m => !m.teams.home.name || !m.teams.away.name || !m.league.name).length, sorted: rows.every((m, i) => !i || Date.parse(rows[i - 1].fixture.date) <= Date.parse(m.fixture.date)) };
  tick(12e3); net.down.add("espn.com"); const r2 = (await day(D)).j.response; await settle(); tick(120e3); const r3 = (await day(D)).j.response; await settle();
  out.espnDown = { short: [r2.length, r2.filter(m => m.fixture.dataStale).length], long: [r3.length, r3.filter(m => m.fixture.dataStale).length > 0, r3.filter(m => m.fixture.status.statusSource === "PitchAPI").length > 0] };
  net.down.clear(); tick(400e3); const r4 = (await day(D)).j.response; await settle(); out.espnBack = { n: r4.length, stale: r4.filter(m => m.fixture.staleReason === "provider").length, frozen: r4.filter(m => m.fixture.dataStale).map(m => m.fixture.id[0]).join("").replace(/(.)\1+/g, "$1"), moved: r4.filter(m => id0.has(pair(m)) && id0.get(pair(m)) !== m.fixture.id).length };
  net.down.add("pitchapi.dev"); tick(700e3); const r5 = (await day(D)).j.response; await settle(); net.down.clear(); out.pitchDown = r5.length;
  // nesneler uyudu, aynı anda bütün kaynaklar kapalı: kayıtlı son liste verilir
  sleepObjects(); for (const h of ["espn.com", "pitchapi.dev", "wikipedia.org", "openligadb.de"]) net.down.add(h); const r6 = await day(D); net.down.clear(); await settle(); out.asleep = [r6.status, r6.j.response.length];
  // liste merkezi çalışmıyor: toplu istek "parçalı iste" der, parçalar eski yoldan gelir
  T.MEM.clear(); tick(60e3); objectDown = /^board/; const all = await day(D), part = await get("/fixtures?date=" + D + "&part=0&size=20"); objectDown = null; out.down = { all: [all.status, all.j.useParts], part: [part.status, Array.isArray(part.j && part.j.response)] };
  tick(60e3); T.BD_GUARD.until = 0; out.back = (await day(D)).j.response.length; net.live = false; sleepObjects(); for (const k in stores) delete stores[k]; }

// 2) Dakikalık hazırlık: yavaş kaynaklar dakikada en çok 1 Wikipedia sayfası + 2 OpenLigaDB ligi
setNow("2026-12-22T09:00:00Z");
{ const max = { wiki: 0, oldb: 0, sub: 0 };
  for (let i = 0; i < 26; i++) { const a = net.calls.length; perCall.length = 0; await T.boardPump(env); await settle(); const c = net.calls.slice(a); max.wiki = Math.max(max.wiki, c.filter(x => x.startsWith("en.wikipedia") && x.includes("title=")).length); max.arc = Math.max(max.arc || 0, c.filter(x => x.startsWith("en.wikipedia") && !x.includes("title=")).length); max.oldb = Math.max(max.oldb, c.filter(x => x.startsWith("api.openligadb")).length); max.sub = Math.max(max.sub, ...perCall.map(x => x[1])); tick(60e3); }
  const st = (await get("/board-status?date=2026-12-22")).j; out.pump = { ...max, quota: ["openligadb", "wikipedia", "espn", "pitchapi"].map(k => (T.quotaTotals()[k] || 0) > 0), statusJobs: st.slow.jobs.length, cup: st.slow.jobs.find(j => j.k === "w:tur.cup"), day: [st.day.matches, st.day.leagues, st.day.bySource] }; }

// 3) 22 Aralık: Türkiye Kupası beşinci tur ilk günü
{ const a = net.calls.length, r = await day("2026-12-22"), rows = r.j.response, cup = rows.filter(m => m.league.code === "tur.cup");
  out.dec22 = { status: r.status, n: rows.length, outside: net.calls.length - a, dup: rows.length - new Set(rows.map(pair)).size, ids: new Set(rows.map(m => m.fixture.id)).size === rows.length, board: r.j.board,
    cup: cup.map(m => [m.teams.home.name, m.teams.away.name, m.fixture.date, m.fixture.status.short, m.goals.home, m.league.round, m.credit && m.credit.n, m.credit && m.credit.t, m.credit && m.credit.d]),
    other: rows.filter(m => m.league.code !== "tur.cup" && m.credit).length, lv: rows.some(m => "lv" in m), merged: rows.filter(m => m.pitchId && m.fixture.id.startsWith("e:")).length, onlyPitch: rows.filter(m => m.fixture.id.startsWith("p:")).length,
    trophy: rows.filter(m => m.league.code === "eng.trophy").map(m => m.league.round), pst: rows.filter(m => m.fixture.status.short === "PST").map(m => m.goals.home) };
  // eski istemci parçaları: kaynağı gösteremeyen sürüme Wikipedia/OpenLigaDB satırı verilmez
  const parts = [], credit = []; for (let i = 0; i < 8; i++) { parts.push(...(await get("/fixtures?date=2026-12-22&part=" + i + "&size=20")).j.response); credit.push(...(await get("/fixtures?date=2026-12-22&part=" + i + "&size=20&credit=1")).j.response); }
  const s = (await get("/fixtures?date=2026-12-22&part=s")).j; parts.push(...s.response);
  out.parts = { n: parts.length, uniq: new Set(parts.map(m => m.fixture.id)).size, credit: parts.filter(m => m.credit).length, cupWithCredit: credit.filter(m => m.league.code === "tur.cup").length, sParts: s.parts, out: (await get("/fixtures?date=2026-12-22&part=99&size=20")).j.response.length };
  const big = []; for (let i = 0; i < 4; i++) big.push(...(await get("/fixtures?date=2026-12-22&part=" + i)).j.response); out.parts.big = big.length + s.response.length; }

// 4) Saati geçen ama sonucu yazılmayan kupa maçı: canlı ya da 0-0 uydurulmaz; sonuç sayfaya işlenince görünür
{ setNow("2026-12-22T12:30:00Z"); await T.boardPump(env); await settle(); const kon = r => r.j.response.find(m => m.fixture.id === "w:tur.cup:2026:konyaspor:umraniyespor"), a = kon(await day("2026-12-22"));
  out.pending = [a.fixture.status.short, a.goals.home, a.fixture.pending === true];
  const page = fx.wiki["2026–27 Turkish Cup"], i = page.lastIndexOf("[[Konyaspor]] (1)"), j = page.indexOf("\n}}", i);
  const box = page.slice(i, j).replace("|score= –", "|score= 2–1").replace("|goals1= ", "|goals1= [[Umut Nayir]] {{goal|12||88|pen.}}").replace("|goals2=", "|goals2= [[Test Oyuncu]] {{goal|45+2}}");
  net.wiki["2026–27 Turkish Cup"] = page.slice(0, i) + box + page.slice(j);
  // 1 saat sonra (maç daha bitmiş olamaz) sayfada skor yazsa da kabul edilmez
  const x = T.bdWikiRows(net.wiki["2026–27 Turkish Cup"], "tur.cup", "2026–27 Turkish Cup", "Europe/Istanbul", 2026).find(r => r.h === "Konyaspor");
  out.early = T.bdPlainRow(x, { n: "Wikipedia" }, Date.parse(x.t) + 60 * 60e3).fixture.status.short;
  setNow("2026-12-22T13:40:00Z"); for (let k = 0; k < 24; k++) { await T.boardPump(env); await settle(); tick(60e3); }
  const b = kon(await day("2026-12-22")), d = (await get("/match?id=w:tur.cup:2026:konyaspor:umraniyespor")).j.match;
  out.result = { list: [b.fixture.status.short, b.goals.home, b.goals.away, "pending" in b.fixture], events: d.events.map(e => [e.time.elapsed, e.time.extra, e.side, e.player.name, e.detail]), venue: d.fixture.venue.name, url: d.credit.url, lv: "lv" in d };
  const old = (await get("/match?id=w:tur.cup:2026:balikesirspor:istanbulspor")).j.match, none = await get("/match?id=w:tur.cup:2026:yok:yok");
  out.detail = { old: [old.fixture.status.short, old.goals.home, old.goals.away, old.events.length, old.league.round], none: none.status, bad: (await get("/match?id=w:<script>")).status }; }

// 5) Birleştirme kuralları (küçük yapay satırlar)
{ const now = Date.parse("2026-12-20T16:00:00Z"), team = n => ({ id: "", name: n, logo: "" });
  const row = (id, code, h, a, t, sh, gh, ga, extra) => ({ fixture: { id, date: t, status: { short: sh, elapsed: null } }, league: { id: "x", code, name: code, country: "", round: "", logo: "" }, teams: { home: team(h), away: team(a) }, goals: { home: gh, away: ga }, ...extra });
  const run = (e, p, w, prev) => T.bdMerge({ ...(e ? { e: { rows: e, at: now, stale: false } } : {}), ...(p ? { p: { rows: p, at: now, stale: false } } : {}), ...(w ? { w: { rows: w, at: now, stale: false } } : {}) }, "2026-12-20", now, prev).rows;
  const k = "2026-12-20T15:00:00Z", one = (e, p, w) => { const r = run(e && [e], p && [p], w && [w]); return [r.length, r[0].fixture.id, r[0].fixture.status.short, r[0].goals.home, r[0].goals.away]; };
  const E = (sh, a, b) => row("e:eng.1:1", "eng.1", "Manchester United", "Wolverhampton Wanderers", k, sh, a, b), P = (sh, a, b) => row("p:m_1", "eng.1", "Man Utd", "Wolves", k, sh, a, b);
  out.fuse = { aheadOne: one(E("2H", 1, 0), P("LIVE", 2, 0)), aheadTwo: one(E("2H", 0, 0), P("LIVE", 2, 0)), lower: one(E("2H", 1, 1), P("LIVE", 1, 0)), notStarted: one(E("NS", null, null), P("LIVE", 0, 0)), finalEarly: one(E("2H", 1, 0), P("FT", 1, 0)), finalScore: one(E("FT", 1, 0), P("FT", 2, 0)) };
  // PitchAPI'nin eski tarihli "ertelendi" kaydı ve aynı takımın 36 saat içindeki ikinci maçı listeye girmez; ayrı kulüpler birleşmez
  const g = run([E("NS", null, null)], [row("p:m_2", "eng.1", "Man Utd", "Wolves", "2026-12-20T18:00:00Z", "PST", null, null), row("p:m_3", "eng.1", "Man Utd", "Everton", "2026-12-20T19:30:00Z", "NS", null, null), row("p:m_4", "eng.1", "Manchester City", "Arsenal", k, "NS", null, null)]);
  out.ghosts = g.map(m => m.fixture.id);
  // kimlik: önce Wikipedia, sonra ESPN satırı gelirse kimlik iyisine geçer ve eskisi "alt"ta kalır; sonra ESPN düşse de yayımlanan kimlik değişmez
  const w1 = row("w:x:1", "tur.cup", "Konyaspor", "Ümraniyespor", k, "NS", null, null, { credit: { n: "Wikipedia", d: "2026-12-20" } }), e1 = row("e:tur.cup:9", "tur.cup", "Konyaspor", "Umraniyespor", k, "NS", null, null);
  const s1 = run(null, null, [w1]), s2 = run([e1], null, [w1], s1); out.idMove = [s1[0].fixture.id, s2[0].fixture.id, s2[0].alt, "credit" in s2[0], s2.length];
  const s3 = run([E("NS", null, null)], [P("NS", null, null)]), s4 = run(null, [P("NS", null, null)], null, s3), s5 = run([E("NS", null, null)], [P("NS", null, null)], null, s4); out.idKeep = [s3[0].fixture.id, s4[0].fixture.id, s4[0].alt, s5[0].fixture.id]; }

// 6) Logo güvenliği: başka kulübün logosu bağlanmaz
{ const teams = { "tur.1": [["1", "Konyaspor", "a1".repeat(20)], ["2", "Amedspor", "a2".repeat(20)]], "tur.2": [["3", "Ümraniyespor", "a3".repeat(20)], ["4", "Adana Demirspor", "a4".repeat(20)], ["5", "Adanaspor", "a5".repeat(20)]], "tur.3": [] }, codes = Object.keys(teams);
  const mk = (h, a, lv, id = "w:tur.cup:2026:x:" + h) => ({ fixture: { id, date: "2026-12-22T11:30:00Z", status: { short: "NS" } }, league: { code: id.startsWith("p:") ? "tur.2" : "tur.cup" }, teams: { home: { id: id.startsWith("p:") ? "4" : "", name: h, logo: "" }, away: { id: id.startsWith("p:") ? "99" : "", name: a, logo: "" } }, lv });
  const rows = [mk("Konyaspor", "Ümraniyespor", [1, 2]), mk("Adana 01", "Amedspor", [3, 1]), mk("Adana Demirspor", "Bilinmeyen", [2, 2], "p:m_9")]; await T.bdFillLogos({}, env, { logos: { at: Date.now(), codes, teams } }, rows);
  out.logos = rows.map(m => [!!m.teams.home.logo, !!m.teams.away.logo]); out.logosLv = rows.some(m => "lv" in m); }

// 7) Yavaş kaynak güvenliği: boşaltılan sayfa, hata ve bulunamayan sayfa doğru veriyi ezmez
{ const hub = T.hubCreate({ storage: store(), waitUntil() {} }); T.hubWake(hub); const s = T.bdSlow(hub), k = "w:tur.cup"; setNow("2026-12-22T20:00:00Z"); await T.bdSlowRun(hub, k); const n = T.bdSlowRows(hub, k).length, full = net.wiki["2026–27 Turkish Cup"];
  net.wiki["2026–27 Turkish Cup"] = full.slice(0, 900); await T.bdSlowRun(hub, k); const j = { ...s.jobs.get(k) }, kept = T.bdSlowRows(hub, k).length; net.wikiStatus = 404; await T.bdSlowRun(hub, k); const nf = s.jobs.get(k).next - Date.now(); net.wikiStatus = 200; net.wiki["2026–27 Turkish Cup"] = full;
  await T.bdSlowRun(hub, k); out.slow = { n, kept, err: j.err, fails: j.fails, wait: Math.round((j.next - Date.now()) / 60e3), notFoundDays: Math.round(nf / 864e5), again: T.bdSlowRows(hub, k).length, fails2: s.jobs.get(k).fails };
  // OpenLigaDB: bitmiş maçın golleri skorla tutarlıysa taşınır
  const o = T.bdOldbRows(fx.oldb.ffb1, "ger.w.1"), done = o.filter(x => x.fin); out.oldb = { n: o.length, done: done.length, goals: done.every(x => !x.g || x.g[0].length === x.sc[0] && x.g[1].length === x.sc[1]), some: done.some(x => x.g), open: o.filter(x => !x.fin).every(x => x.sc === null), round: o[0].r }; }

// 8) Ayrıştırıcılar ve tablolar
{ const ev = JSON.parse(JSON.stringify(fx.espn["20261222"][0])), c = ev.competitions[0];
  const pst = structuredClone(ev); pst.status = { type: { name: "STATUS_POSTPONED", state: "post", completed: false } }; pst.competitions[0].competitors.forEach(x => { x.score = "0"; });
  const tbd = structuredClone(ev); tbd.status = { type: { name: "STATUS_SCHEDULED", state: "pre", completed: false } }; tbd.competitions[0].timeValid = false;
  const pen = structuredClone(ev); pen.competitions[0].altGameNote = "EFL Trophy, Round of 32"; pen.competitions[0].notes = [{ headline: "Barnet win 4-3 on penalties" }]; pen.competitions[0].competitors.forEach((x, i) => { x.shootoutScore = 4 - i; });
  const unknown = structuredClone(ev); unknown.uid = "s:600~l:999999~e:1"; unknown.competitions[0].altGameNote = "Yeni Kupa, Final";
  const u = T.bdEspnRow(unknown), q = T.bdEspnRow(pen); out.espnRow = { pst: [T.bdEspnRow(pst).fixture.status.short, T.bdEspnRow(pst).goals.home], tbd: T.bdEspnRow(tbd).fixture.status.short, pen: [q.league.round, q.score.penalty.home + q.score.penalty.away], unknown: [u.league.code, u.league.name, u.league.round] };
  out.tables = { espn: Object.keys(T.BD_ESPN).length, cups: T.BD_CUPS.length, boardOnly: T.BOARD_LEAGUES.length, metaDup: T.BOARD_LEAGUES.filter(l => T.LEAGUES.some(x => x[0] === l[0])).length, noName: Object.values(T.BD_ESPN).filter(s => T.META[s] && !T.META[s][2]).length, site: T.siteLeagues().bySlug.size, quota: !!T.QUOTA_PLAN.openligadb };
  out.rounds = ["Round of 32", "Quarterfinals", "Semifinals", "Final", "Third round", "First qualifying round"].map(T.bdRoundTR);
  const now = Date.parse("2026-12-22T10:00:00Z"), r = (sh, min, extra) => ({ fixture: { status: { short: sh }, date: new Date(now + min * 60e3).toISOString() }, ...extra });
  out.ttl = [T.bdTtl([r("2H", -60)], now), T.bdTtl([r("NS", 4)], now), T.bdTtl([r("NS", 600)], now), T.bdTtl([r("FT", -300)], now), T.bdTtl([r("NS", -30, { credit: {} })], now)]; }

// 9) Web sitesi: aynı liste, kupa bölümünde kaynak ve tarih
{ setNow("2026-12-22T09:30:00Z"); T.MEM.clear(); const r = await W.fetch(new Request("https://skorhane.example/maclar/2026-12-22", { headers: { accept: "text/html", "user-agent": "Googlebot" } }), env, ctx), t = await r.text(); await settle();
  out.site = { status: r.status, cup: /Türkiye Kupası/.test(t), team: /Ümraniyespor/.test(t), credit: /Kaynak: [^<]*Wikipedia: 2026–27 Turkish Cup \(CC BY-SA 4\.0\) · okunma tarihi 22 Aralık/.test(t.replace(/<\/?a[^>]*>/g, "")), bad: /undefined|NaN|\[object/.test(t) }; }
// 1 Ocak 2027: ileri tarihli maçın saati kaynakta boşken o gün hiç açılmıyordu (RangeError) ve kilit bütün günleri 20 sn kapatıyordu.
{ sleepObjects(); setNow("2027-01-01T17:00:00Z"); net.live = false; const D = "2027-01-24", lv = fx.pitch["2026-12-22"].concat(fx.pitch["2026-12-20"]).slice(0, 3); fx.pitch[D] = [[lv[0][0], "m_bos", null, "Saatsiz A", "Saatsiz B", null, null, "NS", "t_x1", "t_x2"], [lv[1][0], "m_gun", D, "Günlü A", "Günlü B", null, null, "NS", "t_x3", "t_x4"], [lv[2][0], "m_tam", D + "T15:30:00Z", "Saatli A", "Saatli B", null, null, "NS", "t_x5", "t_x6"]];
  const r = await day(D), l = (r.j && r.j.response || []).map(m => [m.fixture.id, m.fixture.status.short, m.fixture.date.slice(0, 16)]); await settle(); out.noClock = { status: r.status, rows: l.sort() };
  T.BD_GUARD.days.set("2027-01-23", Date.now() + 20e3); const bad = await day("2027-01-23"), good = await day("2027-01-25"); T.BD_GUARD.days.clear(); await settle(); out.guard = [bad.status, good.status, T.BD_GUARD.until > Date.now()];
  // Uzak gün: eldeki liste ağ beklenmeden verilir, kaynaklar arkada okunur, sonraki istek yeni listeyi görür
  tick(12 * 36e5); T.MEM.clear(); fx.pitch[D] = fx.pitch[D].map(x => x[1] === "m_bos" ? [...x.slice(0, 2), D + "T17:00:00Z", ...x.slice(3)] : x); net.slow = 1500; const t0 = performance.now(), a = await day(D), ms = performance.now() - t0; await settle(); net.slow = 0; tick(6e3); T.MEM.clear(); const b = await day(D), st = x => x.j.response.find(m => m.fixture.id === "p:m_bos").fixture.status.short; out.behind = { quick: ms < 700, old: st(a), cc: a.cc, fresh: st(b) };
  // Saati üç saatten çok geçtiği hâlde hiçbir kaynağın sonuç vermediği maç "bekleniyor" işareti alır
  const e = structuredClone(Object.values(fx.espn).flat().find(x => !x.status.type.completed) || Object.values(fx.espn).flat()[0]); e.id = "990001"; e.date = "2027-01-01T01:00Z"; e.status = { displayClock: "0'", type: { name: "STATUS_SCHEDULED", state: "pre", completed: false } }; fx.espn["20261231"] = [e]; fx.espn["20270101"] = [{ ...structuredClone(e), id: "990002", date: "2027-01-02T10:00Z" }]; setNow("2027-01-02T05:00:00Z"); T.MEM.clear();
  const p = (await day("2027-01-01")).j.response, q = (await day("2027-01-02")).j.response; await settle(); out.late = [p.filter(m => /990001/.test(m.fixture.id)).map(m => [m.fixture.status.short, !!m.fixture.pending]), q.filter(m => /990002/.test(m.fixture.id)).map(m => [m.fixture.status.short, !!m.fixture.pending])];
  // Takvim yılı ligi: 2027'nin ilk maçı oynanınca "bu sezon" 2027 olur; ertelenen ya da 2026 sezonundan kalan maç saymaz; bilgi öbür günlerin yanıtında da gider
  { const ev = (id, lg, uid, at, yr, done) => { const x = structuredClone(e); x.id = id; x.uid = "s:600~l:" + uid + "~e:" + id; x.date = at; x.season = { ...(x.season || {}), year: yr }; if (done) x.status = { displayClock: "90'", type: { name: "STATUS_FULL_TIME", state: "post", completed: true } }; return x; }, lid = c => Object.entries(T.BD_ESPN).find(x => x[1] === c)[0];
    sleepObjects(); setNow("2027-01-20T20:00:00Z"); fx.espn["20270120"] = [ev("990101", "col.1", lid("col.1"), "2027-01-20T17:00Z", 2027, true), ev("990102", "bra.1", lid("bra.1"), "2027-01-20T18:00Z", 2026, true), ev("990103", "usa.1", lid("usa.1"), "2027-01-20T23:00Z", 2027, false), ev("990104", "eng.1", lid("eng.1"), "2027-01-20T17:30Z", 2026, true)]; fx.espn["20270119"] = []; fx.espn["20270121"] = [ev("990105", "eng.1", lid("eng.1"), "2027-01-21T18:00Z", 2026, false)];
    const a0 = await day("2027-01-20"); await settle(); tick(700e3); T.MEM.clear(); const a1 = await day("2027-01-21"); await settle(); sleepObjects(); tick(4 * 36e5); const a2 = await day("2027-01-20"); await settle(); out.cal = [a0.j.calendar, a1.j.calendar, a2.j.calendar, a0.j.response.map(m => m.league.code + ":" + m.league.season).sort()]; }
  // Uzak günler sırayla hazırlanır: 20 dakikada bir gün, 12 saatte hepsi
  const far = new Set(), ask = ns.get; ns.get = id => { const o = ask(id); return { fetch: async (r, init) => { const q = init && init.body && String(init.body).startsWith("{") ? JSON.parse(init.body) : {}; if (q.op === "touch" && Math.abs(Date.parse(q.date) - Date.parse("2027-01-02")) > 6.5 * 864e5) far.add(q.date); return q.op === "touch" ? new Response("{}") : new Response("{}"); } }; }; for (let k = 0; k < 720; k++) { await T.boardPump(env, Date.parse("2027-01-02T00:00:00Z") + k * 60e3).catch(() => {}); } ns.get = ask; out.far = [far.size, [...far].sort()[0], [...far].sort().pop()]; }
await settle();
console.log(JSON.stringify(out));
process.exit(0);
