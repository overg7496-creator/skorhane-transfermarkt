import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class PlayerProfileFinalHardeningTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.worker = (ROOT / "SkorHane-Worker.js").read_text(encoding="utf-8")
        cls.html = (ROOT / "SkorHane-HTML-kodu-kopyalanabilir.txt").read_text(encoding="utf-8")
        cls.squads = (ROOT / "sync" / "sync_squads_and_clubs.py").read_text(encoding="utf-8")
        cls.stats = (ROOT / "sync" / "sync_league_statistics.py").read_text(encoding="utf-8")
        cls.sql = (ROOT / "database" / "014_player_profile_clubs_and_live_appearance_rollup.sql").read_text(encoding="utf-8")
        cls.dashboard = (ROOT / "database" / "013_player_detail_completion_dashboard.sql").read_text(encoding="utf-8")
        cls.squad_workflow = (ROOT / ".github" / "workflows" / "import-missing-leagues.yml").read_text(encoding="utf-8")
        cls.stats_workflow = (ROOT / ".github" / "workflows" / "seed-league-statistics.yml").read_text(encoding="utf-8")

    def test_tff_third_tier_groups_are_in_squad_and_stats_preseed(self):
        for code in ("TR4A", "TR4B", "TR4C"):
            with self.subTest(code=code):
                self.assertIn(code, self.squads)
                self.assertIn(code, self.stats)
                self.assertIn(code, self.squad_workflow)
                self.assertIn(code, self.stats_workflow)
                self.assertIn(code, self.dashboard)

    def test_tff_second_and_third_tier_group_aliases(self):
        self.assertIn('"af-318", "tur.3", "tff2"', self.worker)
        self.assertIn('"af-321", "tur.4", "tff3"', self.worker)
        self.assertIn('return ["TR3A", "TR3B"]', self.worker)
        self.assertIn('return ["TR4A", "TR4B", "TR4C"]', self.worker)
        self.assertIn("apiFootballTurkeyLowerDivisionFixturesForDay", self.worker)

    def test_stored_standings_are_normalized_and_kept_by_ui(self):
        self.assertIn("function tmExtractTableRows(payload)", self.worker)
        self.assertIn("clubDirectoryById", self.worker)
        # Ekrandaki (resmî defterden gelen) tablo, sonradan gelen /league yanıtıyla ezilmez (23 Aralık)
        self.assertIn("tables:local.tables&&local.tables.length?local.tables:(j.tables||[])", self.html)

    def test_profile_bundle_includes_club_directory_and_live_stats_rollup(self):
        for token in (
            "tm_club_directory",
            "club_directory",
            "tm_live_appearance_contributions",
            "tm_rollup_live_appearance_to_player_season",
            "tm_appearances_live_season_rollup",
            "history_source",
            "tm_refresh_player_league_season_totals_cache",
        ):
            with self.subTest(token=token):
                self.assertIn(token, self.sql)

    def test_worker_resolves_club_logos_and_keeps_match_fields(self):
        for token in (
            "resolvePlayerClub",
            "fromLogo",
            "toLogo",
            "scoreHome",
            "scoreAway",
            "tm-player-profile-bundle:v10:",
            "pf55:",
        ):
            with self.subTest(token=token):
                self.assertIn(token, self.worker)

    def test_player_history_ui_has_seasons_injuries_transfers_market_and_matches(self):
        # Oyuncu ekranı 26 Ara 2026'da yenilendi: aynı bölümler yeni adlarıyla durur (davranış: test_8_issues, test_dec21_*).
        for token in (
            "data-injury-season",
            "player-injury-row",
            "transfer-history-row",
            "player-value-row",
            "player-match-row",
            "player-season-row",
            "player-nat-row",
            "function pxMarketChart(",
            "TFF 1. Lig",
            "TFF 2. Lig",
            "TFF 3. Lig",
        ):
            with self.subTest(token=token):
                self.assertIn(token, self.html)

    def test_browser_profile_cache_lives_in_indexeddb_only(self):
        self.assertIn("indexeddb-v3", self.html)
        self.assertIn("idbSavePlayerProfile", self.html)
        self.assertRegex(self.html, r"PLAYER_PROFILE_SCHEMA_VERSION=\d+;")
        # Oyuncu paketi localStorage'a yazılmaz (kota); eski anahtarları yazan ya da okuyan kod kalmadı.
        self.assertNotIn("skorhane.playerinfo.tm.", self.html)
        self.assertNotIn("skorhane.playerstats.tm.", self.html)


if __name__ == "__main__":
    unittest.main()
