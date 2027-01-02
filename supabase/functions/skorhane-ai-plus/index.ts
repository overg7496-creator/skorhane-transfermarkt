// SkorHane AI servisi (sürüm 8).
// Yanıttaki sayılar dil modelinden değil, uygulamanın kendi verisinden gelir: soru önce Worker'daki /ask yoluna gider.
// Dil modeli yalnız yorum, genel futbol/basketbol sorusu ve İngilizce çeviri için çağrılır; ücretsiz kotası dolsa da veri yanıtları sürer.
const WORKER = "https://skor3.overg7496.workers.dev";
const env = (k: string) => String(Deno.env.get(k) || "").trim();
const ORIGIN_FN = env("SUPABASE_URL").replace(/\/+$/, "") + "/functions/v1/skorhane-ai";
const cors = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Methods": "POST, GET, OPTIONS",
  "Access-Control-Allow-Headers": "content-type, apikey, x-skorhane-ai-session, authorization",
  "Access-Control-Max-Age": "86400",
};
const enc = new TextEncoder();
const json = (d: unknown, s = 200) => new Response(JSON.stringify(d), { status: s, headers: { ...cors, "Content-Type": "application/json; charset=utf-8" } });
const fail = (error: string, code: string, s: number, more: Record<string, unknown> = {}) => json({ ok: false, schema_version: 1, error, code, ...more }, s);

// ---- Veritabanı (servis anahtarı yalnız burada) ----
function cfg() {
  const base = env("SUPABASE_URL").replace(/\/+$/, "");
  let map: Record<string, string> = {};
  try { map = JSON.parse(env("SUPABASE_SECRET_KEYS") || "{}"); } catch { /* tek anahtar biçimi */ }
  const key = String(map.default || env("SUPABASE_SERVICE_ROLE_KEY") || env("SUPABASE_SECRET_KEY")).trim();
  return { base, key, opaque: key.startsWith("sb_secret_") };
}
function hdr(extra: Record<string, string> = {}) {
  const c = cfg(), h: Record<string, string> = { apikey: c.key, Accept: "application/json", ...extra };
  if (!c.opaque) h.Authorization = "Bearer " + c.key;
  return h;
}
async function rest(path: string, method = "GET", body?: unknown) {
  const r = await fetch(cfg().base + "/rest/v1/" + path, { method, signal: AbortSignal.timeout(12000), headers: hdr(body === undefined ? {} : { "Content-Type": "application/json", ...(path.startsWith("rpc/") ? {} : { Prefer: "return=minimal" }) }), body: body === undefined ? undefined : JSON.stringify(body) });
  const t = await r.text();
  if (!r.ok) throw new Error(method + " " + path.split("?")[0] + " " + r.status + " " + t.slice(0, 160));
  try { return t ? JSON.parse(t) : null; } catch { return t; }
}
function b64d(v: string) {
  const bin = atob(v.replace(/-/g, "+").replace(/_/g, "/") + "=".repeat((4 - v.length % 4) % 4)), b = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) b[i] = bin.charCodeAt(i);
  return b;
}
async function visitorOf(req: Request, body: Record<string, unknown>) {
  try {
    const parts = String(req.headers.get("x-skorhane-ai-session") || body.session_token || "").split(".");
    if (parts.length !== 2) return null;
    const key = await crypto.subtle.importKey("raw", enc.encode(cfg().key), { name: "HMAC", hash: "SHA-256" }, false, ["verify"]);
    if (!await crypto.subtle.verify("HMAC", key, b64d(parts[1]), enc.encode(parts[0]))) return null;
    const p = JSON.parse(new TextDecoder().decode(b64d(parts[0])));
    return p.iss === "skorhane-ai" && typeof p.sub === "string" && p.exp > Date.now() / 1000 ? p.sub as string : null;
  } catch { return null; }
}
// Ücretsiz veritabanının alanı maç verisine ayrılmıştır: yer azalınca önce kartlar, sonra konuşmalar saklanmaz. 0: saklama, 1: yalnız metin, 2: kartlarla
let space = { at: 0, v: 1 };
async function room() {
  if (Date.now() - space.at < 600000) return space.v;
  space.at = Date.now();
  try { const n = Number(await rest("rpc/sk_db_size", "POST", {})); space.v = !(n > 0) ? 1 : n < 472e6 ? 2 : n < 480e6 ? 1 : 0; } catch { space.v = 1; }
  return space.v;
}

