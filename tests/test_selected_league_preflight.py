import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class SelectedLeaguePreflightTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from sync import preflight_selected_leagues
        cls.preflight = preflight_selected_leagues

    def test_default_scope_has_four_seasons_and_fourteen_leagues(self):
        self.assertEqual(len(self.preflight.LEAGUES), 14)
        self.assertEqual(self.preflight.SEASONS, ["2023", "2024", "2025", "2026"])

    def test_preflight_requires_exact_api_season_and_nonempty_rosters(self):
        ok = {"seasonId": "2026", "clubs": [{"id": "1"}, {"id": "2"}], "name": "League"}
        row, reason = self.preflight.validate_competition_payload("TR1", "2026", ok)
        self.assertEqual(row["club_count"], 2)
        self.assertEqual(reason, "OK")

        missing = {"seasonId": "2025", "clubs": [{"id": "1"}]}
        row, reason = self.preflight.validate_competition_payload("TR1", "2026", missing)
        self.assertIsNone(row)
        self.assertIn("API sezonu 2025", reason)

        empty = {"seasonId": "2026", "clubs": []}
        row, reason = self.preflight.validate_competition_payload("TR1", "2026", empty)
        self.assertIsNone(row)
        self.assertEqual(reason, "takım listesi boş")

    def test_roster_workflow_dispatches_detail_preload_only_after_all_rosters(self):
        workflow = (ROOT / ".github/workflows/import-14-league-squads-budgeted.yml").read_text(encoding="utf-8")
        self.assertIn("actions: write", workflow)
        self.assertIn("needs: [preflight, import-rosters]", workflow)
        self.assertIn("needs.import-rosters.result == 'success'", workflow)
        self.assertIn('workflow_id: "refresh-all-imported-player-profiles.yml"', workflow)

    def test_worker_workflow_limits_concurrency_and_uses_new_target(self):
        workflow = (ROOT / ".github/workflows/import-14-league-squads-budgeted.yml").read_text(encoding="utf-8")
        self.assertIn("max-parallel: 2", workflow)
        self.assertIn("TM_TEAMS_ONLY: \"0\"", workflow)
        self.assertIn("TM_CURRENT_SEASON: \"2026\"", workflow)
        self.assertIn("tm_storage_budget_status", workflow)


if __name__ == "__main__":
    unittest.main()
