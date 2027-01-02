// SkorHane AI servisi (Supabase işlevi, sürüm 8): veri yanıtı dil modeline gitmez; yorumda veri modele verilir; kotalar dolsa da yanıt gelir.
import { fileURLToPath } from "node:url";
const KEY = "deneme-anahtari", calls = [], saved = []; let handler = null, world = {};
const ENV = { SUPABASE_URL: "https://db.test", SUPABASE_SERVICE_ROLE_KEY: KEY, GROQ_API_KEY: "g", GEMINI_API_KEY: "m", ZAI_API_KEY: "z", OPENROUTER_API_KEY: "o" };
globalThis.Deno = { env: { get: k => ENV[k] }, serve: f => { handler = f; } };
const J = (b, s = 200, h = {}) => new Response(JSON.stringify(b), { status: s, headers: { "Content-Type": "application/json", ...h } });
globalThis.fetch = async (u, o = {}) => {
  u = String(u); const body = o.body ? JSON.parse(o.body) : null; calls.push({ u, body, m: o.method || "GET", h: o.headers || {} });
  if (u.includes("/ask?")) { const q = new URL(u).searchParams; world.asked = { q: q.get("q"), sport: q.get("sport"), page: JSON.parse(q.get("page") || "null"), prev: JSON.parse(q.get("prev") || "null") }; return world.ask === 404 ? J({ error: "Bilinmeyen adres" }, 404) : world.ask === "kopuk" ? Promise.reject(new Error("ağ")) : J(world.ask); }
  if (u.includes("rpc/sk_db_size")) return J(world.size ?? 400e6);
  if (u.includes("rpc/sk_ai_consume")) return J([{ allowed: !world.hizli }]);
  if (u.includes("/rest/v1/sk_ai_conversations?select")) return J(world.conv ? [world.conv] : []);
  if (u.includes("/rest/v1/")) { saved.push({ u: u.split("/rest/v1/")[1], m: o.method, body }); return new Response("", { status: 201 }); }
  if (u.includes("/functions/v1/skorhane-ai")) return J({ ok: true, eski: true, action: body && body.action });
  const model = u.includes("googleapis") ? /models\/([^:]+)/.exec(u)[1] : body.model, r = world.llm(model, body); if (typeof r === "number") return new Response("", { status: r, headers: r === 429 ? { "retry-after": "120" } : {} });
  return J(u.includes("googleapis") ? { candidates: [{ content: { parts: [{ text: r }] } }] } : { choices: [{ message: { content: r } }] });
};
await import(fileURLToPath(new URL("../../supabase/functions/skorhane-ai-plus/index.ts", import.meta.url)));
const b64 = b => Buffer.from(b).toString("base64url"), part = b64(JSON.stringify({ iss: "skorhane-ai", sub: "11111111-1111-4111-8111-111111111111", exp: Date.now() / 1000 + 999 }));
const key = await crypto.subtle.importKey("raw", new TextEncoder().encode(KEY), { name: "HMAC", hash: "SHA-256" }, false, ["sign"]), token = part + "." + b64(new Uint8Array(await crypto.subtle.sign("HMAC", key, new TextEncoder().encode(part))));
const send = async (b, o = {}) => { calls.length = saved.length = 0; const r = await handler(new Request("https://x.test/", { method: "POST", headers: { "Content-Type": "application/json", "x-skorhane-ai-session": o.token ?? token }, body: JSON.stringify({ action: "chat", ...b }) })); return { s: r.status, ...(await r.json()) }; };
const models = () => calls.filter(c => /groq|googleapis|z\.ai|openrouter/.test(c.u)).map(c => c.body.model || /models\/([^:]+)/.exec(c.u)[1]);
const out = {}, CARD = { t: "table", title: "Süper Lig", cols: ["P"], rows: [{ r: 1, name: "Galatasaray", v: [39] }] }, DATA = { reply: "**Galatasaray** 39 puanla lider.\n\nİkinci bölüm.", final: true, lang: "tr", sport: "football", intent: "league", cards: [CARD], followups: ["Zirve yarışı nasıl?"], sources: ["SkorHane puan durumu"], ent: [{ k: "team", name: "Galatasaray" }], league: "tur.1", I: ["table"] };
const C = "22222222-2222-4222-8222-222222222222"; world.llm = () => "Model yanıtı.";

world.ask = DATA; let r = await send({ message: "Süper Lig puan durumu", sport: "football", page: { kind: "league", id: "tur.1", name: "Süper Lig", code: "tur.1", pic: ["https://x/y.png"], sub: "Türkiye" } });
out.veri = { ok: r.ok, reply: r.reply, kart: r.cards.length, model: models(), saglayici: r.provider, guven: r.confidence, sayfa: world.asked.page, prev: world.asked.prev, kayit: saved.map(x => x.m + " " + x.u.split("?")[0]), rol: saved[1].body.map(x => x.role), sira: saved[1].body[0].created_at < saved[1].body[1].created_at, meta: Object.keys(saved[1].body[1].metadata).filter(k => ["ent", "league", "I", "cards", "sport", "followups"].includes(k)).sort(), ayni: saved[1].body[1].id === r.assistant_message_id && saved[0].body.id === r.conversation_id, kapsam: saved[0].body.scope };
r = await send({ message: "Süper Lig puan durumu", answer_length: "short" }); out.kisa = r.reply;

