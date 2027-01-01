"""27 Ara: uygulama paketindeki (APK) sayfa yeni yayını kendiliğinden alır; index'i her yayında elle kopyalamak gerekmez."""
import unittest

from test_dec26_player_screen import PAGE, ROOT, has_playwright, run


class ShellUpdateSourceTests(unittest.TestCase):
    def test_loader_is_the_first_script_and_the_page_may_be_fetched(self):
        html = PAGE.read_text(encoding="utf-8")
        self.assertEqual(html.index("<script"), html.index('<script id="sk-boot">'))  # sonraki betikler çalışmadan sürüm seçilir
        headers = (ROOT / "public/_headers").read_text(encoding="utf-8")
        for path in ("/\n", "/index.html\n"):
            self.assertIn("\n" + path + "  Cache-Control: no-cache\n  Access-Control-Allow-Origin: *\n", headers)


@unittest.skipUnless(has_playwright(), "Playwright yok")
class ShellUpdateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r = run("shell_update.js", PAGE, playwright=True, timeout=150)

    def test_new_release_opens_by_itself(self):
        f = self.r["first"]
        self.assertEqual((f["mark"], f["own"], f["app"], f["pages"], f["errors"]), ("B", False, True, 1, []))
        self.assertEqual((f["mode"], f["lang"], f["plain"]), ("CSS1Compat", "tr", 0))
        self.assertEqual(self.r["stable"], {"mark": "B", "pages": 1})  # yenileme döngüsü yok
        s = self.r["second"]
        self.assertEqual((s["mark"], s["pages"], s["asked"]), ("B", 1, True))  # sonraki açılış indirmez, yalnız sürümü sorar

    def test_works_offline_and_recovers_a_lost_copy(self):
        self.assertEqual((self.r["offline"]["mark"], self.r["offline"]["app"]), ("B", True))
        self.assertEqual((self.r["lost"]["mark"], self.r["lost"]["app"]), ("A", True))
        self.assertEqual(self.r["refetched"], 2)

    def test_same_page_is_not_stored_or_reloaded(self):
        s = self.r["same"]
        self.assertEqual((s["mark"], s["own"], s["st"]), ("A", True, {"sha": "s1", "same": 1}))
        self.assertEqual(self.r["sameAgain"], {"mark": "A", "pages": 1})

    def test_screen_in_use_is_not_replaced(self):
        self.assertEqual([self.r[k] for k in ("touched", "shortAway", "sheetOpen", "back")], ["A", "A", "A", "B"])

    def test_broken_release_falls_back_to_the_bundled_page(self):
        self.assertEqual(self.r["broken"], [False, False])
        k = self.r["rescued"]
        self.assertEqual((k["mark"], k["own"], k["app"], k["errors"]), ("A", True, True, []))
        self.assertEqual(self.r["noLoop"], 1)
        self.assertEqual((self.r["repaired"]["mark"], self.r["repaired"]["app"]), ("D", True))

    def test_screen_audit_measures_the_given_file(self):
        self.assertEqual(self.r["fixed"], ["A", 0, 0])
        self.assertIn("window.SK_NO_SHELL = true", (ROOT / "scripts/screen_audit.cjs").read_text(encoding="utf-8"))

    def test_live_site_is_untouched(self):
        self.assertEqual(self.r["site"], ["L", "undefined", None])


if __name__ == "__main__":
    unittest.main()
