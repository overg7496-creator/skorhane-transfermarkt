"""Yan menü ve menü sayfaları (1 Ocak 2027): ayarlar, bildirimler, profil, maç simülatörü, veri kaynakları, sistem durumu.
Masaüstü Chromium, telefon boyutu taklidi (gerçek Android cihaz testi değildir)."""
import math
import re
import unittest

from test_dec26_player_screen import PAGE, ROOT, has_playwright, run

HTML = (ROOT / "public/index.html").read_text(encoding="utf-8")
WORKER = (ROOT / "SkorHane-Worker.js").read_text(encoding="utf-8")
SIZES = ("360dark", "320light", "430light", "820")
MENU = len(re.findall(r"^  \['", HTML.split("const DW_MENU=[")[1].split("\n];")[0], re.M))  # menüdeki satır sayısı


@unittest.skipUnless(has_playwright(), "playwright gerekli")
class MenuPagesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r = run("menu_pages.js", PAGE, playwright=True, timeout=170)

    def test_no_script_error(self):
        self.assertEqual(self.r["err"], [])

    def test_drawer_rows_are_aligned_and_informative(self):
        """Menü satırları aynı sırada; bütün satırların metni aynı hizada; emoji yok; takımda lig, ligde ülke, oyuncuda kulüp yazar."""
        for name in ("360dark", "320light", "430genis", "820"):
            d = self.r["drawer"][name]
            self.assertEqual((d["rows"], d["lefts"], d["svg"], d["emoji"], d["head"]), ([MENU, 7, 10, 10], 1, MENU, False, 56), name)
            self.assertGreaterEqual(d["minH"], 44)
            self.assertEqual(d["x"], [44, 44, True])
            self.assertEqual(d["bad"], [], name)
            self.assertEqual(d["teams"], ["Süper Lig", "La Liga", "Bundesliga", "Premier Lig"])
            self.assertIn("Türkiye", d["leagues"])
            self.assertTrue(d["salah"].endswith("Muhammed Salah\nGençlerbirliği"))  # kulüp adı Türkçe harfleriyle
        self.assertEqual([self.r["drawer"][n]["w"][0] for n in ("360dark", "320light", "820")], [0, 0, 0])
        self.assertLessEqual(self.r["drawer"]["320light"]["w"][1], 320 * .87)

    def test_drawer_closes_in_every_way(self):
        c = self.r["closing"]
        self.assertEqual([c[k] for k in ("button", "backdrop", "esc", "back", "swipe")], [False] * 5)
        self.assertEqual((c["short"], c["vertical"], c["still"], c["after"]), (True, True, "", 0))  # kısa ya da dikey hareket kapatmaz

    def test_pages_are_clean_at_every_size(self):
        """Dokuz sayfa × 320/360/430/820 px × açık/koyu × geniş yazı tipi: küçük yazı, küçük dokunma alanı, taşma ve bozuk değer yok."""
        for s in SIZES:
            self.assertEqual(self.r["pages"][s], {}, s)

    def test_navigation(self):
        n = self.r["nav"]
        for k in ("settings", "profile", "simulate"):
            self.assertEqual(n[k], [True, False, "page", k, True, True], k)
        self.assertEqual((n["home"], n["sub"], n["subBack"], n["once"], n["closed"]), (False, "sources", ["settings", "Ayarlar"], "settings", False))

    def test_settings(self):
        s = self.r["settings"]
        self.assertEqual(s["start"], [False, "dark", None, "Koyu"])
        self.assertEqual(s["light"], [True, "light", None, "Açık"])
        self.assertEqual(s["dark"], [False, "dark", None, "Koyu"])
        self.assertEqual(s["auto"], [True, "light", "auto", "Cihaza uy"])          # cihaz açık temada
        self.assertEqual(s["autoDark"], [False, "dark", "auto", "Cihaza uy"])      # cihaz koyuya geçince uygulama da geçer
        self.assertEqual(s["autoStart"], [True, "light"])                          # açılışta da cihazın teması geçerli
        self.assertEqual(s["guestAccount"], ["profile", "Profil"])                 # giriş yapılmadan hesap sayfası açılmaz
        self.assertEqual(s["en"], ["en", "Settings", "Türkçe", "Light"])
        self.assertEqual(s["tr"], ["tr", "Ayarlar", "Açık"])
        self.assertEqual((s["soundOff"], s["soundOn"], s["size"]), ([False, "false"], True, [True, True]))
        self.assertEqual(s["cleared"], [None, True, True, "light"])                # önbellek gider, favori ve ayar kalır
        self.assertEqual((s["same"], s["ready"], s["fail"], s["sha"]), (["Uygulama güncel", False], ["Yeni sürüm indirildi, açmak için dokun", True], ["Bağlantı yok, sonra yeniden dene", False], "abc1234"))

    def test_notifications(self):
        n = self.r["notifs"]
        self.assertEqual(n["before"], [True, True, True, False, {"goal": True, "lineup": True, "kickoff": False, "halftime": False, "fulltime": False}, "23:00"])
        self.assertEqual(n["after"], [True, True, False, True, {"goal": False, "lineup": True, "kickoff": True, "halftime": False, "fulltime": False}, "23:00"])
        self.assertEqual((n["aria"], n["quiet"], n["rows"], n["cleared"], n["off"]), (["false", "true", "true"], "22:15", 2, [0, True], "Bildirimler kapalı"))
        self.assertTrue(n["honest"])

    def test_profile(self):
        p = self.r["profile"]
        self.assertEqual(p["nums"], ["0", "2", "2"])
        self.assertEqual([b[0] for b in p["bars"]], ["21", "", "", "65", "", "", "16"])
        self.assertEqual(max(b[1] for b in p["bars"]), 64)
        self.assertTrue(p["club"])
        self.assertEqual(p["land"], [["tur.1", "Türkiye"], ["eng.1", "İngiltere"]])  # "Süper Lig" Çin ligiyle karışmaz
        self.assertEqual((p["league"], p["player"]), (["league", "tur.1"], ["player", "Arda Güler"]))
        self.assertEqual(p["removed"], [["Uzunisimli Futbolcu Oğulcan Çağlayangil"], ["İngiltere|Premier Lig"]])
        self.assertEqual((p["lgTitle"], p["pressed"], p["none"], p["added"]), ("Favori lig ekle", "true", True, ["Profil", 2]))
        self.assertGreaterEqual(p["found"], 1)
        self.assertEqual(p["list"], ["A | Arda Güler | Real Madrid · Ofansif orta saha", "A | Arda Kızıldağ | Gaziantep FK · Stoper"])
        self.assertEqual(p["players"], ["Uzunisimli Futbolcu Oğulcan Çağlayangil", "Arda Güler"])

    def test_account(self):
        a = self.r["account"]
        for t in ("Deneme Kişi", "@deneme", "Üyelik: Kasım 2026", "Profili düzenle"):
            self.assertIn(t, a["text"])
        self.assertEqual((a["title"], a["bad"], a["msg"]), ("Profili düzenle", [], [False, "Ad soyad en az 2 karakter olmalı."]))

    def test_simulator_math(self):
        """Gol beklentisi puan durumundan, olasılıklar Poisson dağılımından; aynı hesap burada bağımsız yapılır."""
        m, mh, ma = self.r["sim"]["math"], 56 / 32, 48 / 32
        rel = lambda g, n, avg: (g + 4 * avg) / (n + 4) / avg
        x, y = mh * rel(24, 8, mh) * rel(12, 8, mh), ma * rel(12, 8, ma) * rel(8, 8, ma)
        self.assertAlmostEqual(m["rates"][0], x, 9)
        self.assertAlmostEqual(m["rates"][1], y, 9)
        pois = lambda l, k: math.exp(-l) * l ** k / math.factorial(k)
        grid = {(i, j): pois(x, i) * pois(y, j) for i in range(11) for j in range(11)}
        tot = sum(grid.values())
        want = [sum(v for (i, j), v in grid.items() if f(i, j)) / tot for f in (lambda i, j: i > j, lambda i, j: i == j, lambda i, j: i < j)]
        for got, w in zip(m["p"], want):
            self.assertAlmostEqual(got, w, 9)
        self.assertEqual(m["top"], ["%d-%d" % k for k, _ in sorted(grid.items(), key=lambda kv: -kv[1])[:5]])
        self.assertEqual((sum(m["pct"]), sum(m["even"])), (100, 100))

    def test_simulator_play_and_pick(self):
        s = self.r["sim"]
        self.assertEqual(s["teams"], ["Galatasaray | Süper Lig | 1. sırada", "Beşiktaş | Süper Lig | 2. sırada"])
        self.assertEqual((s["hidden"], s["played"], s["tally"]), (True, [True, "MS", True, True, 1], [2, True]))
        self.assertEqual((s["swap"], s["pick"], s["chosen"], s["same"]), (["Beşiktaş", 0, None], ["simTeam", "tur.1"], ["simulate", "Gençlerbirliği"], [True, True]))
        self.assertIn("Bu ligin puan durumu henüz yok.", s["empty"])
        self.assertEqual(self.r["replay"], {"mid": True, "end": True})              # başka sayfaya gidip dönünce maç kaldığı yerden biter

    def test_english(self):
        self.assertEqual(self.r["english"], {})


