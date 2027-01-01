// 27 Ara: uygulama paketinin (APK) içindeki sayfa yeni yayını kendiliğinden alır. Gömülü sayfa file:// adresinden açılır; canlı site ve
// API yanıtları burada üretilir. Kullanım: node shell_update.js <index.html>
const { chromium } = require("playwright"), fs = require("fs"), os = require("os"), path = require("path"), page = fs.readFileSync(process.argv[2], "utf8"), LIVE = "https://skor3.overg7496.workers.dev";
const mark = m => page.replace("<title>SkorHane</title>", `<title>SkorHane</title><script>window.MARK=${JSON.stringify(m)}</script>`), broken = mark("C").replace("function openTeam(", "function openTeam((").replace("function openMatch(", "function openMatch((");
(async () => {
  const b = await chromium.launch(), out = {};
  const world = async (embedded, live, sha) => {
    const dir = fs.mkdtempSync(path.join(os.tmpdir(), "skshell-")), file = path.join(dir, "index.html"); fs.writeFileSync(file, embedded);
    const c = await b.newContext({ viewport: { width: 390, height: 800 }, isMobile: true, hasTouch: true, serviceWorkers: "block" }), w = { c, live, sha, down: false, pages: 0, versions: 0, errors: [], url: "file://" + file, dir };
    await c.route(u => u.protocol === "https:", async r => { const u = new URL(r.request().url()), h = { "access-control-allow-origin": "*" }; if (w.down) return r.abort(); if (u.origin !== LIVE) return r.abort();
      if (u.pathname === "/version") { w.versions++; return r.fulfill({ status: 200, contentType: "application/json", headers: h, body: JSON.stringify({ sha: w.sha }) }); } if (u.pathname === "/") { w.pages++; return r.fulfill({ status: 200, contentType: "text/html; charset=utf-8", headers: h, body: w.live }); }
      return r.fulfill({ status: 200, contentType: "application/json", headers: h, body: "{}" }); });
    w.p = await c.newPage(); w.p.on("pageerror", e => w.errors.push(String(e.message).slice(0, 120))); return w;
  };
  const start = w => w.p.goto(w.url, { waitUntil: "load" }), state = async w => (await upto(w, () => !!window.MARK && document.readyState === "complete") /* sayfa bütünüyle okunmadan bakılmaz */, w.p.evaluate(() => ({ mark: window.MARK || "", own: window.SKShell ? window.SKShell.own : null, st: JSON.parse(localStorage.getItem("sk:shell") || "null"), app: typeof openMatch === "function" && !!document.querySelector("#list,.top"), lang: document.documentElement.lang, mode: document.compatMode, plain: document.getElementsByTagName("plaintext").length }))), upto = (w, f, arg) => w.p.waitForFunction(f, arg, { timeout: 30000 });
  const rec = w => ({ pages: w.pages, versions: w.versions, errors: w.errors.splice(0) });
  await Promise.all([
    (async () => { // Eski gömülü sayfa: yeni sürüm iner, dokunulmadıysa hemen açılır; sonraki açılış indirmeden yeni sürümdür; ağ yokken de açılır
      const w = await world(mark("A"), mark("B"), "s1"); await start(w); await upto(w, () => window.MARK === "B"); await upto(w, () => { const s = JSON.parse(localStorage.getItem("sk:shell") || "{}"); return s.sha === "s1" && !s.fail; }); out.first = { ...await state(w), ...rec(w) };
      await w.p.waitForTimeout(2600); out.stable = { mark: (await state(w)).mark, pages: w.pages }; const v = w.versions; await start(w); await upto(w, () => window.MARK === "B"); await w.p.waitForTimeout(2600); out.second = { ...await state(w), pages: w.pages, asked: w.versions > v };
      const ready = () => typeof openMatch === "function" && typeof translateTree === "function" && document.readyState === "complete"; w.down = true; await start(w); await upto(w, ready); out.offline = await state(w); w.down = false; await w.p.evaluate(() => new Promise(ok => { const q = indexedDB.deleteDatabase("skShell"); q.onsuccess = q.onerror = q.onblocked = ok; })); await start(w); await upto(w, ready); out.lost = await state(w); await upto(w, () => window.MARK === "B"); out.refetched = w.pages;
    })(),
    (async () => { const w = await world(mark("A"), mark("A"), "s1"); await start(w); await upto(w, () => (JSON.parse(localStorage.getItem("sk:shell") || "{}")).same === 1); out.same = { ...await state(w), pages: w.pages }; await start(w); await w.p.waitForTimeout(2600); out.sameAgain = { mark: (await state(w)).mark, pages: w.pages }; })(),
    (async () => { // Dokunulmuşsa ekran değiştirilmez; uygulama arka plandan dönünce geçilir
      const w = await world(mark("A"), mark("B"), "s1"); await start(w); await w.p.touchscreen.tap(200, 700); await upto(w, () => (JSON.parse(localStorage.getItem("sk:shell") || "{}")).sha === "s1"); await w.p.waitForTimeout(400); out.touched = (await state(w)).mark;
      const away = ms => w.p.evaluate(ms => { const set = v => Object.defineProperty(document, "visibilityState", { value: v, configurable: true }), t = Date.now(); set("hidden"); dispatchEvent(new Event("visibilitychange")); const old = Date.now; Date.now = () => t + ms; set("visible"); dispatchEvent(new Event("visibilitychange")); Date.now = old; }, ms);
      await away(5e3); await w.p.waitForTimeout(300); out.shortAway = (await state(w)).mark; await w.p.evaluate(() => showSheet()); await away(60e3); await w.p.waitForTimeout(300); out.sheetOpen = (await state(w)).mark; await w.p.evaluate(() => closeSheet(true)).catch(() => {}); await w.p.evaluate(() => { sheetOpen = false; }); await away(60e3); await upto(w, () => window.MARK === "B"); out.back = (await state(w)).mark;
    })(),
    (async () => { // Bozuk yayın: iki açılıştan sonra gömülü sayfa çalışır, düzeltilen yayın yine kendiliğinden gelir
      const w = await world(mark("A"), broken, "s2"); await start(w); await upto(w, () => window.MARK === "C"); out.broken = [(await state(w)).app]; await start(w); out.broken.push((await state(w)).app); await w.p.goto("about:blank"); w.errors.length = 0; /* bozuk sürümün kendi hataları sayılmaz; olaylar sırayla gelir */ await start(w); out.rescued = { ...await state(w), errors: w.errors.splice(0) }; await w.p.waitForTimeout(2600); out.noLoop = w.pages; w.live = mark("D"); w.sha = "s3"; await start(w); await upto(w, () => window.MARK === "D"); out.repaired = await state(w);
    })(),
    (async () => { // Ekran gezgini (SK_NO_SHELL): sürüm sorulmaz, ölçülen sayfa değişmez
      const w = await world(mark("A"), mark("B"), "s1"); await w.p.addInitScript(() => { window.SK_NO_SHELL = true; }); await start(w); await w.p.waitForTimeout(6500); out.fixed = [(await state(w)).mark, w.versions, w.pages];
    })(),
    (async () => { // Canlı adreste devreye girmez
      const c = await b.newContext({ serviceWorkers: "block" }), p = await c.newPage(); await p.route("**/*", r => { const u = new URL(r.request().url()); return u.origin !== LIVE ? r.abort() : u.pathname === "/" ? r.fulfill({ status: 200, contentType: "text/html; charset=utf-8", body: mark("L") }) : r.fulfill({ status: 200, contentType: "application/json", body: '{"sha":"zz"}' }); }); await p.goto(LIVE + "/", { waitUntil: "load" }); await p.waitForTimeout(2600); out.site = await p.evaluate(() => [window.MARK, typeof window.SKShell, localStorage.getItem("sk:shell")]);
    })()
  ]);
  await b.close(); console.log(JSON.stringify(out));
})();
