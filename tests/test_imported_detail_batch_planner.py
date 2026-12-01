import os
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


class ImportedDetailBatchPlannerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from sync import prepare_imported_detail_batches as planner
        cls.planner = planner

    def test_batches_deduplicated_roster_ids(self):
        with (
            patch.dict(os.environ, {"REQUIRE_COMPLETE_ROSTER_SCOPE": "0"}),
            patch.object(self.planner, "PAGE_SIZE", 2),
            patch.object(
                self.planner, "request_json", side_effect=[
                    [{"id": 1, "tm_id": "123"}, {"id": 2, "tm_id": "123"}],
                    [{"id": 3, "tm_id": "456"}],
                ]
            ),
        ):
            self.assertEqual(self.planner.all_player_ids(), ["123", "456"])

    def test_profile_store_batch_planner_requires_verified_legacy_scope(self):
        source=(ROOT / "sync/prepare_imported_detail_batches.py").read_text(encoding="utf-8")
        self.assertIn("require_verified_legacy_scope", source)
        self.assertIn("PROFILE_SCOPE_SOURCE_SUPABASE_URL", source)
        self.assertIn("PROFILE_SCOPE_VERIFIED", source)

    def test_detail_preload_requires_all_53_verified_roster_scopes(self):
        self.assertEqual(len(self.planner.EXPECTED_SCOPES), 53)
        with self.assertRaisesRegex(RuntimeError, "Roster import is not complete"):
            self.planner.validate_roster_scope_coverage(set())
        self.planner.validate_roster_scope_coverage(set(self.planner.EXPECTED_SCOPES))

    def test_storage_budget_stops_detail_batch_planning(self):
        self.assertIn("WAL", self.planner.stop_reason({
            "database_bytes": 100 * 1048576,
            "wal_bytes": 250 * 1048576,
            "database_plus_wal_bytes": 350 * 1048576,
            "soft_limit_bytes": 300 * 1048576,
            "wal_soft_limit_bytes": 250 * 1048576,
            "combined_soft_limit_bytes": 550 * 1048576,
        }))

    def test_detail_worker_stops_at_soft_storage_limits(self):
        from sync import sync_transfermarkt as sync
        source=(ROOT / "sync/sync_transfermarkt.py").read_text(encoding="utf-8")
        self.assertIn('rpc("tm_storage_budget_status", {})', source)
        budget = {
            "database_bytes": 12 * 1048576,
            "wal_bytes": 250 * 1048576,
            "database_plus_wal_bytes": 262 * 1048576,
            "soft_limit_bytes": 300 * 1048576,
            "wal_soft_limit_bytes": 250 * 1048576,
            "combined_soft_limit_bytes": 550 * 1048576,
        }
        self.assertIn("WAL", sync.storage_budget_stop_reason(budget))

    def test_workflow_uses_two_workers_and_prebuilds_all_snapshots(self):
        workflow=(ROOT / ".github/workflows/refresh-all-imported-player-profiles.yml").read_text(encoding="utf-8")
        self.assertIn("max-parallel: 2", workflow)
        self.assertIn("TM_DETAIL_PLAYER_IDS", workflow)
        self.assertIn("tm_storage_budget_status", workflow)
        self.assertIn("TM_DETAIL_REQUESTED_ENDPOINTS", workflow)
        self.assertIn("refresh_player_profile_snapshots.py", workflow)
        self.assertIn("needs: [plan, enrich]", workflow)


if __name__ == "__main__":
    unittest.main()
