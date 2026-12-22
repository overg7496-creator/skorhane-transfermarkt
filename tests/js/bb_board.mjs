// Madde 1 (22 Ara): basketbol liste merkezi. Worker'ın gerçek kodu, 17–21 Aralık 2026'da kaydedilen gerçek SportScore ve ESPN yanıtlarıyla
// sahte Durable Object'ler üzerinde çalıştırılır. Ağ yok, saat elle ilerletilir. Sahte SportScore da gerçeği gibi günü 200 satırda keser.
import { DatabaseSync } from "node:sqlite"; import fs from "node:fs"; import os from "node:os"; import path from "node:path"; import zlib from "node:zlib"; import { pathToFileURL } from "node:url";
async function setup(workerFile, fixtureFile) {
  const fx = JSON.parse(zlib.gunzipSync(fs.readFileSync(fixtureFile))), tmp = path.join(fs.mkdtempSync(path.join(os.tmpdir(), "bb-")), "w.mjs");
  fs.writeFileSync(tmp, fs.readFileSync(workerFile, "utf8") + "\nexport const __t = { MEM, BB_OBJ, BB_GUARD, bbState, bbSsState, bbSsRow, bbEspnRow, bbTeamName, bbComp, bbTable, bbBuild, quotaTotals, QUOTA_PLAN, boardAsk, boardPump, SS_Q, BB_DROP };\n");
  const RealDate = Date; let off = 0; globalThis.Date = class extends RealDate { constructor(...a) { a.length ? super(...a) : super(RealDate.now() + off); } static now() { return RealDate.now() + off; } };
  const setNow = iso => { off = RealDate.parse(iso) - RealDate.now(); }, tick = ms => { off += ms; };
  const net = { calls: [], down: new Set(), status: {}, liveLag: 0, log: false };
  const reply = (b, s = 200) => new Response(JSON.stringify(b), { status: s, headers: { "content-type": "application/json" } }), img = u => u ? String(u).replace("~", "https://img.thesports.com/basketball/") : null;
  // Kaydedilen son durumdan, verilen andaki görünüm: başlamadıysa "upcoming", ilk 110 dakikada canlı (çeyrek ve orantılı skor), sonra kayıttaki son durum.
  const at = (r, now) => { const [time, c, url, home, away, hs, as, hl, al, sh, sa, st, tx] = r, d = (now - RealDate.parse(time)) / 60e3, k = fx.comps[c] || ["", "", ""]; let status = st, text = tx, a = sh, b = sa;
    if (st === "finished" && d < 110) { if (d < 0) { status = "upcoming"; text = "Not started"; a = b = null; } else { const q = d < 25 ? 1 : d < 50 ? 2 : d < 60 ? 0 : d < 85 ? 3 : 4, f = Math.min(1, d / 110); status = "live"; text = q ? ["", "1st", "2nd", "3rd", "4th"][q] + " quarter" : "Half time"; a = String(Math.floor(Number(sh) * f)); b = String(Math.floor(Number(sa) * f)); } }
    return { home, away, home_logo: img(hl), away_logo: img(al), home_score: a, away_score: b, status, status_text: text, time, competition: k[0], country: k[1], competition_logo: img(k[2]), url, home_slug: hs, away_slug: as, competition_slug: c }; };
  const nextDay = d => new RealDate(RealDate.parse(d) + 864e5).toISOString().slice(0, 10);
  const espnAt = (e, lg, now) => { const d = (now - RealDate.parse(e.date)) / 60e3, fin = e.status.state === "post", s = !fin || d >= 140 ? { type: { name: e.status.name, state: e.status.state }, period: e.status.period, displayClock: e.status.clock } : d < 0 ? { type: { name: "STATUS_SCHEDULED", state: "pre" }, period: 0, displayClock: "0.0" } : { type: { name: "STATUS_IN_PROGRESS", state: "in" }, period: lg === "mens-college-basketball" ? (d < 70 ? 1 : 2) : Math.min(4, 1 + Math.floor(d / 35)), displayClock: "5:12" };
    const sc = v => fin && d >= 0 && d < 140 ? String(Math.floor(Number(v) * d / 140)) : fin && d < 0 ? "0" : v; const side = (t, k) => ({ homeAway: k, team: { id: t.id, displayName: t.name, logo: t.logo }, score: sc(t.score) }); return { id: e.id, date: e.date, status: s, competitions: [{ competitors: [side(e.home, "home"), side(e.away, "away")] }] }; };
  globalThis.fetch = async url => {
    const u = new URL(String(url && url.url || url)), now = Date.now(); net.calls.push([now, u.hostname, u.pathname + u.search]); if (net.log) console.log(u.hostname + u.pathname + u.search);
    for (const d of net.down) if (u.hostname.includes(d)) return reply({ error: "x" }, net.status[d] || 503);
    if (u.hostname === "sportscore.com") {
      if (u.pathname.endsWith("/v1/basketball/live/")) { const t = now - net.liveLag, all = Object.values(fx.ss).flat().map(r => at(r, t)).filter(m => m.status === "live"); return reply({ sport: "basketball", count: all.length, matches: all }); }
      const d = u.searchParams.get("date"), c = u.searchParams.get("competition"); let l = [...(fx.ss[d] || []), ...(fx.ss[nextDay(d)] || []).filter(r => r[0].slice(11, 16) === "00:00")]; if (c) l = l.filter(r => r[1] === c); return reply({ sport: "basketball", date: d, count: l.length, matches: l.slice(0, 200).map(r => at(r, now)) });
    }
    const m = /basketball\/([a-z-]+)\/scoreboard/.exec(u.pathname); if (m) return reply({ events: ((fx.espn[m[1]] || {})[u.searchParams.get("dates")] || []).map(e => espnAt(e, m[1], now)) });
    if (u.hostname.endsWith(".supabase.co")) return reply(u.pathname.includes("/rpc/") ? null : []);
    return reply({}, 404);
  };
  const mod = await import(pathToFileURL(tmp).href), T = mod.__t, stores = {}, objects = {}, tasks = [], use = { read: 0, write: 0 }; let objectDown = null;
  const store = () => { const db = new DatabaseSync(":memory:"); return { sql: { databaseSize: 4096, exec(q, ...b) { const st = db.prepare(q), read = /^\s*(select|with)/i.test(q), rows = read ? st.all(...b).map(r => ({ ...r })) : []; let w = 0; if (!read) w = Number(st.run(...b).changes) || 0; use.read += rows.length; use.write += w; return { toArray: () => rows, rowsRead: rows.length, rowsWritten: w }; } }, setAlarm() {}, getAlarm: async () => null }; };
  const base = { SUPABASE_URL: "https://db.example.supabase.co", SUPABASE_SERVICE_ROLE_KEY: "k", PLAYER_PROFILE_SUPABASE_URL: "https://db.example.supabase.co", PLAYER_PROFILE_SUPABASE_KEY: "k", PITCH_API_KEY: "pk" };
  const ns = { idFromName: n => n, get: id => ({ fetch: async (r, init) => { if (objectDown && objectDown.test(id)) throw new Error("nesne yok"); stores[id] ||= store(); objects[id] ||= new mod.SkHub({ storage: stores[id], waitUntil: p => tasks.push(p) }, { ...base, SK_HUB: ns }); return objects[id].fetch(r instanceof Request ? r : new Request(r, init)); } }) };
  const env = { ...base, SK_HUB: ns }, ctx = { waitUntil: p => tasks.push(p) };
  const get = async p => { const r = await mod.default.fetch(new Request("https://skor.example" + p), env, ctx), t = await r.text(); let j = null; try { j = JSON.parse(t); } catch (_) {} return { status: r.status, j, t, cc: r.headers.get("cache-control") || "" }; };
  const settle = async () => { for (let i = 0; i < tasks.length; i++) await Promise.resolve(tasks[i]).catch(() => {}); tasks.length = 0; };
  const step = async () => { const r = await T.boardAsk({ ...env, __hub: null }, T.BB_OBJ, { op: "step" }, 25e3); await settle(); return r; };
  return { fx, net, T, get, settle, step, tick, setNow, stores, objects, use, wipe: () => { for (const k in objects) delete objects[k]; for (const k in stores) delete stores[k]; T.MEM.clear(); }, sleep: () => { for (const k in objects) delete objects[k]; T.MEM.clear(); }, down: re => { objectDown = re; }, iso: () => new Date().toISOString() };
}

