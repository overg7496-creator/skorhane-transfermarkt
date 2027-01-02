// Ek ligler (2 Oca 2027): gerçek sayfa + gerçek Worker + kayıtlı kaynak yanıtları, Chromium'da. Son satır JSON (test_jan02_leagues.py denetler).
import { createRequire } from "node:module"; import fs from "node:fs"; import { world } from "./extra_world.mjs";
const { chromium } = createRequire(import.meta.url)("playwright"), PNG = Buffer.from("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII=", "base64");
const W = await world(process.argv[2], process.argv[3]), { T, net, ids } = W, html = fs.readFileSync(process.argv[4], "utf8"), step = () => W.ask(T.SF_OBJ, { op: "step" }).catch(() => null), out = { errors: [] };
W.setNow("2027-01-01T12:20:10Z"); for (let i = 0; i < 10; i++) { await step(); W.tick(60e3); } await W.get("/fixtures?date=2027-01-01&part=all"); W.tick(12e3); await W.get("/fixtures?date=2027-01-01&part=all");
for (let i = 0; i < 8; i++) { const j = (await W.get("/pitch-fixtures?code=tur.4")).j; if (!j.pending) break; W.tick(8e3); }
const b = await chromium.launch(); let asked = [], chain = Promise.resolve();
async function open(theme, lang) {
  const c = await b.newContext({ viewport: { width: 360, height: 800 }, isMobile: true, hasTouch: true, serviceWorkers: "block", locale: "tr-TR", timezoneId: "Europe/Istanbul", reducedMotion: "reduce" }), p = await c.newPage();
  p.on("pageerror", e => out.errors.push(String(e.message).slice(0, 200)));
  const off = Date.now() - W.RealDate.now(); // sayfanın saati = Worker'ın saati
  await p.addInitScript(([t, l, off]) => { const R = Date; window.__off = off; window.Date = class extends R { constructor(...a) { a.length ? super(...a) : super(R.now() + window.__off); } static now() { return R.now() + window.__off; } }; window.SK_NO_SHELL = true; localStorage.setItem("canliskor.theme", t); localStorage.setItem("canliskor.language", l); }, [theme, lang, off]);
  await p.route("**/*", async r => {
    const u = new URL(r.request().url()); if (u.hostname === "app.test") return r.fulfill({ status: 200, contentType: "text/html; charset=utf-8", body: html });
    if (!/workers\.dev$/.test(u.hostname)) return /\.(png|jpg|jpeg|webp|svg)|combiner|wikimedia|thesports/.test(u.href) ? r.fulfill({ status: 200, contentType: "image/png", body: PNG }) : r.abort();
    asked.push(u.pathname + u.search); const x = await (chain = chain.then(() => W.get(u.pathname + u.search)).catch(e => ({ status: 500, j: { error: String(e.message) } })));
    return r.fulfill({ status: x.status, contentType: "application/json", headers: { "access-control-allow-origin": "*" }, body: JSON.stringify(x.j) }).catch(() => {});
  });
  await p.goto("https://app.test/", { waitUntil: "domcontentloaded" }); await p.evaluate(() => { for (const s of ["#skAuth", "#splash"]) document.querySelector(s)?.remove(); });
  const till = (f, x) => p.waitForFunction(f, x, { timeout: 20000, polling: 60 });
  await till(() => !!document.querySelector("#list .ss-foot")); // liste parça parça yazılır; dipnot en son gelir
  const see = () => p.evaluate(() => { const q = document.querySelector("#shBody"), bad = []; const w = document.createTreeWalker(q, NodeFilter.SHOW_TEXT); let n; while (n = w.nextNode()) if (/undefined|NaN|\[object|\bnull\b/.test(n.nodeValue)) bad.push(n.nodeValue.trim().slice(0, 60)); return { text: q.textContent.replace(/\s+/g, " ").trim(), bad, flow: document.documentElement.scrollWidth > innerWidth || q.scrollWidth > q.clientWidth + 1 }; });
  return { c, p, till, see };
}
const J = {
  // Ana liste: ek ligler, kaynak bağlantısı, artımlı çizim = baştan çizim, kısa yanıt
  async ana() {
    const { c, p, till } = await open("dark", "tr"), R = out.ana = {};
    Object.assign(R, await p.evaluate(() => ({ rows: document.querySelectorAll("#list .m").length, foot: [...document.querySelectorAll("#list .ss-foot a")].map(a => [a.textContent, a.href, a.rel]), names: [...document.querySelectorAll("#list .lg")].slice(0, 60).map(e => e.innerText.replace(/\s+/g, " ").trim()).filter(Boolean).length })));
    const score = () => p.evaluate(() => [...document.querySelectorAll("#list .m")].map(e => [e.dataset.m, e.dataset.homeScore, e.dataset.awayScore, e.dataset.status].join())), first = await score();
    asked = []; for (const wait of [55e3, 55e3, 55e3, 55e3, 11 * 60e3]) { W.tick(wait); await step(); await p.evaluate(async off => { window.__off = off; await load(true); }, Date.now() - W.RealDate.now()); }
    const last = await score(); const was = new Set(first); R.moved = last.filter(x => !was.has(x)).length; R.live = last.filter(x => /,(1H|2H|HT)$/.test(x)).length;
    R.short = asked.filter(x => /part=now/.test(x)).length; const full = asked.filter(x => /^\/fixtures\?/.test(x) && !/part=now/.test(x)); R.long = full.filter(x => x.includes("date=2027-01-01")); R.other = full.length - R.long.length; // komşu günlerin ön yüklemesi ayrı iştir, yavaş makinede bu aralığa düşebilir
    R.same = await p.evaluate(async () => { const norm = () => document.querySelector("#list").innerHTML.replace(/ style="[^"]*"/g, "").replace(/match flash"/g, "match \"").replace(/\s+/g, " "), a = norm(); homeListReset(); render(); for (let i = 0; i < 200 && !document.querySelector("#list .ss-foot"); i++) await new Promise(r => requestAnimationFrame(r)); const z = norm(); let i = 0; while (i < a.length && a[i] === z[i]) i++; return [a.length > 2e4, a === z, a === z ? "" : a.slice(Math.max(0, i - 160), i + 160) + " ≠≠ " + z.slice(Math.max(0, i - 20), i + 160)]; });
    await c.close();
  },
  // Maç: penaltı atışları, kaynak bağlantısı, boş bölüm yok; lig sayfası ve takım sayfası
  async ekran() {
    W.setNow("2027-01-02T12:45:00Z"); const { c, p, till, see } = await open("dark", "tr"), R = out.ekran = { bad: [], flow: [] }, add = (k, s) => { if (s.bad.length) R.bad.push([k, s.bad]); if (s.flow) R.flow.push(k); return s.text; };
    await p.evaluate(id => openMatch("s:" + id, null), ids.pens); await till(() => cur && cur.kind === "match" && cur.data && document.querySelector("#shBody .mx-pk"));
    R.pens = { text: add("pens", await see()), dots: await p.evaluate(() => document.querySelectorAll("#shBody .mx-pk .ok, #shBody .mx-pk .no, #shBody .mx-pk [data-kick]").length), links: await p.evaluate(() => [...document.querySelectorAll('#shBody a[href*="sportscore.com"]')].length), tabs: await p.evaluate(() => [...document.querySelectorAll("#shBody .match-tabs [data-mt]")].map(e => e.dataset.mt)) };
    for (const t of R.pens.tabs) { await p.evaluate(t => document.querySelector('#shBody .match-tabs [data-mt="' + t + '"]').click(), t); await till(t => cur.tab === t, t).catch(async e => { throw Error("pens " + t + " " + await p.evaluate(() => cur.kind + " " + cur.tab)); }); await p.waitForTimeout(80); add("pens:" + t, await see()); }
    await p.evaluate(() => openLeague("TFF 3. Lig", "tur.4", {})); await till(() => cur && cur.kind === "league" && cur.data && (cur.pitchFixtures || []).length > 10);
    R.league = { tabs: await p.evaluate(() => [...document.querySelectorAll("#shBody [data-ltab]")].map(e => e.dataset.ltab)), text: {} };
    for (const t of R.league.tabs) { await p.evaluate(t => document.querySelector('#shBody [data-ltab="' + t + '"]').click(), t); await till(t => cur.tab === t, t); await p.waitForTimeout(250); R.league.text[t] = add("lig:" + t, await see()).slice(0, 700); }
    await p.evaluate(() => openTeam(JSON.stringify(["s:fatsa-belediyespor", "tur.4", "Fatsa Belediyespor", "Fatsa Belediyespor", "", "", "", ""]))); await till(() => cur && cur.kind === "team" && cur.tk && cur.tk.team);
    await p.waitForTimeout(250); R.team = { tabs: await p.evaluate(() => [...document.querySelectorAll("#shBody [data-tt]")].map(e => e.dataset.tt)), text: {} };
    for (const t of R.team.tabs) { await p.evaluate(t => document.querySelector('#shBody [data-tt="' + t + '"]').click(), t); await till(t => cur.tab === t, t); await p.waitForTimeout(200); R.team.text[t] = add("takim:" + t, await see()).slice(0, 700); }
    await p.evaluate(() => { const t = document.querySelector('#shBody [data-tt="kadro"]'); if (t) t.click(); }); await p.waitForTimeout(150); R.slug = await p.evaluate(() => { const e = document.querySelector("#shBody [data-player-profile][data-player-ss]"); return e ? e.dataset.playerSs : ""; });
    await c.close();
  },
  // İngilizce + açık tema: canlı oran açıklaması, lig arama sırası
  async dil() {
    const { c, p, till, see } = await open("light", "en"), R = out.dil = {};
    await p.evaluate(id => openMatch("s:" + id, null, "iddaa"), ids.live); await till(() => cur && cur.kind === "match" && cur.data); await till(() => /odds/i.test(document.querySelector("#shBody").textContent)); await p.waitForTimeout(400); R.odds = (await see()).text.slice(0, 900);
    R.find = await p.evaluate(async () => { await lgMoreLoad(); return [lgFind("tff 3", 3), lgFind("zambia", 3), lgFind("primera fed", 2)].map(l => l.map(x => x.code || x[0])); }); R.foot = await p.evaluate(() => document.querySelector("#list .ss-foot")?.textContent); await c.close();
  },
};
const only = (process.argv[5] || "").split(",").filter(Boolean); for (const k of Object.keys(J)) if (!only.length || only.includes(k)) try { await J[k](); } catch (e) { out.errors.push(k + ": " + String(e.message).slice(0, 300)); }
await b.close(); console.log(JSON.stringify(out)); process.exit(0);
