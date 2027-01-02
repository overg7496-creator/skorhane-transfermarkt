"""22 Ara Madde 1-kota: merkez nesnesi (Durable Object), günlük + aylık kota tablosu, 10 ms işlemci sınırının dışına taşınan ağır işler.
Ağ sahte; nesnenin SQLite'ı node:sqlite ile gerçek SQL çalıştırır."""
import json
import os
import re
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKER = ROOT / "SkorHane-Worker.js"


class HubTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        run = subprocess.run(["node", str(ROOT / "tests" / "js" / "hub.mjs"), str(WORKER)], capture_output=True, text=True, timeout=120, env=dict(os.environ))
        assert run.returncode == 0, run.stderr[-2000:]
        cls.r = json.loads(run.stdout.strip().splitlines()[-1])
        cls.src = WORKER.read_text(encoding="utf-8")

    def test_requests_run_in_hub_and_are_shared(self):
        f = self.r["forward"]
        self.assertEqual((f["first"]["status"], f["first"]["hub"]), (200, "RUN"))
        self.assertEqual((f["second"]["hub"], f["second"]["net"]), ("HIT", 0))  # hazır yanıt: ağ yok
        self.assertTrue(f["sameBody"])
        self.assertEqual(f["joined"], ["JOIN", "JOIN", "JOIN", "RUN"])  # aynı anda gelen 4 istek tek hesap
        self.assertEqual((f["joinedSame"], f["dup"]), (1, 0))
        self.assertEqual(f["place"], ["hub-v1", "eeur"])

    def test_local_paths_and_private_requests(self):
        self.assertEqual(self.r["local"]["forwarded"], 0)
        self.assertEqual(self.r["local"]["hub"], [None, None, None])
        self.assertEqual(self.r["notShared"], ["RUN", "RUN", "RUN"])  # yetkili ya da ?refresh= isteği hazır yanıttan verilmez (HIT/JOIN olmaz)

    def test_persistent_cache_in_hub(self):
        p = self.r["persist"]
        self.assertEqual(p["wrote"], ["uzun:1", "uzun:buyuk", "pitch:cron-state:v2", "diag:result:v1"])  # kısa ömürlü kayıt Supabase'e gitmez
        self.assertEqual((p["k"], p["u"], p["bigSame"], p["readCalls"]), ({"a": 1}, {"a": "ü"}, True, 0))
        self.assertGreater(p["parts"], 1)
        self.assertEqual(p["partsAfter"], 1)  # küçülen kaydın eski parçaları silinir
        self.assertEqual((p["shared"], p["sharedCalls"]), ({"s": 9}, 1))
        self.assertEqual((p["none"], p["absentCalls"]), ([None, None], 1))
        self.assertEqual((p["d"], p["dbCalls"]), ([{"v": 5}, {"v": 5}], 1))
        self.assertEqual((p["swept"], p["again"], p["gone"]), (1, 0, 0))
        self.assertEqual(p["stale"], [{"a": 1}, True])  # süresi dolan kayıt son doğru kopya olarak duruyor
        self.assertEqual(p["sqlError"], "")

    def test_cron_runs_in_its_own_object(self):
        c = self.r["cron"]
        self.assertIn(["jobs-v1", "weur"], c["first"])
        # Madde 7 ve 1: aynı dakikada maç deposu ve günün listesi nesneleri de çağrılır; başka nesne uyandırılmaz
        self.assertEqual(c["first"][0], ["pump-v1", "eeur"])  # 25 Ara: Worker yalnız zamanlayıcıyı çağırır, diğer çağrılar oradan çıkar
        self.assertEqual([x for x in c["first"][1:] if x[0] != "jobs-v1" and not (re.fullmatch(r"pitch-20\d\d|board-(src|bb|arc|ref|pl|ss|tf|20\d\d-\d\d-\d\d)", x[0]) and x[1] == "eeur")], [])
        self.assertTrue(c["state"] and c["localCalls"])
        self.assertEqual(c["busy"], {"busy": True})
        self.assertGreaterEqual(c["after"]["ms"], 0)  # süreyi ve sayımları çağıran toplar
        self.assertIsInstance(c["after"]["stats"], list)

    def test_fallback_when_hub_fails(self):
        f = self.r["fallback"]
        self.assertEqual(f["status"], [200, 200, 200])
        self.assertEqual(f["hub"], [None, None, None])
        self.assertEqual(f["tried"], 1)  # ikinci hatadan sonra kısa süre denenmez
        self.assertTrue(f["logged"])
        self.assertFalse(f["leak"])
        self.assertEqual(self.r["noBinding"]["status"], 200)
        b = self.r["budget"]
        self.assertEqual((b["status"], b["hub"], b["tried"], b["pausedMin"]), ([200, 200], [None, None], 1, 10))

    def test_quota_status_daily_and_monthly(self):
        q = self.r["quota"]
        for p in ["sportscore", "api-football", "oddspapi", "espn", "pitchapi", "thesportsdb", "football-data", "wikipedia", "wikidata", "youtube",
                  "image-cdn", "instagram", "iddaa", "tff", "other", "supabase"]:
            self.assertIn(p, q["ids"])
        for p in ["workers", "kv-read", "kv-write", "do-request", "do-second", "do-row-read", "do-row-write"]:
            self.assertIn(p, q["platform"])
        self.assertTrue(q["every"] and q["hub"])
        if q["sameMonth"]:
            self.assertEqual(q["espn"][1] - q["espn"][0], 400)  # dün 400 istek + bugün
        self.assertEqual(q["colo"], "FRA")
        self.assertGreater(q["histCalls"], 0)
        self.assertEqual(q["histCalls2"], 0)
        self.assertFalse(q["secretLike"])

    def test_memory_cache_is_bounded_by_size(self):
        m = self.r["mem"]
        self.assertTrue(m["ok"] and m["last"] and m["dropped"] and m["zero"])
        self.assertFalse(m["first"])
        self.assertGreater(m["ratio"], 0.8)

    def test_wrangler_binding_uses_free_sqlite_class(self):
        text = re.sub(r"^\s*//.*$", "", (ROOT / "wrangler.jsonc").read_text(encoding="utf-8"), flags=re.M)
        cfg = json.loads(text)
        self.assertEqual(cfg["durable_objects"]["bindings"], [{"name": "SK_HUB", "class_name": "SkHub"}])
        self.assertEqual(cfg["migrations"], [{"tag": "v1-skhub", "new_sqlite_classes": ["SkHub"]}])
        self.assertIn("export { SkHub };", self.src)
        self.assertNotIn("new_classes", json.dumps(cfg))


if __name__ == "__main__":
    unittest.main()
