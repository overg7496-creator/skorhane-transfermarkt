// Madde 1-kota (22 Ara): merkez nesnelerinin günlük süre hakkı — Worker'ın gerçek kodu, sahte ağ ve sahte Durable Object. node do_budget.mjs <worker yolu>
// Bekleyen zamanlayıcı nesneyi uyanık tutar ve süre haktan düşer: istek bitince hiçbir zamanlayıcı açık kalmamalı.
import { DatabaseSync } from "node:sqlite"; import fs from "node:fs"; import os from "node:os"; import path from "node:path";
const src = fs.readFileSync(process.argv[2], "utf8"), dir = fs.mkdtempSync(path.join(os.tmpdir(), "skdo-")), file = path.join(dir, "w.mjs"); process.on("exit", () => fs.rmSync(dir, { recursive: true, force: true }));
fs.writeFileSync(file, src + "\nexport const __t = { skTimeout, skTimeoutEnd, skRace, hubSeconds, hubPaused, STORE_KEEP, seasonStartYear, HUB_HERE, MON, monTake, quotaCount, quotaUsed, QUOTA, QUOTA_PLATFORM, isoId, storeAsk: storeCall, boardAsk, ST_PACE, HUB_GUARD };\n");
const open = new Set(), st0 = globalThis.setTimeout, ct0 = globalThis.clearTimeout;
globalThis.setTimeout = (f, ms, ...a) => { const t = st0(() => { open.delete(t); f(...a); }, ms); if (ms >= 200) open.add(t); return t; }; globalThis.clearTimeout = t => { open.delete(t); ct0(t); };
const J = (b, s = 200) => new Response(JSON.stringify(b), { status: s, headers: { "content-type": "application/json" } }), wait = ms => new Promise(r => st0(r, ms));
const net = { stats: [], flush: [], reads: 0, seen: [] };
globalThis.fetch = async (url, opt = {}) => { const u = String(url && url.url || url); net.seen.push(u);
  if (u.includes("ornek/bozuk")) throw new TypeError("fetch failed"); if (u.includes("ornek/yok")) return J({}, 404);
  if (u.includes("ornek/yavas")) return new Promise((ok, no) => { opt.signal.addEventListener("abort", () => no(opt.signal.reason)); });
  if (u.includes("ornek/")) return J({ a: 1 });
  if (u.includes("/rest/v1/sk_provider_stats")) { net.reads++; return J(net.stats); } if (u.includes("/rpc/sk_monitor_record")) { net.flush.push(JSON.parse(opt.body || "{}")); return J(null); }
  if (u.includes("/rpc/")) return J(null); if (u.includes("/rest/v1/")) return J([]); if (u.includes("/scoreboard")) return J({ events: [] }); if (u.includes("cdn-cgi/trace")) return new Response("colo=FRA\n"); if (u.includes("pitchapi")) return J({ data: { leagues: [], matches: [] } }); return J({}, 404); };
const M = await import(file), W = M.default, T = M.__t, out = {};
// 1) Zamanlayıcılar
{ const n = () => open.size, o = {};
  await (await fetch("https://ornek/a", { signal: T.skTimeout(9000) })).json(); o.json = n(); await (await fetch("https://ornek/a", { signal: T.skTimeout(9000) })).text(); o.text = n();
  const r = await fetch("https://ornek/a", { signal: T.skTimeout(9000) }); o.reading = n(); const c = r.clone(); await r.arrayBuffer(); o.buffer = n(); o.clone = (await c.json()).a;
  o.missing = (await fetch("https://ornek/yok", { signal: T.skTimeout(9000) })).status; o.missingOpen = n();
  o.broken = await fetch("https://ornek/bozuk", { signal: T.skTimeout(9000) }).catch(e => e.message); o.brokenOpen = n();
  const t0 = Date.now(); o.slow = await fetch("https://ornek/yavas", { signal: T.skTimeout(220) }).catch(e => e.name); o.slowMs = Date.now() - t0 < 1500; o.slowOpen = n();
  o.race = [await T.skRace(Promise.resolve(5), 5000, "geç"), await T.skRace(wait(600), 210, "geç"), await T.skRace(Promise.reject(new Error("iş")), 5000, null).catch(e => e.message), await T.skRace(wait(600), 210, new Error("süre")).catch(e => e.message)]; o.raceOpen = n();
  await fetch("https://ornek/a", { signal: T.skTimeout(9000) }); const late = await fetch("https://ornek/a", { signal: T.skTimeout(9000) }); o.unread = n(); await wait(1150); o.unreadLater = n(); o.lateRead = (await late.json()).a; o.lateOpen = n();   // okunmayan gövde; geç okunan gövde
  const lim = T.skTimeout(9000); T.skTimeoutEnd(lim); T.skTimeoutEnd(undefined); o.end = n(); out.timers = o; }