const S = await setup(process.argv[2], process.argv[3]), { net, T, fx } = S, out = {}, cnt = (l, f) => l.reduce((o, x) => { const k = f(x); o[k] = (o[k] || 0) + 1; return o; }, {});
const list = async d => { T.MEM.clear(); const r = await S.get("/basketball?date=" + d); await S.settle(); return r; }, ssCalls = from => net.calls.slice(from).filter(c => c[1] === "sportscore.com");
const run = async (n, ms = 60e3) => { let max = 0; for (let i = 0; i < n; i++) { const a = net.calls.length; await S.step(); max = Math.max(max, ssCalls(a).length); S.tick(ms); } return max; };
const pair = m => m.league.slug + "|" + [m.home.name, m.away.name].sort().join("|"), dup = l => l.length - new Set(l.map(pair)).size, ist = d => new Date(Date.parse(d) + 3 * 36e5).toISOString().slice(0, 10);
const D = "2026-12-19";

// 1) Kesik gün: kaynağın 200 satırlık yanıtında olmayan maçlar yarışma yarışma tamamlanır
{ S.setNow("2026-12-19T12:00:30Z"); const r1 = await list(D), full = fx.ss[D].filter(r => ist(r[0]) === D), first = new Set(fx.ss[D].slice(0, 200).map(r => r[2] + r[0]));
  const hidden = full.filter(r => !first.has(r[2] + r[0]) && !T.BB_DROP.has(r[1])), has = (l, r) => l.some(m => m.slug === r[2].split("/").filter(Boolean)[2]);
  out.first = { status: r1.status, n: r1.j.count, incomplete: r1.j.incomplete, left: r1.j.leaguesLeft > 0, hidden: hidden.length, missing: hidden.filter(r => !has(r1.j.items, r)).length, turkish: r1.j.items.filter(m => m.league.country === "Türkiye").length };
  const max = await run(45), r2 = await list(D), it = r2.j.items; out.full = { n: it.length, incomplete: r2.j.incomplete, left: r2.j.leaguesLeft, missing: hidden.filter(r => !has(it, r)).length, dup: dup(it), maxPerMinute: max, cc: r2.cc, board: r2.j.board, bad: it.filter(m => !m.home.name || !m.away.name || !m.league.name || !m.time || m.league.order == null).length, day: it.every(m => ist(m.time) === D), ids: new Set(it.map(m => m.id)).size === it.length };
  out.order = [...new Map(it.map(m => [m.league.slug, m.league])).values()].map(l => [l.order, l.country, l.name]); out.src = cnt(it, m => m.src); out.espnOnly = it.filter(m => /^(NBA|NBA G League|NBL|NCAA)/.test(m.league.name)).every(m => m.src === "ESPN");
  out.nbaDetail = it.filter(m => m.league.name === "NBA").map(m => !!m.slug && !!m.home.slug && !!m.away.slug);
  // Ayrıntı ekranı ham adla doğrulanır: Türkçeleştirilen her adın yanında kaynağın kendi adı bulunur
  const rawOf = r => r[3] + "|" + r[4], rawOk = m => fx.ss[D].some(r => r[2].split("/").filter(Boolean)[2] === m.slug && rawOf(r) === (m.home.raw || m.home.name) + "|" + (m.away.raw || m.away.name)); out.raw = it.filter(m => m.slug && m.src === "SportScore" && !rawOk(m)).map(m => m.id);
  // Kaynağın iki kez yazdığı maç (eski saatli "başlamadı" kaydı + biten kayıt) tek satırdır ve sonucu olan kalır
  const addr = l => l.reduce((o, r) => { (o[r[2]] ||= []).push(r); return o; }, {}); out.doubled = Object.values(addr(fx.ss[D])).filter(l => l.length > 1).map(l => it.filter(m => m.slug === l[0][2].split("/").filter(Boolean)[2]).length); out.rawN = it.filter(m => m.home.raw).length; out.ncaa = cnt(it.filter(m => /^NCAA/.test(m.league.name)), m => m.league.name); out.teams = it.filter(m => m.league.order < 100).flatMap(m => [m.home.name, m.away.name]);
  out.live = it.filter(m => m.status === "LIVE" || m.status === "HT").map(m => m.statusText).filter((x, i, a) => a.indexOf(x) === i).sort(); }
