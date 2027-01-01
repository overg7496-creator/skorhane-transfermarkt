"""Madde 9 (20 Ara): başlamamış maçta "- -" yerine Türkiye saatiyle başlama bilgisi.

Tarayıcı saat dilimi bilerek America/New_York seçilir; etiketler yine Türkiye saatini göstermeli.
Masaüstü Chromium 360/430 px (gerçek Android testi değildir).
"""
import json
import os
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HTML = ROOT / "public" / "index.html"


@unittest.skipUnless(shutil.which("node"), "node gerekli")
class KickoffLabelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        env = dict(os.environ)
        env["NODE_PATH"] = subprocess.run(["npm", "root", "-g"], capture_output=True, text=True).stdout.strip()
        out = subprocess.run(["node", str(ROOT / "tests" / "js" / "kickoff_m9.js"), str(HTML)], capture_output=True,
                             text=True, timeout=300, check=True, env=env).stdout
        cls.r = json.loads(out.strip().splitlines()[-1])

    def test_labels_in_turkey_time(self):
        self.assertNotIn("fatal", self.r)
        for key in ("w360", "w430"):
            r = self.r[key]
            self.assertEqual(r["errors"], [])
            labels = r["labels"]
            self.assertEqual(labels[0], "Bugün 20:00")
            self.assertEqual(labels[1], "Yarın 21:45")
            self.assertRegex(labels[2], r"^\d{1,2} \w+ \w+ 19:00$")          # "25 Aralık Cuma 19:00"
            self.assertEqual(labels[3], "Bugün · Ertelendi")
            self.assertTrue(labels[4].endswith("· saat belli değil"))

    def test_no_dashes_for_not_started(self):
        for key in ("w360", "w430"):
            r = self.r[key]
            self.assertFalse(r["listDash"])
            self.assertEqual(r["listScores"][0], "2 1")                       # biten maç skoru aynen
            self.assertTrue(all(x == "" for x in r["listScores"][1:]))       # saat/durum soldaki hücrede, tekrar yok
            self.assertIn("Başlama: Bugün 20:00", r["listAria"])
            h = r["header"]
            self.assertEqual(h["n1"], "20:00 Bugün 7 sa 55 dk sonra")
            self.assertEqual(h["n2"], "21:45 Yarın")
            self.assertTrue(h["n3"].startswith("19:00 "))
            self.assertEqual(h["n4"], "Ertelendi Bugün")
            self.assertIn("saat belli değil", h["n5"])
            self.assertEqual(h["f1"], "2 - 1 Maç Sonu")
            self.assertEqual(r["below"].strip(), "21 Aralık Pazartesi")          # alt bilgi de Türkiye tarihi (cihaz New York saatinde)
            # Lig ekranı: gün başlıkta, saat solda; ertelenen maçta ve saati açıklanmamış maçta uydurma saat yazılmaz.
            row = r["leagueRow"]
            self.assertEqual((row[0], row[2]), ("Yarın", "Bugün"))
            self.assertTrue(row[1].startswith("21:45 ") and row[3].startswith("Ertelendi ") and row[5].startswith("— "), row)
            self.assertEqual(r["searchTimes"], ["20:00", "Yarın 21:45"])
            self.assertFalse(r["searchOverflow"])
            self.assertFalse(r["ovf"])


if __name__ == "__main__":
    unittest.main()
