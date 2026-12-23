// Madde 21 ve 13 (22 Ara): kadro merkezi. Worker'ın gerçek kodu, 22 Aralık 2026'nın gerçek maç listesi (ESPN + PitchAPI) ve Sporting – Estoril'in iki kaynaktaki
// gerçek kadrosuyla, sahte Durable Object'ler üzerinde dakika dakika çalıştırılır. Ağ yok, saat elle ilerletilir. Kadronun kaynakta "yayımlandığı" an testte belirlenir.
import { DatabaseSync } from "node:sqlite"; import fs from "node:fs"; import os from "node:os"; import path from "node:path"; import zlib from "node:zlib"; import { pathToFileURL } from "node:url";
const [, , workerFile, dayFile, lineupFile] = process.argv, gz = f => JSON.parse(zlib.gunzipSync(fs.readFileSync(f))), fx = gz(dayFile), lx = gz(lineupFile);
const tmp = path.join(fs.mkdtempSync(path.join(os.tmpdir(), "xi-")), "w.mjs");
fs.writeFileSync(tmp, fs.readFileSync(workerFile, "utf8") + `
export const __t = { MON, boardPump, boardAsk, xiWanted, xiDue, xiFull, XI_OBJ, XI_ASKS, storeCall, stCodes, stInit, stAlike, MEM, SP, PITCH_EXTRA_LEAGUE_ALIASES, PITCH_COUNTRY_CODES, pitchNorm, quotaTotals, stImg, parseSummary, QUOTA_PLAN, PITCH_BREAKER };
`);
const RealDate = Date; let off = 0;
globalThis.Date = class extends RealDate { constructor(...a) { a.length ? super(...a) : super(RealDate.now() + off); } static now() { return RealDate.now() + off; } };
const setNow = iso => { off = RealDate.parse(iso) - RealDate.now(); }, tick = ms => { off += ms; }, hm = () => new Date().toISOString().slice(11, 16);
const reply = (b, s = 200) => new Response(JSON.stringify(b), { status: s, headers: { "content-type": "application/json" } });

// ---- kaynaklar: kadronun yayımlandığı an (ESPN ve PitchAPI ayrı) ----
const REAL = "401885358", REALP = lx.pitch.match_id, HOME = lx.espn.rosters[0].team.id, pub = { espn: {}, pitch: {} }, net = { calls: [], down: new Set(), refuse: new Set() };
const REGION = { uefa: "UEFA", fifa: "WORLD", conmebol: "CONMEBOL", concacaf: "CONCACAF", caf: "CAF", afc: "AFC" };
const out = {}, D = "2026-12-22", events = [...fx.espn["20261222"]], pitchRows = [...fx.pitch[D]], days = { "20261222": events }, pitchDays = { [D]: pitchRows };
const allEvents = () => Object.values(days).flat(), isOut = (t, id) => pub[t][id] && Date.now() >= Date.parse(pub[t][id]);
const summary = id => { // gerçek yanıt; başka maçta aynı biçim, o maçın takımları ve uydurma adlar. Yayımlanmadan önce ESPN iki boş kadro yollar.
  const ev = allEvents().find(e => e.id === id), j = structuredClone(lx.espn), comp = j.header.competitions[0]; j.header.id = id; comp.id = id; comp.date = ev.date; comp.status = { type: { name: "STATUS_SCHEDULED", state: "pre", completed: false } };
  if (id !== REAL) { const t = ev.competitions[0].competitors; comp.competitors.forEach((c, i) => { c.id = t[i].team.id; c.team = { ...c.team, ...t[i].team }; }); j.rosters.forEach((r, i) => { r.team = { ...t[i].team }; r.roster.forEach((e, k) => { e.athlete = { id: id + i + k, displayName: "Oyuncu" + i + " " + String.fromCharCode(65 + k) + id }; }); }); }
  if (!isOut("espn", id)) j.rosters = j.rosters.map(r => ({ homeAway: r.homeAway, team: r.team, roster: [] }));
  return j;
};
const pitchLineups = id => { const r = Object.values(pitchDays).flat().find(x => x[1] === id), j = structuredClone(lx.pitch); if (id !== REALP) { j.match_id = id; j.home_team = { id: r[8], name: r[3] }; j.away_team = { id: r[9], name: r[4] }; for (const [i, s] of [j.home, j.away].entries()) for (const l of [s.starters, s.subs]) for (const p of l) { p.player_id = "p_" + i + id.slice(2, 5) + p.shirt_number; p.name = "Futbolcu" + i + " " + p.shirt_number; } }
  if (!isOut("pitch", id)) for (const s of [j.home, j.away]) { s.confirmed = false; s.lineup_type = "lastStarting11"; } return j; };
