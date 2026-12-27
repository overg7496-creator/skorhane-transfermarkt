import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class PitchStatsRuntimeReliabilityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.worker = (ROOT / "SkorHane-Worker.js").read_text(encoding="utf-8")
        cls.html = (ROOT / "public" / "index.html").read_text(encoding="utf-8")
        cls.html_copy = (ROOT / "SkorHane-HTML-kodu-kopyalanabilir.txt").read_text(encoding="utf-8")
        cls.worker_copy = (ROOT / "SkorHane-Worker-kodu-kopyalanabilir.txt").read_text(encoding="utf-8")
        cls.html_copy_legacy = (ROOT / "SkorHane-HTML-kopyalanabilir.txt").read_text(encoding="utf-8")
        cls.worker_copy_legacy = (ROOT / "SkorHane-Worker-kopyalanabilir.txt").read_text(encoding="utf-8")

    @staticmethod
    def section(source, start, end):
        left = source.index(start)
        right = source.index(end, left + len(start))
        return source[left:right]

    def test_one_completed_fixture_rule_is_used_for_all_player_and_team_totals(self):
        self.assertIn("function pitchIsCompletedMatch(match)", self.worker)
        for start, end in (
            ("async function pitchLeaderBatch(", "function pitchH2HExtract("),
            ("async function pitchStatLeaderBatch(", "// Haftanın takımı:"),
            ("async function pitchTeamStatsBatch(", "// ---------- PitchAPI ultra maç merkezi"),
            ("async function pitchTeamStandingsForCode(", "async function pitchLeagueChampionsForCode("),
            ("async function pitchPlayerRecentBatch(", "function pitchH2HExtract("),
        ):
            with self.subTest(function=start):
                body = self.section(self.worker, start, end)
                self.assertIn("pitchIsCompletedMatch", body)

    def test_current_transfermarkt_season_supports_all_provider_season_labels(self):
        helper = self.section(self.worker, "function tmSeasonStatCandidates(", "function tmCompetitionIdsForCode(")
        self.assertIn('start+"/"+String(end).slice(-2)', helper)
        self.assertIn('start+"/"+end', helper)
        self.assertIn("String(start)", helper)
        league = self.section(self.worker, "async function tmLeagueData(", "async function tmLeagueAchievements(")
        self.assertIn("season_id=in.(", league)
        self.assertIn("tmSeasonStatCandidates(season)", league)

    def test_recent_match_cache_is_short_and_can_be_bypassed_for_live_refresh(self):
        ttl = self.section(self.worker, "function pitchMatchStatsCacheTtl(", "async function pitchStatLeaderBatch(")
        self.assertIn("if(age<=3*86400000)return 5;", ttl)
        for token in (
            "pitch:player-recent-lines:v5:",
            "pitch:team-player-lines:v12:",
            "pitch:team-player-events:v10:",
            "pitch:team-player-lineups:v9:",
            "pitch:week-team-lines:v9:",
            "pitch:week-team-lineups:v9:",
            "pitch:week-team-advanced:v6:",
            '":refresh:"+String(refreshToken)',
        ):
            with self.subTest(token=token):
                self.assertIn(token, self.worker)

    def test_live_stat_routes_bypass_route_cache_and_do_not_cache_incomplete_batches(self):
        for token in (
            "pitch-leaders:v6:",
            "pitch:stat-leaders-store:v3:",
            "pitch:week-team:v20:",  # 23 Ara: seçim maç kimliğiyle; eski (iki haftayı karıştıran) kayıtlar kullanılmaz
            "pitch:team-stats:v17:",
            "Number(body&&body.failedMatches)>0?1:",
        ):
            with self.subTest(token=token):
                self.assertIn(token, self.worker)

    def test_live_player_summary_reports_scan_coverage_before_career_ui_uses_it(self):
        recent = self.section(self.worker, "async function pitchPlayerRecentBatch(", "function pitchH2HExtract(")
        self.assertIn("diagnostics.failedMatches=settled.filter", recent)
        self.assertIn("coverageMatches:diagnostics.scannedFixtures", recent)
        self.assertIn("failedMatches:diagnostics.failedMatches", recent)
        self.assertIn("seasonStats:pitchResult&&pitchResult.seasonStats||null", self.worker)

    def test_player_comparison_aggregates_duplicate_season_labels_without_double_counting(self):
        aggregate = self.section(self.html, "function compareSeasonYear(", "function comparePlayerMetrics(")
        self.assertIn("new Map()", aggregate)
        self.assertIn("competition", aggregate)
        self.assertIn("club", aggregate)
        self.assertIn("compareSeasonYear(selectedSeason)", aggregate)
        self.assertIn("comparePlayerSeasonAggregate(rows,seasonText)", self.html)

    def test_player_career_prefers_verified_live_current_season_totals(self):
        # Güncel sezon, kendi maç depomuzun lig lig toplamlarıyla aynı satırda tazelenir (davranış: CareerInRowMergeTests)
        fresh = self.section(self.html, "const pxFresh=my=>{", "\n")
        for field in ("season:r.season", "apps:r.apps", "goals:r.goals", "assists:r.assists", "minutes:r.minutes", "tmCompId:r.tm"):
            self.assertIn(field, fresh)
        self.assertIn("mergeCareerCurrentSeason(Array.isArray(j.seasons)?j.seasons:[],(j.seasons||[]).length?pxFresh(my):[])", self.html)

    def test_team_and_weekly_xi_retry_failed_stat_pages(self):
        team_loader = self.section(self.html, "async function loadPitchWeekTeam(", "// Ülke adı (Türkçe/İngilizce) → ISO-3166 kodu")
        self.assertIn("for(let attempt=0;attempt<3;attempt++)", team_loader)
        self.assertIn("result.failedMatches", team_loader)
        # 26 Ara: takım istatistikleri tek yanıttadır (/team-screen); düşen istek ve "bekle" yanıtı yinelenir (davranış: test_dec26_team_page)
        team_screen = self.section(self.html, "async function tkLoad(my,tries)", "async function tkOldLoad(")
        self.assertIn("tries<TK_ASK.length", team_screen)
        self.assertIn("eldeki kopya ekranda kalır", team_screen)

    def test_goal_refresh_token_survives_all_pages_and_is_cleared_only_when_idle(self):
        self.assertIn("function clearPitchStatsRefreshIfIdle(my)", self.html)
        self.assertIn("clearPitchStatsRefreshIfIdle(my)", self.html)
        self.assertIn("if(my&&my.kind==='team'&&cur===my&&my.tk&&!my.tk.old&&!tarPast(my))tkLoad(my,0)", self.html)   # golden sonra takım yanıtı yeniden sorulur
        self.assertIn("my.pitchRecentForceRefresh", self.html)
        self.assertIn("my.pitchRecentRefreshAfterPending", self.html)
        self.assertIn("if(cur.pitchRecentRequestPending)cur.pitchRecentRefreshAfterPending=true;else loadPitchPlayerRecent(cur);", self.html)
        self.assertRegex(self.html, r"finally\{if\(mine\(\)\)\{[^}]*clearPitchStatsRefreshIfIdle\(my\);if\(cur===my\)renderLeague\(\)")
        self.assertIn("pitchStatsRefresh", self.html)

    def test_scouting_snapshot_is_versioned_and_only_shown_until_the_answer_arrives(self):
        self.assertIn("SCOUT_SNAPSHOT_DB='skorhane-scouting-v4'", self.html)
        self.assertIn("indexedDB.deleteDatabase('skorhane-scouting-v3')", self.html)          # eski tarama kayıtları silinir
        self.assertIn("if(!scoutBusy(data.coverage))scoutSnapshotPut(path,data);", self.html)  # yarım veri saklanmaz
        self.assertIn("const kept=await scoutSnapshotGet(path);", self.html)                   # saklanan sonuçtan sonra ağ yine sorulur

    def test_team_and_league_navigation_retries_transient_upstream_failures(self):
        # Madde 9 (23 Ara): sıralı istatistik istekleri kalktı; tek yanıt gelmezse en çok 3 kez yeniden sorulur (davranış: test_dec23_league_stats)
        self.assertIn("e.fails<4?[0,3e3,10e3,30e3][e.fails]:0", self.html)

    def test_live_standings_have_a_pitchapi_fallback_and_retain_knockout_rounds(self):
        self.assertIn("async function loadPitchLeagueStandings(my)", self.html)
        self.assertIn("/pitch-team-standings?code=", self.html)
        self.assertIn("competitionRoundsHTML(rounds)", self.html)
        self.assertIn("my.pitchStandingsRounds", self.html)

    def test_copyable_sources_are_exact_mirrors_of_the_deploy_sources(self):
        self.assertEqual(self.html_copy, self.html)
        self.assertEqual(self.worker_copy, self.worker)
        self.assertEqual(self.html_copy_legacy, self.html)
        self.assertEqual(self.worker_copy_legacy, self.worker)


if __name__ == "__main__":
    unittest.main()
