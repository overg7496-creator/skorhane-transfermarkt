from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class ProfileReadModelArchitectureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.worker = (ROOT / "SkorHane-Worker.js").read_text(encoding="utf-8")
        cls.html = (ROOT / "SkorHane-HTML-kodu-kopyalanabilir.txt").read_text(encoding="utf-8")
        cls.sql = (ROOT / "database/022_profile_read_model_swr_idb.sql").read_text(encoding="utf-8")

    def test_worker_separates_profile_performance_and_batch_routes(self):
        self.assertIn('p === "/player-profile"', self.worker)
        self.assertIn('p === "/player-profile-batch"', self.worker)
        self.assertIn('p === "/pitch-player-recent"', self.worker)
        self.assertIn("profileBodyFromSnapshot", self.worker)

    def test_main_profile_reads_snapshot_without_heavy_rpc(self):
        start = self.worker.index("async function readPlayerSnapshotRow")
        end = self.worker.index("async function resolveTransfermarktPlayer", start)
        section = self.worker[start:end]
        self.assertIn("tm_player_profile_snapshot_read", section)
        self.assertIn("tm_player_profile_snapshot_read_batch", section)
        self.assertNotIn("tm_player_profile_snapshots?select=tm_id,payload,refreshed_at", section)
        self.assertIn("tm_enqueue_player_profile_snapshots", section)

    def test_prepared_snapshot_profile_path_skips_external_enrichment(self):
        helper = self.worker.split("async function profileBodyFromSnapshot", 1)[1].split("async function pendingPlayerProfile", 1)[0]
        self.assertIn('env, "", playerName, expectedTmId', helper)
        self.assertIn('"all", "player"', helper)
        self.assertIn("bundle, true", helper)
        player_full = self.worker.split("async function playerFull(", 1)[1].split("\\nasync function ", 1)[0]
        self.assertIn("if (!wantStats) tasks.push", player_full)
        self.assertIn("if(!skipExternalEnrichment&&!coach", player_full)
        self.assertIn("const result = await tmPlayer(env, id, preparedProfileBundle)", player_full)

    def test_cloudflare_cache_has_fresh_and_stale_windows(self):
        self.assertIn("caches.default", self.worker)
        self.assertIn("PROFILE_EDGE_FRESH_MS = 24 * 60 * 60 * 1000", self.worker)
        self.assertIn("PROFILE_EDGE_STALE_MS = 7 * 24 * 60 * 60 * 1000", self.worker)
        self.assertIn("stale-while-revalidate=604800", self.worker)

    def test_main_profile_uses_prebuilt_recent_matches_without_pitchapi(self):
        helper = self.worker.split("async function profileBodyFromSnapshot", 1)[1].split("async function pendingPlayerProfile", 1)[0]
        self.assertIn("profile.recentMatches = Array.isArray(profile.recentMatches)", helper)
        self.assertIn("slice(0, 13)", helper)
        self.assertIn('p === "/pitch-player-recent"', self.worker)
        recent = self.html.split("function loadPitchPlayerRecent(my)", 1)[1].split("async function loadPitchPlayerProfilePhoto", 1)[0]
        photo = self.html.split("async function loadPitchPlayerProfilePhoto(my)", 1)[1].split("function schedulePlayerProfilePoll", 1)[0]
        self.assertNotIn("api('/pitch-player-recent?", recent)
        self.assertNotIn("api('/pitch-player-photo?", photo)
        self.assertIn("my.stats.recentMatches", recent)
        self.assertIn("profile.photo", photo)

    def test_browser_uses_indexeddb_for_profiles(self):
        self.assertIn("indexedDB.open(PLAYER_PROFILE_DB_NAME", self.html)
        self.assertIn("PLAYER_PROFILE_CACHE_LIMIT=600", self.html)
        self.assertIn("/player-profile-batch?ids=", self.html)
        self.assertIn("/player-profile?tm=", self.html)
        self.assertNotIn("localStorage.setItem(playerInfoCacheKey", self.html)
        self.assertNotIn("localStorage.setItem(playerStatsCacheKey", self.html)

    def test_known_profile_shell_renders_before_hydration(self):
        open_at = self.html.index("function openPlayer(it)")
        shell_at = self.html.index("renderPlayer(); // Known row data", open_at)
        fetch_at = self.html.index("fetchPlayerProfile(my.it).then", open_at)
        self.assertLess(shell_at, fetch_at)

    def test_cold_snapshot_retries_and_name_resolution_is_prefetch_only(self):
        self.assertIn("function schedulePlayerProfilePoll(my)", self.html)
        self.assertIn("schedulePlayerProfilePoll(my);", self.html)
        self.assertIn("profileResolving:true", self.html)
        shell_fetch = self.html.split("async function fetchPlayerProfileFromWorker(it)", 1)[1].split("function refreshPlayerProfileInBackground", 1)[0]
        self.assertIn("role==='__profile_shell_only'", shell_fetch)
        prefetch = self.html.split("async function drainPlayerPrefetchQueue()", 1)[1].split("function scheduleVisiblePlayerPrefetch", 1)[0]
        self.assertIn("/player-profile-resolve?", prefetch)
        self.assertIn("/player-profile-batch?ids=", prefetch)

    def test_sql_never_builds_snapshot_synchronously_and_preserves_values(self):
        self.assertIn("tm_profile_jsonb_preserve_existing", self.sql)
        self.assertIn("initial_profile_snapshot_backfill", self.sql)
        self.assertIn("snapshot_pending", self.sql)
        self.assertNotIn("v_payload := public.tm_player_profile_bundle(p_tm_id)", self.sql)

    def test_profile_reads_fail_closed_to_the_dedicated_store(self):
        base = self.worker.split("function tmSupabaseBase(", 1)[1].split("function tmSupabaseApiHeaders(", 1)[0]
        self.assertIn('const profileStore = store === "profile";', base)
        self.assertIn("env.PLAYER_PROFILE_SUPABASE_URL", base)
        self.assertNotIn("dedicatedProfileUrl &&", base)
        search = self.worker.split("async function tmSearch(", 1)[1].split("async function espnPlayerPortrait", 1)[0]
        self.assertIn('store = "profile"', search)
        self.assertIn("tmDbRows(env, \"tm_players?\" + params.toString(), store)", search)

    def test_local_scope_and_refresher_do_not_require_legacy_supabase(self):
        migration = (ROOT / "database/028_local_player_profile_scope.sql").read_text(encoding="utf-8")
        refresher = (ROOT / "sync/refresh_local_player_profile_snapshots.py").read_text(encoding="utf-8")
        workflow = (ROOT / ".github/workflows/refresh-player-profile-snapshots.yml").read_text(encoding="utf-8")
        self.assertIn("tm_sync_local_player_profile_scope", migration)
        self.assertIn("olhrzxtwpxdwsnifpnlu", migration)
        self.assertIn("tm_sync_local_player_profile_scope", refresher)
        self.assertNotIn("PROFILE_SCOPE_SOURCE_SUPABASE_URL", refresher)
        self.assertNotIn("cbsspqhjkpvzceokjdhp", refresher)
        self.assertNotIn("secrets.SUPABASE_URL", workflow)
        self.assertNotIn("PROFILE_SCOPE_SOURCE_SUPABASE", workflow)


if __name__ == "__main__":
    unittest.main()