let W, T;
globalThis.fetch = async url => {
  const u = new URL(String(url && url.url || url)), p = u.pathname; net.calls.push([hm(), u.hostname, p + u.search]);
  for (const d of net.down) if (u.hostname.includes(d)) return reply({ error: "x" }, 503);
  for (const d of net.refuse) if (u.hostname.includes(d)) return reply({ code: 403 }, 403);
  if (/^(?:site\.web|sports\.core)\.api\.espn\.com$/.test(u.hostname)) return reply({ code: 403 }, 403); // gerçekte de Worker'a hep 403 veriyorlar (24 saatte 1.822 istekten 1.822'si)
  if (/espn\.com$/.test(u.hostname)) {
    if (p.endsWith("/all/scoreboard")) return reply({ events: days[u.searchParams.get("dates")] || [] });
    if (p.endsWith("/summary")) return reply(summary(u.searchParams.get("event")));
    return reply({});
  }
  if (u.hostname === "api.pitchapi.dev") {
    if (p === "/v1/leagues") return reply({ data: { leagues: fx.catalog.map(l => ({ id: l.providerId, name: T.PITCH_EXTRA_LEAGUE_ALIASES[l.code][0], country_code: REGION[l.code.split(".")[0]] || T.PITCH_COUNTRY_CODES[T.pitchNorm(l.country)] || "", seasons: ["2026/2027"] })) } });
    const pid = new Map(fx.catalog.map(l => [l.code, l.providerId])), row = r => ({ id: r[1], league: { id: pid.get(r[0]), name: r[0] }, home_team: { id: r[8], name: r[3] }, away_team: { id: r[9], name: r[4] }, time_utc: r[2], status: "not_started", score_home: null, score_away: null });
    let m = /^\/v1\/date\/(\d{4}-\d\d-\d\d)$/.exec(p); if (m) return reply({ data: { date: m[1], matches: (pitchDays[m[1]] || []).map(row) } });
    m = /^\/v1\/matches\/([^/]+)(\/lineups)?$/.exec(p); const r = m && Object.values(pitchDays).flat().find(x => x[1] === m[1]);
    if (r) return reply({ data: m[2] ? pitchLineups(m[1]) : row(r) });
    return reply({ error: { code: "NOT_FOUND", message: "x" } }, 404);
  }
  if (u.hostname.endsWith(".supabase.co")) return reply(p.includes("/rpc/") ? null : []);
  return reply({}, 404);
};
const mod = await import(pathToFileURL(tmp).href); W = mod.default; T = mod.__t;
const stores = {}, objects = {}, tasks = [], perCall = [];
const store = () => { const db = new DatabaseSync(":memory:"); return { db, sql: { databaseSize: 4096, exec(q, ...b) { const st = db.prepare(q), read = /^\s*(select|with)/i.test(q), rows = read ? st.all(...b).map(r => ({ ...r })) : []; let w = 0; if (!read) w = Number(st.run(...b).changes) || 0; return { toArray: () => rows, rowsRead: rows.length, rowsWritten: w }; } } }; };
const base = { SUPABASE_URL: "https://db.example.supabase.co", SUPABASE_SERVICE_ROLE_KEY: "k", PLAYER_PROFILE_SUPABASE_URL: "https://db.example.supabase.co", PLAYER_PROFILE_SUPABASE_KEY: "k", PITCH_API_KEY: "pk" };
const ns = { idFromName: n => n, get: id => ({ fetch: async (r, init) => { stores[id] ||= store(); objects[id] ||= new mod.SkHub({ storage: stores[id], waitUntil: p => tasks.push(p) }, { ...base, SK_HUB: ns }); const a = net.calls.length, res = await objects[id].fetch(r instanceof Request ? r : new Request(r, init)); perCall.push([id, net.calls.length - a]); return res; } }) };
const env = { ...base, SK_HUB: ns }, ctx = { waitUntil: p => tasks.push(p) };
const get = async p => { const r = await W.fetch(new Request("https://skor.example" + p), env, ctx), t = await r.text(); let j = null; try { j = JSON.parse(t); } catch (_) {} return { status: r.status, j, cc: r.headers.get("cache-control") || "" }; };
const settle = async () => { for (let i = 0; i < tasks.length; i++) await Promise.resolve(tasks[i]).catch(() => {}); tasks.length = 0; };
const sleep = () => { for (const k in objects) delete objects[k]; T.MEM.clear(); }, wipe = () => { sleep(); for (const k in stores) delete stores[k]; Object.assign(T.PITCH_BREAKER, { until: 0, fails: [] }); }; // saat geri alındığı için kesici de sıfırlanır
// Dakikalık görev: her dakika nesneler uyumuş olabilir (gerçekte ~10 sn sonra uyurlar)
const minutes = async (n, each) => { for (let i = 0; i < n; i++) { T.MEM.clear(); await T.boardPump(env); await settle(); if (each) await each(i); tick(60e3); if (i % 3 === 2) sleep(); } }; // yayın anları :22 ve sonrası; dakikalar :02'de başlar (saat gerçek zamanla da ilerler, yavaş makinede 2 saniyelik pay yetmiyordu)
const lineupCalls = (l = net.calls) => ({ closed: l.filter(c => /^(?:site\.web|sports\.core)\./.test(c[1])).length, espn: l.filter(c => /\/summary\?/.test(c[2])).length, pitch: l.filter(c => /\/lineups$/.test(c[2])).length });
const row = async (id, d = D) => (await get("/fixtures?date=" + d + "&part=all")).j.response.find(m => [m.fixture.id, ...(m.alt || [])].includes(id));

