"""Madde 1-kota (22 Ara): merkez nesnelerinin (Durable Object) günlük süre ve satır hakkı — sahte ağ, gerçek Worker kodu.

Canlı ölçüm (22 Ara 21:09 UTC): 525 sn işlemci süresine karşılık 106.425 sn etkin süre. Neden: istek bittikten sonra da çalışan süre sayaçları."""
import datetime, json, os, re, subprocess, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKER = ROOT / "SkorHane-Worker.js"


class ObjectBudgetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        env = {**os.environ, "NODE_NO_WARNINGS": "1"}
        out = subprocess.run(["node", str(ROOT / "tests" / "js" / "do_budget.mjs"), str(WORKER)], capture_output=True, text=True, timeout=120, env=env)
        assert out.returncode == 0, out.stderr[-2000:]
        cls.r = json.loads(out.stdout.strip().splitlines()[-1])

    def test_no_timer_stays_open_after_a_request(self):
        t = self.r["timers"]
        self.assertGreater(t["reading"], 0)  # gövde okunana kadar sınır sürer
        self.assertEqual([t[k] for k in ("json", "text", "buffer", "missingOpen", "brokenOpen", "slowOpen", "raceOpen", "unreadLater", "lateOpen", "end")], [0] * 10)
        self.assertEqual((t["missing"], t["broken"], t["slow"], t["slowMs"], t["clone"], t["lateRead"]), (404, "fetch failed", "TimeoutError", True, 1, 1))
        self.assertEqual(t["race"], [5, "geç", "iş", "süre"])
        self.assertEqual(self.r["open"], 0)  # dakikalık görev bittikten sonra da açık sayaç yok

    def test_seconds_are_not_lost_by_rounding(self):
        self.assertTrue(self.r["round"])
        self.assertEqual(self.r["roundZero"], [0, 0, 0, 3])

    def test_counts_after_the_answer_survive_sleep_once(self):
        s = self.r["stow"]
        self.assertEqual((s["before"], s["left"], s["next"], s["again"]), (0, 0, 3, 0))

    def test_every_object_gets_the_totals_of_the_day(self):
        c = self.r["cron"]
        self.assertEqual(c["paths"], ["/__board", "/__cron", "/__pump", "/__store"])
        self.assertTrue(c["totals"] and c["used"])
        self.assertEqual(c["flush"], 2)  # bütün nesnelerin sayımı tek yazma; ikincisi Worker'da süren depo doldurmanın
        self.assertLessEqual(c["reads"], 3)
        self.assertEqual(c["paused"], "do-row-read")  # %60 geçilince arka plan doldurma durur
        self.assertEqual(c["keep"], "")  # güncel sezonun maçları ve resmî lig defteri %90'a kadar sürer
        self.assertLessEqual(c["past"], 2)
        self.assertGreaterEqual(c["now"], 1)

    def test_minute_job_is_one_call_for_the_worker(self):
        # 25 Ara ölçümü (24 saat, 1.435 çağrı): görev nesneleri Worker'dan tek tek çağrılırken 575 çağrı 10 ms işlemci sınırını aşıyordu (p99 22 ms).
        m, c = self.r["minute"], self.r["cron"]
        self.assertEqual((m["quiet"], m["again"]), (["pump-v1/__pump"], ["pump-v1/__pump"]))
        self.assertEqual(m["flush"], 1)
        self.assertGreaterEqual(m["counted"], 10)  # zamanlayıcının yaptığı çağrılar günlük haktan düşülür
        self.assertEqual((m["pumpStow"], m["days"]), (0, 0))  # dakikada boşuna satır yazılmaz
        # 26 Ara ölçümü: depo dolarken kalan işi Worker sürdürünce 358 çağrının 4'ü yine 10 ms'yi geçti (en çok 13,5 ms). Etkin süre bolken beklemeler nesnededir …
        self.assertEqual(self.r["inside"]["own"], ["pump-v1/__pump"])
        self.assertGreaterEqual(self.r["inside"]["fills"], 2)
        # … günün etkin süresi 30.000 saniyeyi geçtiyse eskisi gibi Worker'da sürer: 1 + en çok 7
        self.assertEqual(c["own"][0], "pump-v1/__pump")
        self.assertEqual(set(c["own"][1:]), {"pitch-%d/__store" % self.season()})
        self.assertLessEqual(len(c["own"]), 8)

    def test_minute_job_survives_a_broken_object(self):
        m = self.r["minute"]
        self.assertEqual(m["back"][-1], "pump-v1/__pump")
        self.assertTrue({"jobs-v1/__cron", "board-gün/__board", "board-src/__board", "board-bb/__board"} <= set(m["back"]))  # eski yol: Worker kendisi çağırır
        self.assertEqual(m["backFlush"], 1)
        self.assertEqual((m["noJobs"], m["jobsFail"]), (["pump-v1/__pump"], [[1, "jobs-v1"]]))  # görev nesnesi bozulursa zamanlayıcı üstlenir ve kaydeder

    @staticmethod
    def season():
        d = datetime.datetime.now(datetime.timezone.utc)
        return d.year if d.month >= 7 else d.year - 1

    def test_budgets_leave_room_for_the_measured_difference(self):
        for k, (limit, budget) in self.r["budgets"].items():
            self.assertLessEqual(budget, limit * .9, k)
        # 23 Ara ölçümü: yazılan satır sayacımız Cloudflare'inkiyle aynı (66.877/67.130), etkin süre ise 1,68 kat yüksek (10.122/6.025 sn)
        self.assertLessEqual(self.r["budgets"]["do-row-read"][1], self.r["budgets"]["do-row-read"][0] * .8)
        self.assertLessEqual(self.r["budgets"]["do-second"][1] * 1.68, self.r["budgets"]["do-second"][0])

    def test_source_rules(self):
        s = WORKER.read_text(encoding="utf-8")
        code = "\n".join(l for l in s.splitlines() if not l.lstrip().startswith("//"))
        self.assertNotIn("AbortSignal.timeout(", code)
        for m in re.finditer(r"Promise\.race\(", code):  # yarışan bekleme zamanlayıcısını kapatmalı
            self.assertIn("clearTimeout(", code[max(0, m.start() - 400):m.start() + 700], code[m.start():m.start() + 160])
        # Süre sınırı olmayan dış istek yok: yalnız canlı akış (nesneye girmez), kendi hedefimiz ve tarayıcı betiği ayrıdır.
        free = []
        for m in re.finditer(r"(?<![\w.])fetch\(", code):
            d, k = 0, m.end() - 1
            while True:
                d += {"(": 1, ")": -1}.get(code[k], 0)
                if d == 0:
                    break
                k += 1
            call = code[m.start():k + 1]
            if "signal" not in call and not re.match(r"fetch\((request|location\.href|url, opt|r\))", call) and "/live/stream" not in call:
                free.append(call[:160])
        self.assertEqual(free, [])


if __name__ == "__main__":
    unittest.main()
