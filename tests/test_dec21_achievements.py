"""Madde 3 (21 Ara): Başarılar kök neden/kimlik/önbellek ve ortak kaydırmalı sekme bileşeni (SKTabs)."""
import json
import os
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HTML = ROOT / "public" / "index.html"
WORKER = ROOT / "SkorHane-Worker.js"


def node(script, *args):
    env = {**os.environ}
    env.setdefault("NODE_PATH", subprocess.run(["npm", "root", "-g"], capture_output=True, text=True).stdout.strip())
    r = subprocess.run(["node", str(ROOT / "tests" / "js" / script), *map(str, args)], capture_output=True, text=True, timeout=180, env=env)
    if r.returncode or not r.stdout.strip():
        raise AssertionError(r.stderr[-1500:])
    return json.loads(r.stdout.strip().splitlines()[-1])


class AchievementsWorkerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.a = node("achievements_n3.mjs", WORKER, "A")
        cls.b = node("achievements_n3.mjs", WORKER, "B")

    def test_no_error_field_that_breaks_the_screen(self):
        # Kök neden: "error" alanı içeren 200 yanıtı ön yüzde "Kupa geçmişi şu anda alınamadı" gösteriyordu.
        for key in ("ok", "mismatch", "noborn", "none", "trOnly", "namesake"):
            self.assertEqual(self.a[key]["status"], 200, key)
            self.assertNotIn("error", self.a[key], key)
        self.assertNotIn("error", self.b["down"])
        self.assertEqual((self.a["afCalls"], self.a["tmCalls"]), (0, 0))

    def test_identity_by_birth_date(self):
        self.assertTrue(self.a["ok"]["available"])
        for key in ("mismatch", "noborn", "none"):
            self.assertFalse(self.a[key]["available"], key)
            self.assertEqual(self.a[key]["trophies"], [])
            self.assertTrue(self.a[key]["message"])
        # Aynı adlı iki oyuncu: doğum tarihi tutan kaydın kupası gelir, diğerininki (Süper Lig) gelmez.
        self.assertEqual([t["title"] for t in self.a["namesake"]["trophies"]], ["TFF First League"])

    def test_runner_up_is_not_a_trophy(self):
        for key, title in (("ok", "Turkish Cup"), ("trOnly", "Türkiye Süper Kupası")):
            row = next(t for t in self.a[key]["trophies"] if t["title"] == title)
            self.assertIsNone(row["count"])
            self.assertEqual(row["place"], "runner-up")

    def test_persisted_and_transient_not_persisted(self):
        self.assertTrue(any("kerem" in k for k in self.a["persistKeys"]))
        self.assertTrue(self.b["down"]["transient"])
        self.assertIn("max-age=60", self.b["down"]["cc"])
        self.assertEqual(self.b["persistKeys"], [])


class AchievementsScreenTests(unittest.TestCase):
    def test_screen(self):
        r = node("achievements_ui_n3.js", HTML)
        self.assertEqual(r["errors"], [])
        self.assertTrue(r["ok"]["loadedBeforeTab"])
        self.assertIn("born=1993-02-19", r["url"])
        won, places = r["ok"]["secs"][0], r["ok"]["secs"][1]
        self.assertIn("Süper Lig", won)
        self.assertNotIn("Türkiye Kupası", won)
        self.assertIn("2 kupa", won)
        # Kaynak, bağlantısı ve okuma tarihi yazılır.
        self.assertEqual(r["ok"]["src"], "Kupalar: Wikipedia (26 Ara 2026, CC BY-SA)")
        self.assertEqual(r["ok"]["link"], "https://en.wikipedia.org/wiki/Oyuncu_A")
        self.assertIn("İkincilikler ve finaller Kupa sayısına girmez", places)
        self.assertIn("Türkiye Kupası", places)
        self.assertEqual(r["cachedCalls"], 1)
        self.assertTrue(r["down"]["retry"])
        self.assertNotIn("Bağlantıyı kontrol et", " ".join(r["down"]["secs"]))
        self.assertIn("bulunamadı", r["afterRetry"])
        self.assertTrue(r["team"]["before"])
        self.assertIn("Kaynak: Wikipedia – Galatasaray S.K. (football) (26 Ara 2026) · CC BY-SA 4.0", r["team"]["text"])
        self.assertIn("İkincilikler Türkiye Kupası İkincilik · 1980/81 6", r["team"]["text"])
        self.assertLessEqual(r["overflow"], 0)


class SharedTabsTests(unittest.TestCase):
    def check(self, width):
        r = node("sk_tabs_all.js", HTML, width)
        self.assertEqual(r["errors"], [])
        for name in ("player", "coach", "team", "league", "hubRecords", "hubUefa", "search"):
            s = r[name]
            self.assertNotIn("err", s, name)
            n = s["start"]["n"]
            self.assertEqual(s["start"]["i"], 0, name)
            self.assertTrue(s["ghostDuringTap"], name)
            self.assertFalse(s["ghostLeft"], name)
            self.assertEqual(s["afterTap"]["i"], 1, name)
            left = min(2, n - 1)
            self.assertEqual(s["afterSwipeLeft"]["i"], left, name)
            for key in ("afterSwipeRight", "afterVertical", "afterSmall", "afterEdge"):
                self.assertEqual(s[key]["i"], left - 1, name + " " + key)
            self.assertTrue(s["activeVisible"], name)
            self.assertFalse(s["overflow"], name)
            if name not in ("search", "hubRecords", "hubUefa"):  # merkez sayfaları 1 Ocak'tan beri bölmeli düğme: çizgi yerine dolgu
                self.assertTrue(s["ink"], name)
        self.assertEqual(r["nested"]["seq"], "upcoming/maclar > recent/maclar > all/maclar > all/puan")
        self.assertTrue(r["nested"]["chipGhost"])
        self.assertEqual(r["reduced"], {"ghost": False, "tab": "puan"})

    def test_360(self):
        self.check(360)

    def test_430(self):
        self.check(430)


if __name__ == "__main__":
    unittest.main()
