from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class DatabasePerformanceIndexTests(unittest.TestCase):
    def test_team_season_appearance_index_matches_worker_filters(self):
        migration = ROOT / "supabase/migrations/20261204150456_index_tm_appearances_team_season_date.sql"
        sql = migration.read_text(encoding="utf-8").lower()
        worker = (ROOT / "SkorHane-Worker.js").read_text(encoding="utf-8")

        self.assertIn("create index if not exists tm_appearances_team_season_date_idx", sql)
        self.assertIn("payload->'club'->>'id'", sql)
        self.assertIn("payload->>'season_id'", sql)
        self.assertIn("played_at desc", sql)
        self.assertIn('payload->club->>id=eq.', worker)
        self.assertIn('payload->>season_id=eq.', worker)


if __name__ == "__main__":
    unittest.main()
