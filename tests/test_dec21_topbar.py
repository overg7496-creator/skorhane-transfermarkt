"""Madde 2 (21 Aralık 2026): ana sayfa üst çubuğu ve günün maç süzme kutusu.
Tarayıcı testi masaüstü Chromium'da mobil genişliklerde (360/390/412/430 px) yapılır; gerçek Android cihaz testi değildir."""
import os
import shutil
import unittest
from pathlib import Path

from tests.test_8_issues import node_json

ROOT = Path(__file__).resolve().parents[1]
HTML = ROOT / "public" / "index.html"


class TopbarStaticTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.s = HTML.read_text(encoding="utf-8")
        cls.top = cls.s[cls.s.index('<div class="top">'):cls.s.index("</header>")]

    def test_order_right_to_left(self):
        t = self.top
        idx = [t.index(k) for k in ('id="menuBtn"', 'class="logo"', 'data-sport="football"', 'data-sport="basketball"',
                                    'id="skAiHomeOpen"', 'id="searchBtn"')]
        self.assertEqual(idx, sorted(idx))

    def test_text_sport_buttons_removed(self):
        self.assertNotIn("⚽ Futbol</button>", self.s)
        self.assertNotIn("🏀 Basketbol</button>", self.s)
        self.assertNotIn('class="sport-switch"', self.s)
        self.assertIn('aria-label="Futbol"', self.top)
        self.assertIn('aria-label="Basketbol"', self.top)

    def test_day_filter_box_visible(self):
        self.assertNotIn(".subhead #q{display:none!important}", self.s)
        self.assertIn('id="q" type="search"', self.s)

    def test_turkish_fold(self):
        self.assertIn("function skFold(v){return String(v==null?'':v).toLocaleLowerCase('tr-TR')", self.s)
        self.assertIn("const q=skFold(state.q);", self.s)
        self.assertIn("bbMatchesQuery(m,bq)", self.s)


@unittest.skipUnless(shutil.which("node"), "node gerekli")
class TopbarBrowserTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = node_json("topbar_m2.js", HTML)

    def test_all_widths_and_themes(self):
        self.assertEqual(len(self.rows), 12)  # 4 genişlik × (koyu, açık, koyu + geniş DejaVu Sans yazı tipi)
        for r in self.rows:
            with self.subTest(w=r["w"], theme=r["theme"], font=r["font"]):
                self.assertEqual(r["errors"], [])
                self.assertTrue(r["order"], "sıra bozuk ya da öğeler üst üste biniyor")
                self.assertTrue(r["inView"], "üst çubuk öğesi ekran dışına taşıyor")
                self.assertTrue(r["rightmostSearch"])
                self.assertTrue(r["touchOk"], r["touch"])
                self.assertFalse(r["overflow"])
                self.assertFalse(r["overflowBB"])
                self.assertEqual(r["textBtns"], 0)
                self.assertTrue(r["qVisible"])
                self.assertTrue(r["footballOn"])

    def test_football_filter_turkish(self):
        r = self.rows[0]
        self.assertEqual(r["fAll"], 4)
        self.assertEqual(r["fIst"], 1)        # "istanbul" → İstanbul Başakşehir
        self.assertEqual(r["fISTcap"], 1)     # "İSTANBUL" aynı sonuç
        self.assertEqual(r["fBesiktas"], 1)   # "besiktas" → Beşiktaş
        self.assertEqual(r["fTurkiye"], 2)    # ülke Türkçe adıyla
        self.assertEqual(r["fSpain"], 1)      # "ispanya" → İspanya (La Liga)
        self.assertEqual(r["fNone"], 0)

    def test_basketball_filter_and_saved_choice(self):
        r = self.rows[0]
        self.assertEqual(r["saved"], "basketball")
        self.assertTrue(r["bbOn"])
        self.assertEqual(r["bAll"], 3)
        self.assertEqual(r["bFener"], 1)
        self.assertEqual(r["bEfes"], 1)
        self.assertEqual(r["bTurkiye"], 1)
        self.assertEqual(r["bNone"], 0)
        self.assertIn("eşleşen basketbol maçı yok", r["bNoneMsg"])
        self.assertEqual(r["afterReload"], {"sport": "basketball", "on": True})


if __name__ == "__main__":
    unittest.main()


class TeamHistoryPlaceholderTests(unittest.TestCase):
    """21 Ara: takım özetindeki "Son 5 sezon" kartı istek başlamadan "yükleniyor" yazmaz (yazısız iskelet);
    yalnız istek sürerken "yükleniyor" yazar. Ekran gezgini (audit) sayfayı bu yüzden bitmemiş sayıyordu."""

    def test_placeholder_only_while_loading(self):
        s = HTML.read_text(encoding="utf-8")
        self.assertIn("if(cur.pitchTeamHistoryLoading)h+='<div class=\"ts3-empty\" aria-busy=\"true\">Son 5 sezonun verileri yükleniyor…</div>';", s)
        self.assertIn("else if(!cur.pitchTeamHistory&&!cur.pitchTeamHistoryError)h+='<div class=\"ts3-hist-skel\" aria-hidden=\"true\">", s)
        self.assertNotIn("if(cur.pitchTeamHistoryLoading||(!cur.pitchTeamHistory&&!cur.pitchTeamHistoryError))", s)
