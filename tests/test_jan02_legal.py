"""Yasal belgeler (2 Ocak 2027): KVKK Aydınlatma Metni, Gizlilik Politikası, Kullanıcı Sözleşmesi, Hesap ve Veri Silme.
Tek metin kaynağı public/yasal/belgeler.json; uygulama ve web sitesi aynı dosyayı gösterir. Kayıt onayı, hesap silme ve veri indirme.
Masaüstü Chromium, telefon boyutu taklidi (gerçek Android cihaz testi değildir)."""
import datetime
import json
import re
import tempfile
import unittest
from pathlib import Path

from test_dec26_player_screen import PAGE, ROOT, WORKER, has_playwright, run

DATA = json.loads((ROOT / "public/yasal/belgeler.json").read_text(encoding="utf-8"))
HTML = PAGE.read_text(encoding="utf-8")
SITE = WORKER.read_text(encoding="utf-8")
IDS = ("sozlesme", "kvkk", "gizlilik", "silme")
PATHS = {"sozlesme": "kullanici-sozlesmesi", "kvkk": "kvkk", "gizlilik": "gizlilik", "silme": "hesap-silme"}
TMP = tempfile.TemporaryDirectory(prefix="yasal-")
IDENTITY = ("unvan", "adres", "telefon", "kep", "mersis", "verbis", "temsilci")


def words(x):
    if isinstance(x, str):
        yield x
    elif isinstance(x, list):
        for i in x:
            yield from words(i)
    elif isinstance(x, dict):
        for i in x.values():
            yield from words(i)


def shape(x):
    return "s" if isinstance(x, str) else [shape(i) for i in x] if isinstance(x, list) else {k: shape(v) for k, v in x.items()} if isinstance(x, dict) else x


def text(doc, lang):
    d = DATA["belgeler"][doc][lang]
    return "\n".join([d["ad"], d["oz"], *(t for s in d["bolum"] for t in (s["b"], *words(s["i"])))])


def site():
    if not hasattr(site, "r"):
        site.r = run("legal_site.mjs", WORKER, TMP.name)
    return site.r


