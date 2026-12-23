"""Haftanın Takımı (23 Ara): sekme canlıda hiç açılmıyordu (HTTP 400). Uygulamanın kendi isteği gerçek Worker koduna verilir."""
import json
import os
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


@unittest.skipUnless(shutil.which("node"), "node gerekli")
class WeekTeamTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        p = subprocess.run(["node", str(ROOT / "tests/js/week_team.mjs"), str(ROOT / "SkorHane-Worker.js"), str(ROOT / "public/index.html")],
                           capture_output=True, text=True, timeout=120, env=dict(os.environ, TZ="Europe/Istanbul"))
        if p.returncode:
            raise AssertionError(p.stderr[-3000:])
        cls.o = json.loads(p.stdout.strip().splitlines()[-1])

    def test_every_week_the_screen_offers_is_answered(self):
        self.assertEqual(self.o["weeks"], 5)
        self.assertEqual([(r["status"], r["matches"], r["eleven"]) for r in self.o["app"]], [(200, 3, 11)] * 5)

    def test_neighbouring_weeks_are_not_mixed(self):
        # Her haftada pazartesi maçı var; 11'deki oyuncular yalnız o haftanın maçlarından gelir. 1. haftanın 3. hafta içinde oynanan
        # erteleme maçı 1. haftada sayılır, 3. haftaya karışmaz.
        self.assertEqual([r["rounds"] for r in self.o["app"]], ["0", "1", "2", "3", "4"])
        self.assertEqual([r["late"] for r in self.o["app"]], [True, False, False, False, False])

    def test_matches_without_an_official_rating_use_our_own_and_say_so(self):
        self.assertEqual([r["source"] for r in self.o["app"]], ["PitchAPI"] * 4 + ["SkorHane"])

    def test_formation_adds_up_to_ten_field_players(self):
        for r in self.o["app"]:
            self.assertEqual(sum(int(x) for x in r["formation"].split("-")), 10, r["formation"])
            self.assertEqual(r["message"], "")

    def test_installed_older_app_works_too(self):
        # Kurulu APK sıra numaralı anahtarı kimliksiz yollar: sunucu numarayı yok sayar, günlere göre seçer.
        self.assertTrue(self.o["key"].startswith("week:") and self.o["key"].endswith(":2"), self.o["key"])
        self.assertIn("&ids=m_r2x0abc,m_r2x1abc,m_r2x2abc", self.o["path"])
        self.assertNotIn(":2&", self.o["path"].replace("%3A", ":"))
        self.assertEqual([self.o["old"][k] for k in ("status", "matches", "eleven", "rounds")], [200, 3, 11, "3"])
        self.assertEqual(self.o["bad"]["status"], 400)


if __name__ == "__main__":
    unittest.main()