// ---- Uygulamanın verisi ----
type Ask = { reply?: string; final?: boolean; rule?: boolean; wait?: boolean; lang?: string; sport?: string; intent?: string; league?: string; cards?: unknown[]; followups?: string[]; sources?: unknown[]; ent?: unknown[]; I?: string[] };
const PAGE_KEYS = ["kind", "sport", "id", "name", "raw", "pid", "tm", "wiki", "team", "code", "nation", "season", "slug", "qid", "country", "home", "away", "hid", "aid", "hl", "al", "hslug", "aslug", "date", "state", "names"];
function pageOf(v: unknown) {
  if (!v || typeof v !== "object" || Array.isArray(v)) return null;
  const s = v as Record<string, unknown>, o: Record<string, unknown> = {};
  for (const k of PAGE_KEYS) { const x = s[k]; if (typeof x === "string" && x) o[k] = x.slice(0, 180); else if (typeof x === "number" || x === true) o[k] = x; else if (k === "names" && Array.isArray(x)) o[k] = x.slice(0, 2).map((y) => String(y).slice(0, 80)); }
  return o.kind ? o : null;
}
async function ask(q: string, sport: string, page: unknown, prev: unknown): Promise<Ask | null> {
  const u = new URLSearchParams({ q: q.slice(0, 400) });
  if (sport) u.set("sport", sport);
  if (page) u.set("page", JSON.stringify(page));
  if (prev) u.set("prev", JSON.stringify(prev));
  try {
    const r = await fetch(WORKER + "/ask?" + u, { signal: AbortSignal.timeout(22000) });
    if (!r.ok) return null;
    const j = await r.json();
    return j && typeof j === "object" && typeof j.reply === "string" ? j : null;
  } catch { return null; }
}

