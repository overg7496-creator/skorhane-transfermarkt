const ORIGIN_FN = (Deno.env.get("SUPABASE_URL") || "").replace(/\/+$/, "") + "/functions/v1/skorhane-ai";
const WORKER = "https://skor3.overg7496.workers.dev";
const cors = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Methods": "POST, GET, OPTIONS",
  "Access-Control-Allow-Headers": "content-type, apikey, x-skorhane-ai-session, authorization",
  "Access-Control-Max-Age": "86400",
};
const enc = new TextEncoder();
const json = (d: unknown, s = 200) => new Response(JSON.stringify(d), { status: s, headers: { ...cors, "Content-Type": "application/json; charset=utf-8" } });

function cfg() {
  const base = (Deno.env.get("SUPABASE_URL") || "").replace(/\/+$/, "");
  let map: Record<string, string> = {};
  try { map = JSON.parse(Deno.env.get("SUPABASE_SECRET_KEYS") || "{}"); } catch { /* */ }
  const key = String(map.default || Deno.env.get("SUPABASE_SERVICE_ROLE_KEY") || Deno.env.get("SUPABASE_SECRET_KEY") || "").trim();
  return { base, key, opaque: key.startsWith("sb_secret_") };
}
function hdr(extra: Record<string, string> = {}) {
  const c = cfg();
  const h: Record<string, string> = { apikey: c.key, Accept: "application/json", ...extra };
  if (!c.opaque) h.Authorization = "Bearer " + c.key;
  return h;
}
async function db(path: string, init: RequestInit = {}) {
  const r = await fetch(cfg().base + "/rest/v1/" + path, { ...init, headers: hdr((init.headers || {}) as Record<string, string>) });
  const t = await r.text();
  if (!r.ok) throw new Error("db " + r.status + " " + t.slice(0, 200));
  try { return t ? JSON.parse(t) : null; } catch { return t; }
}
async function rpc(name: string, args: Record<string, unknown>) {
  const r = await fetch(cfg().base + "/rest/v1/rpc/" + name, { method: "POST", headers: hdr({ "Content-Type": "application/json" }), body: JSON.stringify(args) });
  const t = await r.text();
  if (!r.ok) throw new Error("rpc " + r.status);
  try { return JSON.parse(t); } catch { return null; }
}
function b64d(v: string) {
  const p = v.replace(/-/g, "+").replace(/_/g, "/") + "=".repeat((4 - v.length % 4) % 4);
  const bin = atob(p); const b = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) b[i] = bin.charCodeAt(i);
  return b;
}
async function visitorOf(req: Request, body: Record<string, unknown>) {
  try {
    const token = req.headers.get("x-skorhane-ai-session") || (typeof body.session_token === "string" ? body.session_token : "");
    const parts = token.split(".");
    if (parts.length !== 2) return null;
    const key = await crypto.subtle.importKey("raw", enc.encode(cfg().key), { name: "HMAC", hash: "SHA-256" }, false, ["verify"]);
    if (!await crypto.subtle.verify("HMAC", key, b64d(parts[1]), enc.encode(parts[0]))) return null;
    const p = JSON.parse(new TextDecoder().decode(b64d(parts[0])));
    if (p.iss !== "skorhane-ai" || typeof p.sub !== "string" || !(p.exp > Date.now() / 1000)) return null;
    return p.sub as string;
  } catch { return null; }
}

