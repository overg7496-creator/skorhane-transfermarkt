// Yasal belgeler, kayıt onayı, hesap ve verilerim (2 Oca 2027). Masaüstü Chromium, telefon boyutu taklidi; ağ tamamen taklit.
// node legal_app.js <index.html mutlak yol> <web sayfalarının HTML klasörü>
const { chromium } = require("playwright"), fs = require("fs"), path = require("path"); const [, , file, site] = process.argv;
const DOCS = fs.readFileSync(path.join(path.dirname(file), "yasal/belgeler.json"), "utf8"), J = JSON.parse(DOCS), IDS = Object.keys(J.belgeler);
const b64 = s => Buffer.from(s).toString("base64url"), AI = b64(JSON.stringify({ iss: "skorhane-ai", sub: "cccccccc-3333-4333-8333-333333333333", exp: 4e9 })) + ".imza", UID = "aaaaaaaa-1111-4111-8111-111111111111";
const person = (meta = {}) => ({ id: UID, email: "kisi@example.com", user_metadata: { full_name: "Deneme Kişi", ...meta } });
const logged = meta => ({ "skorhane.auth.v1": { access_token: "a.JETON.b", refresh_token: "YENILEME", expires_at: 4e9, user: person(meta) } });
const SEEN = { terms: "1.0", kvkk: "1.0", privacy: "1.0", at: "2027-01-02T00:00:00Z", via: "guest" }, seen = { "skorhane.legal.v1": { seen: SEEN, ai: { v: "1.0", at: "x" } } };
(async () => {
  const b = await chromium.launch(), out = { err: [] };
  const open = async (o = {}) => {
    const c = await b.newContext({ viewport: { width: o.w || 360, height: 800 }, isMobile: true, hasTouch: true, locale: "tr-TR", timezoneId: "Europe/Istanbul", reducedMotion: "reduce", acceptDownloads: true }), p = await c.newPage(); p.setDefaultTimeout(9000);
    p.req = []; p.user = person(o.meta); p.srv = o.srv || 404; p.docs = o.docs || 200;
    p.on("pageerror", e => out.err.push(String(e.message).slice(0, 140)));
    await p.route(u => /^https?:/.test(u.protocol), r => {
      const q = r.request(), u = new URL(q.url()), m = q.method(), H = { "access-control-allow-origin": "*", "access-control-allow-headers": "*", "access-control-allow-methods": "*" }, send = (d, s = 200) => r.fulfill({ status: s, headers: H, contentType: "application/json", body: typeof d === "string" ? d : JSON.stringify(d) });
      if (m === "OPTIONS") return r.fulfill({ status: 204, headers: H });
      if (/supabase\.co$/.test(u.hostname)) {
        let body = null; try { body = q.postDataJSON() } catch (_) {} const a = u.pathname.replace(/^\/(auth|functions|rest)\/v1\//, ""); p.req.push({ a: m + " " + a + u.search, body, auth: q.headers().authorization || "" });
        if (a === "signup") { p.user = person(body.data); return send({ access_token: "a.JETON.b", refresh_token: "YENILEME", expires_in: 3600, user: p.user }); }
        if (a === "token") return send({ access_token: "a.JETON.b", refresh_token: "YENILEME", expires_in: 3600, user: p.user });
        if (a === "user") { if (m === "PUT") p.user = person({ ...p.user.user_metadata, ...body.data }); return send(p.user); }
        if (a === "skorhane-account") return p.srv === 200 ? send(body.action === "status" ? { ok: true, v: 1 } : body.action === "export" ? { ok: true, data: { yapayZeka: { sohbetler: [{ baslik: "Süper Lig" }] } } } : { ok: true, deleted: true }) : p.srv === "yarim" && body.action === "status" ? send({ ok: true }) : send({ ok: false, error: p.srv === "oturum" ? "Oturum geçersiz ya da süresi dolmuş." : "yok" }, p.srv === "yarim" ? 502 : 404);
        if (a === "skorhane-ai-plus") return send(body.action === "session" ? { session_token: AI, expires_at: 4e9 } : body.action === "chat" ? { ok: true, conversation_id: "c", reply: "Galatasaray lider.", cards: [], followups: [], sources: [] } : { ok: true, conversations: [], messages: [], preferences: {} });
        return send({});
      }
      if (u.pathname === "/yasal/belgeler.json") return p.docs === 200 ? send(DOCS) : send({}, p.docs);
      return /workers\.dev$/.test(u.hostname) ? send({}) : r.abort();
    });
    await p.addInitScript(([th, lang, ls]) => { try { if (performance.navigation.type === 1) return; /* yeniden yüklemede depo olduğu gibi kalır */ localStorage.setItem("canliskor.theme", th); localStorage.setItem("canliskor.language", lang); for (const k in ls) localStorage.setItem(k, typeof ls[k] === "string" ? ls[k] : JSON.stringify(ls[k])); } catch (_) {} }, [o.th || "dark", o.lang || "tr", { ...(o.guest === false ? {} : { "skorhane.guest.v1": "1" }), ...(o.ls || {}) }]);
    await p.goto("file://" + file, { waitUntil: "domcontentloaded" }); await p.waitForFunction(() => window.SKLEGAL && typeof SKAUTH === "object" && window.__SKORHANE_READY__);
    await p.evaluate(() => { const s = document.getElementById("splash"); if (s) s.remove(); });
    if (o.font) await p.addStyleTag({ content: '*{font-family:"DejaVu Sans"!important}' });
    return p;
  };
  const upto = (p, f, a) => p.waitForFunction(f, a, { timeout: 8000 }).then(() => true, () => false), txt = (p, s) => p.evaluate(s => (document.querySelector(s) || {}).innerText || "", s), wait = ms => new Promise(r => setTimeout(r, ms));
  const shown = (p, id) => upto(p, n => SKLEGAL.isOpen() && document.querySelector("#hkS1") && document.querySelector("#hkTitle").textContent === n, id), closed = p => upto(p, () => !SKLEGAL.isOpen()), calls = (p, re) => p.req.filter(r => re.test(r.a));
  const legal = p => p.evaluate(() => JSON.parse(localStorage.getItem("skorhane.legal.v1") || "{}"));
  const defects = (p, sel) => p.evaluate(sel => {
    const root = document.querySelector(sel), W = innerWidth, R = root.getBoundingClientRect(), bad = [], vis = e => { const r = e.getBoundingClientRect(); return r.width > 0 && r.height > 0 && getComputedStyle(e).visibility !== "hidden" };
    const lum = c => { const m = c.match(/[\d.]+/g).map(Number), f = v => { v /= 255; return v <= .03928 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4 }; return .2126 * f(m[0]) + .7152 * f(m[1]) + .0722 * f(m[2]) }, bg = e => { for (; e; e = e.parentElement) { const c = getComputedStyle(e).backgroundColor; if (/^rgb\(/.test(c)) return c } return "rgb(0,0,0)" };
    const w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT); let n;
    while ((n = w.nextNode())) { const t = n.nodeValue.trim(), e = n.parentElement; if (!t || !vis(e)) continue; const s = getComputedStyle(e); if (parseFloat(s.fontSize) < 11) bad.push("küçük yazı " + t.slice(0, 20)); if (/undefined|\bnull\b|NaN|\[object|\*\*|belge:|\{(eposta|ad)\}/.test(t)) bad.push("bozuk " + t.slice(0, 30)); if (/^rgb\(/.test(s.color) && !e.closest("button:disabled,.hk-bs [disabled]")) { const a = lum(s.color), z = lum(bg(e)), k = (Math.max(a, z) + .05) / (Math.min(a, z) + .05); if (k < 4.5) bad.push("karşıtlık " + k.toFixed(1) + " " + t.slice(0, 24)) } }
    for (const e of root.querySelectorAll("button,summary,input:not([type=checkbox]),a.hk-go,a.hk-b,label")) { if (!vis(e)) continue; const r = e.getBoundingClientRect(); if (r.height < 40 || r.width < 40) bad.push("dokunma " + Math.round(r.width) + "x" + Math.round(r.height) + " " + e.innerText.slice(0, 16)) }
    for (const e of root.querySelectorAll("*")) { const r = e.getBoundingClientRect(); if (r.width > 1 && r.height > 1 && !e.closest("svg") && !(e.closest("thead") && getComputedStyle(e.closest("thead")).position === "absolute") && (r.right > Math.min(W, R.right) + 1 || r.left < R.left - 1)) { bad.push("taşma " + e.tagName + " " + (e.innerText || "").slice(0, 24)); break } }
    if (document.documentElement.scrollWidth > W + 1 || root.scrollWidth > root.clientWidth + 1) bad.push("yatay kayma");
    return [...new Set(bad)].slice(0, 8);
  }, sel);
  const settings = async p => { await p.evaluate(() => openPage("settings")); await upto(p, () => document.querySelector('#shBody [data-hk-open="kvkk"]')); };

  // 1) Kayıt: kutu işaretsizdir, işaretlenmeden istek gitmez; belgeler giriş ekranının üstünde açılır, yazılanlar durur.
  const signup = async () => {
    const p = await open({ guest: false }), r = out.signup = {}; await p.waitForSelector("#skAuth.show");
    r.login = { box: await p.evaluate(() => document.querySelector("#hkOk").hidden), foot: await txt(p, "#hkFoot"), links: await p.evaluate(() => [...document.querySelectorAll("#hkFoot a")].map(a => a.dataset.hkOpen + " " + a.getAttribute("href"))) };
    await p.click('[data-skmode="signup"]'); r.box = await p.evaluate(() => { const c = document.querySelector("#hkTerms"); return { tick: c.checked, hidden: document.querySelector("#hkOk").hidden, boxes: document.querySelectorAll("#skAuth input[type=checkbox]").length, text: document.querySelector("#hkOk").innerText, size: document.querySelector("#hkOk label").getBoundingClientRect().height } });
    await p.fill("#skName", "Ayşe Yılmaz"); await p.fill("#skEmail", "ayse@example.com"); await p.fill("#skPass", "gizli123"); await p.click("#skSubmit"); r.stopped = { msg: await txt(p, "#skMsg"), sent: calls(p, /signup/).length, focus: await p.evaluate(() => document.activeElement.id) };
    await p.click('#hkOk a[data-hk-open="sozlesme"]'); r.doc = await shown(p, "Kullanıcı Sözleşmesi"); r.above = await p.evaluate(() => !!document.elementFromPoint(180, 400).closest("#hkLayer")); r.untouched = await p.evaluate(() => document.querySelector("#hkTerms").checked);
    await p.goBack().catch(() => {}); await closed(p); const same = () => p.evaluate(() => [document.querySelector("#skAuth").classList.contains("show"), document.querySelector("#skName").value, document.querySelector("#skEmail").value, document.querySelector("#skPass").value, !document.querySelector("#hkOk").hidden]); r.kept = await same();
    await p.click('#hkOk a[data-hk-open="kvkk"]'); await shown(p, "KVKK Aydınlatma Metni"); await p.keyboard.press("Escape"); await closed(p); r.keptEsc = await same();
    await p.click('[data-skmode="login"]'); await p.click('[data-skmode="signup"]'); await p.check("#hkTerms"); await p.click("#skSubmit"); await upto(p, () => !document.querySelector("#skAuth").classList.contains("show"));
    const s = calls(p, /signup/)[0]; r.sent = s && { keys: Object.keys(s.body.data), legal: s.body.data.legal, n: calls(p, /signup/).length }; r.local = (await legal(p)).seen; await p.evaluate(() => SKLEGAL.check(1)); await wait(150); r.note = await p.evaluate(() => !!document.querySelector("#hkNote")); await p.context().close();
    const g = await open({ guest: false }); await g.waitForSelector("#skAuth.show"); await g.click("#skGuest"); await upto(g, () => !document.querySelector("#skAuth").classList.contains("show")); r.guest = (await legal(g)).seen; r.guestCalls = calls(g, /user|signup/).length; await g.context().close();
  };
  // 2) Eski üye: giriş engellenmez; bir kez, kapatılabilir haber. "Tamam" sürümü hesabın üst verisine yazar.
  const member = async () => {
    const p = await open({ guest: false, meta: { fav_team: "Galatasaray" } }), r = out.member = {}; await p.waitForSelector("#skAuth.show"); await p.fill("#skEmail", "kisi@example.com"); await p.fill("#skPass", "gizli123"); await p.click("#skSubmit"); r.in = await upto(p, () => !document.querySelector("#skAuth").classList.contains("show"));
    r.note = await upto(p, () => document.querySelector("#hkNote")); r.text = await txt(p, "#hkNote"); r.bad = await defects(p, "#hkNote"); r.usable = await p.evaluate(() => !document.elementFromPoint(180, 300).closest("#hkNote"));
    await p.click('#hkNote [data-k="read"]'); r.read = await shown(p, "Kullanıcı Sözleşmesi"); await p.evaluate(() => SKLEGAL.back()); await p.click('#hkNote [data-k="ok"]'); await upto(p, () => !document.querySelector("#hkNote")); for (let i = 0; i < 40 && !calls(p, /^PUT user/).length; i++) await wait(50);
    const w = calls(p, /^PUT user/); r.put = w.map(x => Object.keys(x.body.data)); r.stamp = w[0] && w[0].body.data.legal; r.fav = p.user.user_metadata.fav_team;
    await p.reload({ waitUntil: "domcontentloaded" }); await p.waitForFunction(() => window.SKLEGAL && window.__SKORHANE_READY__); await p.evaluate(() => SKLEGAL.check(1)); await wait(200); r.again = await p.evaluate(() => !!document.querySelector("#hkNote")); await p.context().close();
    const o = await open({ ls: { "skorhane.legal.v1": { seen: { ...SEEN, terms: "0.9" } } } }); await o.evaluate(() => SKLEGAL.check(1)); await upto(o, () => document.querySelector("#hkNote")); r.updated = (await txt(o, "#hkNote")).split("\n")[0]; await o.context().close();
    const e = await open({ th: "light", w: 320, lang: "en", font: 1 }); await e.evaluate(() => SKLEGAL.check(1)); await upto(e, () => document.querySelector("#hkNote")); r.en = { text: await txt(e, "#hkNote"), bad: await defects(e, "#hkNote") }; await e.context().close();
  };
  // 3) Belgeler: Ayarlar'dan açılır; metin web sayfasıyla aynıdır; her tema, genişlik ve geniş yazı tipinde kusursuzdur.
  const docs = async () => {
    const d = out.docs = { text: {}, bad: {} }, flat = s => s.replace(/\s+/g, "");
    for (const [w, th, lang, font] of [[360, "dark", "tr"], [360, "light", "en", 1], [430, "light", "tr", 1], [320, "dark", "en", 1], [820, "dark", "tr"]]) {
      const p = await open({ w, th, lang, font, ls: seen }), key = w + th + lang; await settings(p); if (!d.rows) d.rows = await p.evaluate(() => [...document.querySelectorAll("#shBody [data-hk-open]")].map(e => [e.dataset.hkOpen, Math.round(e.getBoundingClientRect().height)]));
      for (const id of IDS) {
        await p.evaluate(id => SKLEGAL.open(id), id); await shown(p, J.belgeler[id][lang].ad); d.bad[key + " " + id] = await defects(p, "#hkLayer"); if (font) continue;
        d.text[id + "-" + lang] = await p.evaluate(() => ({ head: document.querySelector(".hk-lead").innerText, sec: [...document.querySelectorAll("#hkIn .hk-s")].map(s => s.textContent) }));
      }
      await p.context().close();
    }
    const p = await open({ lang: "en", ls: seen }); d.en = []; for (const id of IDS) { await p.evaluate(id => SKLEGAL.open(id), id); await shown(p, J.belgeler[id].en.ad); d.text[id + "-en"] = await p.evaluate(() => ({ head: document.querySelector(".hk-lead").innerText, sec: [...document.querySelectorAll("#hkIn .hk-s")].map(s => s.textContent) })); d.en.push(...await p.evaluate(() => document.querySelector("#hkLayer").innerText.match(/\S*[çğıöşüÇĞİÖŞÜ]\S*/g) || [])); }
    d.en = [...new Set(d.en)]; await p.context().close();
    // Web sayfasındaki bölümler (aynı JSON'dan): boşluklar dışında harfi harfine aynı
    const w = await (await b.newContext({ javaScriptEnabled: false })).newPage(); d.same = {};
    for (const id of IDS) for (const l of ["tr", "en"]) { await w.setContent(fs.readFileSync(path.join(site, J.belgeler[id].yol + "-" + l + ".html"), "utf8")); const s = await w.$$eval("main section", L => L.map(x => x.textContent)), a = d.text[id + "-" + l]; d.same[id + "-" + l] = [s.length, a.sec.length, s.every((x, i) => flat(x) === flat(a.sec[i] || ""))]; }
    for (const k in d.text) d.text[k] = { head: d.text[k].head, n: d.text[k].sec.length, chars: d.text[k].sec.join("").length };
  };
  // 4) Gezinme: belge içi bağlantı, geri, kaydırma yeri, içindekiler; metin yüklenemezse dürüst ileti ve yeniden deneme
  const nav = async () => {
    const p = await open({ ls: seen }), r = out.nav = {}; await settings(p); await p.click('#shBody [data-hk-open="gizlilik"]'); r.open = await shown(p, "Gizlilik Politikası"); r.focus = await p.evaluate(() => document.activeElement.id);
    await p.addStyleTag({ content: "#hkLayer .hk-s{scroll-margin:0!important}" }); /* eski tarayıcılar bu boşluğu dış kaydırma kutusuna uygulamıyor */ await p.click("#hkToc summary"); await p.click('#hkToc [data-hk-to="6"]'); r.jump = await upto(p, () => { const t = document.querySelector("#hkS6").getBoundingClientRect().top; return t >= 40 && t < 140 }); await p.evaluate(() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(() => requestAnimationFrame(r))))); r.jump = r.jump && await p.evaluate(() => { const t = document.querySelector("#hkS6").getBoundingClientRect().top; return t >= 40 && t < 140 || t }); const y = await p.evaluate(() => document.querySelector("#hkLayer").scrollTop);
    await p.evaluate(() => document.querySelector('#hkIn section a[data-hk-open="silme"]').click()); r.inner = await shown(p, "Hesap ve Veri Silme"); r.innerTop = await p.evaluate(() => document.querySelector("#hkLayer").scrollTop); await p.goBack().catch(() => {}); r.backDoc = await shown(p, "Gizlilik Politikası"); r.sameSpot = Math.abs(await p.evaluate(() => document.querySelector("#hkLayer").scrollTop) - y) < 3;
    await p.click("#hkBack"); await closed(p); r.settings = await p.evaluate(() => [!!document.querySelector('#shBody [data-hk-open="kvkk"]'), document.activeElement.dataset.hkOpen || ""]); await p.context().close();
    const q = await open({ ls: seen, docs: 503 }); await q.evaluate(() => SKLEGAL.open("kvkk")); await upto(q, () => document.querySelector('#hkIn [data-hk="retry"]')); r.fail = await txt(q, "#hkIn"); q.docs = 200; await q.click('#hkIn [data-hk="retry"]'); r.retry = await shown(q, "KVKK Aydınlatma Metni"); await q.context().close();
  };
  // 5) Hesap ve verilerim
  const AIKEY = { "skorhane.ai.session.v1": AI }, acc = async (o, f) => { const p = await open({ guest: false, ...o, ls: { ...seen, "skorhane.usage.v1": { seconds: 900, days: {} }, "sk_match_cache": { a: 1 }, ...logged({ legal: SEEN }), ...(o.ls || {}) } }); await p.evaluate(() => SKLEGAL.open("hesap")); await upto(p, () => /Hesabımı sil|Delete my account/.test(document.querySelector("#hkIn").innerText)); await upto(p, () => !document.querySelector("#hkIn .hk-sk")); const r = await f(p); await p.context().close(); return r; };
  const btn = (p, k) => p.evaluate(k => { const e = document.querySelector('#hkIn [data-hk="' + k + '"]'); return !!e }, k);
  const account = async () => {
    const r = out.account = {};
    r.off = await acc({ ls: AIKEY }, async p => ({ del: await btn(p, "del"), ai: await btn(p, "ai"), mails: await p.evaluate(() => [...document.querySelectorAll('#hkIn a.hk-b[href^="mailto:"]')].map(a => decodeURIComponent(a.getAttribute("href")))), bad: await defects(p, "#hkLayer") }));
    r.del = await acc({ srv: 200, ls: AIKEY }, async p => {
      const o = { title: await txt(p, "#hkIn section h2"), bad: await defects(p, "#hkLayer") }; await p.click('#hkIn [data-hk="del"]'); o.locked = await p.evaluate(() => document.querySelector("#hkDel").disabled); o.badSure = await defects(p, "#hkLayer");
      await p.evaluate(() => SKLEGAL.back()); o.cancel = [await btn(p, "del"), await p.evaluate(() => SKLEGAL.isOpen())]; await p.click('#hkIn [data-hk="del"]'); await p.check("#hkSure"); await p.click("#hkDel"); await upto(p, () => /Hesabın silindi/.test(document.querySelector("#hkIn").innerText));
      const d = calls(p, /skorhane-account/).filter(x => x.body.action === "delete"); o.sent = d.map(x => [x.body.confirm, x.body.session_token === AI, x.auth, Object.keys(x.body).sort().join()]); o.text = await txt(p, "#hkIn"); o.left = await p.evaluate(() => Object.keys(localStorage).filter(k => !/^sk:shell/.test(k)).filter(k => /auth|ai\.|legal|usage|fav|cache|theme/i.test(k) && localStorage.getItem(k) !== "0")); o.logout = calls(p, /logout/).length;
      await p.click('#hkIn [data-hk="leave"]'); await p.waitForFunction(() => window.SKLEGAL && !SKLEGAL.isOpen() && window.__SKORHANE_READY__); await p.waitForSelector("#skAuth.show"); o.login = true; return o;
    });
    r.half = await acc({ srv: "yarim" }, async p => { await p.click('#hkIn [data-hk="del"]'); await p.check("#hkSure"); await p.click("#hkDel"); await upto(p, () => document.querySelector("#hkIn p.no")); return { msg: await txt(p, "#hkIn p.no"), still: await p.evaluate(() => !!SKAUTH.account() && !!localStorage.getItem("skorhane.usage.v1")) }; });
    r.file = await acc({ srv: 200, ls: AIKEY }, async p => { const [dl] = await Promise.all([p.waitForEvent("download"), p.click('#hkIn [data-hk="file"]')]), t = fs.readFileSync(await dl.path(), "utf8"), j = JSON.parse(t); return { name: dl.suggestedFilename(), keys: Object.keys(j), mail: j.hesap.email, chats: j.sunucu.yapayZeka.sohbetler.length, device: Object.keys(j.cihaz), secret: /JETON|YENILEME|\.imza/.test(t), msg: await txt(p, "#hkIn p.ok") }; });
    r.ai = await acc({ srv: 200, ls: AIKEY }, async p => { await p.click('#hkIn [data-hk="ai"]'); await p.click('#hkIn [data-hk="aiDo"]'); await upto(p, () => document.querySelector("#hkIn p.ok")); return { msg: await txt(p, "#hkIn p.ok"), key: await p.evaluate(() => localStorage.getItem("skorhane.ai.session.v1")), sent: calls(p, /skorhane-account/).filter(x => x.body.action === "ai-delete").map(x => x.body.confirm), still: await p.evaluate(() => !!SKAUTH.account()) }; });
    const g = await open({ ls: { ...seen, "skorhane.usage.v1": { seconds: 900, days: {} } } }); await g.evaluate(() => SKLEGAL.open("hesap")); await upto(g, () => document.querySelector('#hkIn [data-hk="dev"]')); r.guest = { login: await btn(g, "login"), del: await btn(g, "del") }; await g.click('#hkIn [data-hk="dev"]'); await g.click('#hkIn [data-hk="devDo"]'); await upto(g, () => /silindi/.test(document.querySelector("#hkIn").innerText)); r.guest.left = await g.evaluate(() => Object.keys(localStorage).filter(k => !/^sk:shell/.test(k) && localStorage.getItem(k) !== "0")); await g.context().close();
    const e = await open({ lang: "en", th: "light", w: 430, font: 1, srv: 200, guest: false, meta: { full_name: "Sam" }, ls: { ...seen, ...logged({ full_name: "Sam", legal: SEEN }), ...AIKEY } }); await e.evaluate(() => SKLEGAL.open("hesap")); await upto(e, () => document.querySelector('#hkIn [data-hk="del"]')); for (const k of ["ai", "del"]) await e.evaluate(k => document.querySelector('#hkIn [data-hk="' + k + '"]').click(), k); r.en = { bad: await defects(e, "#hkLayer"), tr: await e.evaluate(() => document.querySelector("#hkLayer").innerText.match(/\S*[çğıöşüÇĞİÖŞÜ]\S*/g)) }; await e.context().close();
  };
  // 6) SkorHane AI: ilk sorudan önce bir kez bilgi satırı
  const ai = async () => {
    const p = await open({ ls: { "skorhane.legal.v1": { seen: SEEN } } }), r = out.ai = {}; await p.evaluate(() => SkorHaneAIClient.open()); await upto(p, () => document.querySelector("#hkAi") && !document.querySelector("#skAiOverlay").hidden); r.text = await txt(p, "#hkAi"); r.bad = await defects(p, "#hkAi");
    await p.click('#hkAi [data-k="read"]'); r.doc = await shown(p, "Gizlilik Politikası"); await p.keyboard.press("Escape"); await closed(p); r.still = await p.evaluate(() => !document.querySelector("#skAiOverlay").hidden);
    await p.evaluate(() => SkorHaneAIClient.send("Lider kim?")); await upto(p, () => !document.querySelector("#hkAi")); r.gone = await p.evaluate(() => !document.querySelector("#hkAi")); r.saved = (await legal(p)).ai; await p.reload({ waitUntil: "domcontentloaded" }); await p.waitForFunction(() => window.SKLEGAL && window.SkorHaneAIClient); await p.evaluate(() => SkorHaneAIClient.open()); await wait(250); r.again = await p.evaluate(() => !!document.querySelector("#hkAi")); await p.context().close();
    const e = await open({ th: "light", w: 320, lang: "en", font: 1 }); await e.evaluate(() => SkorHaneAIClient.open()); await upto(e, () => document.querySelector("#hkAi") && !document.querySelector("#skAiOverlay").hidden); r.en = { text: await txt(e, "#hkAi"), bad: await defects(e, "#hkAi") }; await e.context().close();
  };
  // 7) Giriş ekranı, İngilizce ve dar ekran
  const auth = async () => {
    const r = out.auth = {}; for (const [w, th, lang, font] of [[360, "dark", "tr"], [320, "light", "en", 1], [430, "dark", "en"]]) { const p = await open({ guest: false, w, th, lang, font }); await p.waitForSelector("#skAuth.show"); await p.click('[data-skmode="signup"]'); r[w + lang] = { bad: await defects(p, "#hkOk"), foot: await defects(p, "#hkFoot"), side: await p.evaluate(() => document.documentElement.scrollWidth - innerWidth), tr: null }; if (lang === "en") { await p.fill("#skName", "Sam Lee"); await p.fill("#skEmail", "sam@example.com"); await p.fill("#skPass", "secret1"); await p.click("#skSubmit"); await wait(120); r[w + lang].msg = await txt(p, "#skMsg"); r[w + lang].all = await p.evaluate(() => { const a = document.querySelector("#skAuth"), t = a.innerText + " " + [...a.querySelectorAll("[placeholder]")].map(e => e.placeholder).join(" ") + " " + a.getAttribute("aria-label"); return [/SkorHane/.test(t), t.match(/\S*[çğıöşüÇĞİÖŞÜ]\S*|\b(veya|ornek|Kay|Hesap|devam)\b/g)] }); await p.evaluate(() => applyLanguage("tr")); await upto(p, () => /Kayıt ol/.test(document.querySelector("#skAuth").innerText)); r[w + lang].tr = await p.evaluate(() => /Create account|Sign up|Password|User Agreement/.test(document.querySelector("#skAuth").innerText)) || null; } await p.context().close(); }
  };
  // 8) Web sayfaları: telefon, tablet ve masaüstünde taşma, küçük yazı ve soluk renk yok
  const web = async () => {
    const r = out.web = {}; for (const [w, th] of [[360, "dark"], [360, "light"], [820, "light"], [1280, "dark"]]) { const c = await b.newContext({ viewport: { width: w, height: 800 }, isMobile: w < 600, colorScheme: th }), p = await c.newPage(); let html = ""; await p.route("**/*", x => x.request().url() === "https://site.test/x" ? x.fulfill({ contentType: "text/html; charset=utf-8", body: html }) : x.abort());
      for (const id of IDS) for (const l of w === 360 ? ["tr", "en"] : ["tr"]) { html = fs.readFileSync(path.join(site, J.belgeler[id].yol + "-" + l + ".html"), "utf8"); await p.goto("https://site.test/x"); const k = id + "-" + l + " " + w + th; r[k] = await defects(p, "main"); if (l === "en") r[k].push(...(await p.evaluate(() => document.body.innerText.match(/\S*[çğıöşüÇĞİÖŞÜ]\S*/g) || [])).filter(x => !/^(Türkçe|Türkiye[.,]?|5\/2-ç\))$/.test(x)).slice(0, 5).map(x => "Türkçe " + x)); if (w === 360 && th === "dark") { await p.click("main .hk-i summary"); await p.click('main .hk-i a[href="#b3"]'); const top = await p.evaluate(() => document.querySelector("#b3").getBoundingClientRect().top); if (top < 60 || top > 220) r[k].push("içindekiler " + top); } }
      await c.close(); }
  };
  const only = process.argv[4]; for (const [k, f] of Object.entries({ signup, member, docs, nav, account, ai, auth, web })) if (!only || only.split(",").includes(k)) { const t = Date.now(); await f(); process.stderr.write(k + " " + (Date.now() - t) + " ms\n"); }
  console.log(JSON.stringify(out)); await b.close(); process.exit(0);
})().catch(e => { console.error(e); process.exit(1); });