class LegalTextTests(unittest.TestCase):
    def test_both_languages_are_complete(self):
        """Dört belge, iki dilde aynı yapıda; boş yazı yok; sürüm ve yürürlük tarihi geçerli."""
        self.assertEqual(tuple(DATA["belgeler"]), IDS)
        for doc in IDS:
            d = DATA["belgeler"][doc]
            self.assertEqual(d["yol"], PATHS[doc])
            self.assertRegex(d["surum"], r"^\d+\.\d+$")
            datetime.date.fromisoformat(d["tarih"])
            self.assertEqual(shape(d["tr"]["bolum"]), shape(d["en"]["bolum"]), doc)
            self.assertGreaterEqual(len(d["tr"]["bolum"]), 7)
            for lang in ("tr", "en"):
                for t in words(d[lang]):
                    self.assertTrue(t.strip(), (doc, lang))
                    for ref in re.findall(r"\(belge:(\w+)\)", t):
                        self.assertIn(ref, IDS)
        tr = re.compile(r"[çğışöüÇĞİŞÖÜ]")
        left = {w for doc in IDS for w in re.findall(r"\S+", text(doc, "en")) if tr.search(w) and not re.fullmatch(r"Türkiye[.,’s]*|5/2-ç\)?[,;]?", w)}
        self.assertEqual(left, set(), "İngilizce metinde Türkçe kalmamalı")

    def test_controller_identity_is_never_invented(self):
        """Veri sorumlusunun bilinmeyen bilgileri tek yerde boş durur ve hiçbir sayfada görünmez; metinlerde uydurma numara ya da yer tutucu yoktur."""
        k = DATA["kimlik"]
        self.assertEqual((k["ad"], k["eposta"]), ("SkorHane", "info@skorhane.com"))
        self.assertLessEqual(set(IDENTITY), set(k))
        site()
        for doc in IDS:
            for lang in ("tr", "en"):
                t, page = text(doc, lang), Path(TMP.name, f"{PATHS[doc]}-{lang}.html").read_text(encoding="utf-8")
                self.assertNotRegex(t, r"(?i)\bTODO\b|XXX|lorem|\.{4,}|_{3,}|\[(?:unvan|adres|şirket|company|address)")
                self.assertNotRegex(t, r"\d{10,}")
                for f in IDENTITY:
                    label = f"<dt>{DATA['etiket'][lang][f]}</dt>"
                    self.assertEqual(label in page, bool(k[f]) and '<dl class="kv">' in page, (doc, lang, f))

    def test_kvkk_notice_has_the_legally_required_parts(self):
        """6698 m.10 ve Aydınlatma Tebliği: sorumlu, amaç, hukuki sebep, aktarım, toplama yöntemi, haklar, başvuru yolu; açık rıza istenmez."""
        t = text("kvkk", "tr")
        for part in ("Veri sorumlusu", "Amaç", "Hukuki sebep", "aktar", "Yurt dışına aktarım", "yöntem", "11. madde", "Başvuru", "30 gün", "60 gün", "m. 5/2"):
            self.assertIn(part, t)
        self.assertNotRegex(t, r"kabul ediyorum|onaylıyorum")
        e = text("sozlesme", "tr")
        for part in ("bahis", "18 yaş", "Fikrî haklar", "Sorumluluk", "SkorHane AI", "Türkiye Cumhuriyeti hukuku"):
            self.assertRegex(e, re.compile(part, re.I))

    def test_retention_periods_match_the_cleanup_job(self):
        """Metindeki süreler, saklama süresi göçündeki sürelerle aynıdır (günlük iş en çok bir gün gecikebilir)."""
        sql = next((ROOT / "supabase/migrations").glob("*veri_saklama_sureleri.sql")).read_text(encoding="utf-8")
        days = {t: {int(x) for x in re.findall(rf"from {t} where \w+ < now\(\) - interval '(\d+) days'", sql)} for t in ("sk_ai_conversations", "sk_ai_preferences", "sk_ai_rate_limits", "sk_game_rooms")}
        self.assertEqual(days, {"sk_ai_conversations": {180}, "sk_ai_preferences": {180}, "sk_ai_rate_limits": {2}, "sk_game_rooms": {30}})
        p, done = text("gizlilik", "tr") + text("silme", "tr"), "UYGULANMADI" not in sql
        for part in ("180 gün kullanılmayanlar günlük temizlikte silinir", "En çok 3 gün", "son hareketten en geç 31 gün"):
            (self.assertIn if done else self.assertNotIn)(part, p)  # iş devreye alınmadan metin kendiliğinden silme sözü vermez
        self.assertNotRegex(re.sub(r"--.*", "", sql), r"(?i)\b(drop|truncate|alter)\b")

    def test_menu_names_in_the_texts_exist_in_the_app(self):
        for name in ("Hesap ve verilerim", "Yapay zekâ sohbetlerimi sil", "Verilerimi indir", "Bu cihazdaki verileri sil", "Hesabımı sil", "Önbelleği temizle", "Geçmişi temizle", "Profili düzenle"):
            self.assertIn(name, text("silme", "tr") + text("gizlilik", "tr"))
            self.assertIn(name, HTML)
        for name in ("Account and my data", "Delete data on this device", "Download my data", "Delete my AI conversations", "Delete my account"):
            self.assertIn(name, text("silme", "en") + text("gizlilik", "en"))
            self.assertIn(name, HTML)

    def test_single_source_and_same_versions(self):
        """Uygulamadaki adres, ad ve sürüm listesi kaynakla aynı; belge metni ne index.html'de ne Worker'da yinelenir."""
        listed = re.search(r"const HK_D=\{[^\n]*\n(.*?)\};", HTML, re.S).group(1)
        rows = re.findall(r"(\w+):\['([\w-]+)','([^']+)','([^']+)','([\d.]+)'\]", listed)
        self.assertEqual({r[0]: r[1:] for r in rows}, {d: (PATHS[d], DATA["belgeler"][d]["tr"]["ad"], DATA["belgeler"][d]["en"]["ad"], DATA["belgeler"][d]["surum"]) for d in IDS})
        for doc in IDS:
            for lang in ("tr", "en"):
                long = [t for s in DATA["belgeler"][doc][lang]["bolum"] for t in words(s["i"]) if len(t) > 90]
                self.assertGreater(len(long), 2)
                for t in long:
                    self.assertNotIn(t, HTML)
                    self.assertNotIn(t, SITE)
        self.assertRegex((ROOT / "public/_headers").read_text(encoding="utf-8"), r"/yasal/\*\n\s+Cache-Control: public, max-age=3600\n\s+Access-Control-Allow-Origin: \*")
        self.assertNotIn("Set-Cookie", SITE)
        self.assertNotIn("document.cookie", HTML)  # Gizlilik Politikası: SkorHane çerez yerleştirmez

    def test_contact_address_is_the_same_everywhere(self):
        """Adres değişirse belgeler.json, uygulama, web sitesi ve hesap işlevi birlikte değişmelidir."""
        fn = (ROOT / "supabase/functions/skorhane-account/index.ts").read_text(encoding="utf-8")
        for name, src in (("uygulama", HTML), ("site", SITE), ("işlev", fn)):
            self.assertEqual(set(re.findall(r"info@[\w.-]+\w", src)), {DATA["kimlik"]["eposta"]}, name)

    def test_hooks_are_in_place(self):
        for hook in ("data:{full_name:name,...(window.SKLEGAL?{legal:window.SKLEGAL.stamp('signup')}:{})}", "window.SKLEGAL.aiSent()", "SKLEGAL.adult()", "SKLEGAL.card()", "SKLEGAL.link()"):
            self.assertEqual(HTML.count(hook), 1, hook)
        self.assertEqual((SITE.count("// LEGAL-BEGIN"), SITE.count("// LEGAL-END")), (1, 1))