const APP_KB = `SKORHANE UYGULAMA REHBERİ: Ana sayfada "Ara…" ve AI logosu var; üç çizgi menüde Profil, Oyunlar, Oyuncu Keşif Merkezi, SkorHane AI, Ayarlar, Simüle bulunur. Bildirim Merkezi Ayarlar içindedir. Rehberde olmayan bir özelliği uydurma.`;
let kbCache: { t: number; kb: string; rules: string } | null = null;
async function getKb() {
  if (kbCache && Date.now() - kbCache.t < 60000) return kbCache;
  try {
    const rows = await db("sk_ai_kb?select=key,content");
    const m: Record<string, string> = {}; for (const r of rows || []) m[r.key] = r.content;
    kbCache = { t: Date.now(), kb: m.kb || APP_KB, rules: m.rules || "" };
  } catch { kbCache = { t: Date.now(), kb: APP_KB, rules: "" }; }
  return kbCache;
}
const SYSTEM = `Sen SkorHane AI'sın: SkorHane futbol uygulamasının asistanı. Türkçe, kısa, net, arkadaşça ve doğru yanıt ver.
KESİN KURALLAR:
1) Maç sonucu, skor, puan durumu, gol/asist krallığı, fikstür, güncel kadro/teknik direktör gibi güncel bilgileri SADECE aşağıdaki "VERİ" bloğundan ver. Blokta yoksa uydurma; "Bu bilgiye şu an ulaşamadım" de ve bildiğin genel bilgiyi ayrıca "genel bilgi" diye etiketle.
2) Oyuncu istatistiği, skor, tarih, isim uydurma. Emin değilsen söyle.
3) Uygulama sorularında yalnızca UYGULAMA REHBERİ'ndeki adımları kullan.
4) Bugünün tarihi ve saati VERİ bloğundadır. Saatler Türkiye saatidir (UTC+3). "CANLI" yalnızca durumu CANLI yazan maçlardır; toplam maç sayısını canlı maç sayısı diye söyleme.
5) Sayıları ve sıralamaları veriden aynen aktar. Puan durumu sorulduğunda oynanan maç, G/B/M ve puanı da yaz. Tabloları madde madde, kısa yaz. Gereksiz giriş cümlesi, özür, tekrar yok.
6) Futbol dışı konularda kibarca futbola yönlendir.
7) Yanıtın sonunda mutlaka şu biçimde 2 kısa devam sorusu ver:
Devam edebileceğin sorular:
- soru 1
- soru 2`;

const LEAGUES: [string, RegExp][] = [
  ["tur.1", /süper lig|super lig|trendyol|türkiye ligi|turkiye ligi/i],
  ["tur.2", /1\.?\s*lig|tff 1|tff birinci/i],
  ["eng.1", /premier lig|premier league|ingiltere/i],
  ["eng.2", /championship/i],
  ["esp.1", /la ?liga|ispanya/i],
  ["ger.1", /bundesliga|almanya/i],
  ["ita.1", /serie a|italya/i],
  ["fra.1", /ligue 1|fransa/i],
  ["ned.1", /eredivisie|hollanda/i],
  ["por.1", /portekiz|primeira|liga portugal/i],
  ["bel.1", /belçika|belcika|pro league/i],
  ["sco.1", /İskoç|iskoç|scottish/i],
  ["gre.1", /yunanistan|yunan ligi/i],
  ["rus.1", /rusya|rus ligi/i],
  ["bra.1", /brezilya|brasileir/i],
  ["arg.1", /arjantin/i],
  ["usa.1", /\bmls\b|amerika ligi|abd ligi/i],
  ["ksa.1", /suudi|saudi/i],
  ["uefa.champions", /şampiyonlar ligi|sampiyonlar ligi|champions league|\bucl\b/i],
  ["uefa.europa", /avrupa ligi|europa league|\buel\b/i],
  ["uefa.europa.conf", /konferans|conference league/i],
];
const CODE_RE = /^[a-z]{2,6}\.[a-z0-9.]{1,20}$/;
function seasonYear() { const d = new Date(Date.now() + 3 * 3600e3); return d.getUTCMonth() >= 6 ? d.getUTCFullYear() : d.getUTCFullYear() - 1; }

