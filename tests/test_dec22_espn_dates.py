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


if __name__ == "__main__":
    unittest.main()
