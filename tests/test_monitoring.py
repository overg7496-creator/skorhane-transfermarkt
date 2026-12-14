"""İzleme sistemi regresyon testleri (Worker gerçek kodu + taklit sağlayıcılar; arayüz Playwright ile)."""
import json
import os
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def run(cmd):
    env = dict(os.environ)
    env["NODE_PATH"] = subprocess.run(["npm", "root", "-g"], capture_output=True, text=True).stdout.strip()
    out = subprocess.run(cmd, capture_output=True, text=True, timeout=300, check=True, env=env, cwd=ROOT).stdout
    return json.loads(out.strip().splitlines()[-1])


@unittest.skipUnless(shutil.which("node"), "node gerekli")
class WorkerMonitoringTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = Path("/tmp/skorhane-monitor-test.mjs")
        tmp.write_text((ROOT / "SkorHane-Worker.js").read_text(encoding="utf-8"), encoding="utf-8")
        cls.r = run(["node", "tests/js/monitoring.mjs", str(tmp)])

    def test_frozen_live_match_detected_and_recovers(self):
        self.assertFalse(self.r["t0"]["stale"])
        self.assertEqual((self.r["after7minNoChange"]["stale"], self.r["after7minNoChange"]["reason"]), (True, "no-change"))
        self.assertFalse(self.r["afterUpdate"]["stale"])

    def test_provider_outage_marks_old_data_and_recovers(self):
        self.assertEqual((self.r["providerDown"]["stale"], self.r["providerDown"]["reason"]), (True, "provider"))
        self.assertEqual(self.r["providerBack"], {"elapsed": "76", "stale": False, "reason": ""})

    def test_counters_flushed_without_secrets(self):
        self.assertGreaterEqual(self.r["flushCalls"], 1)
        self.assertGreater(self.r["espn"]["ok"], 0)
        self.assertGreater(self.r["espn"]["fail"], 0)
        self.assertGreater(self.r["pitch"]["fail"], 0)
        self.assertFalse(self.r["secretLeak"])
        self.assertGreater(self.r["liveRows"], 0)

    def test_admin_endpoint_locked(self):
        self.assertEqual(self.r["adminNoToken"], 404)
        self.assertEqual(self.r["adminWrong"], 404)
        self.assertEqual(self.r["adminOk"]["status"], 200)
        self.assertFalse(self.r["adminOk"]["leak"])


@unittest.skipUnless(shutil.which("node"), "node gerekli")
class HealthUiTests(unittest.TestCase):
    def test_stale_marker_and_admin_screen(self):
        r = run(["node", "tests/js/health_ui.js", str(ROOT / "public" / "index.html")])
        self.assertNotIn("st-stale", r["cells"]["fresh"])
        self.assertIn("st-stale", r["cells"]["stale"])
        self.assertIn("12 dakikadır", r["cells"]["stale"])
        self.assertIn("st-stale", r["cells"]["provider"])
        self.assertNotIn("st-stale", r["cells"]["finishedIgnoresFlag"])
        self.assertIn("Ara verildi", r["cells"]["int"])
        self.assertTrue(r["noTokenShowsOnlyInput"])
        self.assertIn("geçersiz", r["wrong"])
        self.assertEqual(len(r["ok"]), 7)
        self.assertTrue(r["headerSent"])
        self.assertFalse(r["overflow"])
        self.assertEqual(r["errors"], [])
