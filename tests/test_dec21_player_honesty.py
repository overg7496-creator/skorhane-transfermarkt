"""21 Aralık 2026 canlı kontrolü: oyuncu ekranında puansız maç 0 sayılmaz, metinler Türkçe, yükleme sürerken "bulunamadı" denmez."""
import unittest

from test_dec21_wiki_players import HTML, node


class PlayerHistoryHonestyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r = node("player_history_honesty_ui.js", HTML)

    def test_missing_ratings_are_not_zero(self):
        self.assertIn("– Ort. puan", self.r["avgNone"])
        self.assertIn("6,5 Ort. puan", self.r["avg"])   # yalnız puanlı iki maçın ortalaması
        self.assertIn("– Asist", self.r["avg"])         # kaynakta olmayan asist 0 yazılmaz

    def test_header_is_turkish(self):
        self.assertEqual(self.r["head"], "Fas · Orta saha")
        self.assertEqual(self.r["facts"], ["Yaş 20", "Boy 1,80 m", "Uyruk Fas, İspanya"])
        self.assertEqual(self.r["heights"], ["1,80 m"] * 4 + ["", "—"])

    def test_fee_note_only_where_a_fee_could_exist(self):
        self.assertEqual(self.r["rows"], [
            "2026 26 Eki Sarıyer Alanya 1221 FSK kulübünden Kiralıktan dönüş", "2026 3 Eyl Kulübünden ayrıldı Sarıyer",
            "2026 16 Oca Sarıyer U19 Bedelsiz", "2025 3 Eyl B A kulübünden Bonservis 600 bin €"])
        self.assertNotIn("Bedel bilinmiyor", " ".join(self.r["rows"]))

    def test_not_found_only_after_sources_answer(self):
        for tab, empty in (("transferler", "Transfer kaydı yok"), ("kariyer", "Kariyer kaydı yok")):
            self.assertEqual(self.r[tab][:2], ["yükleniyor"] * 2, tab)   # profil, sonra Wikipedia sorulurken
            self.assertTrue(self.r[tab][2].startswith(empty), self.r[tab][2])

    def test_no_errors_or_overflow(self):
        self.assertEqual(self.r["errors"], [])
        self.assertFalse(self.r["overflow"])


if __name__ == "__main__":
    unittest.main()
