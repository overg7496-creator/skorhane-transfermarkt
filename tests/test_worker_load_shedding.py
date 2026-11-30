import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class WorkerLoadSheddingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.workflow = (ROOT / ".github" / "workflows" / "backfill-14-league-player-details.yml").read_text(encoding="utf-8")
        cls.worker_workflow = (ROOT / ".github" / "workflows" / "reusable-refresh-14-league-player-details-worker.yml").read_text(encoding="utf-8")
        cls.sync = (ROOT / "sync" / "sync_transfermarkt.py").read_text(encoding="utf-8")
        cls.planner = (ROOT / "sync" / "prepare_player_detail_workers.py").read_text(encoding="utf-8")
        cls.verifier = (ROOT / "sync" / "verify_player_detail_snapshots.py").read_text(encoding="utf-8")

    def test_all_four_twenty_worker_waves_are_shed_to_two_concurrent_jobs(self):
        self.assertEqual(self.workflow.count("max-parallel: 2"), 4)
        self.assertNotIn("max-parallel: 20", self.workflow)
        self.assertIn("two", self.workflow.lower())

    def test_worker_timeout_and_retry_budget_handle_cloudflare_522(self):
        self.assertIn('HTTP_TIMEOUT_SECONDS: "120"', self.worker_workflow)
        self.assertIn('SUPABASE_HTTP_TIMEOUT_SECONDS: "120"', self.worker_workflow)
        self.assertIn('SUPABASE_HTTP_MAX_ATTEMPTS: "8"', self.worker_workflow)
        self.assertEqual(self.worker_workflow.count("SUPABASE_HTTP_MAX_ATTEMPTS:"), 1)

    def test_supabase_retry_handles_cloudflare_origin_timeouts(self):
        block = self.sync.split("def supabase_http_request(", 1)[1].split("\ndef ", 1)[0]
        for status in ("520", "522", "523", "524"):
            with self.subTest(status=status):
                self.assertIn(status, block)
        self.assertIn("retry_after", block)
        self.assertIn("wait_seconds = min(180", block)

    def test_planner_and_verifier_retry_cloudflare_origin_timeouts(self):
        for label, source in (("planner", self.planner), ("verifier", self.verifier)):
            with self.subTest(component=label):
                for status in ("520", "522", "523", "524"):
                    self.assertIn(status, source)
                self.assertIn("retry_after", source)
                self.assertIn('SUPABASE_HTTP_MAX_ATTEMPTS", "8"', source)

    def test_planner_uses_small_db_batches_and_retries_market_value_522(self):
        self.assertIn("BATCH = 50", self.planner)
        current_values = self.planner.split("def fetch_current_values(", 1)[1].split("\ndef ", 1)[0]
        for status in ("520", "522", "523", "524"):
            self.assertIn(status, current_values)
        self.assertIn("retry_after", current_values)
        self.assertIn("timeout=HTTP_TIMEOUT", current_values)

    def test_only_fixed_player_ids_are_retried_by_the_new_run(self):
        self.assertIn("parse_detail_player_ids_from_env", self.sync)
        self.assertIn("Sabit işçi kapsamı veritabanıyla eşleşmiyor", self.sync)


if __name__ == "__main__":
    unittest.main()
