import sys
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "sync"))
import sync_transfermarkt as sync  # noqa: E402


class NativeTransfermarktFallbackTests(unittest.TestCase):
    def test_native_player_repair_extracts_portrait_and_exact_euro_value(self):
        record = {
            "id": "1595958",
            "name": "Test Player",
            "imageUrl": "https://img.a.transfermarkt.technology/portrait/big/1595958-1.png",
            "marketValueDetails": {
                "current": {"value": 1250000, "date": "2026-11-20", "currency": "EUR"},
                "lastUpdated": "2026-11-20",
            },
        }

        repaired = sync.native_player_repair_data(record)

        self.assertEqual(
            repaired["photo_url"],
            "https://img.a.transfermarkt.technology/portrait/big/1595958-1.png",
        )
        self.assertEqual(repaired["current_market_value_eur"], 1250000)
        self.assertEqual(repaired["current_market_value_text"], "€1,250,000")
        self.assertEqual(repaired["current_market_value_date"], "2026-11-20")

    def test_native_player_repair_extracts_primary_tmapi_portrait_url(self):
        image_url = "https://img.a.transfermarkt.technology/portrait/big/123-1770000000.jpg"
        repaired = sync.native_player_repair_data({
            "id": "123",
            "portraitUrl": image_url,
            "marketValueDetails": {
                "current": {"value": 750000, "currency": "EUR", "determined": "2026-11-20"}
            },
        })

        self.assertEqual(repaired["photo_url"], image_url)
        self.assertEqual(repaired["current_market_value_eur"], 750000)
        self.assertEqual(repaired["current_market_value_date"], "2026-11-20")

    def test_native_player_batch_reads_primary_tmapi_portrait_url(self):
        image_url = "https://img.a.transfermarkt.technology/portrait/big/123-1770000000.jpg"
        response = {
            "success": True,
            "message": "OK",
            "data": [{
                "id": "123",
                "name": "Sample Player",
                "portraitUrl": image_url,
                "marketValueDetails": {"current": {"value": 250000, "currency": "EUR"}},
            }],
        }
        with (
            patch.object(sync, "TM_NATIVE_API_BASE", "https://tmapi.transfermarkt.technology"),
            patch.object(sync, "json_request", return_value=response) as request,
        ):
            found = sync.fetch_native_player_details(["123"])

        self.assertEqual(found["123"]["portraitUrl"], image_url)
        self.assertEqual(
            request.call_args.args[0],
            "https://tmapi.transfermarkt.technology/players?ids%5B%5D=123",
        )
        self.assertEqual(
            sync.native_player_repair_data(found["123"])["photo_url"],
            image_url,
        )

    def test_native_player_repair_accepts_nested_image_url_and_rejects_non_eur_value(self):
        repaired = sync.native_player_repair_data({
            "id": "123",
            "image": {"url": "https://img.a.transfermarkt.technology/portrait/medium/123.png"},
            "marketValueDetails": {
                "current": {"value": 500000, "currency": "GBP", "date": "2026-11-01"}
            },
        })

        self.assertEqual(
            repaired,
            {"photo_url": "https://img.a.transfermarkt.technology/portrait/medium/123.png"},
        )

    def test_native_player_repair_does_not_store_zero_or_placeholder_values(self):
        repaired = sync.native_player_repair_data({
            "id": "456",
            "imageUrl": "https://img.a.transfermarkt.technology/portrait/default.jpg",
            "marketValueDetails": {"current": {"value": 0, "currency": "EUR"}},
        })

        self.assertEqual(repaired, {})

    def test_native_response_rows_accept_data_array(self):
        rows = sync.native_player_rows({
            "data": [{"id": "10", "name": "Player A"}, {"id": "11", "name": "Player B"}]
        })
        self.assertEqual([row["id"] for row in rows], ["10", "11"])

    def test_native_player_rows_accept_squad_wrapper(self):
        rows = sync.native_player_rows({
            "squad": [
                {"id": "321", "name": "Player A"},
                {"id": "654", "name": "Player B"},
            ]
        })

        self.assertEqual([row["id"] for row in rows], ["321", "654"])

    def test_native_club_squad_indexes_only_real_player_portraits(self):
        image_url = "https://img.a.transfermarkt.technology/portrait/big/321-1.png"
        with patch.object(
            sync,
            "json_request",
            return_value={
                "players": [
                    {"id": "321", "name": "Player A", "imageUrl": image_url},
                    {"id": "654", "name": "Player B", "imageUrl": "https://img.a.transfermarkt.technology/portrait/medium/default.jpg"},
                ]
            },
        ) as request:
            squad = sync.fetch_native_club_squad("738")

        self.assertEqual(set(squad), {"321"})
        self.assertEqual(squad["321"]["imageUrl"], image_url)
        self.assertEqual(
            request.call_args.args[0],
            f"{sync.FELIPE_API_BASE}/clubs/738/players?season_id={sync.TM_SEASON}",
        )

    def test_native_club_squad_rejects_invalid_club_id_without_request(self):
        with patch.object(sync, "json_request") as request:
            squad = sync.fetch_native_club_squad("not-a-club")

        self.assertEqual(squad, {})
        request.assert_not_called()

    def test_native_single_player_profile_uses_official_image_endpoint(self):
        image_url = "https://img.a.transfermarkt.technology/portrait/big/123-1.png"
        with patch.object(
            sync,
            "json_request",
            return_value={"id": "123", "name": "Sample Player", "imageUrl": image_url},
        ) as request:
            profile = sync.fetch_native_player_profile("123")

        self.assertEqual(profile["imageUrl"], image_url)
        self.assertEqual(
            request.call_args.args[0],
            f"{sync.TM_NATIVE_API_BASE}/player/123",
        )

    def test_native_single_player_profile_rejects_mismatched_id(self):
        with patch.object(
            sync,
            "json_request",
            return_value={"id": "999", "imageUrl": "https://img.example/999.png"},
        ):
            profile = sync.fetch_native_player_profile("123")

        self.assertEqual(profile, {})

    def test_native_players_are_fetched_in_max_25_id_batches(self):
        with (
            patch.object(sync, "TM_NATIVE_API_BATCH_SIZE", 25),
            patch.object(sync, "TM_NATIVE_API_BASE", "https://tmapi-alpha.transfermarkt.technology"),
            patch.object(sync, "json_request", return_value={"data": [{"id": "1", "name": "Player 1"}]}) as request,
        ):
            found = sync.fetch_native_player_details([str(i) for i in range(1, 27)])

        self.assertEqual(request.call_count, 2)
        self.assertEqual(found["1"]["name"], "Player 1")
        first_query = parse_qs(urlparse(request.call_args_list[0].args[0]).query)
        second_query = parse_qs(urlparse(request.call_args_list[1].args[0]).query)
        self.assertEqual(len(first_query["ids[]"]), 25)
        self.assertEqual(len(second_query["ids[]"]), 1)


if __name__ == "__main__":
    unittest.main()