// 2) Aralarda uyuyan nesne: kayıtlar SQLite'tan gelir, kaynağa yeniden gidilmez
{ S.sleep(); const a = net.calls.length, r = await list(D); out.asleep = { n: r.j.count, asked: ssCalls(a).filter(c => /competition=/.test(c[2])).length }; }
// 3) Canlı akış geri giderse (sağlayıcının bayat kopyası) skor geri gitmez
{ S.setNow("2026-12-19T16:20:30Z"); await run(3); const sum = l => Object.fromEntries(l.filter(m => m.src === "SportScore" && m.home.score != null).map(m => [m.id, m.home.score + m.away.score])), a = sum((await list(D)).j.items); net.liveLag = 40 * 60e3; await run(3); const b = sum((await list(D)).j.items); net.liveLag = 0; await run(8); const c = sum((await list(D)).j.items);
  out.back = { liveSeen: Object.keys(a).length > 0, lower: Object.keys(a).filter(k => b[k] != null && b[k] < a[k]).length, resumed: Object.keys(b).filter(k => c[k] > b[k]).length > 0 }; }
// 4) Kaynak kapanır: liste kaybolmaz; 429'da tamamlama turu durur
{ const n0 = (await list(D)).j.count; net.down.add("sportscore.com"); net.status["sportscore.com"] = 429; await run(4); const a = net.calls.length; await run(1); out.down = { same: (await list(D)).j.count === n0, paused: ssCalls(a).length }; net.down.clear(); delete net.status["sportscore.com"]; await run(12); }
// 5) Gün bitince: sonuçlar kesinleşir, sonucu bilinmeyen maç beklemede kalır, 0–0 yazılmaz
{ await run(620); const it = (await list(D)).j.items; out.done = { status: cnt(it, m => m.status), wait: it.filter(m => m.pending).map(m => m.statusText), zero: it.filter(m => m.home.score === 0 && m.away.score === 0).length, scores: it.filter(m => /^(FT|AET)$/.test(m.status) && m.home.score == null).length,
    right: fx.ss[D].filter(r => ist(r[0]) === D && r[11] === "finished" && Number(r[9]) + Number(r[10]) > 0 && !T.BB_DROP.has(r[1])).filter(r => { const m = it.find(x => x.slug === r[2].split("/").filter(Boolean)[2] && x.src === "SportScore"); return m && (m.home.score !== Number(r[9]) || m.away.score !== Number(r[10])); }).length }; }