class FavouriteClubTests(unittest.TestCase):
    """Menüdeki oyuncunun altında kulübü yazar; kulüp yalnız kimlikle ya da birebir adla bağlanır, bulunamazsa boş kalır."""
    @classmethod
    def setUpClass(cls):
        cls.r = run("fav_clubs.mjs", str(ROOT / "SkorHane-Worker.js"))

    def test_one_query_and_exact_match(self):
        f = self.r["full"]
        self.assertEqual(f["clubs"], {"Mohamed Salah": "Trabzonspor", "Victor Osimhen": "Galatasaray", "Mason Greenwood": "Fenerbahçe", "Dušan Vlahović": "Beşiktaş", "Kylian Mbappé": "Real Madrid", "Lamine Yamal": "FC Barcelona", "Harry Kane": "Bayern Münih", "Erling Haaland": "Manchester City", "Cristiano Ronaldo": "Al-Nassr"})
        self.assertEqual((len(f["db"]), f["ask"]), (1, ["Cristiano Ronaldo", "Lionel Messi"]))

    def test_source_failures(self):
        self.assertEqual((self.r["noDb"]["clubs"], len(self.r["noDb"]["ask"])), ({"Victor Osimhen": "Galatasaray"}, 4))  # alt istek sayısı sınırlı
        self.assertEqual(self.r["allDown"]["clubs"], {})


class MenuSourceTests(unittest.TestCase):
    def test_old_drawer_pages_are_gone(self):
        for w in ("drawerView", "DRAWER_ICONS", "function renderMenu", "runMatchSimulation", "class=\"drawer-page", "Web Push sunucu"):
            self.assertNotIn(w, HTML)
        self.assertIsNone(re.search(r"backdrop-filter:blur\(3px\)", HTML))

    def test_every_source_is_named(self):
        block = HTML[HTML.index("const PG_SOURCES="):HTML.index("const pgSources=")]
        for w in ("PitchAPI", "ESPN", "OpenLigaDB", "ODbL", "API-Football", "Transfermarkt", "Powered by SportScore", "CC BY-SA 4.0", "CC0", "Wikimedia Commons", "TheSportsDB", "Flagpedia", "YouTube", "Instagram", "OddsPapi", "dino.markets"):
            self.assertIn(w, block)

    def test_favourite_players_carry_their_club(self):
        self.assertIn("async function favClubs(env)", WORKER)
        self.assertEqual(len(re.findall(r'\["[^"]+"(?:, \d+)?\]', WORKER[WORKER.index("const FAV_P = "):WORKER.index("async function favClubs")])), 10)


if __name__ == "__main__":
    unittest.main()
