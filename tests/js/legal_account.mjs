// Hesap ve veri işlevi (supabase/functions/skorhane-account): küçük bir sahte Auth + veritabanı ile; ağa çıkılmaz.
import { fileURLToPath } from "node:url";
const U = "aaaaaaaa-1111-4111-8111-111111111111", RIVAL = "bbbbbbbb-2222-4222-8222-222222222222", V = "cccccccc-3333-4333-8333-333333333333", OTHER = "dddddddd-4444-4444-8444-444444444444";
const ENV = { SUPABASE_URL: "https://db.test/", SUPABASE_SERVICE_ROLE_KEY: "GIZLI-SERVIS-ANAHTARI" }; let handler = null, db, calls, logs = [], broken = "";
globalThis.Deno = { env: { get: k => ENV[k] }, serve: f => { handler = f; } };
console.error = (...a) => logs.push(a.join(" "));
const J = (b, s = 200) => new Response(s === 204 ? null : JSON.stringify(b), { status: s });
const fresh = () => ({
  users: [U, RIVAL],
  sk_game_rooms: [{ code: "AAA", game: "draft", status: "done", host_id: U, host_name: "Benim Adım", guest_id: RIVAL, guest_name: "Rakip Kişi", updated_at: "2027-01-01" }, { code: "BBB", game: "quiz", status: "playing", host_id: RIVAL, host_name: "Rakip Kişi", guest_id: U, guest_name: "Konuk Adım", updated_at: "2027-01-02" }, { code: "CCC", game: "quiz", status: "open", host_id: RIVAL, host_name: "Rakip Kişi", guest_id: null, guest_name: null, updated_at: "2027-01-02" }],
  sk_ai_conversations: [{ id: "c1", visitor_id: V, title: "Süper Lig", scope: "main" }, { id: "c2", visitor_id: OTHER, title: "Başkasının sohbeti", scope: "main" }],
  sk_ai_messages: [{ conversation_id: "c1", visitor_id: V, role: "user", content: "Lider kim?", metadata: {} }, { conversation_id: "c1", visitor_id: V, role: "assistant", content: "Galatasaray.", metadata: { provider: "groq", model: "m" } }, { conversation_id: "c2", visitor_id: OTHER, role: "user", content: "gizli soru", metadata: {} }],
  sk_ai_feedback: [{ conversation_id: "c1", visitor_id: V, message_id: "m", is_helpful: true }], sk_ai_preferences: [{ visitor_id: V, language: "tr" }, { visitor_id: OTHER, language: "en" }],
  sk_ai_rate_limits: [{ bucket_key: "chat:" + V }, { bucket_key: "chat:" + OTHER }, { bucket_key: "session-ip:abc" }],
});
// PostgREST'in burada kullanılan süzgeçleri; süzgeçsiz istek hata verir (tablonun tamamını okuyan ya da silen çağrı testi düşürür).
function match(q) {
  const or = /\(host_id\.eq\.([^,]+),guest_id\.eq\.([^)]+)\)/.exec(q.get("or") || ""); if (or) return r => r.host_id === or[1] || r.guest_id === or[2];
  for (const k of ["visitor_id", "bucket_key"]) { const v = q.get(k); if (v && v.startsWith("eq.")) return r => r[k] === v.slice(3); }
  throw new Error("süzgeçsiz istek");
}
globalThis.fetch = async (u, o = {}) => {
  const url = new URL(u), m = o.method || "GET", p = url.pathname, h = o.headers || {}; calls.push(m + " " + p + " " + (h.Authorization || "-")); if (broken && p.includes(broken)) return J({ message: "bozuk" }, 500);
  if (p === "/auth/v1/user") { const id = /^Bearer a\.([^.]+)\.b$/.exec(h.Authorization || ""); return id && db.users.includes(id[1]) ? J({ id: id[1], email: "kisi@example.com" }) : J({ msg: "invalid JWT" }, 403); }
  if (p.startsWith("/auth/v1/admin/users/")) { const id = p.split("/").pop(), had = db.users.includes(id); db.users = db.users.filter(x => x !== id); return J({}, had ? 200 : 404); }
  const t = p.split("/").pop(), f = match(url.searchParams), off = Number(url.searchParams.get("offset") || 0);
  if (m === "DELETE") { const gone = db[t].filter(f).map(r => r.id); db[t] = db[t].filter(r => !f(r)); if (t === "sk_ai_conversations") for (const x of ["sk_ai_messages", "sk_ai_feedback"]) db[x] = db[x].filter(r => !gone.includes(r.conversation_id)); return J(null, 204); }
  return J(db[t].filter(f).slice(off, off + 1000));
};
await import(fileURLToPath(new URL("../../supabase/functions/skorhane-account/index.ts", import.meta.url)));
const b64 = b => Buffer.from(b).toString("base64url");
async function ai(sub, { key = ENV.SUPABASE_SERVICE_ROLE_KEY, exp = Date.now() / 1000 + 999, iss = "skorhane-ai" } = {}) { const part = b64(JSON.stringify({ iss, sub, exp })), k = await crypto.subtle.importKey("raw", new TextEncoder().encode(key), { name: "HMAC", hash: "SHA-256" }, false, ["sign"]); return part + "." + b64(new Uint8Array(await crypto.subtle.sign("HMAC", k, new TextEncoder().encode(part)))); }
const send = async (body, { user, session, method = "POST" } = {}) => {
  calls = []; const r = await handler(new Request("https://x.test/", { method, headers: { "Content-Type": "application/json", apikey: "p", ...(user ? { Authorization: "Bearer a." + user + ".b" } : {}) }, ...(method === "POST" ? { body: typeof body === "string" ? body : JSON.stringify({ ...body, session_token: session }) } : {}) }));
  const text = await r.text(); return { s: r.status, text, ...(text ? JSON.parse(text) : {}), cors: r.headers.get("access-control-allow-origin"), cc: r.headers.get("cache-control") };
};
const out = {}, tok = await ai(V), left = () => Object.fromEntries(Object.entries(db).map(([k, v]) => [k, v.length])); let r;
db = fresh(); r = await send({ action: "status" }); out.status = [r.s, r.ok, calls.length, r.cors, r.cc];
out.preflight = (await handler(new Request("https://x.test/", { method: "OPTIONS" }))).status;
out.bad = []; for (const [b, o] of [[{}, { method: "GET" }], ["{bozuk", {}], [{ action: "yok" }, {}], [{ action: "delete" }, { user: U }], [{ action: "ai-delete" }, { session: tok }], [{ action: "delete", confirm: "true" }, { user: U }], [{ action: "export" }, {}], [{ action: "x".repeat(9000) }, {}]]) { r = await send(b, o); out.bad.push([r.s, r.code]); }
out.badLeft = JSON.stringify(left()) === JSON.stringify(Object.fromEntries(Object.entries(fresh()).map(([k, v]) => [k, v.length])));

