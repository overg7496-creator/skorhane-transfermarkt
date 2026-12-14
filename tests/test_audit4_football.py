"""Denetim 4 regresyon testleri: futbol mantığı, Android geri tuşu ve kadro dizilişleri.
Gerçek public/index.html tarayıcıda (Playwright/Chromium) çalıştırılır; veri sağlayıcı yanıtları taklittir."""
import json
import os
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HTML = ROOT / "public" / "index.html"


def node_json(script, *args):
    env = dict(os.environ)
    root = subprocess.run(["npm", "root", "-g"], capture_output=True, text=True).stdout.strip()
    env["NODE_PATH"] = root
    out = subprocess.run(["node", str(ROOT / "tests" / "js" / script), str(HTML), *args], capture_output=True, text=True,
                         timeout=600, check=True, env=env).stdout
    return json.loads(out.strip().splitlines()[-1])


@unittest.skipUnless(shutil.which("node"), "node gerekli")
class FootballLogicTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r = node_json("football_logic.js")

    def test_own_goal_goes_to_opponent_score_with_any_provider_semantics(self):
        self.assertEqual(self.r["og_actor_header"], ["1-0"])
        self.assertEqual(self.r["og_credit_nolineup"], "1-0")  # eskiden 0-1
        self.assertEqual(self.r["og_actor_nolineup"], "1-0")
        self.assertEqual(self.r["og_credit_homeScorers"], ["Milan Škriniar(KK)"])

    def test_own_goal_not_counted_as_players_goal(self):
        self.assertEqual(json.loads(self.r["og_actor_badge"])["goal"], 0)
        self.assertEqual(json.loads(self.r["og_actor_badge"])["og"], 1)
        self.assertEqual(json.loads(self.r["flag_og_badge"])["goal"], 0)
        self.assertIsNone(self.r["og_actor_homeBadge"])

    def test_missed_penalty_not_a_goal(self):
        self.assertEqual(self.r["missed_pen"], "null")

    def test_events_never_override_provider_score_when_inconsistent(self):
        self.assertIsNone(self.r["mismatch"])  # eskiden 2-0 maç 1-1 gösteriliyordu

    def test_multi_events(self):
        m = json.loads(self.r["multi"])
        self.assertEqual(m["fred"]["goal"], 2)
        self.assertEqual(m["kerem"]["goal"], 1)
        self.assertEqual((m["ederson"]["y"], m["ederson"]["r"]), (1, 1))
        self.assertEqual(m["torreira"]["out"], "60")
        self.assertEqual(self.r["multi_header"], "2-1")


@unittest.skipUnless(shutil.which("node"), "node gerekli")
class AndroidBackButtonTests(unittest.TestCase):
    def test_back_closes_layers_in_order_and_double_back_exits(self):
        r = node_json("back_button.js")
        self.assertEqual(r["afterBack1"]["kind"], "league")
        self.assertEqual(r["scroll"]["now"], 900)
        self.assertFalse(r["afterBack2"]["sheet"])
        self.assertTrue(r["drawerClosed"])
        self.assertEqual(r["ai"], {"opened": True, "firstBackClosesModuleOnly": True, "secondBackClosesAi": True})
        self.assertEqual(r["kesfet"], {"opened": True, "firstBackClosesViewer": True, "secondBackClosesKesfet": True})
        self.assertTrue(r["gamesClosed"])
        self.assertTrue(r["authClosed"])
        self.assertEqual(r["home1"], {"result": "back", "exited": False})
        self.assertEqual(r["home2"], {"result": "EXIT", "exited": True})
        self.assertEqual(r["afterTimeout"], {"result": "back", "exited": False})
        self.assertEqual(r["errors"], [])


@unittest.skipUnless(shutil.which("node"), "node gerekli")
class LineupFormationTests(unittest.TestCase):
    def check(self, width, max_label_overlap):
        r = node_json("lineup_formations.js", str(width))
        self.assertEqual(r["errs"], [])
        self.assertEqual(len(r["out"]), 18)
        for name, x in r["out"]:
            with self.subTest(formation=name, width=width):
                self.assertEqual(x["players"], 22)
                self.assertEqual(x["dotOverlap"], 0)
                self.assertEqual(x["outside"], 0)
                self.assertFalse(x["overflowX"])
                self.assertEqual(x["ratingMismatch"], [])
                self.assertEqual(x["goal5"], "1/2")
                self.assertEqual(x["own3"], "1/0")
                self.assertEqual(x["missed7"], 0)
                self.assertEqual(x["red9"], 1)
                self.assertTrue(x["out8"])
        self.assertLessEqual(sum(x["labelOverlap"] for _, x in r["out"]), max_label_overlap)

    def test_360(self):
        self.check(360, 3)

    def test_412(self):
        self.check(412, 1)

    def test_desktop(self):
        self.check(1280, 4)
