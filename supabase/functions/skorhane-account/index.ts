// SkorHane hesap ve veri işlevi (sürüm 1): verilerimi indir, yapay zekâ sohbetlerimi sil, hesabımı sil.
// Herkes yalnız kendi verisine ulaşır: hesap kimliği Supabase Auth'un doğruladığı jetondan, yapay zekâ kimliği HMAC imzalı oturumdan alınır.
// İstek gövdesindeki hiçbir kimlik okunmaz. Günlüğe kimlik, e-posta ya da içerik yazılmaz.
// verify_jwt=false ile yayınlanır: hesabı olmayan kullanıcı da yapay zekâ sohbetlerini silebilir; doğrulamayı işlevin kendisi yapar.
const env = (k: string) => String(Deno.env.get(k) || "").trim();
const cors = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Methods": "POST, OPTIONS",
  "Access-Control-Allow-Headers": "content-type, apikey, x-skorhane-ai-session, authorization",
  "Access-Control-Max-Age": "86400",
};
const enc = new TextEncoder();
const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
const json = (d: unknown, s = 200) => new Response(JSON.stringify(d), { status: s, headers: { ...cors, "Content-Type": "application/json; charset=utf-8", "Cache-Control": "no-store" } });
const fail = (error: string, code: string, s: number) => json({ ok: false, error, code }, s);

// ---- Veritabanı ve Auth (servis anahtarı yalnız burada; skorhane-ai-plus ile aynı okuma düzeni) ----
function cfg() {
  const base = env("SUPABASE_URL").replace(/\/+$/, "");
  let map: Record<string, string> = {};
  try { map = JSON.parse(env("SUPABASE_SECRET_KEYS") || "{}"); } catch { /* tek anahtar biçimi */ }
  const key = String(map.default || env("SUPABASE_SERVICE_ROLE_KEY") || env("SUPABASE_SECRET_KEY")).trim();
  return { base, key, opaque: key.startsWith("sb_secret_") };
}
function hdr(extra: Record<string, string> = {}) {
  const c = cfg(), h: Record<string, string> = { apikey: c.key, Accept: "application/json", ...extra };
  if (!c.opaque && !h.Authorization) h.Authorization = "Bearer " + c.key;
  return h;
}
async function rest(path: string, method = "GET") {
  const r = await fetch(cfg().base + "/rest/v1/" + path, { method, signal: AbortSignal.timeout(12000), headers: hdr() }), t = await r.text();
  if (!r.ok) throw new Error(method + " " + path.split("?")[0] + " " + r.status);
  return t ? JSON.parse(t) : null;
}
// Sunucu tek yanıtta en çok 1.000 satır verir; 20.000 satırdan sonrası "eksik" diye bildirilir.
async function all(path: string) {
  const rows: any[] = []; let cut = false;
  for (let from = 0; ; from += 1000) {
    const part = await rest(path + "&limit=1000&offset=" + from); rows.push(...(part || []));
    if (!part || part.length < 1000) break;
    if (from >= 19000) { cut = true; break; }
  }
  return { rows, cut };
}

// ---- Kimlik ----
function b64d(v: string) {
  const bin = atob(v.replace(/-/g, "+").replace(/_/g, "/") + "=".repeat((4 - v.length % 4) % 4)), b = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) b[i] = bin.charCodeAt(i);
  return b;
}
async function visitorOf(req: Request, body: Record<string, unknown>): Promise<string> {
  try {
    const parts = String(req.headers.get("x-skorhane-ai-session") || body.session_token || "").split(".");
    if (parts.length !== 2 || !cfg().key) return "";
    const key = await crypto.subtle.importKey("raw", enc.encode(cfg().key), { name: "HMAC", hash: "SHA-256" }, false, ["verify"]);
    if (!await crypto.subtle.verify("HMAC", key, b64d(parts[1]), enc.encode(parts[0]))) return "";
    const p = JSON.parse(new TextDecoder().decode(b64d(parts[0])));
    return p.iss === "skorhane-ai" && UUID.test(String(p.sub)) && p.exp > Date.now() / 1000 ? String(p.sub) : "";
  } catch { return ""; }
}
// Jetonu Auth doğrular (imza, süre ve oturumun hâlâ açık olması). Dönüş: kimlik; "" = jeton yok; null = jeton geçersiz.
async function userOf(req: Request): Promise<string | null> {
  const token = String(req.headers.get("authorization") || "").replace(/^Bearer\s+/i, "").trim();
  if (token.split(".").length !== 3) return "";
  const r = await fetch(cfg().base + "/auth/v1/user", { signal: AbortSignal.timeout(12000), headers: hdr({ Authorization: "Bearer " + token }) });
  if (r.status === 401 || r.status === 403 || r.status === 404) { await r.body?.cancel(); return null; }
  if (!r.ok) throw new Error("auth " + r.status);
  const u = await r.json(); return UUID.test(String(u && u.id)) ? String(u.id) : null;
}