// 6) Bir günün istek bütçesi: izleyen yokken ve varken (tahmin değil, ölçüm)
{ S.wipe(); S.setNow("2026-12-19T00:00:30Z"); await run(400); let a = net.calls.length; const step = async (n, see) => { for (let i = 0; i < n; i++) { if (see && i % 5 === 0) await list(ist(new Date().toISOString())); await S.step(); S.tick(60e3); } }; S.setNow("2026-12-20T00:00:30Z"); a = net.calls.length; await step(1440, false); const quiet = net.calls.slice(a); a = net.calls.length; await step(1440, true); const seen = net.calls.slice(a);
  const c = l => ({ ss: l.filter(x => x[1] === "sportscore.com").length, live: l.filter(x => /\/live\//.test(x[2])).length, espn: l.filter(x => /espn\.com$/.test(x[1])).length }); out.budget = { quiet: c(quiet), seen: c(seen), cap: T.QUOTA_PLAN.sportscore.budget }; }
// 7) Merkez yanıt vermezse eski yol
{ T.MEM.clear(); T.BB_GUARD.until = 0; S.down(/^board-bb/); const r = await S.get("/basketball?date=2026-12-21"); S.down(null); out.legacy = { status: r.status, board: r.j.board || 0, n: r.j.count > 0, twice: r.j.items.filter(m => /ncaa-division/.test(m.league.name)).length }; T.BB_GUARD.until = 0; }
{ const r = await S.get("/basketball-status"); out.status = { http: r.status, days: Object.keys(r.j.days || {}).length, unknown: (r.j.unknown || []).length }; }
// 8) Tek tek kurallar
const st = (a, b, h, w) => { const s = T.bbSsState({ status: a, status_text: b, home_score: h, away_score: w }); return [s.st, s.x, s.s]; };
out.rules = { zero: st("finished", "Finished", "0", "0"), ot: st("finished", "After overtime", "90", "88"), q3: st("live", "3rd quarter", "51", "60"), q1end: st("live", "1st quarter ended", "20", "18"), half: st("live", "Half time", "40", "41"), otl: st("live", "Overtime", "80", "80"), cancel: st("upcoming", "Cancelled", null, null), cut: st("upcoming", "Interrupted", "12", "10"), tbd: st("upcoming", "To be determined", null, null),
  names: [["Pinar Karsiyaka", "pinar-karsiyaka", "basketbol-super-ligi", "Türkiye"], ["Fenerbahce Women", "fenerbahce-women", "euroleague-women", "Avrupa"], ["Turkey Women", "turkey-women", "europe-womens-basketball", "Avrupa"], ["Real Madrid", "real-madrid", "euroleague", "Avrupa"], ["CBK Mersin Women", "cbk-mersin-women", "turkey-wkbbl", "Türkiye"]].map(a => T.bbTeamName(...a)),
  newCup: (({ name, country, order }) => [name, country, order])(T.bbComp({ comps: { "turkish-cup-x": { n: "Turkish Basketball Cup", c: "Turkey" } } }, "turkish-cup-x")), newLeague: (({ name, order }) => [name, order])(T.bbComp({ comps: { "yeni-lig": { n: "Portugal New League", c: "Portugal" } } }, "yeni-lig")) };
out.table = (() => { const t = [...T.bbTable()], names = t.map(([, v]) => v.n + "|" + v.c); return { n: t.length, twice: names.length - new Set(names).size }; })();
console.log(JSON.stringify(out));
