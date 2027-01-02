// Ek ligler (2 Oca 2027) için ortak dünya: Worker'ın gerçek kodu, 31 Aralık – 3 Ocak'ta kaydedilen gerçek SportScore yanıtlarıyla çalışır.
// Ağ yok; Durable Object'ler bellekte, saat elle ilerler. extra_leagues.mjs (sunucu) ve extra_leagues_ui.mjs (gerçek sayfa) kullanır.
import { DatabaseSync } from "node:sqlite"; import { AsyncLocalStorage } from "node:async_hooks";
import fs from "node:fs"; import os from "node:os"; import path from "node:path"; import zlib from "node:zlib"; import { pathToFileURL } from "node:url";
// more: sınanacak ek işlevlerin adları ("tfScore, tfPick, ")
export async function world(workerFile, fixtureFile, more = "") {
const fx = fixtureFile ? JSON.parse(zlib.gunzipSync(fs.readFileSync(fixtureFile))) : { docs: {}, ids: [], days: {} }, { docs, ids, days } = fx;
const tmp = path.join(fs.mkdtempSync(path.join(os.tmpdir(), "extra-")), "w.mjs");
fs.writeFileSync(tmp, fs.readFileSync(workerFile, "utf8") + "\nexport const __t = { " + more + "MEM, META, SF_COMPS, SF_SLUGS, SF_NEW, SF_OBJ, SF_STEP_MAX, SF_DAY_MAX, SF_MIN_MAX, SF_MIN_BG, sfSpare, SF_CAL_RE, BD_CAL_RE, stCodes, cupKind, sfOnly, sfCal, sfRow, sfState, sfTeamName, sfPerson, sfRank, sfBook, sfFit, sfTableBody, sfScorerBody, sfOdds, bdSfRow, bdMerge, boardAsk, ssGet, quotaTotals, QUOTA_PLAN, sxListCodes };\n");
const RealDate = Date; let off = 0; globalThis.Date = class extends RealDate { constructor(...a) { a.length ? super(...a) : super(RealDate.now() + off); } static now() { return RealDate.now() + off; } };
const setNow = iso => { off = RealDate.parse(iso) - RealDate.now(); }, tick = ms => { off += ms; };
const net = { calls: [], down: false, extra: null }, scope = new AsyncLocalStorage();
const reply = (b, s = 200) => new Response(JSON.stringify(b), { status: s, headers: { "content-type": "application/json" } });
// Kayıtlı biten maç, saat ileri alındıkça başlamamış → canlı → bitti olur.
const at = (m, now) => {
  const d = (now - RealDate.parse(m.time)) / 60e3; if (m.status !== "finished") return m;
  if (d < 0) return { ...m, status: "upcoming", status_text: "Not started", home_score: null, away_score: null, live_minute: null, home_shootout_score: null, away_shootout_score: null };
  if (d >= 111) return m; const f = Math.min(1, d / 105), sc = v => v == null ? null : String(Math.floor(Number(v) * f)), ht = d >= 47 && d < 62;
  return { ...m, status: "live", status_text: ht ? "Half time" : d < 47 ? "1st half" : "2nd half", live_minute: ht ? "HT" : d < 47 ? (d > 45 ? "45+" : String(Math.max(1, Math.floor(d)))) : d - 15 > 90 ? "90+" : String(Math.floor(d - 15)), home_score: sc(m.home_score), away_score: sc(m.away_score), home_shootout_score: null, away_shootout_score: null };
};
globalThis.fetch = async url => {
  const u = new URL(String(url && url.url || url)), now = Date.now(), q = k => u.searchParams.get(k); net.calls.push([now, u.hostname, u.pathname + u.search]); const own = scope.getStore(); if (own) own[1]++;
  if (net.extra) { const r = net.extra(u); if (r) return r; }
  if (u.hostname === "sportscore.com") {
    if (net.down) return reply({ error: "x" }, 503); const p = u.pathname.replace(/^.*\/v1\//, ""), doc = k => docs[k] ? reply(docs[k]) : reply({ error: "not found" }, 404);
    if (q("sport") === "basketball" || p.startsWith("basketball/")) return reply({ matches: [], count: 0 });
    if (p === "football/live/") { const all = Object.values(days).flat().map(r => at(r, now)).filter(m => m.status === "live"); return reply({ sport: "football", count: all.length, matches: all }); }
    if (p === "fixtures/") { const d = q("date"), c = q("competition"); let l = (days[d] || []).map(r => at(r, now)); if (c) l = l.filter(r => r.competition_slug === c); return reply({ sport: "football", date: d, count: Math.min(200, l.length), matches: l.slice(0, 200) }); }
    if (p === "match/") return doc("match:" + q("id")); if (p === "standings/") return doc("standings:" + q("competition")); if (p === "team/") return doc("team:" + q("slug"));
    if (p === "topscorers/") return doc((q("stat") || "goals") + ":" + q("competition")); if (p === "h2h/") return doc("h2h:" + [q("team1"), q("team2")].sort().join("~")); return reply({ error: "not found" }, 404);
  }
  if (u.hostname === "site.api.espn.com") return reply({ events: [] }); if (u.hostname.endsWith(".supabase.co")) return reply(u.pathname.includes("/rpc/") ? null : []); return reply({}, 404);
};
const mod = await import(pathToFileURL(tmp).href), T = mod.__t, stores = {}, objects = {}, tasks = [], perCall = [], use = { write: 0 };
const store = () => { const db = new DatabaseSync(":memory:"); return { sql: { databaseSize: 4096, exec(s, ...b) { const st = db.prepare(s), read = /^\s*(select|with)/i.test(s), rows = read ? st.all(...b).map(r => ({ ...r })) : []; let w = 0; if (!read) w = Number(st.run(...b).changes) || 0; use.write += w; return { toArray: () => rows, rowsRead: rows.length, rowsWritten: w }; } } }; };
const base = { SUPABASE_URL: "https://db.example.supabase.co", SUPABASE_SERVICE_ROLE_KEY: "k", PLAYER_PROFILE_SUPABASE_URL: "https://db.example.supabase.co", PLAYER_PROFILE_SUPABASE_KEY: "k", ODDSPAPI_KEY: "k", DINO_API_KEY: "k" };
const ns = { idFromName: n => n, get: id => ({ fetch: async (r, init) => { stores[id] ||= store(); objects[id] ||= new mod.SkHub({ storage: stores[id], waitUntil: p => tasks.push(p) }, { ...base, SK_HUB: ns }); const own = [id, 0]; perCall.push(own); return scope.run(own, () => objects[id].fetch(r instanceof Request ? r : new Request(r, init))); } }) };
const env = { ...base, SK_HUB: ns }, ctx = { waitUntil: p => tasks.push(p) };
const settle = async () => { for (let i = 0; i < tasks.length; i++) await Promise.resolve(tasks[i]).catch(() => {}); tasks.length = 0; };
const pics = { n: 0, big: [] }; const get = async p => { const r = await mod.default.fetch(new Request("https://skor.example" + p), env, ctx), t = await r.text(); await settle(); for (const u of t.match(/https:\/\/img\.thesports\.com\/football\/[^"]+/g) || []) { pics.n++; if (!/\?x-oss-process=image\/resize,w_192\/format,webp$/.test(u)) pics.big.push(p.slice(0, 50) + " " + u); } let j = null; try { j = JSON.parse(t); } catch (_) {} return { status: r.status, j, cc: r.headers.get("cache-control") || "" }; };
const ask = async (name, q) => { const r = await T.boardAsk({ ...env, __hub: null }, name, q, 25e3); await settle(); return r; };
return { net, T, env, get, pics, ask, settle, tick, setNow, stores, objects, tasks, perCall, docs, ids, days, mod, RealDate };
}