// ---- maç deposu: Portekiz ligi oyuncuları (PitchAPI'deki gerçek kimlikler ve numaralar) + karışabilecek adaşlar ----
const key = pid => [...pid].reduce((s, c) => s + c.charCodeAt(0).toString(16), "").padEnd(64, "a").slice(0, 64), P = lx.pitch, H = P.home_team.id, A = P.away_team.id;
const men = [[H, P.home], [A, P.away]].flatMap(([t, s]) => [...s.starters, ...s.subs].map(p => [p.player_id, p.name, t, Number(p.shirt_number)]));
const others = [["p_kadin1", "Luis Suárez", "t_kadin1", 9], ["p_genc01", "João Simões", "t_genc01", 8], ["p_genc02", "Eduardo Quaresma", "t_genc01", 72], ["p_genc03", "Flávio Gonçalves", "t_genc01", 58], ["p_adas01", "João Carvalho", H, 40], ["p_soyad1", "Marco Lima", A, 88]];
const fill = (skip = new Set()) => { const s = stores["pitch-2026"] ||= store(), hub = { sql: s.sql, ctx }; T.stInit(hub); const list = [...men.filter(m => !skip.has(m[0])), ...others], teams = Object.fromEntries([...new Set(list.map(m => m[2]))].map(t => [t, [t, ""]]));
  const players = list.map(([pid, name, t, num]) => { const r = []; r[T.SP.pid] = pid; r[T.SP.name] = name; r[T.SP.teams] = [t]; r[T.SP.num] = num; r[T.SP.last] = "2026-12-14"; r[T.SP.pos] = name === "Pedro Lima" ? { RB: 5, RWB: 2 } : {}; r[T.SP.broad] = name === "Zeno Debast" ? { DF: 3 } : {}; return r; });
  s.db.prepare("INSERT OR REPLACE INTO pl(code,name,season,upd,nxt,done,stored,none,ver,tver,tat,nag,want,err,fail,have,list) VALUES('por.1','Liga Portugal','2026/2027',0,0,1,150,0,1,1,1,0,0,'','','',?)").run(JSON.stringify({ teams, m: [] }));
  s.db.prepare("INSERT OR REPLACE INTO pt VALUES('por.1',?)").run(JSON.stringify({ players, teams: [], mids: [], refs: [], n: 150, at: 1 }));
  s.db.prepare("INSERT OR REPLACE INTO px VALUES('por.1',?)").run(JSON.stringify(Object.fromEntries(list.filter(m => m[0] !== "p_0sWTAm").map(m => [m[0], key(m[0])])))); };

