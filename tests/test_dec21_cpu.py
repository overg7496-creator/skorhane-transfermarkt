"""21 Ara Madde 1.a: /fixtures CPU iyileştirmesi (takım adı normalleştirme belleği, tekilleştirme) — sonuç değişmez."""
import json, os, subprocess, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKER = ROOT / "SkorHane-Worker.js"


class TeamNormCpuTests(unittest.TestCase):
    def test_same_result_as_before(self):
        out = subprocess.run(["node", str(ROOT / "tests" / "js" / "team_norm_equiv.mjs"), str(WORKER)], capture_output=True, text=True, check=True, timeout=60).stdout
        r = json.loads(out.strip().splitlines()[-1])
        self.assertEqual(r["checked"], 40)
        self.assertEqual(r["mismatch"], [])
        self.assertEqual(r["matches"], [True, True, False, True, False, True])  # U19 ayrımı korunur
        self.assertTrue(r["memo"] and r["same"])

    def test_wiring(self):
        s = WORKER.read_text(encoding="utf-8")
        self.assertIn('.normalize("NFD").replace(/[\\u0300-\\u036f]/g, "").toLowerCase()', s)
        fn = s[s.index("function pitchTeamTextNorm("):s.index("const TEAM_VARIANTS_MEMO")]
        self.assertNotIn('.split("").filter(', fn)
        self.assertIn("const TEAM_VARIANTS_MEMO = new Map();", s)
        self.assertIn("const old=unique[i],oldDate=uniqueDates[i];", s)
        self.assertIn('const rangeMode = addDays(date, -1).replace(/-/g, "") + "-" + date.replace(/-/g, "")', s)
        self.assertIn("await Promise.allSettled([quotaRefresh(env), ssDailyUsed(env), opQuotaLoad(env), afQuotaSync(env)]);", s)


if __name__ == "__main__":
    unittest.main()