// ---- Dil modeli: ücretsiz sağlayıcılar sırayla; kotası dolan ya da hata veren bir süre atlanır ----
const YORUM = `Sen SkorHane uygulamasının futbol ve basketbol asistanısın. Türkçe, akıcı, kısa ve tarafsız yazarsın.
Kurallar:
1) Skor, sıralama, kadro, sakatlık, istatistik, tarih gibi her güncel bilgiyi YALNIZ "VERİ" bölümünden al. Orada olmayanı söyleme, tahmin edip sayı üretme.
2) Kullanıcı veriyi zaten kartlarda görüyor: listeyi tekrar etme, soruyu yanıtla ve nedenini en önemli bir iki sayıyla açıkla.
3) Tahmin istenirse kesin konuşma; hangi tarafın neden önde göründüğünü söyle, belirsizliği belirt. Bahis önerme.
4) Başlık, tablo, emoji ve giriş cümlesi kullanma.`;
const GENEL = `Sen SkorHane uygulamasının futbol ve basketbol asistanısın. Türkçe, akıcı, kısa ve doğru yazarsın.
Kurallar:
1) Genel futbol ve basketbol bilgisini (tarih, taktik, kural, kavram) kısaca anlat. Emin olmadığın bilgiyi söyleme; "bundan emin değilim" de.
2) Bu sezonun skorlarını, sıralamalarını, kadrolarını, sakatlıklarını ve transferlerini bilmiyorsun: sorulursa "Bu bilgiyi kayıtlarımızda bulamadım" de ve kullanıcıdan takımın, oyuncunun ya da ligin tam adını iste.
3) Uydurma isim, sayı ve tarih yazma. Futbol ve basketbol dışındaki konularda nazikçe bu iki spora dön.
4) Başlık, tablo ve emoji kullanma.`;
const nap = new Map<string, number>();
async function llm(system: string, messages: { role: string; content: string }[], max = 700): Promise<{ text: string; provider: string; model: string } | null> {
  const oa = (provider: string, url: string, key: string, model: string, extra: Record<string, unknown> = {}) => ({ provider, model, key, run: () => fetch(url, { method: "POST", signal: AbortSignal.timeout(15000), headers: { "Content-Type": "application/json", Authorization: "Bearer " + key }, body: JSON.stringify({ model, messages: [{ role: "system", content: system }, ...messages], temperature: .25, max_tokens: max, ...extra }) }), read: (j: any) => j?.choices?.[0]?.message?.content });
  const gm = (model: string, key: string) => ({ provider: "gemini", model, key, run: () => fetch(`https://generativelanguage.googleapis.com/v1beta/models/${model}:generateContent`, { method: "POST", signal: AbortSignal.timeout(15000), headers: { "Content-Type": "application/json", "x-goog-api-key": key }, body: JSON.stringify({ systemInstruction: { parts: [{ text: system }] }, contents: messages.map((m) => ({ role: m.role === "assistant" ? "model" : "user", parts: [{ text: m.content }] })), generationConfig: { temperature: .25, maxOutputTokens: max } }) }), read: (j: any) => j?.candidates?.[0]?.content?.parts?.map((x: any) => x.text || "").join("") });
  const groq = env("GROQ_API_KEY"), gem = env("GEMINI_API_KEY"), G = "https://api.groq.com/openai/v1/chat/completions", low = { reasoning_effort: "low" };
  const chain = [oa("groq", G, groq, "openai/gpt-oss-120b", { ...low, max_tokens: max + 500 }), oa("groq", G, groq, "openai/gpt-oss-20b", { ...low, max_tokens: max + 500 }), gm("gemini-3.8-flash", gem), gm("gemini-3.5-flash-lite", gem), oa("groq", G, groq, "qwen/qwen3.8-27b"), oa("zai", "https://api.z.ai/api/paas/v4/chat/completions", env("ZAI_API_KEY"), "glm-4.7-flash"), oa("openrouter", "https://openrouter.ai/api/v1/chat/completions", env("OPENROUTER_API_KEY"), "openrouter/free")].filter((x) => x.key);
  const end = Date.now() + 34000;
  for (const c of chain) {
    const id = c.provider + ":" + c.model, now = Date.now(); if ((nap.get(id) || 0) > now || now > end) continue;
    try {
      const r = await c.run();
      if (!r.ok) { const s = Number(r.headers.get("retry-after")) || 0; nap.set(id, now + (r.status === 429 ? Math.min(3600, Math.max(45, s)) : r.status < 500 ? 900 : 60) * 1000); console.warn("model", id, r.status); await r.body?.cancel(); continue; }
      const text = String(c.read(await r.json()) || "").replace(/<think>[\s\S]*?<\/think>/g, "").trim();
      if (text) return { text, provider: c.provider, model: c.model };
    } catch (e) { nap.set(id, now + 60000); console.warn("model", id, String(e).slice(0, 80)); }
  }
  return null;
}
const turned = new Map<string, string>(); // İngilizceye çevrilmiş son yanıtlar
async function toEnglish(text: string) {
  const had = turned.get(text); if (had) return had;
  const r = await llm("Translate the user's Turkish football or basketball answer into natural, concise English. Keep every number, name, date and all Markdown marks exactly. Use 24-hour times and mention that times are Türkiye time when a time appears. Output only the translation.", [{ role: "user", content: text }], 900);
  if (!r) return "";
  if (turned.size > 200) turned.clear();
  turned.set(text, r.text); return r.text;
}

