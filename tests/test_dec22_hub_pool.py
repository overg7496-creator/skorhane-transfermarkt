"""22 Ara: merkez + işçi havuzu. Bir Durable Object'e aynı anda gelen istekler tek bağlamı (50 alt istek, 6 bağlantı) paylaşır; canlıda yoğun
anda istekler "Too many subrequests" ile düşüyor, PitchAPI devre kesicisi herkes için açılıyordu. Test her nesneyi ayrı modül kopyasıyla
(ayrı isolate) ve nesne başına 50 alt istek sınırıyla çalıştırır. Aynı test eski kodda 289 reddedilen istek ve parça başına 28–34 eksik lig üretti."""
import json
import os
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class HubPoolTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        run = subprocess.run(["node", str(ROOT / "tests" / "js" / "hub_pool.mjs"), str(ROOT / "SkorHane-Worker.js")], capture_output=True, text=True, timeout=180, env=dict(os.environ))
        assert run.returncode == 0, run.stderr[-3000:]
        cls.r = json.loads(run.stdout.strip().splitlines()[-1])

    def test_burst_never_hits_the_subrequest_limit(self):
        b = self.r["burst"]
        self.assertEqual((b["status"], b["failed"], b["limited"]), ([200] * 8, [0] * 8, 0))
        self.assertLessEqual(b["maxPerObject"], 50)
        self.assertGreaterEqual(b["objects"], 8)  # merkez + en az 7 işçi
        self.assertFalse(b["leak"])  # iç başlıklar kullanıcıya gitmez
        c = self.r["count"]
        self.assertEqual((c["places"], c["redirect"]), (["eeur"], ["manual"]))
        self.assertEqual((c["free"], c["local"], c["waiters"], c["runners"]["busyNow"]), (True, 0, 0, 0))
        self.assertEqual(c["stats"]["sent"], c["stats"]["run"] - 1)

    def test_every_provider_call_is_counted_once_in_the_hub(self):
        c, w, s = self.r["count"], self.r["wake"], self.r["sameIso"]
        self.assertGreater(c["espn"], 200)
        self.assertEqual((c["hub"], c["left"]), (c["espn"], 0))
        self.assertEqual((s["added"], s["ok"]), (s["real"], True))  # aynı isolate'te iki kez eklenmez
        # Bellek boşalınca (10 sn boşta) yazılmamış sayım kaybolmaz; nesne aynı isolate'te yeniden kurulursa iki kez eklenmez
        self.assertEqual((w["before"], w["sameIso"], w["fresh"]), (w["espn"],) * 3)

    def test_runner_results_are_shared_through_the_hub(self):
        s = self.r["shared"]
        self.assertGreater(s["firstFetched"], 0)
        self.assertEqual((s["againScoreboard"], s["againCacheGet"], s["ok"], s["cacheMsgs"]), (0, 0, True, True))

    def test_failover_and_saving_mode(self):
        f, s = self.r["failover"], self.r["saving"]
        self.assertEqual((f["status"], f["failed"], f["tried"], f["down"]), ([200, 200], [0, 0], 2, 2))
        self.assertIn(None, f["hub"])  # merkez doluyken işçiler de düşerse Worker kendi hakkıyla yanıtlar
        self.assertEqual((s["runs"], s["failed"], s["hub"].count(None)), (0, [0, 0, 0], 2))
        self.assertEqual(self.r["route"], {"self": 1, "bad": [400, "RUN", True], "quota": 200})

    def test_own_limits_do_not_open_the_provider_breaker(self):
        b = self.r["breaker"]
        self.assertEqual((b["limit"], b["open1"], b["used"], b["after"]), (["limit"], False, 0, "ok"))
        self.assertEqual((b["down"], b["open2"]), (["fail"] * 5 + ["CIRCUIT_OPEN"] * 2, True))  # gerçek kesintide koruma sürer
        self.assertEqual((b["limitRow"], b["pitchFail"]), (8, 5))

    def test_live_state_is_shared(self):
        v = self.r["live"]
        self.assertEqual((v["stale"], v["cleared"], v["back"]), (True, False, False))
        self.assertEqual((v["final"], v["gone"], v["sharedFinals"]), (["FT", 2, 1], False, 1))


if __name__ == "__main__":
    unittest.main()
