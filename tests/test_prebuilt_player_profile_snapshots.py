import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class PreparedPlayerProfileSnapshotTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.worker = (ROOT / "SkorHane-Worker.js").read_text(encoding="utf-8")
        cls.worker_copy = (ROOT / "SkorHane-Worker-kodu-kopyalanabilir.txt").read_text(encoding="utf-8")
        cls.worker_copy_alt = (ROOT / "SkorHane-Worker-kopyalanabilir.txt").read_text(encoding="utf-8")
        cls.html = (ROOT / "SkorHane-HTML-kodu-kopyalanabilir.txt").read_text(encoding="utf-8")
        cls.sql = (ROOT / "database" / "021_prebuilt_player_profile_snapshots.sql").read_text(encoding="utf-8")
        cls.scope_sql = (ROOT / "database" / "027_verified_profile_scope_guard.sql").read_text(encoding="utf-8")
        cls.refresher = (ROOT / "sync" / "refresh_player_profile_snapshots.py").read_text(encoding="utf-8")
        cls.scope_verifier = (ROOT / "sync" / "verify_profile_store_scope.py").read_text(encoding="utf-8")
        cls.workflow = (ROOT / ".github" / "workflows" / "refresh-player-profile-snapshots.yml").read_text(encoding="utf-8")

    def test_worker_reads_prebuilt_snapshot_rpc_not_heavy_bundle_rpc(self):
        tm_player = self.worker.split("async function tmPlayer(env, id, preparedBundle = null)", 1)[1].split("\nasync function ", 1)[0]
        self.assertIn("tm-player-profile-bundle:v8:", tm_player)
        self.assertIn('"tm_player_profile_snapshot_get"', tm_player)
        self.assertNotIn('"tm_player_profile_bundle"', tm_player)
        self.assertIn('"pf54:"', self.worker)

    def test_profile_snapshots_use_separate_supabase_store_when_configured(self):
        self.assertIn("PLAYER_PROFILE_SUPABASE_URL", self.worker)
        self.assertIn("PLAYER_PROFILE_SUPABASE_SERVICE_ROLE_KEY", self.worker)
        self.assertIn('"profile")', self.worker.split("async function readPlayerSnapshotRow", 1)[1])
        self.assertIn('"profile")', self.worker.split("async function enqueuePlayerSnapshots", 1)[1])
        self.assertIn("SUPABASE_URL", self.worker)
        self.assertIn("tm_player_profile_snapshot_get", self.worker)

    def test_profile_store_scope_is_required_before_building_snapshots(self):
        self.assertIn("require_verified_legacy_scope", self.refresher)
        self.assertIn("PROFILE_SCOPE_SOURCE_SUPABASE_URL", self.refresher)
        self.assertIn("PROFILE_SCOPE_VERIFIED", self.refresher)
        self.assertIn("verify_scope()", self.refresher)
        self.assertIn("PROFILE_SCOPE_SOURCE_SUPABASE_SERVICE_ROLE_KEY", self.scope_verifier)
        self.assertIn("legacy_ids & profile_ids", self.scope_verifier)
        self.assertIn("PROFILE_SCOPE_PLAYER_IDS", self.scope_verifier)
        self.assertIn("PROFILE_SCOPE_FORCE_REFRESH", self.scope_verifier)
        self.assertIn("missing_from_legacy", self.scope_verifier)
        self.assertIn("tm_enqueue_player_profile_snapshots", self.scope_verifier)
        self.assertIn("tm_sync_verified_player_profile_scope", self.scope_verifier)

    def test_profile_store_scope_rpc_blocks_unverified_ids_and_queues(self):
        self.assertIn("tm_verified_player_profile_scope", self.scope_sql)
        self.assertIn("tm_sync_verified_player_profile_scope", self.scope_sql)
        self.assertIn("tm_player_profile_snapshot_read", self.scope_sql)
        self.assertIn("tm_player_profile_snapshot_read_batch", self.scope_sql)
        self.assertIn("PROFILE_SCOPE_EMPTY", self.scope_sql)
        self.assertIn("tm_verified_player_profile_scope s", self.scope_sql)

    def test_verified_scope_migration_is_repeatable_without_duplicate_joins(self):
        self.assertIn("pg_catalog.strpos(", self.scope_sql)
        self.assertIn("if v_patched <> v_definition then", self.scope_sql)
        self.assertIn("if pg_catalog.strpos(", self.scope_sql)
        self.assertNotIn("pg_catalog.position(", self.scope_sql)
        self.assertIn("from public.tm_player_profile_snapshot_refresh_queue q join public.tm_verified_player_profile_scope scope", self.scope_sql)
        self.assertIn("where exists (select 1 from public.tm_verified_player_profile_scope s where s.tm_id = v_id)", self.scope_sql)
        self.assertIn("profiles_ready", self.scope_sql)
        self.assertIn("count(*) from public.tm_verified_player_profile_scope) > 0", self.scope_sql)

    def test_snapshot_payload_keeps_existing_full_bundle_history(self):
        self.assertIn("public.tm_player_profile_bundle(p_tm_id)", self.sql)
        self.assertIn("payload jsonb not null", self.sql)
        self.assertIn("tm_player_profile_snapshot_get", self.sql)
        self.assertIn("tm_refresh_player_profile_snapshots", self.sql)
        self.assertIn("for update skip locked", self.sql.lower())
        # No broad write/re-import of player history is part of the snapshot migration.
        self.assertNotIn("delete from public.tm_appearances", self.sql)
        self.assertNotIn("delete from public.tm_transfers", self.sql)
        self.assertNotIn("delete from public.tm_player_season_stats", self.sql)

    def test_source_changes_enqueue_only_related_player(self):
        self.assertIn("tm_player_season_stats", self.sql)
        self.assertIn("tm_transfers", self.sql)
        self.assertIn("tm_market_values", self.sql)
        self.assertIn("tm_appearances", self.sql)
        self.assertIn("tm_injuries", self.sql)
        self.assertIn("tm_source_records", self.sql)
        self.assertIn("tm_team_season_squads", self.sql)
        self.assertIn("insert into public.tm_player_profile_snapshot_refresh_queue", self.sql)

    def test_first_click_reuses_singleflight_prefetch_and_local_cache(self):
        self.assertIn("function fetchPlayerProfile(it)", self.html)
        self.assertIn("fetchPlayerProfile(my.it).then(j=>{", self.html)
        self.assertIn("PLAYER_PROFILE_REQUESTS", self.html)
        self.assertIn("PLAYER_PREFETCH_BATCH_SIZE=8", self.html)
        self.assertIn("scheduleVisiblePlayerPrefetch(cur)", self.html)
        self.assertIn("IntersectionObserver", self.html)
        self.assertIn("event=>{", self.html)
        self.assertIn("/player-profile-batch?ids=", self.html)
        self.assertIn("idbReadPlayerProfile", self.html)
        self.assertIn("PLAYER_PROFILE_CACHE_LIMIT=600", self.html)
        self.assertNotIn("localStorage.setItem(playerInfoCacheKey", self.html)
        self.assertNotIn("localStorage.setItem(playerStatsCacheKey", self.html)

    def test_background_refresher_drains_queue_in_bounded_batches(self):
        self.assertIn("tm_enqueue_all_player_profile_snapshots", self.refresher)
        self.assertIn("tm_storage_budget_status", self.refresher)
        self.assertIn("tm_refresh_player_profile_snapshots", self.refresher)
        self.assertIn("BATCH_SIZE", self.refresher)
        self.assertIn("MAX_RUNTIME", self.refresher)
        self.assertIn("remaining", self.refresher)
        self.assertIn("rpc_missing", self.refresher)
        self.assertIn("300 MiB soft stop", self.refresher)
        self.assertIn("player_count", self.refresher)
        self.assertIn("snapshot_count", self.refresher)
        self.assertIn("queue_count", self.refresher)
        self.assertIn("ALL PROFILES READY", self.refresher)

    def test_snapshot_queue_has_a_manual_verified_scope_runner(self):
        self.assertIn("workflow_dispatch:", self.workflow)
        self.assertNotIn("schedule:", self.workflow)
        self.assertNotIn("cron:", self.workflow)
        self.assertIn("PROFILE_SCOPE_SOURCE_SUPABASE_SERVICE_ROLE_KEY", self.workflow)
        self.assertIn('SUPABASE_URL: ${{ secrets.PLAYER_PROFILE_SUPABASE_URL }}', self.workflow)
        self.assertIn('SUPABASE_SERVICE_ROLE_KEY: ${{ secrets.PLAYER_PROFILE_SUPABASE_SERVICE_ROLE_KEY }}', self.workflow)
        self.assertIn('PROFILE_SCOPE_SOURCE_SUPABASE_URL: ${{ secrets.SUPABASE_URL }}', self.workflow)
        self.assertIn('PROFILE_SCOPE_SOURCE_SUPABASE_SERVICE_ROLE_KEY: ${{ secrets.SUPABASE_SERVICE_ROLE_KEY }}', self.workflow)
        self.assertIn('PROFILE_SCOPE_VERIFIED: "true"', self.workflow)
        self.assertIn('PROFILE_SCOPE_PLAYER_IDS: "401923"', self.workflow)
        self.assertIn('PROFILE_SCOPE_FORCE_REFRESH: "true"', self.workflow)
        self.assertIn("Osimhen 401923 only", self.workflow)
        # Manual execution only, after dual-project ID intersection verification.
        self.assertIn("PROFILE_SNAPSHOT_BATCH_SIZE: \"1\"", self.workflow)
        self.assertNotIn("free-db-transition-pitch-fixes-2026-12", self.workflow)
        self.assertIn("tm_sync_verified_player_profile_scope", self.scope_sql)
        self.assertIn("-- 027:", self.scope_sql)
        self.assertIn("refresh_player_profile_snapshots.py", self.workflow)

    def test_worker_export_copies_remain_identical(self):
        self.assertEqual(self.worker, self.worker_copy)
        self.assertEqual(self.worker, self.worker_copy_alt)


if __name__ == "__main__":
    unittest.main()