async function wfetch(path: string, ms = 9000): Promise<any> {
  try {
    const r = await fetch(WORKER + path, { signal: AbortSignal.timeout(ms) });
    if (!r.ok) return null;
    return await r.json();
  } catch { return null; }
}
const strip = (_k: string, v: unknown) => (typeof v === "string" && /^https?:\/\//.test(v)) ? undefined : v;
function trim(o: unknown, n: number) { try { return JSON.stringify(o, strip).slice(0, n); } catch { return ""; } }

type Plan = { intent: string; leagues: string[]; teams: string[]; players: string[]; needs: string[]; web: boolean };
function regexPlan(msg: string): Plan {
  const leagues = LEAGUES.filter(([, re]) => re.test(msg)).map(([c]) => c);
  const needs: string[] = [];
  if (/puan durumu|sıralama|lider|kaçıncı|averaj|puan tablosu|küme|şampiyon/i.test(msg)) needs.push("standings");
  if (/gol kral|en çok gol|golcü|attı|gol sıralaması/i.test(msg)) needs.push("goals");
  if (/asist/i.test(msg)) needs.push("assists");
  if (/bugün|maçlar|canlı|şu an|bu akşam|fikstür|kimin maçı|ne zaman|hafta|yarın|dün|son maç|skor/i.test(msg)) needs.push("fixtures");
  return { intent: "football", leagues, teams: [], players: [], needs, web: /transfer|haber|iddia|sakat|açıkladı|imza/i.test(msg) };
}
let lastErrs: string[] = [];
async function llm(messages: unknown[], opts: { json?: boolean; max?: number; temp?: number; to?: number } = {}): Promise<{ text: string; provider: string; model: string } | null> {
  const errs: string[] = [];
  const attempts: { p: string; run: () => Promise<{ text: string; model: string } | null> }[] = [];
  const groq = Deno.env.get("GROQ_API_KEY");
  const gem = Deno.env.get("GEMINI_API_KEY");
  const zai = Deno.env.get("ZAI_API_KEY");
  const orr = Deno.env.get("OPENROUTER_API_KEY");
  const oa = async (url: string, key: string, model: string, extra: Record<string, unknown> = {}) => {
    const r = await fetch(url, { method: "POST", signal: AbortSignal.timeout(opts.to ?? 24000), headers: { "Content-Type": "application/json", Authorization: "Bearer " + key },
      body: JSON.stringify({ model, messages, temperature: opts.temp ?? 0.2, max_tokens: opts.max ?? 1400, ...extra }) });
    if (!r.ok) { errs.push(model + ":" + r.status); return null; }
    const j = await r.json();
    const t = String(j?.choices?.[0]?.message?.content || "").trim();
    return t ? { text: t, model } : null;
  };
  if (groq) {
    attempts.push({ p: "groq", run: () => oa("https://api.groq.com/openai/v1/chat/completions", groq, "openai/gpt-oss-120b", opts.json ? { response_format: { type: "json_object" } } : { reasoning_effort: "low" }) });
    attempts.push({ p: "groq", run: async () => { await new Promise((r) => setTimeout(r, 1200)); return await oa("https://api.groq.com/openai/v1/chat/completions", groq, "openai/gpt-oss-120b", opts.json ? { response_format: { type: "json_object" } } : { reasoning_effort: "low" }); } });
    attempts.push({ p: "groq", run: () => oa("https://api.groq.com/openai/v1/chat/completions", groq, "qwen/qwen3.8-27b", opts.json ? { response_format: { type: "json_object" } } : {}) });
  }
  if (gem) {
    attempts.push({ p: "gemini", run: async () => {
      const sys = (messages as any[]).filter((m) => m.role === "system").map((m) => m.content).join("\n");
      const contents = (messages as any[]).filter((m) => m.role !== "system").map((m) => ({ role: m.role === "assistant" ? "model" : "user", parts: [{ text: m.content }] }));
      let model = "gemini-3.8-flash";
      const call = (mdl: string) => fetch(`https://generativelanguage.googleapis.com/v1beta/models/${mdl}:generateContent?key=${gem}`, { method: "POST", signal: AbortSignal.timeout(opts.to ?? 24000), headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ systemInstruction: { parts: [{ text: sys }] }, contents, generationConfig: { temperature: opts.temp ?? 0.2, maxOutputTokens: opts.max ?? 1400, ...(opts.json ? { responseMimeType: "application/json" } : {}) } }) });
      let r = await call(model);
      if (!r.ok) {
        errs.push("gemini:" + r.status);
        model = "gemini-3.5-flash-lite";
        r = await call(model);
        if (!r.ok) { errs.push("gemini-lite:" + r.status); return null; }
      }
      const j = await r.json();
      const t = String(j?.candidates?.[0]?.content?.parts?.map((x: any) => x.text || "").join("") || "").trim();
      return t ? { text: t, model } : null;
    } });
  }
  if (zai) attempts.push({ p: "zai", run: () => oa("https://api.z.ai/api/paas/v4/chat/completions", zai, "glm-4.7-flash") });
  if (orr) attempts.push({ p: "openrouter", run: () => oa("https://openrouter.ai/api/v1/chat/completions", orr, "openrouter/free") });
  for (const a of attempts) {
    try { const r = await a.run(); if (r) return { ...r, provider: a.p }; } catch (e) { errs.push(a.p + ":" + String(e).slice(0, 80)); }
  }
  lastErrs = errs;
  return null;
}
async function plan(msg: string, history: string): Promise<Plan> {
  const base = regexPlan(msg);
  if (base.leagues.length && base.needs.length) return base;
  const appQ = /^(merhaba|selam|hey|sa)\b|sen kimsin|ne yapabilirsin|nasıl (kullan|ekle|gir|aç|kapat|kur|oyna|bul)|nerede|nereden|menü|menu|ayarlar|giriş yap|profil|favori|bildirim|keşif merkezi|oyunlar|kaç oyun|uygulama|simüle/i;
  if (appQ.test(msg) && !base.needs.length && !base.leagues.length) return { ...base, intent: "app_help" };
  const r = await llm([
    { role: "system", content: `Futbol sorusunu analiz et ve SADECE JSON döndür: {"intent":"app_help|football|chitchat|other","leagues":["tur.1"],"teams":["Fenerbahçe"],"players":["Arda Güler"],"needs":["standings|goals|assists|fixtures|team|player|news"],"web":false}. Lig kodları: Süper Lig tur.1, TFF 1.Lig tur.2, Premier League eng.1, La Liga esp.1, Bundesliga ger.1, Serie A ita.1, Ligue 1 fra.1, Eredivisie ned.1, Portekiz por.1, Belçika bel.1, İskoçya sco.1, Yunanistan gre.1, Rusya rus.1, Brezilya bra.1, Arjantin arg.1, MLS usa.1, Suudi ksa.1, Şampiyonlar Ligi uefa.champions, Avrupa Ligi uefa.europa, Konferans Ligi uefa.europa.conf. Takım/oyuncu adlarını soruda geçtiği gibi yaz; takımın ligini biliyorsan leagues'e ekle. Uygulamanın nasıl kullanıldığı/menüler/özellikler: intent app_help. web=true yalnızca transfer/haber/sakatlık gibi güncel dedikodu-haber için. Önceki konuşma: ${history.slice(-500)}` },
    { role: "user", content: msg },
  ], { json: true, max: 300, temp: 0, to: 8000 });
  if (!r) return base;
  try {
    const j = JSON.parse(r.text.replace(/^```json|```$/g, ""));
    const arr = (v: unknown) => Array.isArray(v) ? v.map(String).slice(0, 4) : [];
    const lg = [...new Set([...arr(j.leagues).filter((c) => CODE_RE.test(c)), ...base.leagues])].slice(0, 3);
    return { intent: String(j.intent || "football"), leagues: lg, teams: arr(j.teams), players: arr(j.players), needs: [...new Set([...arr(j.needs), ...base.needs])], web: !!j.web || base.web };
  } catch { return base; }
}

