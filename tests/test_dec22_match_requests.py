"""22 Ara: tek maç açılışı ücretsiz plandaki 50 alt istek sınırının altında kalır (canlıda 94–396 istek ölçülmüştü)."""
import json
import os
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class MatchRequestTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        run = subprocess.run(["node", str(ROOT / "tests/js/match_requests.mjs"), str(ROOT / "SkorHane-Worker.js")], capture_output=True, text=True,
                             env={**os.environ, "NODE_NO_WARNINGS": "1"}, timeout=120)
        if run.returncode:
            raise AssertionError(run.stderr[-3000:])
        cls.r = json.loads(run.stdout.strip().splitlines()[-1])

    def test_cold_match_stays_under_the_limit(self):
        for code in ("eng.1", "bra.1", "tur.1", "lva.1", "tur.2"):
            m = self.r[code]
            self.assertEqual((m["status"], m["starters"]), (200, 22), code)
            self.assertLessEqual(m["n"], 30, code)
            # Fotoğraf için ESPN araması, eski maç taraması ve oyuncu başına profil sorgusu yapılmaz
            self.assertEqual((m["espn"], m["profiles"], m["rosterScan"]), (0, 0, 1), code)

    def test_photos_need_no_database_when_complete(self):
        for code in ("eng.1", "bra.1"):
            m = self.r[code]
            self.assertEqual((m["startersPhoto"], m["subsPhoto"], m["eventsPhoto"], m["db"]), (22, m["subs"], m["events"], 0), code)

    def test_missing_photos_come_from_the_match_store_by_player_id(self):
        s, plain = self.r["store"], self.r["lva.1"]
        self.assertEqual(s["asked"], 2)  # maç deposu + oyuncu defteri, ikisi de kimlikle ve toplu; oyuncu başına istek yok
        self.assertEqual(plain["ids"] - s["ids"], self.r["storeWant"])
        self.assertGreaterEqual(s["fromStore"], self.r["storeWant"])
        self.assertGreater(s["eventsPhoto"], plain["eventsPhoto"])  # olaydaki aynı oyuncu da tamamlanır
        self.assertLessEqual(s["n"] - plain["n"], 1)  # kaynağa ek istek yok; yalnız ortak yüz kaydı bir kez okunur

    def test_match_without_player_rows_asks_only_the_starters(self):
        m = self.r["noRows"]
        self.assertEqual((m["profiles"], m["startersPhoto"], m["eventsPhoto"]), (22, 22, m["events"]))
        self.assertLess(m["n"], 45)


if __name__ == "__main__":
    unittest.main()