// 1) Gerçek akış: ESPN kadroyu 19:54'te, PitchAPI 20:09'da yayımlar (22 Ara ölçümü); öteki maçlar da kendi saatinde
{ setNow("2026-12-22T19:20:02Z"); fill(); pub.espn[REAL] = "2026-12-22T19:54:22Z"; pub.pitch[REALP] = "2026-12-22T20:09:00Z"; pub.espn["401880833"] = "2026-12-22T18:45:00Z"; pub.espn["401928184"] = "2026-12-22T19:31:43Z";
  const seen = {}; let screen = 0, early = null, ttl = []; await get("/fixtures?date=" + D + "&part=all"); await settle(); const a = net.calls.length, predicted = [];
  await minutes(75, async () => {
    const r = await get("/match-xi?id=e:por.1:" + REAL + "&pid=" + REALP); screen++; if (r.j.found && !seen.app) { seen.app = hm(); seen.src = r.j.src; seen.before = r.j.before; early = r.j; } if (!r.j.found && predicted.length < 3) predicted.push(r.cc);
    const m = await row("e:por.1:" + REAL); if (m.xi && !seen.list) seen.list = hm(); if (seen.list && !m.xi) seen.lost = hm();
    if (hm() === "19:30" || hm() === "20:30") ttl.push(Number(/max-age=(\d+)/.exec((await get("/fixtures?date=" + D + "&part=all")).cc)[1]));
  });
  const c = net.calls.slice(a), after = c.filter(x => x[0] > "19:56" && x[2].includes(REAL)); const L = early.lineups;
  out.flow = { ...seen, ttl, waiting: predicted, calls: lineupCalls(c.filter(x => x[2].includes(REAL) || x[2].includes(REALP))), afterFound: after.length, xi: L.map(s => [s.team.name, s.formation, s.startXI.length, s.substitutes.length, s.confirmed]), kit: L.map(s => s.kit),
    photo: L.flatMap(s => s.startXI).filter(e => /^https:/.test(e.player.photo || "")).length, status: (await get("/lineup-status")).j.list.map(x => [x.id, x.src, x.before]) };
  // Oyuncu kimliği: 46 adın hepsi iki kaynağın ortak forma numarasıyla denetlenir
  const truth = [P.home, P.away].map(s => new Map([...s.starters, ...s.subs].map(p => [Number(p.shirt_number), p.player_id]))), all = L.flatMap((s, i) => [...s.startXI, ...s.substitutes].map(e => [e.player.name, truth[i].get(Number(e.player.number)), e.player.pitchId, e.player.photo || ""]));
  out.identity = { n: all.length, right: all.filter(x => x[1] === x[2]).length, wrong: all.filter(x => x[2] && x[1] !== x[2]), none: all.filter(x => !x[2]).map(x => x[0]), noPhoto: all.filter(x => !x[3]).map(x => x[0]), ownPhoto: all.filter(x => x[3]).every(x => x[3] === T.stImg(key(x[1]))) }; }

// 2) Tahminî kadro asla resmî sayılmaz; ESPN kapalıyken PitchAPI, PitchAPI kapalıyken ESPN yeter; ikisi de kapalıysa bekler
for (const [name, start, down] of [["pitchOnly", "20:03", ["espn.com"]], ["espnOnly", "19:51", ["pitchapi.dev"]], ["none", "20:08", ["espn.com", "pitchapi.dev"]]]) { wipe(); setNow("2026-12-22T" + start + ":02Z"); if (name !== "espnOnly") pub.espn = {}; if (name === "none") pub.pitch = {}; fill(); await get("/fixtures?date=" + D + "&part=all"); await settle(); let at = "", src = ""; await minutes(1); down.forEach(d => net.down.add(d)); if (name !== "espnOnly") pub.espn[REAL] = "2026-12-22T19:54:22Z"; if (name === "none") pub.pitch[REALP] = "2026-12-22T20:09:00Z";
  await minutes(name === "none" ? 4 : 8, async () => { const r = await get("/match-xi?id=e:por.1:" + REAL + "&pid=" + REALP); if (r.j.found && !at) { at = hm(); src = r.j.src; } }); net.down.clear(); out[name] = [at, src]; }

