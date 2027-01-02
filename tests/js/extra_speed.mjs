// SportScore anahtarsız erişimde dakikada yaklaşık 60 isteği geçince 429 veriyor (2 Ocak 2027, canlı ölçüm: 70. istekte).
// Burada kaynak aynı biçimde sınırlanır: önden hazırlık, kısa sürede açılan çok sayıda maç ve 429 sonrası toparlanma denenir. Çıktı: tek satır JSON.
import { world } from "./extra_world.mjs";
const { net, T, get, ask, tick, setNow, docs, ids, days } = await world(process.argv[2], process.argv[3]);
const LIMIT = 60, seen = [], out = {}; let refused = 0, force = 0, peak = 0, kinds = {};
const model = docs["match:" + ids.tam], row = new Map(Object.values(days).flat().map(r => [String(r.url).split("/").filter(Boolean).pop(), r]));
net.extra = u => {
  if (u.hostname !== "sportscore.com") return null; const now = Date.now(), p = u.pathname.replace(/^.*\/v1\//, "").replace(/\/$/, ""); while (seen.length && seen[0] <= now - 60e3) seen.shift(); seen.push(now); peak = Math.max(peak, seen.length); kinds[p] = (kinds[p] || 0) + 1;
  if (force > 0 || seen.length > LIMIT) { force--; refused++; return new Response("{}", { status: 429, headers: force >= 0 ? { "Retry-After": "20" } : {} }); }
  if (p !== "match") return null; const r = row.get(u.searchParams.get("id")); if (!r) return null; const j = structuredClone(model), m = j.match, over = Date.parse(r.time) < now - 2 * 36e5;
  Object.assign(m, { home: r.home, away: r.away, home_slug: r.home_slug, away_slug: r.away_slug, time: r.time, url: r.url, competition: r.competition, competition_slug: r.competition_slug, status: over ? "finished" : "upcoming", status_text: over ? "Finished" : "Not started" }); return new Response(JSON.stringify(j), { status: 200 });
};
const step = () => ask(T.SF_OBJ, { op: "step" }).catch(e => ({ error: String(e) })), status = () => ask(T.SF_OBJ, { op: "status" }), q = (m, o) => new URLSearchParams({ home: m.teams.home.name, away: m.teams.away.name, date: "2027-01-02", ...o }), open = async m => (await Promise.all([get("/match?" + q(m, { id: m.fixture.id })), get("/match-h2h?" + q(m, { code: m.league.code, hid: m.teams.home.id, aid: m.teams.away.id })), get("/standings?league=" + m.league.code)]))[0].j.match; // uygulamanın bir maçı açarken sorduğu üç sayfa
// 1) Sabah: liste dolar, sonra sıradaki maçların sekmeleri kullanıcı açmadan okunur
setNow("2027-01-02T07:00:05Z"); const late = []; for (let i = 0; i < 45; i++) { await step(); tick(60e3); const q = (await status()).ahead; if (q && q.done["2027-01-02"]) late.push(i); }
const rows = (await get("/fixtures?date=2027-01-02&part=all")).j.response.filter(m => /^s:/.test(m.fixture.id) && m.fixture.status.short !== "PST" && m.fixture.status.short !== "CANC"); let s = await status(); out.ahead = { rows: rows.length, queue: s.ahead && s.ahead.queue, done: s.ahead && s.ahead.done["2027-01-02"], from: late[0], spare: s.spare > 0, peak, refused, used: s.used.n };
// 2) Hazırlık bitmeden 40 ayrı maç aynı anda açılır: kaynak hiç 429 vermez, bekleyenler birkaç dakikada dolar
const pick = rows.slice(-40); peak = 0; let M = await Promise.all(pick.map(open)); out.burst = { first: M.filter(m => !m.pending).length }; let wait = 0;
for (; M.some(m => m.pending) && wait < 40; wait++) { tick(5e3); if (wait % 12 === 11) await step(); M = await Promise.all(M.map((m, i) => m.pending ? open(pick[i]) : m)); } Object.assign(out.burst, { left: M.filter(m => m.pending).length, seconds: wait * 5, peak, refused });
// 3) Kaynak yine de 429 verirse: istediği süre kadar durulur, maçlar dakikalarca boş kalmaz
tick(70e3); const more = rows.slice(0, rows.length - 40).filter(m => m.fixture.status.short === "NS"); setNow(new Date(Date.now() + 1000).toISOString()); const S = await status(); out.before = S.pauseUntil; force = 1; const x = (await ask(T.SF_OBJ, { op: "doc", k: "h2h", a: "aaa~bbb", wait: 800 }).catch(e => ({ err: String(e.message) }))); s = await status(); out.slow = { pause: s.pauseUntil ? Math.round((Date.parse(s.pauseUntil) - Date.now()) / 1000) : 0, refused };
tick(26e3); const y = await ask(T.SF_OBJ, { op: "doc", k: "h2h", a: "aaa~ccc", wait: 3000 }).catch(e => ({ err: String(e.message) })); out.after = { pause: (await status()).pauseUntil, asked: kinds.h2h > 0, text: String(y.text || y.err || "").slice(0, 60) };
// 4) Günün kalanında canlı skorun payı korunur: hak azalınca önden hazırlık durur
{ const q = await status(); out.reserve = T.sfSpare ? [T.sfSpare({ use: { n: 0 } }, Date.parse("2027-01-02T00:00:00Z")) > 1000, T.sfSpare({ use: { n: 4200 } }, Date.parse("2027-01-02T12:00:00Z")) < 0, T.sfSpare({ use: { n: 4200 } }, Date.parse("2027-01-02T21:00:00Z")) > 0] : null; out.kinds = kinds; out.used = q.used.n; }
console.log(JSON.stringify(out)); process.exit(0);
