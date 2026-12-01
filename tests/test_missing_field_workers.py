import os
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "sync"))
import sync_transfermarkt as sync  # noqa: E402


class MissingFieldWorkerTests(unittest.TestCase):
    def _candidate(self, **overrides):
        row = {
            "tm_id": "12345",
            "name": "Test Player",
            "team_name": "Test Club",
            "position": "Forward",
            "photo_url": "https://example.test/player.jpg",
            "current_market_value_eur": 1000000,
            "last_felipe_synced_at": "2999-01-01T00:00:00+00:00",
            "needs_photo": False,
            "needs_position": False,
            "needs_market_value": False,
            "needs_current_season_stats": False,
            "worker_competition_id": "TR1",
            "worker_shard_id": 1,
            "worker_club_id": "738",
        }
        row.update(overrides)
        return row

    def test_explicit_detail_worker_reads_only_its_fixed_ids_queue_states(self):
        expected = {"12345": {"status": "blocked"}, "54321": {"status": "completed"}}
        with patch.object(sync, "load_player_detail_queue_states", return_value=expected) as load_states:
            states = sync.load_worker_detail_queue_states(["12345", "54321"])
        self.assertEqual(states, expected)
        load_states.assert_called_once_with(tm_ids=["12345", "54321"])

    def test_non_explicit_worker_still_reads_queue_state(self):
        expected = {"12345": {"status": "retry"}}
        with patch.object(sync, "load_player_detail_queue_states", return_value=expected) as load_states:
            states = sync.load_worker_detail_queue_states([])
        self.assertEqual(states, expected)
        load_states.assert_called_once_with()

    def test_bulk_worker_queue_mirror_skips_supabase_roundtrip(self):
        with (
            patch.dict(os.environ, {"TM_DETAIL_PLAYER_IDS": "12345,54321"}),
            patch.object(sync, "db_get") as read,
            patch.object(sync, "db_patch") as write,
        ):
            sync.update_worker_refresh_queue("12345", "running")
        read.assert_not_called()
        write.assert_not_called()

    def test_worker_reads_only_missing_field_view_and_keeps_recently_synced_incomplete_rows(self):
        candidate = self._candidate(needs_market_value=True)
        with (
            patch.dict(os.environ, {
                "TM_DETAIL_COMPETITION_ID": "TR1",
                "TM_DETAIL_WORKER_SHARD": "1",
                "TM_DETAIL_PRESEED_ALL_HISTORY": "true",
            }),
            patch.object(sync, "db_get", return_value=[candidate]) as read,
        ):
            rows = sync.load_pending_player_detail_candidates()

        self.assertEqual(rows, [candidate])
        query = read.call_args.args[0]
        self.assertIn("tm_detail_missing_field_candidates_by_team_worker", query)
        self.assertIn("needs_photo", query)
        self.assertIn("needs_current_season_stats", query)
        self.assertIn("worker_club_id", query)
        self.assertNotIn("last_felipe_synced_at=is.null", query)

    def test_worker_reads_multiple_disjoint_shards_in_one_job(self):
        first = self._candidate(tm_id="12345", worker_shard_id=1, needs_market_value=True)
        second = self._candidate(tm_id="54321", worker_shard_id=3, needs_photo=True)
        with (
            patch.dict(os.environ, {
                "TM_DETAIL_COMPETITION_ID": "TR1",
                "TM_DETAIL_WORKER_SHARD": "",
                "TM_DETAIL_WORKER_SHARDS": "1,2,3",
                "TM_DETAIL_PRESEED_ALL_HISTORY": "true",
            }),
            patch.object(sync, "db_get", return_value=[first, second]) as read,
        ):
            rows = sync.load_pending_player_detail_candidates()

        self.assertEqual(rows, [first, second])
        query = read.call_args.args[0]
        self.assertIn("worker_competition_id=eq.TR1", query)
        self.assertIn("worker_shard_id=in.(1,2,3)", query)

    def test_worker_rejects_duplicate_or_out_of_range_shards(self):
        for shards, message in (
            ("1,2,2", "aynı takım grubu"),
            ("1,6", "1-5 arasında"),
            ("1,x", "virgülle ayrılmış"),
        ):
            with self.subTest(shards=shards), patch.dict(os.environ, {
                "TM_DETAIL_COMPETITION_ID": "TR1",
                "TM_DETAIL_WORKER_SHARD": "",
                "TM_DETAIL_WORKER_SHARDS": shards,
            }), self.assertRaisesRegex(RuntimeError, message):
                sync.load_pending_player_detail_candidates()

    def test_duplicate_player_id_stops_worker_before_processing(self):
        candidate = self._candidate(needs_photo=True)
        with (
            patch.dict(os.environ, {
                "TM_DETAIL_COMPETITION_ID": "TR1",
                "TM_DETAIL_WORKER_SHARD": "1",
            }),
            patch.object(sync, "db_get", return_value=[candidate, dict(candidate)]),
            self.assertRaisesRegex(RuntimeError, "aynı oyuncu birden fazla gruba"),
        ):
            sync.load_pending_player_detail_candidates()

    def test_only_endpoints_for_the_missing_fields_are_requested(self):
        cases = (
            ({"needs_photo": True}, {"profile"}),
            ({"needs_position": True}, {"profile"}),
            ({"needs_market_value": True}, {"market_value"}),
            ({"needs_current_season_stats": True}, {"matches"}),
            (
                {
                    "needs_photo": True,
                    "needs_market_value": True,
                    "needs_current_season_stats": True,
                },
                {"profile", "market_value", "matches"},
            ),
        )
        for flags, expected in cases:
            with self.subTest(flags=flags), patch.object(sync, "db_get", return_value=[]):
                due = sync.player_detail_refresh_plan(
                    "12345",
                    self._candidate(**flags),
                    missing_fields_only=True,
                )
            self.assertEqual(due, expected)
            self.assertTrue(due.isdisjoint({"transfers", "stats", "injuries", "absences"}))

    def test_current_season_stats_preserve_competition_and_club_ids(self):
        rows = sync.build_current_season_stats([{
            "competition": {"id": "GB1", "name": "Premier League"},
            "club": {"id": "31", "name": "Liverpool FC"},
            "participation": "played",
            "minutesPlayed": 90,
            "goals": 1,
        }])
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["competitionID"], "GB1")
        self.assertEqual(rows[0]["clubID"], "31")
        self.assertEqual(rows[0]["appearances"], 1)

    def test_missing_league_stats_rechecks_fresh_snapshot_when_target_league_match_exists(self):
        now = datetime.now(timezone.utc).isoformat()
        candidate = self._candidate(
            needs_current_season_stats=True,
            worker_competition_id="GB1",
        )
        source_rows = [{
            "record_type": "current_season_matches",
            "record_key": "2026",
            "fetched_at": now,
            "payload": {
                "matches": [{
                    "competition": {"id": "GB1", "name": "Premier League"},
                    "club": {"id": "31", "name": "Liverpool FC"},
                    "participation": "played",
                    "minutesPlayed": 90,
                }],
                "stats": [{
                    "seasonID": "2026",
                    "competitionName": "Premier League",
                    "clubName": "Liverpool FC",
                    "appearances": 1,
                    "minutes": 90,
                }],
            },
        }]
        with (
            patch.object(sync, "TM_SEASON", 2026),
            patch.object(sync, "db_get", return_value=source_rows),
        ):
            due = sync.player_detail_refresh_plan(
                "12345", candidate, missing_fields_only=True
            )
        self.assertEqual(due, {"matches"})

    def test_fresh_empty_source_snapshots_do_not_suppress_still_missing_fields(self):
        now = datetime.now(timezone.utc).isoformat()
        source_rows = [
            {
                "record_type": "player_profile",
                "record_key": "",
                "fetched_at": now,
                "payload": {"id": "12345", "name": "Test Player"},
            },
            {
                "record_type": "player_market_values",
                "record_key": "",
                "fetched_at": now,
                "payload": {"marketValueHistory": []},
            },
            {
                "record_type": "current_season_matches",
                "record_key": "2026",
                "fetched_at": now,
                "payload": {"matches": [], "stats": []},
            },
        ]
        candidate = self._candidate(
            needs_photo=True,
            needs_market_value=True,
            needs_current_season_stats=False,
        )
        with (
            patch.object(sync, "TM_SEASON", 2026),
            patch.object(sync, "db_get", return_value=source_rows),
        ):
            due = sync.player_detail_refresh_plan(
                "12345", candidate, missing_fields_only=True
            )
        self.assertEqual(due, {"profile", "market_value"})

        # An explicit forced sweep should retry the audited missing endpoints even
        # when their latest snapshots are fresh but contain no usable values.
        # even when their latest snapshots are fresh but contain no usable values.
        candidate["needs_market_value"] = True
        with (
            patch.object(sync, "TM_SEASON", 2026),
            patch.dict(os.environ, {"TM_DETAIL_FORCE_MISSING_FIELD_REFRESH": "true"}),
            patch.object(sync, "db_get", return_value=source_rows),
        ):
            forced_due = sync.player_detail_refresh_plan(
                "12345", candidate, missing_fields_only=True
            )
        self.assertEqual(forced_due, {"profile", "market_value"})


if __name__ == "__main__":
    unittest.main()