class LegalSiteTests(unittest.TestCase):
    def test_pages_in_both_languages(self):
        r = site()
        for doc, p in PATHS.items():
            for lang in ("tr", "en"):
                s, url = r["pages"][f"{p}-{lang}"], "https://site.test/" + p
                self.assertEqual((s["status"], s["type"], s["cc"], s["lang"], s["noindex"], s["bad"]), (200, "text/html; charset=utf-8", "public, max-age=3600", lang, False, False))
                self.assertTrue(s["title"].startswith(DATA["belgeler"][doc][lang]["ad"]))
                self.assertEqual(s["canon"], url + ("?dil=en" if lang == "en" else ""))
                self.assertEqual(s["alt"], [f"tr {url}", f"en {url}?dil=en"])
                self.assertEqual(s["switchTo"], "/" + p + ("" if lang == "en" else "?dil=en"))
                self.assertEqual(s["footer"], [x + ("?dil=en" if lang == "en" else "") for x in ("/kvkk", "/gizlilik", "/kullanici-sozlesmesi", "/hesap-silme")])

    def test_linked_from_other_pages_and_sitemap(self):
        r = site()
        self.assertEqual((r["otherFooter"], r["otherCss"], r["sitemap"], r["extra"], r["net"]), ([True] * 5, False, [True] * 4, 404, 0))

    def test_unreadable_source_gives_an_honest_answer(self):
        self.assertEqual(site()["broken"], {"status": 503, "cc": "no-store", "mail": True})


