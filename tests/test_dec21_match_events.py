"""21 Aralık – Madde 4 (maç olayları ekranı) ve Madde 5 (gol satırındaki skor). Veri: 77 gerçek maç: 19–21 Aralık 2026 (64), 9 Aralık Şampiyonlar Ligi, 17 Aralık Kral Kupası, 2026 Dünya Kupası finali."""
import json
import os
import pathlib
import shutil
import subprocess
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
HTML = ROOT / "public" / "index.html"
WORKER = ROOT / "SkorHane-Worker.js"


def run(script, target):
    env = dict(os.environ)
    env.setdefault("NODE_PATH", subprocess.run(["npm", "root", "-g"], capture_output=True, text=True).stdout.strip())
    out = subprocess.run(["node", str(ROOT / "tests" / "js" / script), str(target)], capture_output=True, text=True, timeout=600, env=env)
    if out.returncode:
        raise AssertionError(out.stderr[-1500:])
    return json.loads(out.stdout.strip().splitlines()[-1])


@unittest.skipUnless(shutil.which("node"), "node gerekli")
class GoalLedgerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r = run("goal_ledger.js", HTML)

    def test_real_matches(self):
        self.assertEqual(self.r["errors"], [])
        self.assertGreaterEqual(len(self.r["real"]), 77)
        self.assertEqual([x["t"] for x in self.r["real"] if not x["ok"]], [])       # her golde +1, son satır = maç skoru
        self.assertEqual([x["t"] for x in self.r["real"] if not x["again"]], [])    # yeniden açınca değişmez
        self.assertEqual([x["t"] for x in self.r["real"] if not x["sameUnderWrongProviderScore"]], [])
        manisa = next(x for x in self.r["real"] if x["t"].startswith("Manisa FK 6-2"))
        self.assertEqual([y["score"] for y in manisa["rows"]], ["1–0", "2–0", "3–0", "3–1", "4–1", "5–1", "5–2", "6–2"])

    def test_edge_cases(self):
        s = self.r["syn"]
        self.assertEqual(s["tekGol"], ["23 1–0 e"])
        self.assertEqual(s["kendiKalesine"], ["9 0–1 d", "50 1–1 e"])
        self.assertEqual(s["penaltiVeKacan"], ["11 1–0 e", "60 1–1 d"])
        self.assertEqual(s["varIptal"], ["10 1–0 e", "80 1–1 d"])
        self.assertEqual(s["uzatma"], ["45+2 1–0 e", "46 1–1 d", "90+3 2–1 e", "90+5 3–1 e"])
        self.assertEqual(s["ayniDakika"], ["60 1–0 e", "60 1–1 d"])
        self.assertEqual(s["ciftKayit"], ["11 1–0 e", "30 1–1 d"])
        self.assertEqual(s["ikiGercekGol"], ["60 1–0 e", "61 2–0 e"])
        self.assertEqual(s["seriPenalti"], ["20 1–0 e", "70 1–1 d"])

    def test_mismatch_hides_and_logs(self):
        self.assertEqual(self.r["syn"]["uyusmazlik"], ["10 · e"])
        self.assertIn("skor uyuşmuyor 3-0 1-0", self.r["log"])

    def test_live_sequence_never_flickers(self):
        self.assertEqual(self.r["live"], [" @0-0", "12 · e @0-0", "12 1–0 e @1-0", "12 1–0 e | 30 · d @1-0", "12 1–0 e | 30 1–1 d @1-1",
                                          "12 1–0 e | 30 1–1 d @1-1", "12 1–0 e @1-1", "12 1–0 e | 30 1–1 d | 55 1–2 d @1-2",
                                          "12 1–0 e | 30 1–1 d | 55 · d @1-1", "12 1–0 e | 30 1–1 d @1-1", "12 1–0 e | 30 1–1 d | 55 1–2 d @1-2"])

    def test_tff1_score_after_goal_format(self):
        self.assertEqual(self.r["tff"], [["5 1–0 e", "20 2–0 e", "70 2–1 d"]] * 2)


@unittest.skipUnless(shutil.which("node"), "node gerekli")
class GoalWorkerTests(unittest.TestCase):
    def test_worker_scores_on_real_matches(self):
        r = run("goal_worker.mjs", WORKER)
        self.assertEqual(r["bad"], [])
        self.assertGreaterEqual(sum(v[0] for v in r["leagues"].values()), 45)
        self.assertTrue(all(a == b for a, b in r["leagues"].values()))
        self.assertEqual(r["manisa"], ["1-0", "2-0", "3-0", "3-1", "4-1", "5-1", "5-2", "6-2"])
        self.assertTrue(r["twice"])
        self.assertEqual(r["partial"], [[{"home": None, "away": None}, None]])


@unittest.skipUnless(shutil.which("node"), "node gerekli")
class MatchEventsUiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r = run("match_events_ui.js", HTML)

    def test_layout_all_widths_and_themes(self):
        self.assertEqual(self.r["errors"], [])
        self.assertEqual(self.r["bad"], [])
        self.assertEqual(self.r["checked"], 120)

    def test_names_keep_surname_in_two_lines(self):
        for full, shown in zip(["Alexander-Arnold", "Taşkan", "Rodri", "Enes Erol", "Ezeh"], self.r["fit"]):
            self.assertTrue(shown.endswith(full), shown)
        self.assertEqual(self.r["fit"][2:4], ["Rodri", "Enes Erol"])

    def test_shootout_score_and_turkish_round(self):
        self.assertEqual(self.r["pens"], [{"home": 1, "away": 3}, {"home": 5, "away": 4}, None, "Penaltılarla 3-1 Tenerife kazandı",
                                          "Toplamda 4-3 Lyon kazandı", "Son 16 Turu", "17. Hafta"])

    def test_two_sources_never_repeat_a_substitution_or_card(self):
        self.assertEqual(self.r["repeats"], [])
        self.assertGreaterEqual(self.r["dropped"], 30)          # düzeltmeden önce bu satırlar ekranda iki kez görünüyordu
        self.assertEqual(self.r["keep"], [2, 2, 2, 2])          # gerçekten ayrı olaylar korunur

    def test_every_event_kind_has_its_icon(self):
        self.assertEqual(self.r["kinds"], ["goal", "penalty", "missed-penalty", "own-goal", "disallowed", "yellow", "goal", "sub",
                                           "second-yellow", "red", "var", "disallowed", "goal"])
        self.assertEqual(self.r["scores"], ["1–0", "1–1", "1–2", "2–2", "3–2"])
        self.assertEqual(self.r["dividers"], ["Devre Arası 2–2", "Maç Sonu 3–2"])
        self.assertTrue(self.r["extra"])

    def test_empty_live_and_tap(self):
        self.assertEqual(self.r["empty"], ["Maç henüz başlamadı", "Henüz önemli bir olay yok", "Bu maç için olay bilgisi yok"])
        self.assertEqual(self.r["goalless"], ["Devre Arası 0–0", "Maç Sonu 0–0"])
        self.assertEqual(self.r["live"], [[False], [False, True], [False, False]])
        self.assertTrue(self.r["tap"].startswith("player|"))


if __name__ == "__main__":
    unittest.main()
