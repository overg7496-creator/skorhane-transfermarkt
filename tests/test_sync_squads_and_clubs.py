import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "sync"))
import sync_squads_and_clubs as squads  # noqa: E402


class StorageBudgetTests(unittest.TestCase):
    def test_storage_budget_allows_usage_below_soft_limits(self):
        budget = {
            "database_bytes": 100 * 1048576,
            "wal_bytes": 100 * 1048576,
            "database_plus_wal_bytes": 200 * 1048576,
            "soft_limit_bytes": 300 * 1048576,
            "wal_soft_limit_bytes": 250 * 1048576,
            "combined_soft_limit_bytes": 550 * 1048576,
        }
        self.assertIsNone(squads.storage_budget_stop_reason(budget))

    def test_storage_budget_stops_on_database_soft_limit(self):
        budget = {
            "database_bytes": 300 * 1048576,
            "wal_bytes": 50 * 1048576,
            "database_plus_wal_bytes": 350 * 1048576,
        }
        self.assertIn("DB", squads.storage_budget_stop_reason(budget))

    def test_storage_budget_stops_on_wal_soft_limit(self):
        budget = {
            "database_bytes": 50 * 1048576,
            "wal_bytes": 250 * 1048576,
            "database_plus_wal_bytes": 300 * 1048576,
        }
        self.assertIn("WAL", squads.storage_budget_stop_reason(budget))

    def test_storage_budget_stops_on_combined_hard_limit(self):
        budget = {
            "database_bytes": 340 * 1048576,
            "wal_bytes": 370 * 1048576,
            "database_plus_wal_bytes": 710 * 1048576,
        }
        # The importer stops at the earlier DB/WAL soft limits; SQL also has a
        # combined 700 MiB hard stop as a final safeguard.
        reason = squads.storage_budget_stop_reason(budget)
        self.assertIsNotNone(reason)
        self.assertIn("DB", reason)
        self.assertIn("WAL", reason)
        self.assertGreater(budget["database_plus_wal_bytes"], 700 * 1048576)


class ProfileStoreRosterSafetyTests(unittest.TestCase):
    def test_profile_store_rejects_full_roster_import(self):
        with patch.object(squads, "SUPABASE_URL", "https://olhrzxtwpxdwsnifpnlu.supabase.co"):
            with self.assertRaisesRegex(RuntimeError, "Full roster imports are disabled"):
                squads.require_config()

    def test_legacy_project_remains_eligible_for_roster_sync(self):
        with patch.object(squads, "SUPABASE_URL", "https://cbsspqhjkpvzceokjdhp.supabase.co"):
            with patch.object(squads, "SUPABASE_SERVICE_ROLE_KEY", "test-key"):
                with patch.object(squads, "FELIPE_API_BASE", "http://127.0.0.1:8000"):
                    with patch.object(squads, "TM_LEAGUES", ["TR1"]):
                        with patch.object(squads, "TM_SEASONS", ["2026"]):
                            with patch.object(squads, "TM_WORKER_COUNT", 1):
                                with patch.object(squads, "TM_WORKER_INDEX", 0):
                                    squads.require_config()


