import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class PlayerProfileFallbackTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sql = (ROOT / "database" / "005_player_profile_fallbacks.sql").read_text(encoding="utf-8").lower()
        cls.worker = (ROOT / "SkorHane-Worker.js").read_text(encoding="utf-8")
        cls.html = (ROOT / "SkorHane-HTML-kodu-kopyalanabilir.txt").read_text(encoding="utf-8")
        cls.sync = (ROOT / "sync" / "sync_transfermarkt.py").read_text(encoding="utf-8")
        cls.workflow = (ROOT / ".github" / "workflows" / "transfermarkt-sync.yml").read_text(encoding="utf-8")

    def test_migration_adds_normalized_injuries_and_profile_rpc(self):
        self.assertIn("create table if not exists public.tm_injuries", self.sql)
        self.assertIn("create or replace function public.tm_replace_player_injuries", self.sql)
        self.assertIn("create or replace function public.tm_player_profile_bundle", self.sql)
        self.assertIn("'injuries'", self.sql)
        self.assertIn("create or replace function public.tm_player_data_diagnostic", self.sql)
        self.assertIn("jsonb_array_length(coalesce(p_rows, '[]'::jsonb)) = 0", self.sql)
        self.assertIn("an empty upstream response", self.sql)

    def test_diagnostic_reports_all_requested_database_tables(self):
        for field in (
            "exact_player_rows",
            "resolved_tm_id",
            "normalized_candidate_match_count",
            "numeric_id_format_matches",
            "appearances_rows",
            "season_stats_rows",
            "market_value_rows",
            "transfer_rows",
            "injury_rows",
            "raw_payload_counts",
            "source_records",
            "last_felipe_synced_at",
        ):
            with self.subTest(field=field):
                self.assertIn("'" + field + "'", self.sql)


    def test_profile_rpc_resolves_a_unique_numeric_id_format_match(self):
        self.assertIn("resolved_tm_id", self.sql)
        self.assertIn("select count(*)", self.sql)
        self.assertIn("regexp_replace(p.tm_id, '[^0-9]', '', 'g')", self.sql)

    def test_worker_falls_back_to_current_season_matches(self):
        self.assertIn("rawCurrentMatches", self.worker)
        self.assertIn('listPayload(currentSeason, ["matches", "matchHistory", "data", "items"])', self.worker)
        self.assertIn('appearanceRows.length ? appearanceRows : rawCurrentMatches', self.worker)
        self.assertIn('bundle && bundle.appearances', self.worker)
        self.assertIn('"current_season_matches", true', self.worker)

    def test_worker_uses_normalized_injuries_then_raw_snapshot(self):
        self.assertIn("bundleInjuries", self.worker)
        self.assertIn('listPayload(row.injuries_payload || {}, ["injuries", "data", "items", "injuryHistory"])', self.worker)

    def test_injury_sync_writes_normalized_rows(self):
        self.assertIn('rpc("tm_replace_player_injuries"', self.sync)
        self.assertIn('"p_tm_id": tm_id', self.sync)
        self.assertIn('"p_rows": injury_rows', self.sync)

    def test_preseed_is_full_felipe_refresh_not_missing_only(self):
        marker = "def sync_preseed_players("
        start = self.sync.index(marker)
        end = self.sync.index("\ndef ", start + len(marker))
        body = self.sync[start:end]
        self.assertIn("sync_felipeall(only_player=player_id, missing_only=False)", body)
        self.assertNotIn("missing_only=True", body)

    def test_batch_workflow_verifies_supabase_counts_for_all_detail_tables(self):
        self.assertIn("Verify selected player batch rows in Supabase", self.workflow)
        for table in (
            "tm_players",
            "tm_player_season_stats",
            "tm_appearances",
            "tm_market_values",
            "tm_transfers",
            "tm_injuries",
        ):
            with self.subTest(table=table):
                self.assertIn(table, self.workflow)
        self.assertIn("BATCH_SUPABASE_VERIFY_OK", self.workflow)

    def test_player_profile_is_read_only_and_uses_the_supabase_bundle(self):
        player = self.worker.split("async function tmPlayer(env, id, preparedBundle = null)", 1)[1].split("async function tsdbPlayer", 1)[0]
        self.assertIn('profileDbRpc(env, "tm_player_profile_snapshot_get"', self.worker)
        self.assertIn('state: refreshPlan.required ? "preload-required" : "current"', player)
        self.assertNotIn("queueTmPlayerRefresh(", self.worker)
        self.assertNotIn("tmDbWrite(", self.worker)
        self.assertNotIn("await fetch(", player)

    def test_match_absences_fall_back_to_verified_rosters_for_cup_matches(self):
        helper = self.worker.split("async function tmMatchAbsences", 1)[1].split("async function tmHeadToHead", 1)[0]
        for competition in ("TR1", "TR2", "GB1", "ES1", "L1", "IT1", "FR1"):
            self.assertIn('"' + competition + '"', helper)
        self.assertIn("priority-seven-current-season", helper)
        self.assertIn("const enforceCompetition=competitionIds.length>0&&scopedRows.length>0", helper)
        self.assertIn("if(enforceCompetition&&itemCompetition", helper)
        self.assertIn('"match-absences-transfermarkt:v5:"', self.worker)

    def test_transfer_logos_use_transfermarkt_png_from_resolved_club_id(self):
        player = self.worker.split("async function tmPlayer(env, id, preparedBundle = null)", 1)[1].split("async function tsdbPlayer", 1)[0]
        self.assertIn("const resolvedId = rawId || String(found && (found.club_id || found.id)", player)
        self.assertIn("transfermarktClubPng(resolvedId)", player)
        self.assertIn('fromLogo:fromClub.logo || transfermarktClubPng(fromClub.id)', player)

    def test_html_uses_short_nonblocking_empty_states(self):
        # Kısa, dürüst boş durumlar; kullanıcıya teknik bilgi (iş kuyruğu, veritabanı) yazılmaz.
        for text in ("Transfer kaydı yok", "Kariyer kaydı yok", "Kupa kaydı yok", "Sakatlık kaydı yok", "Piyasa değeri yok", "Maç kaydı yok"):
            self.assertIn(text, self.html)
        for old in ("GitHub Actions kuyruğuna", "GitHub Actions başlatılmadı", "GITHUB_ACTIONS_TOKEN", "Hazır profil paketi", "Transfermarkt kariyer verileri yükleniyor"):
            self.assertNotIn(old, self.html)


    def test_manual_workflow_seeds_felipe_player_match_history(self):
        self.assertIn("seed-player-matches", self.workflow)
        self.assertIn("TM_PRESEED_SEASONS", self.workflow)
        self.assertIn(
            'python sync/sync_transfermarkt.py seed-player-matches --player-ids "$TM_PRESEED_PLAYER_IDS" --seasons "$TM_PRESEED_SEASONS"',
            self.workflow,
        )


    def test_full_match_archive_rpc_migration_and_worker_read_mapping(self):
        migration = (ROOT / "database" / "006_player_profile_full_history.sql").read_text(encoding="utf-8").lower()
        self.assertIn("'appearances', coalesce((", migration)
        self.assertIn("'recent_appearances', coalesce((", migration)
        self.assertIn("limit 13", migration)
        self.assertIn("'absences', coalesce((", migration)
        self.assertIn("bundleappearancerows", self.worker.lower())
        self.assertIn("appearanceRows.length ? appearanceRows", self.worker)
        match_reader = self.worker.split("out.recentMatches =", 1)[1].split("out.photo =", 1)[0]
        self.assertNotIn(".slice(0, 13)", match_reader)

    def test_player_data_response_does_not_fetch_supplemental_career_logos(self):
        profile = self.worker.split("async function playerFull(", 1)[1].split("// ---------- PitchAPI:", 1)[0]
        self.assertNotIn("const careerLogoTask", profile)
        self.assertNotIn("attachCareerTeamLogos(env, [...sp.seasons", profile)
        self.assertIn("const sp = splitSeasons(rows);", profile)


if __name__ == "__main__":
    unittest.main()