world.conv = { id: C, sk_ai_messages: [{ role: "assistant", content: "b", metadata: { ent: [{ k: "team", name: "Galatasaray" }], league: "tur.1", I: ["table"] } }, { role: "user", content: "a", metadata: {} }] };
r = await send({ message: "Peki son maçları?", conversation_id: C }); out.devam = { prev: world.asked.prev, yeni: saved.some(x => x.u === "sk_ai_conversations"), guncel: saved.some(x => x.m === "PATCH") };
world.conv = null; r = await send({ message: "x y", conversation_id: C }); out.yabanci = [r.s, r.code]; r = await send({ message: "x y", conversation_id: "1 or 1" }); out.bozuk = [r.s, r.code, calls.length];

world.ask = { ...DATA, final: false, intent: "team" }; world.llm = (m, b) => { world.sys = b.messages ? b.messages[0].content : b.systemInstruction.parts[0].text; world.user = b.messages ? b.messages.at(-1).content : b.contents.at(-1).parts[0].text; return m === "openai/gpt-oss-120b" ? 429 : "<think>iç</think>Yorum."; };
r = await send({ message: "Neden lider?", page: { kind: "match", id: "p:m_1", name: "Galatasaray – Fenerbahçe", code: "tur.1" } }); out.yorum = { reply: r.reply, model: models(), guven: r.confidence, veri: world.user.includes("VERİ:\n**Galatasaray**") && world.user.includes("SORU: Neden lider?"), kural: /YALNIZ "VERİ"/.test(world.sys), kapsam: [saved[0].body.scope, saved[0].body.match_id] };
r = await send({ message: "Neden lider?" }); out.dinlenen = models(); // kotası dolan model beklemede
world.llm = () => 503; r = await send({ message: "Neden lider?" }); out.cokus = { reply: r.reply, yedek: r.fallback_used, kart: r.cards.length };

world.ask = { reply: "", final: false, intent: "general", sport: "basketball", cards: [], followups: [], sources: [] }; r = await send({ message: "Basketbol neden sevilir?", sport: "basketball" }); out.genel = { ok: r.ok, dur: /ücretsiz kullanım hakkı/.test(r.reply), oneri: r.followups[0], guven: r.confidence };
world.ask = { ...DATA, rule: true }; r = await send({ message: "Ofsayt nedir?" }); out.kural = r.eski === true; world.ask = 404; r = await send({ message: "Selam" }); out.yokken = r.eski === true; world.ask = "kopuk"; r = await send({ message: "Selam" }); out.kopuk = r.eski === true;
world.ask = DATA; r = await send({ message: "Bu ne?", images: ["data:image/png;base64,AA"] }); out.resim = r.eski === true; r = await send({ action: "messages", conversation_id: C }); out.gecmis = r.action; r = await send({ message: "Selam" }, { token: part + ".AAAA" }); out.sahte = r.eski === true; r = await send({ message: "  " }); out.bos = [r.s, r.code];
world.hizli = true; r = await send({ message: "Selam" }); out.hizli = [r.s, r.code]; world.hizli = false;

// Ayrı süreç belleği gerektiren durumlar: model dinlenme süresi dolunca İngilizce çeviri, dolu veritabanı
const clock = Date.now; let skip = 2 * 3600e3; Date.now = () => clock() + skip; const tk = b64(JSON.stringify({ iss: "skorhane-ai", sub: "11111111-1111-4111-8111-111111111111", exp: clock() / 1000 + 9e5 })), late = tk + "." + b64(new Uint8Array(await crypto.subtle.sign("HMAC", key, new TextEncoder().encode(tk))));
world.ask = { ...DATA, lang: "en" }; world.llm = () => "**Galatasaray** lead with 39 points."; r = await send({ message: "Süper Lig standings" }, { token: late }); out.ing = [r.reply, r.confidence]; r = await send({ message: "Süper Lig standings" }, { token: late }); out.ingHazir = [r.reply, models().length];
world.ask = DATA; world.size = 475e6; skip += 3600e3; r = await send({ message: "Puan durumu" }, { token: late }); out.azYer = { kart: r.cards.length, saklanan: "cards" in saved[1].body[1].metadata }; world.size = 481e6; skip += 3600e3; r = await send({ message: "Puan durumu" }, { token: late }); out.dolu = { ok: r.ok, kart: r.cards.length, kayit: saved.length, sohbet: r.conversation_id };
console.log(JSON.stringify(out));