function compactStandings(d: any): string {
  const out: string[] = [];
  for (const t of (d?.tables || []).slice(0, 2)) {
    const rows = (t.rows || []).slice(0, 36).map((r: any) => `${r.rank}. ${r.team?.name || "?"} O${r.played} G${r.win} B${r.draw} M${r.lose} A${r.goalsFor} Y${r.goalsAgainst} AV${r.diff} P${r.points}${r.desc ? " [" + r.desc + "]" : ""}`);
    out.push((t.name ? t.name + ":\n" : "") + rows.join("\n"));
  }
  return "(O=oynadığı, G=galibiyet, B=beraberlik, M=mağlubiyet, A=attığı, Y=yediği, AV=averaj, P=puan)\n" + out.join("\n");
}
function compactLeaders(d: any, n = 10): string {
  const rows = (d?.rows || d?.leaders || []).slice(0, n);
  return rows.map((r: any, i: number) => `${i + 1}. ${r.name || r.playerName || r.player || "?"} (${r.team || r.teamName || r.club || "?"}) ${r.value ?? r.goals ?? r.assists ?? r.count ?? ""}`).join(" | ");
}
const LIVE_RE = /^(1H|2H|HT|ET|BT|P|LIVE|INT|SUSP)$/i;
const trTime = (iso: string) => { const t = Date.parse(iso); if (!t) return String(iso).slice(0, 16); return new Date(t + 3 * 3600e3).toISOString().slice(5, 16).replace("T", " "); };
function stLabel(f: any) {
  const st = String(f.fixture?.status?.short || f.fixture?.status || "");
  if (LIVE_RE.test(st)) return "CANLI " + st + (f.fixture?.status?.elapsed ? " " + f.fixture.status.elapsed + "'" : "");
  if (/^(FT|AET|PEN)$/i.test(st)) return "Bitti";
  if (/^NS$/i.test(st)) return "Başlamadı";
  return st || "?";
}
function compactFixtures(list: any[], n = 40): string {
  return list.slice(0, n).map((f: any) => {
    const h = f.teams?.home?.name || "?";
    const a = f.teams?.away?.name || "?";
    const g = f.goals || {};
    const sc = (g.home ?? null) !== null ? `${g.home}-${g.away}` : "vs";
    return `${f.league?.name || ""} | ${h} ${sc} ${a} | ${stLabel(f)} | TR saati ${trTime(f.fixture?.date)}`;
  }).join("\n");
}
async function gatherData(p: Plan, msg: string): Promise<{ block: string; sources: string[] }> {
  const season = seasonYear();
  const parts: string[] = []; const sources: string[] = [];
  const tasks: Promise<void>[] = [];
  const add = (label: string, fn: () => Promise<string | null>, src: string) => tasks.push((async () => {
    try { const v = await fn(); if (v && v.trim()) { parts.push(`## ${label}\n${v}`); sources.push(src); } } catch { /* */ }
  })());
  const leagues = p.leagues.length ? p.leagues : (p.needs.length ? ["tur.1"] : []);
  for (const code of leagues.slice(0, 2)) {
    if (p.needs.includes("standings") || (!p.needs.length && p.intent === "football")) {
      add(`Puan durumu ${code}`, async () => compactStandings(await wfetch(`/standings?league=${code}&season=${season}`)), "SkorHane puan durumu");
    }
    if (p.needs.includes("goals")) add(`Gol krallığı ${code}`, async () => compactLeaders(await wfetch(`/pitch-stat-leaders?code=${code}&season=${season}&metric=goals&limit=10`)), "SkorHane gol krallığı");
    if (p.needs.includes("assists")) add(`Asist krallığı ${code}`, async () => compactLeaders(await wfetch(`/pitch-stat-leaders?code=${code}&season=${season}&metric=assists&limit=10`)), "SkorHane asist krallığı");
    if (p.needs.includes("fixtures")) add(`Fikstür/sonuçlar ${code}`, async () => {
      const d = await wfetch(`/pitch-fixtures?code=${code}&season=${season}`, 12000);
      const list: any[] = d?.fixtures || [];
      const now = Date.now();
      const near = list.filter((f) => { const t = Date.parse(f.fixture?.date || 0); return Math.abs(t - now) < 5 * 86400e3; });
      return compactFixtures(near.length ? near : list.slice(-10));
    }, "SkorHane fikstür");
  }
  if ((!p.leagues.length && p.needs.includes("fixtures")) || (p.teams.length && !p.needs.some((n) => ["standings", "goals", "assists"].includes(n)))) {
    add("Bugünkü maçlar", async () => {
      const date = new Date(Date.now() + 3 * 3600e3).toISOString().slice(0, 10);
      const first = await wfetch(`/fixtures?date=${date}&part=0`, 12000);
      const parts = Number(first?.parts) || 1;
      const rest = await Promise.all(Array.from({ length: Math.min(parts, 12) - 1 }, (_, i) => wfetch(`/fixtures?date=${date}&part=${i + 1}`, 12000)));
      const list: any[] = [first, ...rest].flatMap((d) => d?.response || []);
      const live = (f: any) => LIVE_RE.test(String(f.fixture?.status?.short || ""));
      const want = p.teams.map((t) => t.toLowerCase().replace(/[^a-zçğıöşü ]/g, "").slice(0, 6));
      const hit = want.length ? list.filter((f) => want.some((w) => String(f.teams?.home?.name || "").toLowerCase().includes(w) || String(f.teams?.away?.name || "").toLowerCase().includes(w))) : [];
      const major = list.filter((f) => /^(tur\.1|eng\.1|esp\.1|ger\.1|ita\.1|fra\.1|uefa\.)/.test(String(f.league?.code || "")));
      const pick = [...hit, ...list.filter(live), ...major, ...list].filter((f, i, a) => a.indexOf(f) === i);
      const liveN = list.filter(live).length;
      return `Bugün (${date}) toplam ${list.length} maç var; şu an CANLI oynanan: ${liveN}; bitmiş: ${list.filter((f) => /^(FT|AET|PEN)$/i.test(String(f.fixture?.status?.short || ""))).length}. Gösterilen (canlılar önce):\n` + compactFixtures(pick, 45);
    }, "SkorHane günlük fikstür");
  }
  for (const t of p.teams.slice(0, 2)) {
    add(`Takım arama: ${t}`, async () => {
      const d = await wfetch(`/search?q=${encodeURIComponent(t)}&type=team&fast=1`);
      return trim((d?.items || []).slice(0, 3), 700);
    }, "SkorHane arama");
    if (leagues.length) add(`${t} son/sonraki maçlar`, async () => {
      const d = await wfetch(`/pitch-fixtures?code=${leagues[0]}&season=${season}`, 12000);
      const w = t.toLowerCase().slice(0, 6);
      const mine: any[] = (d?.fixtures || []).filter((f: any) => String(f.teams?.home?.name || "").toLowerCase().includes(w) || String(f.teams?.away?.name || "").toLowerCase().includes(w));
      const now = Date.now();
      const past = mine.filter((f) => Date.parse(f.fixture?.date || 0) <= now).slice(-5);
      const next = mine.filter((f) => Date.parse(f.fixture?.date || 0) > now).slice(0, 3);
      return "Son maçlar:\n" + compactFixtures(past) + "\nSıradaki maçlar:\n" + compactFixtures(next);
    }, "SkorHane fikstür");
  }
  for (const pl of p.players.slice(0, 2)) {
    add(`Oyuncu arama: ${pl}`, async () => {
      const d = await wfetch(`/search?q=${encodeURIComponent(pl)}&type=player&fast=1`);
      const items: any[] = d?.items || [];
      let extra = "";
      let tm = items[0]?.tm || items[0]?.tmId || items[0]?.transfermarktId || items[0]?.tmPlayerId;
      if (!tm) { const full = await wfetch(`/search?q=${encodeURIComponent(pl)}&type=player`, 14000); const it = (full?.items || [])[0]; tm = it?.tm || it?.tmId || it?.transfermarktId || it?.tmPlayerId; }
      if (tm) { const prof = await wfetch(`/player-profile?tm=${encodeURIComponent(String(tm))}`, 12000); extra = "\nProfil: " + trim(prof, 2600); }
      for (const code of leagues.slice(0, 1)) {
        const ls = await Promise.all(["goals", "assists"].map((m) => wfetch(`/pitch-stat-leaders?code=${code}&season=${season}&metric=${m}&limit=10`)));
        extra += `\nLig lideri listesi (varsa oyuncu burada görünür) gol: ${compactLeaders(ls[0])} asist: ${compactLeaders(ls[1])}`;
      }
      return trim(items.slice(0, 3), 700) + extra;
    }, "SkorHane arama");
  }
  await Promise.all(tasks);
  const now = new Date(Date.now() + 3 * 3600e3).toISOString().replace("T", " ").slice(0, 16);
  const block = `VERİ (SkorHane canlı veri kaynağı; şu an Türkiye saatiyle ${now}; sezon ${season}/${season + 1}):\n` + (parts.join("\n\n").slice(0, 9000) || "(Bu soru için veri bloğu getirilemedi.)");
  return { block, sources: [...new Set(sources)] };
}