r = await send({ action: "export" }, { user: U, session: tok }); out.export = { data: r.data, rival: /Rakip|bbbbbbbb|gizli soru|Başkası|GIZLI/.test(r.text) };
r = await send({ action: "export" }, { session: tok }); out.exportGuest = Object.keys(r.data || {});
r = await send({ action: "export" }, { user: "yok" }); out.exportExpired = [r.s, r.code, r.error];
db = fresh(); db.sk_ai_messages = Array.from({ length: 2300 }, (_, i) => ({ conversation_id: "c1", visitor_id: V, role: "user", content: "s" + i, metadata: {} })); r = await send({ action: "export" }, { session: tok }); out.pages = [r.data.yapayZeka.sohbetler[0].iletiler.length, calls.filter(c => /sk_ai_messages/.test(c)).length];

out.forged = []; for (const t of [await ai(V, { key: "baska" }), await ai(V, { exp: 1 }), await ai("1 or 1"), await ai(V, { iss: "x" }), "a.b", ""]) { db = fresh(); r = await send({ action: "ai-delete", confirm: true }, { session: t }); out.forged.push([r.s, r.code, calls.length]); }
db = fresh(); r = await send({ action: "ai-delete", confirm: true, visitor_id: OTHER }, { session: tok }); out.aiDelete = { s: r.s, deleted: r.deleted, left: left(), other: db.sk_ai_conversations[0].id, buckets: db.sk_ai_rate_limits.map(x => x.bucket_key.slice(0, 9)) };

// Hesap silme: başka kimlik gövdeyle verilse de yalnız jetonun sahibi silinir; hesap en son silinir.
db = fresh(); r = await send({ action: "delete", confirm: true, user_id: RIVAL, id: RIVAL }, { user: U, session: tok }); out.del = { s: r.s, deleted: r.deleted, ai: r.ai, users: db.users, left: left(), rooms: db.sk_game_rooms.map(x => x.code), last: calls.at(-1).split(" ").slice(0, 2).join(" "), key: calls.at(-1).endsWith("GIZLI-SERVIS-ANAHTARI") };
r = await send({ action: "delete", confirm: true }, { user: U }); out.again = [r.s, r.code];
db = fresh(); r = await send({ action: "delete", confirm: true }, { session: tok }); out.noUser = [r.s, r.code, left().sk_ai_conversations];
db = fresh(); r = await send({ action: "delete", confirm: true }, { user: U }); out.noAi = [r.s, r.ai, db.sk_ai_conversations.length, db.users.length];
out.broken = []; for (const b of ["sk_ai_preferences", "sk_game_rooms", "admin/users", "auth/v1/user"]) { db = fresh(); broken = b; logs.length = 0; r = await send({ action: "delete", confirm: true }, { user: U, session: tok }); broken = ""; out.broken.push([r.s, r.code, db.users.includes(U), logs.join("|")]); }
out.leak = /aaaaaaaa|cccccccc|kisi@|GIZLI/.test(JSON.stringify(out.broken));

// Yeni biçim anahtar (sb_secret_): veritabanına yalnız apikey gider, kullanıcı jetonu Auth'a olduğu gibi gider.
ENV.SUPABASE_SECRET_KEYS = JSON.stringify({ default: "sb_secret_deneme" }); db = fresh(); r = await send({ action: "delete", confirm: true }, { user: U, session: await ai(V, { key: "sb_secret_deneme" }) }); out.opaque = { s: r.s, ai: r.ai, auth: [...new Set(calls.map(c => c.split(" ").slice(2).join(" ")))] };
ENV.SUPABASE_URL = ""; r = await send({ action: "status" }); out.unset = [r.s, r.code];
console.log(JSON.stringify(out));
