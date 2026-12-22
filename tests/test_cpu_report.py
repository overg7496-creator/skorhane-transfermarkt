"""Madde 1.a: yol bazında CPU raporu betiği (ağ yok; ayrıştırma ve yol normalleştirme)."""
import importlib.util, json, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("wcr", ROOT / "scripts" / "worker_cpu_report.py")
wcr = importlib.util.module_from_spec(spec); spec.loader.exec_module(wcr)


class CpuReportTests(unittest.TestCase):
    def test_norm_path(self):
        self.assertEqual(wcr.norm_path("/player-profile?tm=123"), "/player-profile")
        self.assertEqual(wcr.norm_path("/oyuncu/418560/erling-haaland"), "/oyuncu/:id/erling-haaland")
        self.assertEqual(wcr.norm_path(""), "/")

    def test_no_wrangler_tail_and_logs_enabled(self):
        wf = (ROOT / ".github" / "workflows" / "worker-cpu-metrics.yml").read_text(encoding="utf-8")
        code = "\n".join(l for l in wf.splitlines() if not l.lstrip().startswith("#"))
        self.assertNotIn("wrangler tail", code)
        self.assertNotIn("wrangler", code)
        py = "\n".join(l for l in (ROOT / "scripts" / "worker_cpu_report.py").read_text(encoding="utf-8").splitlines() if not l.lstrip().startswith("#"))
        self.assertNotIn("/tail", py)
        cfg = (ROOT / "wrangler.jsonc").read_text(encoding="utf-8")
        self.assertIn('"observability": { "enabled": true', cfg)
        self.assertIn('"head_sampling_rate": 1', cfg)

    def test_operators_valid(self):
        src = (ROOT / "scripts" / "worker_cpu_report.py").read_text(encoding="utf-8")
        self.assertNotIn('"operator": "p50"', src)  # API p50 kabul etmiyor (canlı 400); median kullanılır
        self.assertIn('"operator": "median"', src)

    def test_worker_and_hub_are_reported_separately(self):
        src = (ROOT / "scripts" / "worker_cpu_report.py").read_text(encoding="utf-8")
        self.assertIn('"$workers.executionModel"', src)
        self.assertIn('("stateless", "Worker (10 ms sınırı): yol bazında")', src)
        self.assertIn('("durableObject", "Merkez nesnesi (çağrı başına 30 sn): yol bazında")', src)
        for name in ("durableObjectsInvocationsAdaptiveGroups", "durableObjectsPeriodicGroups", "durableObjectsSqlStorageGroups"):
            self.assertIn(name, src)
        wf = (ROOT / ".github" / "workflows" / "worker-cpu-metrics.yml").read_text(encoding="utf-8")
        self.assertIn("MINUTES: ${{ github.event.inputs.minutes }}", wf)


    def test_own_counter_is_compared_with_cloudflare(self):
        own = {"do-second": {"used": 7295, "budget": 80000, "providerLimit": 101562}, "do-row-read": {"used": 4720608, "budget": 4000000, "providerLimit": 5000000}}
        out = "\n".join(wcr.compare_own({"do-second": 106425.4, "do-row-read": 5637045, "do-request": 30229}, own))
        self.assertIn("| etkin saniye | 106425 | 7295 | %+1358.9 | 80000 | 101562 | %104.8 |", out)
        self.assertIn("| okunan satır | 5637045 | 4720608 | %+19.4 | 4000000 | 5000000 | %112.7 |", out)
        self.assertIn("| istek | 30229 | ? | ? | ? | ? | ? |", out)   # sayaç okunamazsa 0 yazılmaz
        self.assertIn("| yazılan satır | ? | ? |", out)
        self.assertEqual(len(wcr.compare_own({}, {"error": "x"})), 9)


if __name__ == "__main__":
    unittest.main()