function parseFollowups(text: string) {
  const m = text.match(/(?:^|\n)\s*\**Devam edebileceğin sorular\s*:\**\s*\n([\s\S]*)$/i);
  const fb = ["Puan durumunu gösterir misin?", "Bugün hangi maçlar var?"];
  if (!m) return { reply: text.trim(), followups: fb };
  const items = m[1].split("\n").map((l) => l.replace(/^[-*•\d.\s]+/, "").trim()).filter(Boolean).slice(0, 3);
  return { reply: text.slice(0, m.index).trim(), followups: items.length ? items : fb };
}
const RULE_RE = /ofsayt|penaltı kuralı|kural(ı|lar)|ihlal|faul|sarı kart|kırmızı kart|var kural|el ile oynama|hentbol|korner kural|taç atışı|serbest vuruş|uzatma süre/i;

async function handleChat(req: Request, body: Record<string, unknown>, visitor: string) {
  const message = String(body.message || "").trim().slice(0, 2000);
  if (!message) return json({ ok: false, schema_version: 1, error: "Mesaj boş olamaz.", code: "EMPTY_MESSAGE" }, 400);
  const lim = await rpc("sk_ai_consume_rate_limit", { p_bucket_key: "chat:" + visitor, p_limit: 12, p_window_seconds: 60 });
  const rate = Array.isArray(lim) ? lim[0] : lim;
  if (rate && rate.allowed === false) return json({ ok: false, schema_version: 1, error: "Çok hızlı mesaj gönderiyorsun. Bir dakika sonra tekrar dene.", code: "RATE_LIMITED", retry_after: 60 }, 429);

  let convId = String(body.conversation_id || "").slice(0, 80);
  let conv: any = null;
  if (convId) {
    if (!/^[0-9a-f-]{36}$/i.test(convId)) return json({ ok: false, schema_version: 1, error: "Sohbet bulunamadı.", code: "CONVERSATION_NOT_FOUND" }, 404);
    const rows = await db(`sk_ai_conversations?select=id,scope&id=eq.${convId}&visitor_id=eq.${visitor}&limit=1`);
    conv = Array.isArray(rows) ? rows[0] : null;
    if (!conv) return json({ ok: false, schema_version: 1, error: "Sohbet bulunamadı veya bu oturuma ait değil.", code: "CONVERSATION_NOT_FOUND" }, 404);
  } else {
    const rows = await db("sk_ai_conversations", { method: "POST", headers: { "Content-Type": "application/json", Prefer: "return=representation" },
      body: JSON.stringify({ visitor_id: visitor, scope: "main", title: message.slice(0, 72) }) });
    conv = rows[0]; convId = conv.id;
  }
  const hist = await db(`sk_ai_messages?select=role,content&conversation_id=eq.${convId}&visitor_id=eq.${visitor}&order=created_at.desc&limit=8`);
  const history = (Array.isArray(hist) ? hist : []).reverse().filter((r: any) => r.role === "user" || r.role === "assistant");
  const histText = history.map((h: any) => `${h.role}: ${String(h.content).slice(0, 200)}`).join("\n");

  const p = await plan(message, histText);
  const { block, sources } = p.intent === "app_help" || p.intent === "chitchat" ? { block: "", sources: [] as string[] } : await gatherData(p, message);

  const kb = await getKb();
  const msgs: unknown[] = [
    { role: "system", content: SYSTEM + (kb.rules ? "\n" + kb.rules : "") + "\n\n" + kb.kb + (block ? "\n\n" + block : "") },
    ...history.map((h: any) => ({ role: h.role, content: String(h.content).slice(0, 1500) })),
    { role: "user", content: message },
  ];
  const res = await llm(msgs, { max: 1400, temp: 0.25 });
  if (!res) return json({ ok: false, schema_version: 1, error: "Şu an yanıt üretemedim, biraz sonra tekrar dene.", code: "PROVIDER_FAILED", debug: lastErrs.slice(0, 8) }, 503);
  const parsed = parseFollowups(res.text);
  const meta = { model: res.model, provider: res.provider, primary_provider: "groq", fallback_used: res.provider !== "groq", task_type: p.intent, confidence: block ? "high" : "medium", followups: parsed.followups, sources, generated_at: new Date().toISOString(), plus: true };
  const ins = (role: string, content: string, metadata: unknown) => db("sk_ai_messages", { method: "POST", headers: { "Content-Type": "application/json", Prefer: "return=representation" },
    body: JSON.stringify({ conversation_id: convId, visitor_id: visitor, role, content, metadata }) });
  const u = await ins("user", message, { images: [], task_type: p.intent });
  const a = await ins("assistant", parsed.reply, meta);
  await db(`sk_ai_conversations?id=eq.${convId}&visitor_id=eq.${visitor}`, { method: "PATCH", headers: { "Content-Type": "application/json", Prefer: "return=minimal" }, body: JSON.stringify({ updated_at: new Date().toISOString() }) });
  return json({ ok: true, schema_version: 1, conversation_id: convId, reply: parsed.reply, followups: parsed.followups, confidence: meta.confidence,
    user_message_id: u?.[0]?.id || null, assistant_message_id: a?.[0]?.id || null, provider: res.provider, primary_provider: "groq", fallback_used: meta.fallback_used,
    task_type: p.intent, model: res.model, sources, generated_at: meta.generated_at });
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
  const action = String(body.action || "chat");
  if (action !== "chat") return forward(req, raw);
  const hasImages = Array.isArray(body.images) && body.images.length > 0;
  const mc: any = body.match_context;
  const isMatch = mc && typeof mc === "object" && mc.kind === "match";
  if (hasImages || isMatch || RULE_RE.test(String(body.message || ""))) return forward(req, raw);
  const visitor = await visitorOf(req, body);
  if (!visitor) return forward(req, raw);
  try { return await handleChat(req, body, visitor); }
  catch (e) { console.error("plus failed", e); return forward(req, raw); }
});