// 2) Saniye küsuratı kaybolmaz
{ let a = 0; for (let i = 0; i < 20000; i++) a += T.hubSeconds(350); out.round = Math.abs(a / 20000 - .35) < .02; out.roundZero = [T.hubSeconds(0), T.hubSeconds(-5), T.hubSeconds(NaN), T.hubSeconds(3000)]; }
// 3) Nesneler
const makeStorage = () => { const db = new DatabaseSync(":memory:"); return { sql: { databaseSize: 4096, exec(q, ...b) { const st = db.prepare(q), read = /^\s*(select|with)/i.test(q), rows = read ? st.all(...b).map(r => ({ ...r })) : []; let w = 0; if (!read) w = Number(st.run(...b).changes) || 0; return { toArray: () => rows, rowsRead: rows.length, rowsWritten: w }; } } }; };
const stores = {}, objects = {}, tasks = [], sent = [], base = { SUPABASE_URL: "https://db.example.supabase.co", SUPABASE_SERVICE_ROLE_KEY: "k", PITCH_API_KEY: "pk" };
const obj = id => { stores[id] ||= makeStorage(); return objects[id] ||= new M.SkHub({ storage: stores[id], waitUntil: p => tasks.push(p) }, { ...base, SK_HUB: ns }); };
const ns = { idFromName: n => n, get: id => ({ fetch: async (r, init) => { const q = r instanceof Request ? r : new Request(r, init), p = new URL(q.url).pathname; if (p.startsWith("/__")) sent.push([id, p, await q.clone().json().catch(() => null)]); return obj(id).fetch(q); } }) };
const own = [], down = new Set(), env = { ...base, SK_HUB: { idFromName: n => n, get: id => ({ fetch: async (r, init) => { own.push(id + new URL(r.url || r).pathname); if (down.has(id)) throw new Error("kapalı"); return ns.get(id).fetch(r, init); } }) } }, direct = async (id, p, body) => { const r = await obj(id).fetch(new Request("https://hub.internal" + p, { method: "POST", body: JSON.stringify({ iso: "baska", quota: {}, ...body }) })), t = await r.text(); return JSON.parse(p.startsWith("/__board") ? t.slice(t.indexOf("\n") + 1, t.indexOf("\n") + 1 + Number(t.slice(0, t.indexOf("\n")))) || "null" : t); };
const count = (rows, p) => (rows || []).filter(r => r.provider === "q:" + p).reduce((a, r) => a + Number(r.ok || 0) + Number(r.fail || 0), 0);
// 3a) Yanıttan sonra sayılan istek uykuda kaybolmaz, iki kez de sayılmaz
{ T.HUB_HERE.main = false; T.monTake(); const id = "pitch-2021", a = await direct(id, "/__store?y=2021", { op: "status" }), hub = objects[id].hub;
  hub.ctx.waitUntil((async () => { await wait(5); T.quotaCount("espn", 3); })()); await wait(40); const left = T.MON.buckets.size; objects[id] = null; T.monTake();
  const b = await direct(id, "/__store?y=2021", { op: "status" }), c = await direct(id, "/__store?y=2021", { op: "status" }); out.stow = { before: count(a.stats, "espn"), left, next: count(b.stats, "espn"), again: count(c.stats, "espn"), ms: typeof b.ms }; T.monTake(); }
