"""Madde 1 (22 Ara): basketbol liste merkezi. Worker'ın gerçek kodu, 18–21 Aralık 2026'da kaydedilen gerçek SportScore ve ESPN yanıtlarıyla çalıştırılır."""
import json
import os
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "tests/js"


def node(script, *args, timeout=240):
    root = subprocess.run(["npm", "root", "-g"], capture_output=True, text=True).stdout.strip()
    env = {**os.environ, "NODE_NO_WARNINGS": "1", "NODE_PATH": os.environ.get("NODE_PATH") or root}
    run = subprocess.run(["node", str(JS / script), *map(str, args)], capture_output=True, text=True, env=env, timeout=timeout)
    if run.returncode:
        raise AssertionError((run.stdout + run.stderr)[-3000:])
    return json.loads(run.stdout.strip().splitlines()[-1])


class BasketballBoardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r = node("bb_board.mjs", ROOT / "SkorHane-Worker.js", ROOT / "tests/fixtures/bb_day.json.gz")

    def test_cut_day_is_completed(self):
        first, full = self.r["first"], self.r["full"]
        self.assertGreater(first["hidden"], 50)               # kaynağın 200 satırlık yanıtında olmayan gerçek maçlar
        self.assertEqual((first["status"], first["incomplete"], first["left"]), (200, True, True))  # eksik liste tam gibi gösterilmez
        self.assertGreaterEqual(first["turkish"], 14)         # Türkiye ligleri ilk açılışta gelir
        self.assertEqual((full["incomplete"], full["left"], full["missing"]), (False, 0, 0))
        self.assertEqual((full["dup"], full["bad"], full["day"], full["ids"], full["board"]), (0, 0, True, True, 1))
        self.assertEqual(full["cc"], "public, max-age=30")    # canlı maç varken 30 sn
        self.assertLessEqual(full["maxPerMinute"], 16)

    def test_league_order(self):
        order = self.r["order"]
        self.assertEqual([x[0] for x in order], sorted(x[0] for x in order))
        names = [x[2] for x in order]
        self.assertEqual(names[:5], ["Basketbol Süper Ligi", "Türkiye Basketbol Ligi", "Kadınlar Basketbol Süper Ligi", "Türkiye Basketbol 2. Ligi", "NBA"])
        turkish = [i for i, x in enumerate(order) if x[1] == "Türkiye"]
        self.assertEqual(turkish, list(range(len(turkish))))  # bütün Türkiye ligleri en üstte
        europe, rest = [x for x in order if 200 <= x[0] < 1000], [x for x in order if x[0] >= 1000]
        self.assertGreater(len(europe), 25)
        self.assertGreater(len(rest), 20)
        self.assertLess(names.index("Liga ACB"), names.index("Basketball Bundesliga"))
        self.assertLess(names.index("Basketball Bundesliga"), names.index("ABA Ligi"))
        self.assertEqual(self.r["table"]["twice"], 0)

    def test_one_source_per_american_league(self):
        self.assertTrue(self.r["espnOnly"])                   # NBA, G League, NBL ve NCAA yalnız ESPN'den: çift maç yok
        self.assertEqual(self.r["ncaa"], {"NCAA (Erkekler)": 79, "NCAA (Kadınlar)": 79})
        self.assertEqual(self.r["nbaDetail"], [True] * 12)    # ayrıntı ekranı için SportScore adresi eklenir
        self.assertEqual(self.r["raw"], [])                   # Türkçeleştirilen adın yanında kaynağın ham adı da gelir
        self.assertGreater(self.r["rawN"], 20)
        self.assertGreaterEqual(len(self.r["doubled"]), 2)   # kaynağın iki kez yazdığı gerçek maçlar
        self.assertEqual(set(self.r["doubled"]), {1})

    def test_state_survives_sleep_outage_and_stale_feed(self):
        r = self.r
        self.assertEqual(r["asleep"], {"n": r["full"]["n"], "asked": 0})
        self.assertEqual(r["back"], {"liveSeen": True, "lower": 0, "resumed": True})  # sağlayıcının bayat kopyası skoru geri götürmez
        self.assertTrue(r["down"]["same"])
        self.assertLessEqual(r["down"]["paused"], 1)          # 429'dan sonra tamamlama durur

    def test_finished_day(self):
        d = self.r["done"]
        self.assertEqual(d["right"], 0)                       # bütün sonuçlar kaynaktakiyle aynı
        self.assertEqual(d["zero"], 0)                        # bilinmeyen skor 0–0 yazılmaz
        self.assertEqual(set(d["wait"]), {"Sonuç bekleniyor"})
        self.assertNotIn("LIVE", d["status"])
        self.assertGreater(d["status"]["FT"], 300)

    def test_daily_budget(self):
        b = self.r["budget"]
        self.assertEqual(b["cap"], 8500)
        self.assertLess(b["quiet"]["ss"], 1800)               # izleyen yokken
        self.assertLess(b["seen"]["ss"], 3300)                # gün boyu izlenirken
        self.assertLess(max(b["quiet"]["espn"], b["seen"]["espn"]), 6000)

    def test_fallback_and_status(self):
        self.assertEqual(self.r["legacy"], {"status": 200, "board": 0, "n": True, "twice": 0})
        self.assertEqual(self.r["status"], {"http": 200, "days": 10, "unknown": 0})

    def test_rules(self):
        r = self.r["rules"]
        self.assertEqual(r["zero"], ["FT", "", None])
        self.assertEqual(r["ot"], ["AET", "", [90, 88]])
        self.assertEqual([r["q3"][1], r["q1end"][1], r["half"][0], r["otl"][1]], ["3. Periyot", "1. Periyot sonu", "HT", "Uzatma"])
        self.assertEqual([r["cancel"][0], r["cut"][1], r["tbd"][0]], ["CANC", "Yarıda kaldı", "NS"])
        self.assertEqual(r["names"], ["Pınar Karşıyaka", "Fenerbahçe (K)", "Türkiye (K)", "Real Madrid", "ÇBK Mersin (K)"])
        self.assertEqual(r["newCup"], ["Türkiye Kupası", "Türkiye", 1.5])
        self.assertEqual(r["newLeague"], ["Portugal New League", 900])


class BasketballBoardScreenTests(unittest.TestCase):
    def test_order_states_and_notes(self):
        r = node("bb_board_ui.js", ROOT / "public/index.html")
        self.assertNotIn("fatal", r)
        for k, v in r.items():
            self.assertEqual(v["heads"], ["Basketbol Süper Ligi", "Türkiye Basketbol Ligi", "EuroLeague", "NBA", "Liga ACB", "Filipinler MPBL", "Kore Kadınlar Ligi (WKBL)"], k)
            self.assertEqual(v["rows"], ["3. Periyot", "MS", "Yarıda kaldı", "17:00 Sonuç bekleniyor", "02:00 ESPN", "UZ", "MS Skor yok", "00:00 Saat kesin değil"], k)
            self.assertEqual(v["notes"], ["Günün listesi tamamlanıyor: 12 lig sorgusu kaldı.", "Basketbol verileri: ESPN · Powered by SportScore"], k)
            self.assertEqual(v["count"], "8 maç · 7 lig", k)
            self.assertEqual((v["cut"], v["overflow"], v["bad"], v["errors"]), (0, False, False, []), k)
            self.assertEqual((v["soon"], v["done"], v["search"]), (2, 3, 2), k)


if __name__ == "__main__":
    unittest.main()