class SquadNormalizationTests(unittest.TestCase):
    def test_maps_felipe_api_camel_case_response(self):
        row = {
            "id": "1113451",
            "name": "Kojo Peprah Oppong",
            "imageUrl": "https://img.example/player.jpg",
            "position": "Centre-Forward",
            "joinedOn": "2026-07-01",
            "signedFrom": "Club A",
            "marketValue": 250000,
            "shirtNumber": 19,
            "isCaptain": False,
            "nationality": ["Ghana"],
            "height": 180,
            "foot": "right",
        }
        result = squads.normalize_squad_player(
            row,
            competition_id="TR1",
            competition_name="Süper Lig",
            club_id="123",
            club_name="Club B",
            season_id="2026",
        )
        self.assertIsNotNone(result)
        tm_id, player, transfer = result
        self.assertEqual(tm_id, "1113451")
        self.assertEqual(player["name"], "Kojo Peprah Oppong")
        self.assertEqual(player["photo_url"], "https://img.example/player.jpg")
        self.assertEqual(player["current_market_value_eur"], 250000)
        self.assertEqual(player["team_name"], "Club B")
        self.assertEqual(player["profile_payload"]["squad_import"]["shirt_number"], 19)
        self.assertFalse(player["profile_payload"]["squad_import"]["is_captain"])
        self.assertEqual(player["profile_payload"]["squad_import"]["nationality"], ["Ghana"])
        self.assertEqual(transfer["from_club"], "Club A")
        self.assertEqual(transfer["to_club"], "Club B")
        self.assertEqual(transfer["transfer_date"], "2026-07-01")
        self.assertNotIn("html", str(player).lower())

    def test_maps_snake_case_response_and_omits_missing_fields(self):
        result = squads.normalize_squad_player(
            {"id": "12345", "name": "Test Player", "image_url": None, "market_value": None},
            competition_id="GB1",
            competition_name="Premier League",
            club_id="99",
            club_name="Club",
            season_id="2026",
        )
        tm_id, player, transfer = result
        self.assertEqual(tm_id, "12345")
        self.assertNotIn("photo_url", player)
        self.assertNotIn("current_market_value_eur", player)
        self.assertIsNone(transfer)

    def test_rejects_rows_without_transfermarkt_player_id_or_name(self):
        args = {
            "competition_id": "TR1",
            "competition_name": "Süper Lig",
            "club_id": "123",
            "club_name": "Club",
            "season_id": "2026",
        }
        self.assertIsNone(squads.normalize_squad_player({"name": "No ID"}, **args))
        self.assertIsNone(squads.normalize_squad_player({"id": "12345"}, **args))


class SquadPersistenceTests(unittest.TestCase):
    def test_saves_grouped_transfermarkt_competition_table(self):
        payload = {
            "id": "GB1",
            "seasonId": "2026",
            "tables": [{
                "name": "Premier League",
                "rows": [{
                    "clubId": "281", "clubName": "Manchester City", "matches": 5,
                    "wins": 5, "draws": 0, "losses": 0, "goalsFor": 13,
                    "goalsAgainst": 5, "points": 15,
                }],
            }],
        }
        with patch.object(squads, "db_rpc") as rpc:
            squads.save_competition_table("GB1", "2026", payload)
        rpc.assert_called_once()
        self.assertEqual(rpc.call_args.args[1]["p_record_type"], "competition_table")
        self.assertEqual(rpc.call_args.args[1]["p_payload"]["tables"][0]["rows"][0]["clubId"], "281")

    def test_saves_official_club_country_and_stadium_metadata(self):
        profile = {
            "id": "281",
            "name": "Manchester City",
            "image": "https://img.example/city.png",
            "league": {"name": "Premier League", "countryName": "England", "tier": "1"},
            "squad": {"size": 25, "averageAge": 26.1, "averageMarketValue": 42000000},
            "stadium": {
                "name": "Etihad Stadium", "capacity": 53400,
                "countryName": "England", "buildYear": 2003,
                "fieldSurface": "natural grass",
            },
            "coach": {"id": "1", "name": "Manager"},
        }
        with patch.object(squads, "db_rpc") as rpc:
            squads.save_club_metadata("GB1", "Premier League", "281", "Manchester City", "2026", profile)
        payload = rpc.call_args.args[1]["p_payload"]
        self.assertEqual(payload["country"], "England")
        self.assertEqual(payload["stadium_name"], "Etihad Stadium")
        self.assertEqual(payload["stadium_capacity"], 53400)
        self.assertEqual(payload["stadium_build_year"], 2003)
        self.assertEqual(payload["squad_size"], 25)

    def test_empty_competition_table_does_not_replace_existing_payload(self):
        with patch.object(squads, "db_rpc") as rpc:
            squads.save_competition_table("GB1", "2026", {"tables": [{"rows": []}]})
        rpc.assert_not_called()

    def test_historical_squad_does_not_overwrite_current_player_profile(self):
        player = {
            "name": "Test Player",
            "team_name": "Old Club",
            "position": "Forward",
            "photo_url": "https://img.example/player.jpg",
            "is_active": True,
            "current_market_value_eur": 900000,
            "profile_payload": {
                "squad_import": {
                    "competition_id": "ES1",
                    "competition_name": "LaLiga",
                    "season_id": "2022",
                    "club_id": "77",
                    "club_name": "Old Club",
                    "shirt_number": 9,
                }
            },
        }
        with patch.object(squads, "db_rpc") as rpc:
            squads.save_player("12345", player, None, historical_only=True)

        self.assertEqual(rpc.call_args_list[0].args[0], "tm_upsert_player")
        self.assertEqual(
            rpc.call_args_list[0].args[1]["p_player"],
            {
                "name": "Test Player",
                "position": "Forward",
                "photo_url": "https://img.example/player.jpg",
            },
        )
        self.assertEqual(rpc.call_args_list[1].args[0], "tm_upsert_team_season_squad")
        roster_row = rpc.call_args_list[1].args[1]["p_row"]
        self.assertEqual(roster_row["season_id"], "2022")
        self.assertEqual(roster_row["club_name"], "Old Club")


