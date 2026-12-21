"""21 Aralık 2026 canlı kontrolü: oyuncu ekranında puansız maç 0 sayılmaz, metinler Türkçe, yükleme sürerken "bulunamadı" denmez."""
import unittest

from test_dec21_wiki_players import HTML, node


class PlayerHistoryHonestyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r = node("player_history_honesty_ui.js", HTML)

    def test_missing_ratings_are_not_zero(self):
        self.assertEqual(self.r["avgNone"], "— Son maç ort.")
        self.assertEqual(self.r["avg"], "6.5 Son maç ort.")

    def test_header_is_turkish(self):
        self.assertEqual(self.r["meta"], "Efe Terzi Sariyer · Orta Saha Fas, İspanya · 20 yaş · 1,80 m")
        self.assertEqual(self.r["heights"], ["1,80 m"] * 4 + ["", "—"])

    def test_fee_note_only_where_a_fee_could_exist(self):
        self.assertEqual(self.r["rows"], ["⇄ Bilinmeyen takım → Sariyer U19 16 Oca 2026 · Bedelsiz", "⇄ Alanya 1221 FSK → Sariyer 26 Eki 2026 · Kiralıktan dönüş", "⇄ Sariyer → Kulüpsüz 03 Eyl 2026 · Transfer Bedel bilgisi kaynakta yok", "⇄ A → B 03 Eyl 2025 · Bonservis €600.000"])

    def test_not_found_only_after_sources_answer(self):
        for tab, loading in (("transferler", "Transfer geçmişi yükleniyor…"), ("kariyer", "Kariyer yükleniyor…")):
            self.assertEqual(self.r[tab][:2], [loading] * 2)
            self.assertNotIn("yükleniyor", self.r[tab][2])

    def test_no_errors_or_overflow(self):
        self.assertEqual(self.r["errors"], [])
        self.assertFalse(self.r["overflow"])


if __name__ == "__main__":
    unittest.main()