// 3b) Dakikalık görev: günün toplamı bir kez okunur, bütün nesnelere gider; sayımlar tek seferde yazılır; hakların %60'ı geçilince geçmiş sezon ve arşiv dolumu durur, güncel sezon sürer
{ const day = new Date().toISOString(); net.stats = [{ provider: "q:do-row-read", ok: 2_500_000, fail: 0, total_ms: 0 }, { provider: "q:espn", ok: 1234, fail: 0, total_ms: 0 }, { provider: "q:do-second", ok: 31_000, fail: 0, total_ms: 0 }]; T.QUOTA.base = {}; T.QUOTA.loadedAt = 0; T.QUOTA.local = {}; T.QUOTA.viaHubAt = 0; net.reads = 0; net.flush = []; sent.length = 0; T.ST_PACE.gapMs = 40; const w = [];
  await W.scheduled({ scheduledTime: Date.parse(day) }, env, { waitUntil: p => w.push(p) }); await Promise.all(w); await Promise.allSettled(tasks);
  const paths = [...new Set(sent.map(s => s[1]))].sort(); out.cron = { paths, own: [...own], totals: sent.filter(s => /__(cron|store|board)$/.test(s[1])).every(s => s[2] && s[2].quota && Number(s[2].quota["do-row-read"]) >= 2_500_000), reads: net.reads, flush: net.flush.length, used: T.quotaUsed("do-row-read") >= 2_500_000, paused: T.hubPaused(), keep: T.hubPaused(T.STORE_KEEP), past: sent.filter(s => s[1] === "/__store" && s[2].op === "fill" && Number(s[0].slice(6)) < T.seasonStartYear()).length, now: sent.filter(s => s[1] === "/__store" && s[2].op === "fill" && s[0] === "pitch-" + T.seasonStartYear()).length }; }
// 3b2) Etkin süre bolken doldurmanın beklemesi de nesnededir: depo dolarken de Worker'ın tek çağrısı vardır
{ net.stats = [{ provider: "q:do-second", ok: 100, fail: 0, total_ms: 0 }]; T.QUOTA.base = {}; T.QUOTA.loadedAt = 0; T.QUOTA.local = {}; T.QUOTA.viaHubAt = 0; sent.length = own.length = 0; const w = []; await W.scheduled({ scheduledTime: Date.now() }, env, { waitUntil: p => w.push(p) }); for (let i = 0; i < w.length; i++) await w[i]; await Promise.allSettled(tasks);
  out.inside = { own: [...own], fills: sent.filter(s => s[1] === "/__store" && s[2].op === "fill" && s[0] === "pitch-" + T.seasonStartYear()).length }; }
// 3c) Worker'ın kendi çağrıları: yapılacak doldurma yoksa dakikada tek çağrı ve tek yazma; zamanlayıcı yanıt vermezse görev eskisi gibi yürür
{ const minute = async () => { own.length = 0; net.flush = []; const w = []; await W.scheduled({ scheduledTime: Date.now() }, env, { waitUntil: p => w.push(p) }); for (let i = 0; i < w.length; i++) await w[i]; await Promise.allSettled(tasks); return { own: own.map(x => x.replace(/20\d\d-\d\d-\d\d/, "gün")), flush: net.flush.length, rows: net.flush.flatMap(f => f.p_stats || []) }; };
  let quiet = null; for (let i = 0; i < 6; i++) { quiet = await minute(); if (quiet.own.length === 1) break; }
  const again = await minute(), pumpStow = stores["pump-v1"].sql.exec("SELECT count(*) n FROM meta WHERE k='stow'").toArray()[0].n, days = stores["pump-v1"].sql.exec("SELECT count(*) n FROM quota_day").toArray()[0].n;
  const log = console.error; console.error = () => {}; down.add("pump-v1"); const back = await minute(); down.clear(); T.HUB_GUARD.fails = T.HUB_GUARD.downUntil = 0; console.error = log;
  const jobsDown = obj("jobs-v1").fetch; objects["jobs-v1"].fetch = async () => new Response("x", { status: 500 }); const noJobs = await minute(); objects["jobs-v1"].fetch = jobsDown;
  out.minute = { quiet: quiet.own, again: again.own, flush: again.flush, counted: count(again.rows, "do-request"), pumpStow, days, back: [...new Set(back.own)].sort(), backFlush: back.flush, noJobs: noJobs.own, jobsFail: noJobs.rows.filter(r => r.provider === "jobs").map(r => [r.fail, r.last_scope]) }; }
out.budgets = Object.fromEntries(["do-request", "do-second", "do-row-read", "do-row-write"].map(k => [k, [T.QUOTA_PLATFORM[k].limit, T.QUOTA_PLATFORM[k].budget]]));
await wait(1100); out.open = open.size; console.log(JSON.stringify(out)); process.exit(0);
