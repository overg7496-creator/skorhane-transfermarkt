"""22 Aralık 2026: ESPN tarih aralığını (20261201-20261231) bütün liglerde 400 ile reddetmeye başladı.

Kök neden: sezon fikstürü, maç kadrosu yedeği ve yedek gün listesi aralık gönderiyordu; hata sessizce yutulup liste boş kalıyordu
(canlı ölçüm: Premier Lig 2012/13'te 380 yerine 15 maç, Liga MX 2024/25'te 0 maç).
"""
import json
import re
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKER = (ROOT / "SkorHane-Worker.js").read_text(encoding="utf-8")


class EspnDateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        r = subprocess.run(["node", str(ROOT / "tests/js/espn_dates.mjs"), str(ROOT / "SkorHane-Worker.js"), str(ROOT / "tests/fixtures/wiki_czech_cup.txt")], capture_output=True, text=True, timeout=120)
        assert r.returncode == 0, r.stderr[-3000:]
        cls.o = json.loads(r.stdout.strip().splitlines()[-1])

    def test_us_day_follows_new_york_clock(self):
        # Kışın gün 05.00 UTC'de, yazın 04.00 UTC'de döner; saat değişim günleri dahil.
        self.assertEqual(self.o["us"], ["20261219", "20261220", "20260719", "20260720", "20260308", "20260308", "20261101", "20261101"])

    def test_no_range_is_sent_anywhere(self):
        self.assertEqual(self.o["ranges"], 0)
        self.assertIsNone(re.search(r"""scoreboard\?dates=" \+ \w+ \+ "-" """.strip(), WORKER))

    def test_day_list_keeps_istanbul_night_matches(self):
        self.assertEqual(self.o["list"], ["1", "3"])            # 04.00'te başlayan maç ESPN'in bir önceki günündedir
        self.assertEqual(self.o["listUrls"], ["20261220", "20261219"])
        self.assertEqual(self.o["euUrls"], ["20261220"])        # Avrupa ligi için tek istek

    def test_season_fixtures_use_months(self):
        self.assertEqual(self.o["months"][0], "202607")
        self.assertEqual(self.o["months"][-1], "202706")
        self.assertEqual(self.o["season"], ["6", "5", "3"])
        self.assertEqual(self.o["seasonUrls"], self.o["months"])

    def test_lineup_backup_asks_the_right_day(self):
        self.assertEqual(self.o["lineUrls"][:2], ["20261219", "1"])

    def test_czech_cup_one_leg_tables(self):
        c = self.o["cup"]
        self.assertGreaterEqual(len(c), 23)
        self.assertEqual(len({(x[1], x[3]) for x in c}), len(c))
        by = {(x[1], x[3]): x for x in c}
        self.assertEqual(by[("FC Zlín", "FC Viktoria Plzeň")][:3], ["2026-12-02", "FC Zlín", "3-0"])
        self.assertEqual(by[("TJ Tatran Všechovice", "TJ Unie Hlubina")][5], "4-2")
        self.assertEqual(by[("1. SK Prostějov", "FC Hradec Králové")][4], 1)     # uzatma
        self.assertTrue(all(x[8] == 1 for x in c))                                  # sayfada saat yok: "saat bilinmiyor"

    def test_status_shows_only_whether_keys_exist(self):
        self.assertIn("keys:{sportscore:!!env.SPORTSCORE_KEY,bsd:!!env.BSD_API_KEY,highlightly:!!env.HIGHLIGHTLY_API_KEY}", WORKER)


class TeamLeagueCodeTests(unittest.TestCase):
    """Ekran gezgini (22 Ara): maçtan açılan Tayland takımı 4 sn sürdü ve İngiltere istatistiği istendi; Türkiye Kupası tablosu 502 verdi."""

    @classmethod
    def setUpClass(cls):
        r = subprocess.run(["node", str(ROOT / "tests/js/team_comp_codes.mjs"), str(ROOT / "public/index.html"), str(ROOT / "SkorHane-Worker.js")], capture_output=True, text=True, timeout=120)
        assert r.returncode == 0, r.stderr[-3000:]
        cls.o = json.loads(r.stdout.strip().splitlines()[-1])

    def test_competition_name_never_borrows_another_country(self):
        n = self.o["names"]
        self.assertEqual({k: n[k] for k in ("Premier League", "Barclays Premier League", "English Premier League", "Trendyol Süper Lig", "Bundesliga", "Serie A", "LaLiga EA Sports", "Championship")},
                         {"Premier League": "eng.1", "Barclays Premier League": "eng.1", "English Premier League": "eng.1", "Trendyol Süper Lig": "tur.1", "Bundesliga": "ger.1", "Serie A": "ita.1", "LaLiga EA Sports": "esp.1", "Championship": "eng.2"})
        self.assertEqual([n["Thai Premier League"], n["Brazilian Serie A"], n["CAF Champions League"], n["Scottish League Cup"], n["League Cup"], n["European Championship"], n["2026 FIFA World Cup"], n["Ziraat Türkiye Kupası"]],
                         ["tha.1", "bra.1", "caf.champions", "sco.cis", "eng.league_cup", "uefa.euro", "fifa.world", "tur.cup"])
        self.assertEqual({n[k] for k in ("Russian Premier League", "Egyptian Premier League", "Austrian Bundesliga", "Serie A Ecuador", "Super League", "Club Friendly", "")}, {""})

    def test_team_key_carries_league_code_for_every_source(self):
        self.assertEqual(self.o["keys"], [["t_0fOfsu", "tha.1", "Rayong FC"], ["", "tur.cup", "Rayong FC"], ["18851", "ind.1", "Rayong FC"]])   # 26 Ara: PitchAPI kimliği de gider, takım adla aranmaz

    def test_league_missing_at_source_is_not_an_error(self):
        # 23 Ara: Türkiye Kupası artık kendi defterinden gelir; defter yokken yanıt hata değil, açıklamalı boş liste ("hazırlanıyor") olur.
        self.assertEqual(self.o["route"], [[200, False, 0, False, True, False], [200, False, False, 0, True, False]])


if __name__ == "__main__":
    unittest.main()