class LegalAccountFunctionTests(unittest.TestCase):
    """supabase/functions/skorhane-account: sahte Auth ve veritabanıyla."""
    @classmethod
    def setUpClass(cls):
        cls.r = run("legal_account.mjs")

    def test_status_and_bad_requests(self):
        r = self.r
        self.assertEqual((r["status"], r["preflight"], r["unset"]), ([200, True, 0, "*", "no-store"], 204, [503, "NOT_CONFIGURED"]))
        self.assertEqual([x[0] for x in r["bad"]], [405, 400, 400, 400, 400, 400, 401, 413])
        self.assertTrue(r["badLeft"], "Onaysız ya da bozuk istek hiçbir satırı silmez")

    def test_export_contains_only_own_data(self):
        r = self.r
        self.assertFalse(r["export"]["rival"], "Rakibin adı, başkasının sohbeti ve servis anahtarı dosyada olmaz")
        self.assertEqual([x["rol"] for x in r["export"]["data"]["oyunOdalari"]], ["kuran", "katılan"])
        self.assertEqual(len(r["export"]["data"]["yapayZeka"]["sohbetler"][0]["iletiler"]), 2)
        self.assertEqual((r["exportGuest"], r["exportExpired"][:2], r["pages"]), (["yapayZeka"], [401, "NO_SESSION"], [2300, 3]))

    def test_ai_deletion_needs_a_signed_session(self):
        r = self.r
        self.assertEqual(r["forged"], [[401, "NO_AI_SESSION", 0]] * 6)
        self.assertEqual((r["aiDelete"]["s"], r["aiDelete"]["other"], r["aiDelete"]["left"]["users"], r["aiDelete"]["left"]["sk_ai_messages"]), (200, "c2", 2, 1))

    def test_account_deletion_removes_only_the_caller(self):
        r, d = self.r, self.r["del"]
        self.assertEqual((d["s"], d["deleted"], d["ai"], len(d["users"]), d["rooms"]), (200, True, True, 1, ["CCC"]))
        self.assertTrue(d["last"].startswith("DELETE /auth/v1/admin/users/aaaaaaaa"), "Hesap en son silinir")
        self.assertTrue(d["key"])
        self.assertEqual((r["again"], r["noUser"][:2], r["noAi"]), ([401, "NO_SESSION"], [401, "NO_SESSION"], [200, False, 2, 1]))
        for status, code, kept, log in r["broken"]:
            self.assertEqual((status, code, kept), (502, "SERVER_ERROR", True), log)
        self.assertFalse(r["leak"])
        self.assertRegex(r["exportExpired"][2], "(?i)oturum")  # uygulama bu sözcüğe göre "yeniden giriş yap" der

    def test_new_style_secret_key(self):
        self.assertEqual((self.r["opaque"]["s"], self.r["opaque"]["ai"]), (200, True))
        self.assertEqual(self.r["opaque"]["auth"], ["Bearer a.aaaaaaaa-1111-4111-8111-111111111111.b", "-"])