class SquadSyncTests(unittest.TestCase):
    def setUp(self):
        # Unit tests exercise roster API/checkpoint logic without real Supabase
        # requests. The production workflow checks the live DB+WAL budget.
        patcher = patch.object(squads, "require_storage_budget", return_value={})
        patcher.start()
        self.addCleanup(patcher.stop)


    def test_tm_only_club_ids_accept_ascii_numeric_transfermarkt_ids(self):
        self.assertTrue(squads.valid_tm_club_ids({"2420", "7179", "4294"}))
        self.assertTrue(squads.valid_tm_club_ids(set()))
        self.assertFalse(squads.valid_tm_club_ids({"2420,"}))
        self.assertFalse(squads.valid_tm_club_ids({"club-2420"}))
        self.assertFalse(squads.valid_tm_club_ids({"１２３"}))

    def test_current_default_league_list_excludes_nonexistent_2026_group_four(self):
        # TFF's 2026-2027 3. Lig has groups 01-03, not a fourth group.
        self.assertNotIn("TR4D", squads.TM_LEAGUES)


    def test_running_checkpoint_resumes_across_utc_day_boundary(self):
        state = {
            "status": "running",
            "sync_date": "2026-11-25",
            "completed_club_ids": ["10", "20"],
        }
        completed, has_checkpoint = squads.completed_club_checkpoint(
            state, today="2026-11-26"
        )
        self.assertTrue(has_checkpoint)
        self.assertEqual(completed, {"10", "20"})

    def test_completed_checkpoint_is_not_imported_again_on_next_day(self):
        state = {
            "status": "completed",
            "sync_date": "2026-11-25",
            "completed_club_ids": ["10", "20"],
        }
        completed, has_checkpoint = squads.completed_club_checkpoint(
            state, today="2026-11-26"
        )
        self.assertTrue(has_checkpoint)
        self.assertEqual(completed, {"10", "20"})

    def test_force_discards_checkpoint(self):
        state = {
            "status": "running",
            "sync_date": "2026-11-25",
            "completed_club_ids": ["10"],
        }
        completed, has_checkpoint = squads.completed_club_checkpoint(
            state, today="2026-11-26", force=True
        )
        self.assertFalse(has_checkpoint)
        self.assertEqual(completed, set())

    def test_single_season_worker_keeps_historical_rows_out_of_current_player_profile(self):
        # A worker imports one season at a time, but profile writes must still
        # distinguish the true current season from the worker's own season.
        with (
            patch.object(squads, "TM_SEASONS", ["2025"]),
            patch.object(squads, "TM_CURRENT_SEASON", "2026"),
        ):
            self.assertEqual(squads.latest_profile_season(), "2026")
            self.assertTrue(squads.is_historical_season("2025"))
            self.assertFalse(squads.is_historical_season("2026"))

    def test_verified_snapshot_is_limited_to_the_two_exact_2025_clubs(self):
        tondela = squads.fetch_squad_from_verified_snapshot("7179", "2025", "CD Tondela")
        vitoria = squads.fetch_squad_from_verified_snapshot("2420", "2025", "Vitória Guimarães SC")
        self.assertEqual(len(tondela["players"]), 26)
        self.assertEqual(len(vitoria["players"]), 39)
        self.assertEqual(len({p["id"] for p in tondela["players"]}), 26)
        self.assertEqual(len({p["id"] for p in vitoria["players"]}), 39)
        self.assertTrue(all(p["_source"] == "transfermarkt_official_squad_snapshot" for p in tondela["players"]))
        self.assertTrue(all(p["_source_url"].startswith("https://www.transfermarkt.") for p in vitoria["players"]))
        self.assertIsNone(squads.fetch_squad_from_verified_snapshot("7179", "2024", "CD Tondela"))
        self.assertIsNone(squads.fetch_squad_from_verified_snapshot("2503", "2025", "Boavista FC"))
        self.assertIsNone(squads.fetch_squad_from_verified_snapshot("7179", "2026", "CD Tondela"))

    def test_verified_snapshot_rejects_corrupt_or_duplicate_player_ids(self):
        valid = squads.fetch_squad_from_verified_snapshot("7179", "2025", "CD Tondela")
        self.assertIsNotNone(valid)
        original = valid["players"][1]["id"]
        valid["players"][1]["id"] = valid["players"][0]["id"]
        with patch.object(squads.json, "loads", return_value={
            "clubs": {
                "7179": {
                    "players": valid["players"],
                    "expected_player_count": 26,
                    "source_url": "https://www.transfermarkt.de/cd-tondela/kader/verein/7179/saison_id/2025",
                }
            }
        }):
            self.assertIsNone(squads.fetch_squad_from_verified_snapshot("7179", "2025", "CD Tondela"))
        valid["players"][1]["id"] = original

    def test_transfermarkt_html_parser_extracts_only_players_from_squad_table(self):
        html = """
        <table class="items">
          <tbody>
            <tr><td class="hauptlink"><a href="/ricardo-velho/profil/spieler/527026">Ricardo Velho</a></td></tr>
            <tr><td class="hauptlink"><a href="/luiz-felipe/profil/spieler/12345" title="Luiz Felipe"></a></td></tr>
          </tbody>
        </table>
        <table class="items">
          <tr><td><a href="/some-transfer/profil/spieler/99999">Not Squad</a></td></tr>
        </table>
        """
        parser = squads._TransfermarktSquadParser()
        parser.feed(html)
        self.assertEqual(
            parser.players,
            [
                {"id": "527026", "name": "Ricardo Velho"},
                {"id": "12345", "name": "Luiz Felipe"},
            ],
        )

    def test_transfermarkt_web_fallback_tries_de_host_and_canonical_vitoria_slug(self):
        html = b'<table class="items"><tr><td><a href="/player/profil/spieler/999">Player</a></td></tr></table>'
        class FakeResponse:
            def __enter__(self):
                return self
            def __exit__(self, *_args):
                return False
            def read(self):
                return html
            def geturl(self):
                return "https://www.transfermarkt.de/vitoria-guimaraes-sc/kader/verein/2420/saison_id/2024"

        with patch.object(squads, "urlopen", return_value=FakeResponse()) as urlopen_mock:
            result = squads.fetch_squad_from_transfermarkt_web("2420", "2024", "Vitória Guimarães SC")
        self.assertEqual(result["players"], [{"id": "999", "name": "Player"}])
        self.assertIn("www.transfermarkt.de/vitoria-guimaraes-sc/kader/verein/2420/saison_id/2024",
                      urlopen_mock.call_args.args[0].full_url)

    def test_transfermarkt_html_fallback_uses_exact_club_and_season(self):
        html = b"""
        <table class="items">
          <tr><td><a href="/test-player/profil/spieler/98765">Test Player</a></td></tr>
        </table>
        """
        class FakeResponse:
            def __enter__(self):
                return self
            def __exit__(self, *_args):
                return False
            def read(self):
                return html
            def geturl(self):
                return "https://www.transfermarkt.com/sc-farense/kader/verein/4294/saison_id/2024"

        with patch.object(squads, "urlopen", return_value=FakeResponse()) as urlopen_mock:
            result = squads.fetch_squad_from_transfermarkt_web("4294", "2024", "SC Farense")
        self.assertEqual(result["players"], [{"id": "98765", "name": "Test Player"}])
        request = urlopen_mock.call_args.args[0]
        self.assertIn("/verein/4294/saison_id/2024", request.full_url)

    def test_empty_squad_uses_raw_route_when_standard_endpoint_returns_http_502(self):
        recovered = {"id": "4294", "players": [{"id": "123", "name": "Raw Recovered Player"}]}
        with (
            patch.object(squads, "EMPTY_SQUAD_RETRIES", 1),
            patch.object(
                squads, "api_get",
                side_effect=[
                    RuntimeError("Felipe API HTTP 502 (/clubs/4294/players): Unexpected upstream payload"),
                    recovered,
                ],
            ) as api,
        ):
            result = squads.fetch_squad_with_retries(
                "/clubs/4294/players?season_id=2024",
                "SC Farense",
                club_id="4294",
                season_id="2024",
            )
        self.assertEqual(result, recovered)
        self.assertEqual(api.call_count, 2)
        self.assertEqual(api.call_args_list[1].args[0], "/clubs/4294/players-raw?season_id=2024")

    def test_empty_standard_squad_uses_raw_route_before_retries(self):
        recovered = {"id": "2420", "players": [{"id": "456", "name": "Recovered Player"}]}
        with (
            patch.object(squads, "EMPTY_SQUAD_RETRIES", 1),
            patch.object(squads, "api_get", side_effect=[{"players": []}, recovered]) as api,
        ):
            result = squads.fetch_squad_with_retries(
                "/clubs/2420/players?season_id=2025",
                "Vitória Guimarães SC",
                club_id="2420",
                season_id="2025",
            )
        self.assertEqual(result, recovered)
        self.assertEqual(api.call_args_list[1].args[0], "/clubs/2420/players-raw?season_id=2025")

    def test_only_club_id_filter_never_assigns_same_club_to_two_workers(self):
        clubs = [{"id": str(value), "name": f"Club {value}"} for value in (2503, 4294, 7378, 2420, 7179)]
        selected = {str(value) for value in (2503, 4294, 7378, 2420, 7179)}
        by_worker = {
            index: squads.clubs_for_worker(
                clubs, index, 20,
                only_club_ids={club_id for club_id in selected if squads.club_worker_index(club_id, 20) == index},
            )
            for index in range(20)
        }
        ids = [str(club["id"]) for assigned in by_worker.values() for club in assigned]
        self.assertEqual(set(ids), selected)
        self.assertEqual(len(ids), len(set(ids)))
        for index, assigned in by_worker.items():
            self.assertTrue(all(squads.club_worker_index(str(c["id"]), 20) == index for c in assigned))

    def test_only_club_id_filter_rejects_wrong_worker_and_unknown_club(self):
        clubs = [{"id": "2503", "name": "Boavista FC"}]
        wrong_worker = (squads.club_worker_index("2503", 20) + 1) % 20
        with self.assertRaisesRegex(ValueError, "Bu worker'a ait olmayan"):
            squads.clubs_for_worker(clubs, wrong_worker, 20, only_club_ids={"2503"})
        with self.assertRaisesRegex(ValueError, "kaynak sezonun takım listesinde bulunamadı"):
            squads.clubs_for_worker(clubs, 0, 20, only_club_ids={"4294"})

    def test_empty_squad_is_retried_for_the_same_season_before_declaring_failure(self):
        empty = {"players": []}
        populated = {"players": [{"id": "123", "name": "Recovered Player"}]}
        with (
            patch.object(squads, "EMPTY_SQUAD_RETRIES", 2),
            patch.object(squads, "api_get", side_effect=[empty, populated]) as api,
        ):
            result = squads.fetch_squad_with_retries(
                "/clubs/7179/players?season_id=2025", "CD Tondela"
            )
        self.assertEqual(result, populated)
        self.assertEqual(api.call_count, 2)
        self.assertEqual(api.call_args_list[0].args[0], api.call_args_list[1].args[0])
        self.assertIn("season_id=2025", api.call_args_list[1].args[0])

    def test_exact_club_recovery_continues_to_roster_when_optional_profile_returns_502(self):
        competition = {
            "id": "PO1",
            "name": "Liga Portugal",
            "seasonId": "2024",
            "clubs": [{"id": "4294", "name": "SC Farense"}],
        }
        squad = {"id": "4294", "players": [{"id": "123456", "name": "Recovery Player"}]}
        with (
            patch.object(squads, "require_config"),
            patch.object(squads, "TM_LEAGUES", ["PO1"]),
            patch.object(squads, "TM_SEASONS", ["2024"]),
            patch.object(squads, "TM_CURRENT_SEASON", "2026"),
            patch.object(squads, "TM_WORKER_INDEX", 0),
            patch.object(squads, "TM_WORKER_COUNT", 1),
            patch.object(squads, "TM_ONLY_CLUB_IDS", {"4294"}),
            patch.object(squads, "TM_TEAMS_ONLY", False),
            patch.object(squads, "SQUAD_AUTO_CONTINUE", False),
            patch.object(
                squads, "api_get",
                side_effect=[
                    competition,
                    RuntimeError("Felipe API HTTP 502 (/clubs/4294/profile): upstream payload"),
                    squad,
                ],
            ) as api,
            patch.object(squads, "load_league_state", return_value={}),
            patch.object(squads, "save_league_state") as save_state,
            patch.object(squads, "save_club_metadata") as save_club,
            patch.object(squads, "save_player") as save_player,
        ):
            count = squads.sync_squads_and_clubs()

        self.assertEqual(count, 1)
        self.assertEqual(api.call_args_list[2].args[0], "/clubs/4294/players?season_id=2024")
        save_player.assert_called_once()
        save_club.assert_called_once()
        self.assertGreaterEqual(save_state.call_count, 2)

    def test_sync_uses_competition_and_club_roster_endpoints(self):
        competition = {
            "id": "TR1",
            "name": "Süper Lig",
            "seasonId": "2026",
            "clubs": [{"id": "10", "name": "Club A"}, {"id": "20", "name": "Club B"}],
        }
        profile_a = {"id": "10", "name": "Club A", "image": "https://img.example/club-a.png"}
        profile_b = {"id": "20", "name": "Club B"}
        club_a = {"id": "10", "players": [{"id": "100", "name": "Player A"}]}
        club_b = {"id": "20", "players": [{"id": "200", "name": "Player B"}]}
        with (
            patch.object(squads, "require_config"),
            patch.object(squads, "TM_LEAGUES", ["TR1"]),
            patch.object(squads, "TM_SEASON", "2026"),
            patch.object(squads, "TM_SEASONS", ["2026"]),
            patch.object(squads, "api_get", side_effect=[
                competition, profile_a, club_a, profile_b, club_b
            ]) as api,
            patch.object(squads, "load_league_state", return_value={}),
            patch.object(squads, "save_league_state") as save_state,
            patch.object(squads, "save_club_metadata") as save_club,
            patch.object(squads, "save_player") as save_player,
        ):
            count = squads.sync_squads_and_clubs()
        self.assertEqual(count, 2)
        self.assertEqual(api.call_args_list[0].args[0], "/competitions/TR1/clubs?season_id=2026")
        self.assertEqual(api.call_args_list[1].args[0], "/clubs/10/profile")
        self.assertEqual(api.call_args_list[2].args[0], "/clubs/10/players?season_id=2026")
        self.assertEqual(api.call_args_list[3].args[0], "/clubs/20/profile")
        self.assertEqual(api.call_args_list[4].args[0], "/clubs/20/players?season_id=2026")
        self.assertEqual(save_player.call_count, 2)
        self.assertEqual(save_club.call_count, 2)
        self.assertGreaterEqual(save_state.call_count, 3)

    def test_empty_squad_is_not_checkpointed_or_written(self):
        competition = {
            "id": "TR1",
            "name": "Süper Lig",
            "seasonId": "2026",
            "clubs": [{"id": "10", "name": "Club A"}],
        }
        with (
            patch.object(squads, "require_config"),
            patch.object(squads, "TM_LEAGUES", ["TR1"]),
            patch.object(squads, "TM_SEASON", "2026"),
            patch.object(squads, "TM_SEASONS", ["2026"]),
            patch.object(squads, "EMPTY_SQUAD_RETRIES", 0),
            patch.object(squads, "api_get", side_effect=[
                competition, {"id": "10", "name": "Club A"}, {"id": "10", "players": []}
            ]),
            patch.object(squads, "load_league_state", return_value={}),
            patch.object(squads, "save_league_state") as save_state,
            patch.object(squads, "save_player") as save_player,
        ):
            with self.assertRaisesRegex(RuntimeError, "kısmi kaldı"):
                squads.sync_squads_and_clubs()
        save_player.assert_not_called()
        # Only the initial running state is saved; the empty club is not marked complete.
        self.assertEqual(save_state.call_count, 1)
        self.assertEqual(save_state.call_args.args[2]["completed_club_ids"], [])

    def test_same_day_checkpoint_skips_already_completed_club(self):
        from datetime import datetime, timezone

        today = datetime.now(timezone.utc).date().isoformat()
        competition = {
            "id": "TR1",
            "name": "Süper Lig",
            "seasonId": "2026",
            "clubs": [{"id": "10", "name": "Club A"}],
        }
        with (
            patch.object(squads, "require_config"),
            patch.object(squads, "TM_LEAGUES", ["TR1"]),
            patch.object(squads, "TM_SEASON", "2026"),
            patch.object(squads, "TM_SEASONS", ["2026"]),
            patch.object(squads, "api_get", return_value=competition) as api,
            patch.object(squads, "load_league_state", return_value={
                "sync_date": today,
                "status": "completed",
                "completed_club_ids": ["10"],
            }),
            patch.object(squads, "save_league_state"),
            patch.object(squads, "save_player") as save_player,
        ):
            count = squads.sync_squads_and_clubs()
        self.assertEqual(count, 0)
        api.assert_called_once()
        save_player.assert_not_called()


    def test_club_assignments_are_stable_and_disjoint_across_all_workers(self):
        clubs = [{"id": f"club-{index}", "name": f"Club {index}"} for index in range(97)]
        shards = [
            squads.clubs_for_worker(clubs, worker_index, 5)
            for worker_index in range(5)
        ]
        shard_ids = [{club["id"] for club in shard} for shard in shards]
        for left in range(5):
            for right in range(left + 1, 5):
                self.assertTrue(shard_ids[left].isdisjoint(shard_ids[right]))
        self.assertEqual(set.union(*shard_ids), {club["id"] for club in clubs})
        self.assertEqual(shard_ids[2], {
            club["id"] for club in squads.clubs_for_worker(clubs, 2, 5)
        })

    def test_shard_checkpoints_use_independent_keys(self):
        self.assertEqual(squads.shard_record_key("2026", 0, 1), "2026")
        self.assertEqual(squads.shard_record_key("2026", 0, 4), "2026:shard-1-of-4")
        self.assertEqual(squads.shard_record_key("2026", 3, 4), "2026:shard-4-of-4")

    def test_team_only_mode_persists_team_metadata_without_importing_players(self):
        clubs = []
        for worker_index in range(3):
            collected = 0
            probe = 0
            while collected < 4:
                club_id = f"worker-{worker_index}-club-{probe}"
                if squads.club_worker_index(club_id, 3) == worker_index:
                    clubs.append({"id": club_id, "name": f"Club {club_id}"})
                    collected += 1
                probe += 1
        assigned = squads.clubs_for_worker(clubs, 1, 3)
        competition = {
            "id": "GB2",
            "name": "Championship",
            "seasonId": "2026",
            "clubs": clubs,
        }
        profiles = [
            {"id": club["id"], "name": club["name"]}
            for club in assigned
        ]
        with (
            patch.object(squads, "require_config"),
            patch.object(squads, "TM_LEAGUES", ["GB2"]),
            patch.object(squads, "TM_SEASONS", ["2026"]),
            patch.object(squads, "TM_WORKER_INDEX", 1),
            patch.object(squads, "TM_WORKER_COUNT", 3),
            patch.object(squads, "TM_TEAMS_ONLY", True),
            patch.object(squads, "SQUAD_AUTO_CONTINUE", False),
            patch.object(squads, "api_get", side_effect=[competition, *profiles]) as api,
            patch.object(squads, "load_league_state", return_value={}),
            patch.object(squads, "save_league_state") as save_state,
            patch.object(squads, "save_club_metadata") as save_club,
            patch.object(squads, "save_player") as save_player,
        ):
            count = squads.sync_squads_and_clubs()

        self.assertEqual(count, len(assigned))
        self.assertEqual(save_club.call_count, len(assigned))
        save_player.assert_not_called()
        self.assertEqual(api.call_count, 1 + len(assigned))
        self.assertFalse(any("/players?" in call.args[0] for call in api.call_args_list))
        self.assertTrue(all(
            call.kwargs.get("worker_index") == 1 and call.kwargs.get("worker_count") == 3
            for call in save_state.call_args_list
        ))


    def test_team_only_competition_fetch_falls_back_to_api_current_season(self):
        requested = {"id": "BRA1", "name": "Campeonato Brasileiro Série A", "seasonId": "2026", "clubs": []}
        current = {
            "id": "BRA1",
            "name": "Campeonato Brasileiro Série A",
            "seasonId": "2025",
            "clubs": [{"id": "100", "name": "Club A"}, {"id": "200", "name": "Club B"}],
        }
        with patch.object(squads, "api_get", side_effect=[requested, current]) as api:
            result, actual_season = squads.fetch_competition_clubs(
                "BRA1", "2026", allow_current_fallback=True
            )
        self.assertEqual(actual_season, "2025")
        self.assertEqual(len(result["clubs"]), 2)
        self.assertEqual(api.call_args_list[0].args[0], "/competitions/BRA1/clubs?season_id=2026")
        self.assertEqual(api.call_args_list[1].args[0], "/competitions/BRA1/clubs")

    def test_current_season_fallback_does_not_accept_an_empty_team_list(self):
        with patch.object(squads, "api_get", side_effect=[
            {"id": "BRA1", "name": "Brazil", "seasonId": "2026", "clubs": []},
            {"id": "BRA1", "name": "Brazil", "seasonId": "2026", "clubs": []},
        ]):
            with self.assertRaisesRegex(RuntimeError, "kaynak güncel sezon listeleri boş"):
                squads.fetch_competition_clubs("BRA1", "2026", allow_current_fallback=True)

    def test_regular_squad_import_does_not_silently_change_requested_season(self):
        with patch.object(squads, "api_get", return_value={
            "id": "BRA1", "name": "Brazil", "seasonId": "2026", "clubs": []
        }) as api:
            with self.assertRaisesRegex(RuntimeError, "kulüp listesi geçerli/boş değil"):
                squads.fetch_competition_clubs("BRA1", "2026", allow_current_fallback=False)
        api.assert_called_once()


if __name__ == "__main__":
    unittest.main()
