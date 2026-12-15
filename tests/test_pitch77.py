"""77 lig kapsamı, ikili averaj ve yinelenen oyuncu satırı regresyon testleri."""
import json
import re
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKER = ROOT / "SkorHane-Worker.js"


def node(*args):
    out = subprocess.run(["node", *args], capture_output=True, text=True, timeout=300, check=True, cwd=ROOT).stdout
    return json.loads(out.strip().splitlines()[-1])


@unittest.skipUnless(shutil.which("node"), "node gerekli")
class Pitch77Tests(unittest.TestCase):
    def setUp(self):
        self.w = WORKER.read_text(encoding="utf-8")

    def test_cron_uses_full_catalog_not_fixed_30(self):
        self.assertIn("function pitchCronLeagueCodes()", self.w)
        self.assertIn("PITCH_CATALOG_CODES.map(canonicalPitchLeagueCode)", self.w)
        self.assertNotRegex(self.w, r"const PITCH_CRON_LEAGUES = \[")

    def test_cron_rotation_and_subrequest_budget(self):
        tmp = Path("/tmp/skorhane-cron77.mjs")
        tmp.write_text(self.w, encoding="utf-8")
        r = node("tests/js/cron77.mjs", str(tmp))
        # Kullanıcı kararı (15 Ara 2026): yalnız 15 Aralık öncesinde verisi olan 49 lig işlenir (yeni lig yok).
        self.assertEqual(r["leagueCount"], 49)
        self.assertEqual(r["coveredLeagues"], 49)
        self.assertLessEqual(r["ticksToCoverAll"], 45)
        self.assertLess(r["maxSubrequestsPerTick"], 45)  # Cloudflare ücretsiz plan sınırı 50

    def test_shared_turkish_display_names_not_used_for_provider_match(self):
        self.assertIn("function pitchSharedMetaNames()", self.w)
        self.assertIn("if(!league)throw new Error(", self.w)

    def test_head_to_head(self):
        r = node("tests/js/h2h.mjs", str(WORKER))
        self.assertEqual(r, {"complete": "A*B*C", "incomplete": "BAC", "three": "YZX"})

    def test_ingest_dedupes_same_player_with_two_provider_ids(self):
        self.assertIn("seenName.has(sameKey(row))", self.w)
