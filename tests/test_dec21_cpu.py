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
        self.assertIn('const usDay = espnUsDay(Date.parse(date + "T20:30:00Z")), usPrev = espnUsDay(Date.parse(date + "T00:00:00Z"));', s)
        self.assertIn('await Promise.allSettled([quotaRefresh(env), ssDailyUsed(env), opQuotaLoad(env), altQuotaLoad(env, "dino"), afQuotaSync(env), hubQuotaHistory(env), hubPlace(env)]);', s)


class PitchMatchSlimTests(unittest.TestCase):
    def test_unused_live_fields_removed_used_kept(self):
        src = WORKER.read_text(encoding="utf-8")
        i = src.index("function pitchMatchSlim(")
        fn = src[i:src.index("function pitchMatchBodyDedupe(", i)]
        js = fn + """
        const b={match:{lineups:[1]},pitch:{players:[{id:1}],live:{status:'2H',stats:{a:1},home_team:{name:'A'},lineups:{x:new Array(50).fill(1)},on_pitch:[1],stats_halves:{h:1}}}};
        const s=pitchMatchSlim(b);
        console.log(JSON.stringify({keys:Object.keys(s.pitch.live).sort(),players:s.pitch.players.length,match:s.match.lineups.length,origKept:'lineups' in b.pitch.live,none:pitchMatchSlim({match:{}}),same:pitchMatchSlim(s)===s}));"""
        r = json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True).stdout)
        self.assertEqual(r["keys"], ["home_team", "stats", "status"])
        self.assertEqual((r["players"], r["match"]), (1, 1))
        self.assertTrue(r["origKept"])  # önbellekteki nesne yerinde değiştirilmez
        self.assertEqual(r["none"], {"match": {}})
        self.assertTrue(r["same"])

    def test_client_does_not_read_removed_fields(self):
        html = (ROOT / "public" / "index.html").read_text(encoding="utf-8")
        for k in ["live.lineups", ".on_pitch", "stats_halves"]:
            self.assertNotIn(k, html)

    def test_cron_one_match_per_tick(self):
        src = WORKER.read_text(encoding="utf-8")
        self.assertIn("const room = Math.max(1, Math.min(1, Math.floor((BUDGET - used() - 6) / 4)));", src)


if __name__ == "__main__":
    unittest.main()