@unittest.skipUnless(has_playwright(), "playwright gerekli")
class LegalAppTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        site()
        cls.r = run("legal_app.js", PAGE, TMP.name, playwright=True, timeout=170)

    def test_no_script_error(self):
        self.assertEqual(self.r["err"], [])

    def test_registration_needs_the_unticked_box(self):
        s = self.r["signup"]
        self.assertEqual((s["login"]["box"], s["box"]["tick"], s["box"]["hidden"], s["box"]["boxes"]), (True, False, False, 1))
        self.assertIn("Kullanıcı Sözleşmesi’ni okudum ve kabul ediyorum.", s["box"]["text"])
        self.assertIn("KVKK Aydınlatma Metni", s["box"]["text"])
        self.assertGreaterEqual(s["box"]["size"], 44)
        self.assertEqual((s["stopped"]["sent"], s["stopped"]["focus"]), (0, "hkTerms"))
        self.assertIn("kutusunu işaretle", s["stopped"]["msg"])
        self.assertEqual((s["sent"]["n"], s["sent"]["keys"]), (1, ["full_name", "legal"]))
        v = {k: s["sent"]["legal"][k] for k in ("terms", "kvkk", "privacy", "via")}
        self.assertEqual(v, {"terms": DATA["belgeler"]["sozlesme"]["surum"], "kvkk": DATA["belgeler"]["kvkk"]["surum"], "privacy": DATA["belgeler"]["gizlilik"]["surum"], "via": "signup"})
        self.assertRegex(s["sent"]["legal"]["at"], r"^\d{4}-\d\d-\d\dT")
        self.assertFalse(s["note"], "Yeni üyeye ayrıca haber çıkmaz")

    def test_documents_open_above_the_login_without_losing_input(self):
        s = self.r["signup"]
        self.assertEqual((s["doc"], s["above"], s["untouched"]), (True, True, False))
        self.assertEqual(s["kept"], [True, "Ayşe Yılmaz", "ayse@example.com", "gizli123", True])
        self.assertEqual(s["keptEsc"], s["kept"])
        self.assertEqual([x.split()[0] for x in s["login"]["links"]], ["sozlesme", "kvkk", "gizlilik"])
        self.assertIn("Google", s["login"]["foot"])
        self.assertEqual((s["guest"]["via"], s["guestCalls"]), ("guest", 0))

    def test_existing_member_gets_one_dismissible_notice(self):
        m = self.r["member"]
        self.assertEqual((m["in"], m["note"], m["usable"], m["read"], m["bad"], m["again"]), (True, True, True, True, [], False))
        self.assertEqual((m["put"], m["stamp"]["via"], m["fav"]), ([["legal"]], "notice", "Galatasaray"))
        self.assertIn("güncellendi", m["updated"])
        self.assertEqual(m["en"]["bad"], [])

    def test_documents_are_identical_to_the_website_and_clean(self):
        d = self.r["docs"]
        self.assertEqual([x[0] for x in d["rows"]], ["kvkk", "gizlilik", "sozlesme", "hesap"])
        for doc in IDS:
            n = len(DATA["belgeler"][doc]["tr"]["bolum"])
            for lang in ("tr", "en"):
                self.assertEqual(d["same"][f"{doc}-{lang}"], [n, n, True])
                self.assertIn(DATA["belgeler"][doc]["surum"], d["text"][f"{doc}-{lang}"]["head"])
        self.assertEqual(len(d["bad"]), 20)
        self.assertEqual({k: v for k, v in d["bad"].items() if v}, {})
        self.assertEqual([w for w in d["en"] if not re.fullmatch(r"Türkiye[.,]?|5/2-ç\)", w)], [])

    def test_navigation(self):
        n = self.r["nav"]
        self.assertEqual((n["open"], n["focus"], n["jump"], n["inner"], n["innerTop"], n["backDoc"], n["sameSpot"], n["settings"]), (True, "hkBack", True, True, 0, True, True, [True, "gizlilik"]))
        self.assertIn("info@skorhane.com", n["fail"])
        self.assertTrue(n["retry"])

    def test_account_page_without_the_function_offers_email(self):
        o = self.r["account"]["off"]
        self.assertEqual((o["del"], o["ai"], len(o["mails"]), o["bad"]), (False, False, 2, []))
        self.assertTrue(all(m.startswith("mailto:info@skorhane.com?subject=") for m in o["mails"]))

    def test_account_deletion_flow(self):
        d = self.r["account"]["del"]
        self.assertEqual((d["locked"], d["cancel"], d["bad"], d["badSure"]), (True, [True, True], [], []))
        self.assertEqual(d["sent"], [[True, True, "Bearer a.JETON.b", "action,confirm,session_token"]])
        self.assertEqual((d["left"], d["logout"], d["login"]), ([], 0, True))
        h = self.r["account"]["half"]
        self.assertIn("tamamlanamadı", h["msg"])
        self.assertTrue(h["still"], "Silme yarıda kalırsa hesap ve cihaz kayıtları durur")

    def test_download_has_no_secrets(self):
        f = self.r["account"]["file"]
        self.assertRegex(f["name"], r"^skorhane-verilerim-\d{4}-\d\d-\d\d\.json$")
        self.assertEqual((f["mail"], f["chats"], f["secret"]), ("kisi@example.com", 1, False))
        self.assertIn("skorhane.usage.v1", f["device"])
        self.assertNotIn("skorhane.auth.v1", f["device"])

    def test_ai_conversations_and_device_data(self):
        a = self.r["account"]
        self.assertEqual((a["ai"]["key"], a["ai"]["sent"], a["ai"]["still"]), (None, [True], True))
        self.assertEqual((a["guest"]["login"], a["guest"]["del"], a["guest"]["left"]), (True, False, []))
        self.assertEqual(a["en"], {"bad": [], "tr": None})

    def test_ai_information_is_shown_once_before_the_first_question(self):
        a = self.r["ai"]
        self.assertIn("yurt dışındaki yapay zekâ hizmetlerine", a["text"])
        self.assertIn("18 yaş", a["text"])
        self.assertEqual((a["bad"], a["doc"], a["still"], a["gone"], a["again"], a["en"]["bad"]), ([], True, True, True, False, []))
        self.assertEqual(a["saved"]["v"], DATA["belgeler"]["gizlilik"]["surum"])

    def test_login_screen_on_narrow_and_wide_phones(self):
        for key, a in self.r["auth"].items():
            self.assertEqual((a["bad"], a["foot"], a["side"], a["tr"]), ([], [], 0, None), key)
        for key in ("320en", "430en"):
            self.assertEqual(self.r["auth"][key]["msg"], "Tick the User Agreement box to create an account.")
            self.assertEqual(self.r["auth"][key]["all"], [True, None], "İngilizce giriş ekranında Türkçe kalmaz, marka adı çevrilmez")

    def test_web_pages_layout(self):
        self.assertEqual(len(self.r["web"]), 24)
        self.assertEqual({k: v for k, v in self.r["web"].items() if v}, {})


if __name__ == "__main__":
    unittest.main()