// ---- İşlemler ----
const roomsOf = (id: string) => `sk_game_rooms?or=(host_id.eq.${id},guest_id.eq.${id})`;
async function exportData(user: string, visitor: string) {
  const out: Record<string, unknown> = {};
  if (user) {
    // Rakibin adı ve numarası başkasının verisidir; dosyaya yazılmaz.
    const r = await all(roomsOf(user) + "&select=code,game,status,host_id,host_name,guest_name,updated_at&order=updated_at.desc");
    out.oyunOdalari = r.rows.map((x) => { const host = x.host_id === user; return { kod: x.code, oyun: x.game, durum: x.status, rol: host ? "kuran" : "katılan", gorunenAd: host ? x.host_name : x.guest_name, sonHareket: x.updated_at }; });
  }
  if (visitor) {
    const own = "&visitor_id=eq." + visitor, [chats, msgs, votes, prefs] = await Promise.all([
      all("sk_ai_conversations?select=id,title,scope,match_label,is_pinned,created_at,updated_at&order=created_at.asc" + own),
      all("sk_ai_messages?select=conversation_id,role,content,metadata,created_at&order=created_at.asc" + own),
      all("sk_ai_feedback?select=message_id,is_helpful,reason,created_at&order=created_at.asc" + own),
      rest("sk_ai_preferences?select=language,answer_length,memory_enabled,memory,updated_at" + own),
    ]);
    const by = new Map<string, any[]>();
    for (const m of msgs.rows) {
      const d = m.metadata || {}, l = by.get(m.conversation_id) || []; by.set(m.conversation_id, l);
      l.push({ kim: m.role === "assistant" ? "SkorHane AI" : "siz", metin: m.content, zaman: m.created_at, ...(m.role === "assistant" && d.provider ? { hizmet: d.provider, model: d.model } : {}), ...(Array.isArray(d.images) && d.images.length ? { gorseller: d.images } : {}) });
    }
    out.yapayZeka = { tercihler: (prefs && prefs[0]) || null, degerlendirmeler: votes.rows, sohbetler: chats.rows.map((c) => ({ baslik: c.title, bolum: c.scope, mac: c.match_label, sabit: c.is_pinned, acilis: c.created_at, sonHareket: c.updated_at, iletiler: by.get(c.id) || [] })), ...(chats.cut || msgs.cut || votes.cut ? { eksik: "Kayıt sayısı çok yüksek; tamamı için info@skorhane.com adresine yazın." } : {}) };
  }
  return out;
}
async function deleteAi(visitor: string) {
  await rest("sk_ai_conversations?visitor_id=eq." + visitor, "DELETE"); // iletiler ve değerlendirmeler birlikte silinir (ON DELETE CASCADE)
  await rest("sk_ai_preferences?visitor_id=eq." + visitor, "DELETE");
  await rest("sk_ai_rate_limits?bucket_key=eq." + encodeURIComponent("chat:" + visitor), "DELETE");
}
async function deleteUser(id: string) {
  const r = await fetch(cfg().base + "/auth/v1/admin/users/" + id, { method: "DELETE", signal: AbortSignal.timeout(12000), headers: hdr() });
  await r.body?.cancel(); if (!r.ok && r.status !== 404) throw new Error("hesap " + r.status); // 404: hesap zaten silinmiş
}

Deno.serve(async (req: Request) => {
  if (req.method === "OPTIONS") return new Response(null, { status: 204, headers: cors });
  if (req.method !== "POST") return fail("Yalnız POST desteklenir.", "METHOD_NOT_ALLOWED", 405);
  let action = "";
  try {
    const raw = await req.text(); if (raw.length > 8192) return fail("İstek çok büyük.", "TOO_LARGE", 413);
    let body: Record<string, unknown> = {}; try { body = JSON.parse(raw || "{}") || {}; } catch { return fail("İstek okunamadı.", "BAD_JSON", 400); }
    action = String(body.action || "");
    if (action === "status") return cfg().key && cfg().base ? json({ ok: true, v: 1 }) : fail("Hizmet hazır değil.", "NOT_CONFIGURED", 503);
    if (action !== "export" && action !== "ai-delete" && action !== "delete") return fail("Bilinmeyen işlem.", "UNKNOWN_ACTION", 400);
    if (action !== "export" && body.confirm !== true) return fail("Silme işlemi onaylanmadı.", "CONFIRM_REQUIRED", 400);

    const visitor = await visitorOf(req, body);
    if (action === "ai-delete") {
      if (!visitor) return fail("Yapay zekâ oturumu bulunamadı ya da süresi dolmuş.", "NO_AI_SESSION", 401);
      await deleteAi(visitor); return json({ ok: true, deleted: true });
    }
    const user = await userOf(req);
    if (user === null || (action === "delete" && !user)) return fail("Oturum geçersiz ya da süresi dolmuş.", "NO_SESSION", 401);
    if (action === "export") return user || visitor ? json({ ok: true, data: await exportData(user, visitor) }) : fail("Oturum bulunamadı.", "NO_SESSION", 401);
    // Hesap en sona kalır: önceki adımlardan biri yarıda kalırsa kullanıcı aynı hesapla yeniden deneyebilir.
    if (visitor) await deleteAi(visitor);
    await rest(roomsOf(user), "DELETE");
    await deleteUser(user);
    return json({ ok: true, deleted: true, ai: !!visitor });
  } catch (e) {
    console.error("skorhane-account", action, String(e && (e as Error).message || e).slice(0, 120));
    return fail("İşlem tamamlanamadı. Biraz sonra yeniden dene.", "SERVER_ERROR", 502);
  }
});
