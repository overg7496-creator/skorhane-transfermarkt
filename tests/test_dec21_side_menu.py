"""Madde 4 (21 Aralık 2026): UEFA Ülke ve Kulüp Puanı, FIFA Dünya Sıralaması ve Medya Futbol Merkezi'nden yan menüye taşındı.
Masaüstü Chromium, 360 px (gerçek Android cihaz testi değildir)."""
import shutil
import unittest

from tests.test_8_issues import node_json, HTML


@unittest.skipUnless(shutil.which("node"), "node gerekli")
class SideMenuTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r = node_json("side_menu_m4.js", HTML)

    def test_rows_in_drawer_same_format(self):
        r = self.r
        self.assertEqual(r["errors"], [])
        rows = r["rows"]
        self.assertEqual(rows[rows.index("hub"):rows.index("hub") + 4], ["hub", "uefa", "fifa", "media"])
        heights = {v["h"] for v in r["fmt"].values()}
        self.assertEqual(len(heights), 1, r["fmt"])      # her satır aynı yükseklikte (tek satır açıklama)
        for k in ("uefa", "fifa", "media"):
            self.assertTrue(r["fmt"][k]["ico"])
            self.assertTrue(r["fmt"][k]["sub"])
        self.assertEqual(r["fmt"]["uefa"]["title"], "UEFA Ülke ve Kulüp Puanı")
        self.assertEqual(r["fmt"]["fifa"]["title"], "FIFA Dünya Sıralaması")
        self.assertEqual(r["fmt"]["media"]["title"], "Medya")
        self.assertFalse(r["overflow"])

    def test_navigation_and_back(self):
        for k, title in (("uefa", "UEFA Ülke ve Kulüp Puanı"), ("fifa", "FIFA Dünya Sıralaması"), ("media", "Medya")):
            n = self.r["nav"][k]
            self.assertEqual((n["kind"], n["page"], n["title"]), ("hub", k, title))
            self.assertTrue(n["sheetOpen"])
            self.assertTrue(n["drawerClosed"])
            self.assertEqual(n["afterBack"], "none")          # ana listeden açıldı → geri ana listeye döner
            self.assertFalse(n["sheetOpenAfterBack"])
        self.assertEqual(self.r["hubBack"], "hub:home")       # merkez içinden açılan sayfa → geri merkeze

    def test_hub_keeps_other_cards_only(self):
        self.assertEqual(self.r["hubCards"], ["Geçmiş Sezon Arşivi", "Millî Takımlar", "Ödüller Merkezi", "Rekorlar Merkezi"])


if __name__ == "__main__":
    unittest.main()