// ---- Sohbet ----
const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
const NEXT: Record<string, string[]> = { football: ["Bugün öne çıkan maçlar hangileri?", "Süper Lig’de puan durumu nasıl?"], basketball: ["Bugün hangi basketbol maçları var?", "Basketbol Süper Ligi puan durumu nasıl?"] };
const later = (job: Promise<unknown>) => { const E = (globalThis as any).EdgeRuntime, p = job.catch((e) => console.error("kayıt", String(e).slice(0, 200))); if (E && E.waitUntil) { E.waitUntil(p); return Promise.resolve(); } return p; };

async function handleChat(req: Request, raw: string, body: Record<string, unknown>, visitor: string) {
  const message = String(body.message || "").trim().slice(0, 2000); if (!message) return fail("Mesaj boş olamaz.", "EMPTY_MESSAGE", 400);
  const given = String(body.conversation_id || "").trim(); if (given && !UUID.test(given)) return fail("Sohbet bulunamadı.", "CONVERSATION_NOT_FOUND", 404);
  const sport0 = body.sport === "basketball" ? "basketball" : "football", page = pageOf(body.page), match = page && page.kind === "match" && page.id ? page : null;
  const [lim, rows, save] = await Promise.all([
    rest("rpc/sk_ai_consume_rate_limit", "POST", { p_bucket_key: "chat:" + visitor, p_limit: 12, p_window_seconds: 60 }),
    given ? rest(`sk_ai_conversations?select=id,sk_ai_messages(role,content,metadata)&id=eq.${given}&visitor_id=eq.${visitor}&limit=1&sk_ai_messages.order=created_at.desc&sk_ai_messages.limit=6`) : null,
    room(),
  ]);
  const rate = Array.isArray(lim) ? lim[0] : lim;
  if (rate && rate.allowed === false) return fail("Çok hızlı mesaj gönderiyorsun. Bir dakika sonra tekrar dene.", "RATE_LIMITED", 429, { retry_after: 60 });
  if (given && !(Array.isArray(rows) && rows[0])) return fail("Sohbet bulunamadı veya bu oturuma ait değil.", "CONVERSATION_NOT_FOUND", 404);
  const old: any[] = ((given && (rows as any)[0].sk_ai_messages) || []).reverse(), meta0 = old.filter((m) => m.role === "assistant").pop()?.metadata || {};
  const prev = meta0.ent || meta0.league || meta0.I ? { ent: meta0.ent || [], league: meta0.league || "", I: meta0.I || [] } : null;

  const a = await ask(message, sport0, page, prev);
  if (!a || a.rule) return forward(req, raw); // veri katmanına ulaşılamadı ya da hazır kural yanıtı: önceki servis
  const sport = a.sport === "basketball" ? "basketball" : "football", en = a.lang === "en", facts = String(a.reply || "").trim(), size = String(body.answer_length || "auto");
  let reply = facts, from = { provider: "skorhane", model: "veri" }, confidence = "high", fallback = false;
  if (!a.final || !facts) {
    const talk = old.slice(-4).map((m) => ({ role: m.role === "assistant" ? "assistant" : "user", content: String(m.content).slice(0, 500) })), day = new Date(Date.now() + 3 * 3600e3).toISOString().slice(0, 10);
    const r = await llm((facts ? YORUM : GENEL) + `\nBugün ${day}. Yanıt ${size === "short" ? "en çok 2" : size === "long" ? "en çok 9" : "en çok 5"} cümle olsun.${en ? " Write the answer in English." : ""}`, [...talk, { role: "user", content: (facts ? "VERİ:\n" + facts.slice(0, 5200) + "\n\n" : "") + (page ? "AÇIK SAYFA: " + String(page.name || "") + "\n" : "") + "SORU: " + message.slice(0, 700) }]);
    if (r) { reply = r.text; from = { provider: r.provider, model: r.model }; confidence = facts ? "medium" : "low"; }
    else { fallback = true; confidence = facts ? "high" : "low"; if (!facts) reply = a.wait ? "Veri hazırlanıyor; birkaç dakika sonra yeniden sorar mısın?" : "Bu soru yorum gerektiriyor ve yorum hizmetinin bugünkü ücretsiz kullanım hakkı dolmuş görünüyor. Takım, oyuncu, lig ve maç verilerini ise her zaman sorabilirsin."; }
  } else if (en) { const t = await toEnglish(facts); if (t) reply = t; else fallback = true; }
  else if (size === "short" && !/^\|/m.test(facts)) reply = facts.split("\n\n")[0];

  const followups = (Array.isArray(a.followups) && a.followups.length ? a.followups : NEXT[sport]).slice(0, 4), cards = (Array.isArray(a.cards) ? a.cards : []).slice(0, 4), sources = Array.isArray(a.sources) ? a.sources.slice(0, 6) : [], at = new Date();
  const id = given || crypto.randomUUID(), uid = crypto.randomUUID(), aid = crypto.randomUUID(), base = { ...from, primary_provider: "skorhane", fallback_used: fallback, task_type: String(a.intent || ""), confidence, followups, sources, generated_at: at.toISOString(), sport, v: 8 };
  if (save) await later((async () => {
    if (!given) await rest("sk_ai_conversations", "POST", { id, visitor_id: visitor, scope: match ? "match" : "main", ...(match ? { match_id: String(match.id).slice(0, 120), match_label: String(match.name || "").slice(0, 160) } : {}), title: message.slice(0, 72) });
    await rest("sk_ai_messages", "POST", [{ id: uid, conversation_id: id, visitor_id: visitor, role: "user", content: message, metadata: { images: [], task_type: base.task_type, sport }, created_at: at.toISOString() }, { id: aid, conversation_id: id, visitor_id: visitor, role: "assistant", content: reply.slice(0, 11900), metadata: { ...base, ent: a.ent || [], league: a.league || "", I: a.I || [], ...(save > 1 && cards.length ? { cards } : {}) }, created_at: new Date(at.getTime() + 1).toISOString() }]);
    if (given) await rest(`sk_ai_conversations?id=eq.${id}&visitor_id=eq.${visitor}`, "PATCH", { updated_at: at.toISOString() });
  })());
  return json({ ok: true, schema_version: 1, conversation_id: save ? id : given, reply, cards, user_message_id: save ? uid : null, assistant_message_id: save ? aid : null, ...base });
}