// 2b) Kaynak isteği reddederse (HTTP 403) kadro uydurulmaz; hata izlemede ve /lineup-status ucunda adıyla görünür, kaynak açılınca kadro o dakika gelir
{ wipe(); setNow("2026-12-22T19:51:20Z"); pub.espn = {}; pub.pitch = {}; fill(); await get("/fixtures?date=" + D + "&part=all"); await settle(); pub.espn[REAL] = "2026-12-22T19:52:00Z"; net.refuse.add("espn.com"); T.MON.buckets.clear();
  await minutes(3); T.MEM.clear(); const s = (await get("/lineup-status")).j, m = [...T.MON.buckets.values()].filter(r => r.provider === "espn" && /^kadro\//.test(r.last_scope)); const shut = { found: s.matches, fails: s.last.fails, error: s.last.error, waiting: s.last.waiting.filter(x => x.id === "e:por.1:" + REAL).map(x => x.match), mon: m.length > 0 && m.every(r => r.fail > 0 && /HTTP 403/.test(r.last_error)) };
  net.refuse.clear(); await minutes(1); T.MEM.clear(); const o = (await get("/lineup-status")).j; out.refused = { ...shut, after: [(await get("/match-xi?id=e:por.1:" + REAL)).j.found, o.last.fails, o.last.waiting.some(x => x.id === "e:por.1:" + REAL)] }; pub.espn[REAL] = "2026-12-22T19:54:22Z"; pub.pitch[REALP] = "2026-12-22T20:09:00Z"; }

// 3) Yoğun dakika: aynı saatte 120 maç. Her çağrının kendi 50 alt istek hakkı vardır; hiçbir maç atlanmaz
{ wipe(); setNow("2026-12-22T14:00:20Z"); const word = n => { let h = (n + 1) * 2654435761 >>> 0, w = ""; for (let i = 0; i < 9; i++) { w += "abcdefghijklmnoprstuvyz"[h % 23]; h = (h * 1103515245 + 12345) >>> 0; } return w[0].toUpperCase() + w.slice(1); }, many = Array.from({ length: 120 }, (_, i) => { const e = structuredClone(events.find(x => x.id === REAL)); e.id = String(500000000 + i); e.date = "2026-12-22T15:00Z"; e.competitions[0].competitors.forEach((c, k) => { c.team = { ...c.team, id: String(70000 + i * 2 + k), displayName: word(i * 2 + k) }; }); pub.espn[e.id] = "2026-12-22T14:01:00Z"; return e; });
  days["20261222"] = many; pitchDays[D] = []; await get("/fixtures?date=" + D + "&part=all"); await settle(); perCall.length = 0; const a = net.calls.length; await minutes(1); const first = lineupCalls(net.calls.slice(a)); await minutes(3); const l = (await get("/lineup-status")).j.list; T.MEM.clear(); const rows = (await get("/fixtures?date=" + D + "&part=all")).j.response;
  out.peak = { first, found: l.length, flagged: rows.filter(m => m.xi).length, n: rows.length, maxSub: Math.max(...perCall.filter(x => x[0] === T.XI_OBJ).map(x => x[1])), calls: perCall.filter(x => x[0] === T.XI_OBJ).length }; days["20261222"] = events; pitchDays[D] = pitchRows; }

// 4) Gece yarısı (İstanbul) sonrası başlayan maçın kadrosu önceki günün son dakikalarında da izlenir
{ wipe(); setNow("2026-12-22T20:10:20Z"); const e = structuredClone(events.find(x => x.id === REAL)); e.id = "600000001"; e.date = "2026-12-22T21:15Z"; days["20261222"] = [e]; pitchDays[D] = []; pub.espn[e.id] = "2026-12-22T20:12:00Z"; await minutes(6); T.MEM.clear(); const m = await row("e:por.1:600000001", "2026-12-23"); out.midnight = [!!m, m && m.xi]; days["20261222"] = events; pitchDays[D] = pitchRows; }

// 5) Uçlar: ESPN'in boş kadrosu "kadro var" sayılmaz; hızlı yanıt fotoğraflı ilk 11'i taşır; eşleşmiş kimlikle ada göre arama yapılmaz
{ wipe(); setNow("2026-12-22T19:40:00Z"); fill(); const age = r => Number((/max-age=(\d+)/.exec(r.cc) || [])[1]);
  const before = await get("/match?id=e:por.1:" + REAL + "&fast=1"); setNow("2026-12-22T19:56:00Z"); T.MEM.clear(); const now = await get("/match?id=e:por.1:" + REAL + "&fast=1"), s = now.j.match.lineups;
  out.match = { empty: [before.j.match.lineups.map(x => x.startXI.length), before.j.match.lineups.some(x => "confirmed" in x), age(before) <= 60], full: s.map(x => [x.startXI.length, x.confirmed, x.kit, x.startXI.filter(e => /^https:/.test(e.player.photo || "")).length]), pid: s[0].startXI[0].player.pitchId, bench: ["Pedro Lima", "Zeno Debast", "Rui Silva"].map(n => (s[0].substitutes.find(e => e.player.name === n) || { player: {} }).player.pos) };
  T.MEM.clear(); const p1 = await get("/pitch-match-fast?id=" + REALP + "&code=por.1"); setNow("2026-12-22T20:10:00Z"); T.MEM.clear(); const p2 = await get("/pitch-match-fast?id=" + REALP + "&code=por.1"); out.fast = [p1, p2].map(r => r.j.match.lineups.map(x => [x.startXI.length, x.confirmed, x.startXI.filter(e => /^https:/.test(e.player.photo || "")).length]));
  const a = net.calls.length, d = await get("/pitch-match-data?code=por.1&date=2026-12-22&home=Braga%20B&away=Yanl%C4%B1%C5%9F%20Ad&season=2026&pid=" + REALP), c = net.calls.slice(a); out.data = { status: d.status, home: d.j.match && d.j.match.teams.home.name, search: c.filter(x => /\/v1\/(date|leagues)/.test(x[2])).length, ttl: age(d) };
  setNow("2026-12-22T19:41:00Z"); wipe(); fill(); const e = await get("/pitch-match-data?code=por.1&date=2026-12-22&home=Sporting%20CP&away=Estoril&season=2026&pid=" + REALP); out.dataEarly = [e.status, age(e) <= 30, e.j.match.lineups.map(x => x.confirmed)];
  // Tahminî 11 de fotoğraflıdır; "resmî" işareti taşımaz. Kaynağın vermediği numara depodaki son forma numarasıdır.
  for (const x of [...lx.pitch.home.starters]) x.shirt_number = null; T.MEM.clear(); const pr = (await get("/probable-xi?code=por.1&date=2026-12-22&home=Sporting%20CP&away=Estoril&season=2026")).j; out.probable = [pr.available, ...[pr.home, pr.away].map(x => [x.probable, x.confirmed, x.startXI.filter(e => /^https:/.test(e.player.photo || "")).length, x.startXI.map(e => Number(e.player.number)).join()])];
  out.bad = (await Promise.all(["/match-xi?id=x", "/match-xi?id=e:por.1:1&pid=zz", "/match-xi?id=p:m_12"].map(get))).map(r => r.status); }

// 6) Kimlik kuralları: belirsiz ad bağlanmaz
{ wipe(); fill(new Set(["p_38h9kD"])); const sides = l => [{ p: l }, { p: [] }], real = lx.espn.rosters[0].roster.map(e => ["", e.athlete.displayName, Number(e.jersey), e.starter ? 1 : 0]), ask = l => T.storeCall(env, 2026, { op: "faces", code: "por.1", sides: sides(l) });
  const r = (await ask(real))[0], at = n => r[real.findIndex(x => x[1] === n)], few = (await ask(real.slice(0, 4)))[0], swap = (await ask(real.map(x => x[1] === "Pedro Lima" ? ["", "Lima", 99, 0] : x)))[0], twin = (await ask([...real, ["", "João Carvalho", 40, 0]]))[0];
  out.rules = { missing: at("Geny Catamo"), few: few.filter(Boolean).length, wrongNumber: swap[real.findIndex(x => x[1] === "Pedro Lima")], twin: twin[real.length] && twin[real.length][0], women: r.some(x => x && /kadin|genc/.test(x[0])) };
  const byId = (await T.storeCall(env, 2026, { op: "faces", code: "por.1", sides: [{ id: H, p: [["p_1cwyiY", "Kaique Pereira", 30, 1], ["p_yokyok", "Bilinmeyen", 3, 1]] }, { p: [] }] }))[0]; out.byId = [byId[0][0], byId[0][1] === key("p_1cwyiY"), byId[1]];
  const kinds = [["Luis Guilherme", "Luís Guilherme"], ["Kaique", "Kaique Pereira"], ["Xavier Sintes", "Xavi Sintes"], ["J. Simões", "João Simões"], ["Jan Montes", "Jan Martos"], ["Son Heung-min", "Heung-min Son"], ["Marco Lima", "Pedro Lima"]], w = n => { const x = T.pitchNorm(n).split(" "); return { w: x, k: x.slice().sort().join(" ") }; }; out.alike = kinds.map(([a, b]) => T.stAlike(w(a), w(b))); }
console.log(JSON.stringify(out));
process.exit(0);