async function forward(req: Request, raw: string) {
  const r = await fetch(ORIGIN_FN + (req.method === "GET" ? new URL(req.url).search : ""), {
    method: req.method,
    headers: { "Content-Type": "application/json", "x-skorhane-ai-session": req.headers.get("x-skorhane-ai-session") || "", apikey: req.headers.get("apikey") || "", Authorization: req.headers.get("authorization") || "" },
    body: req.method === "GET" ? undefined : raw,
  });
  return new Response(await r.text(), { status: r.status, headers: { ...cors, "Content-Type": r.headers.get("Content-Type") || "application/json" } });
}

Deno.serve(async (req: Request) => {
  if (req.method === "OPTIONS") return new Response(null, { status: 204, headers: cors });
  if (req.method !== "POST") return forward(req, "");
  const raw = await req.text();
  let body: Record<string, unknown> = {};
  try { body = JSON.parse(raw); } catch { return forward(req, raw); }
  // Oturum, tercihler, geçmiş, geri bildirim ve görselli sorular önceki serviste
  if (String(body.action || "chat") !== "chat" || Array.isArray(body.images) && body.images.length) return forward(req, raw);
  const visitor = await visitorOf(req, body); if (!visitor) return forward(req, raw);
  try { return await handleChat(req, raw, body, visitor); } catch (e) { console.error("sohbet", String(e).slice(0, 300)); return forward(req, raw); }
});
