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
            "pitch:stat-leaders:v10:",
            "pitch:week-team:v17:",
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
        self.assertIn("live.failedMatches", self.html)
        self.assertIn("live.seasonStartYear", self.html)
        self.assertIn("live.matches", self.html)
        self.assertIn("live.goals", self.html)
        self.assertIn("live.assists", self.html)
        self.assertIn("liveSeasonReady", self.html)

    def test_team_and_weekly_xi_retry_failed_stat_pages(self):
        team_loader = self.section(self.html, "async function loadPitchWeekTeam(", "function leaguePlayerCard(")
        self.assertIn("for(let attempt=0;attempt<3;attempt++)", team_loader)
        self.assertIn("result.failedMatches", team_loader)
        team_stats = self.section(self.html, "async function loadPitchTeamStats(", "function loadPitchTeamHistory(")
        self.assertIn("for(let attempt=0;attempt<3;attempt++)", team_stats)
        self.assertIn("page.failedMatches", team_stats)
        self.assertIn("pitchTeamStatsRetryCount", team_stats)

    def test_goal_refresh_token_survives_all_pages_and_is_cleared_only_when_idle(self):
        self.assertIn("function clearPitchStatsRefreshIfIdle(my)", self.html)
        self.assertIn("clearPitchStatsRefreshIfIdle(my)", self.html)
        self.assertIn("my.pitchTeamStatsRefresh=''", self.html)
        self.assertIn("my.pitchRecentForceRefresh", self.html)
        self.assertIn("my.pitchRecentRefreshAfterPending", self.html)
        self.assertIn("if(cur.pitchRecentRequestPending)cur.pitchRecentRefreshAfterPending=true;else loadPitchPlayerRecent(cur);", self.html)
        self.assertIn("clearPitchStatsRefreshIfIdle(my);renderLeague()", self.html)
        self.assertIn("pitchStatsRefresh", self.html)

    def test_scouting_current_season_snapshot_is_short_lived_and_versioned(self):
        self.assertIn("function scoutingSnapshotKey(code,season,metric){return ['v4'", self.html)
        self.assertIn("function scoutingSnapshotMaxAge(season)", self.html)
        self.assertIn("15*60*1000", self.html)
        self.assertIn("Date.now()-savedAt<scoutingSnapshotMaxAge(season)", self.html)

    def test_team_and_league_navigation_retries_transient_upstream_failures(self):
        self.assertIn("my.teamLoadRetryCount", self.html)
        self.assertIn("Math.min(15000,3000*my.teamLoadRetryCount)", self.html)
        self.assertIn("my.pitchRetryCount", self.html)
        self.assertIn("my.pitchMetricRetryCounts", self.html)


    def test_stat_leader_store_serves_verified_partial_snapshots_and_tracks_coverage(self):
        route = self.section(self.worker, '} else if (p === "/pitch-stat-leaders")', '} else if (p === "/pitch-ingest")')
        self.assertIn("pitch:stat-leaders-store:v3:", route)
        self.assertIn("const expectedMatches = completedMatches.length", route)
        self.assertIn("const storedMatches = Math.max(0, Number(st.matches) || 0)", route)
        self.assertIn("coverageComplete=storedMatches>=expectedMatches", route)
        self.assertIn("__incomplete:true", route)
        self.assertIn("!storeRes.body.__incomplete", route)
        self.assertIn("coverageComplete: true", route)
        self.assertIn("pitch:stat-leaders:v11:", route)

    def test_rating_fallback_is_conditional_and_rating_pages_are_bounded(self):
        batch = self.section(self.worker, "async function pitchStatLeaderBatch(", "// Haftanın takımı:")
        self.assertIn("standardNeedsFallback", batch)
        self.assertIn("if(standardNeedsFallback)", batch)
        self.assertIn("if(stillMissing&&apiFootballKey(env))", batch)
        self.assertIn('metric==="rating"?4:8', batch)
        self.assertNotIn("||!ratingById.size", batch)

    def test_partial_stat_pages_keep_valid_rows_and_refresh_after_ingestion(self):
        loader = self.section(self.html, "function schedulePitchMetricPartialRefresh(", "function leagueTeamRateRows(")
        self.assertIn("185000", loader)
        self.assertIn("my.pitchMetricPartialByKey[metric]", loader)
        self.assertIn("lastPartial", loader)
        self.assertIn("partialScan:true", loader)
        self.assertIn("failedMatchesTotal>0", loader)
        self.assertIn("schedulePitchMetricPartialRefresh(my,metric,season)", loader)
        self.assertIn("data.coverageComplete!==false", self.html)

    def test_key_pass_reads_documented_pitchapi_fields_and_marks_old_rows_stale(self):
        helper = self.section(self.worker, "function pitchAdvancedMetricNumber(", "function pitchExpectedMissingAnalytics(")
        self.assertIn('["creation","chances_created"]', helper)
        self.assertIn('["passing","key_passes"]', helper)
        self.assertIn('"chances_created"', helper)
        migration = (ROOT / "database" / "043_pitch_analytics_version.sql").read_text(encoding="utf-8")
        self.assertIn("analytics_version >= 2", migration)
        self.assertIn("analytics_version = 2", migration)
        self.assertIn("m.analytics_version >= 2", migration)
        self.assertIn("when 'keypasses'", migration)

    def test_player_metric_loads_use_two_bounded_workers_and_bypass_old_browser_cache_keys(self):
        loader = self.section(self.html, "async function loadPitchStatLeaders(my,metric)", "function leagueTeamRateRows(")
        self.assertIn("activeMetricCount>=2", loader)
        self.assertIn("pitchMetricActiveKeys[metric]=true", loader)
        self.assertIn("'&limit=8&v=2'+refresh", loader)
        self.assertIn("while(Object.values(activeKeys).filter(Boolean).length<2&&queue.length)", loader)
        self.assertIn("delete my.pitchMetricActiveKeys[metric]", loader)
        self.assertIn("my.pitchMetricActiveKeys={}", self.html)

    def test_league_champions_fetch_transfermarkt_once_then_only_missing_pitch_seasons(self):
        loader = self.section(self.html, "async function loadPitchLeagueHistory(my)", "async function loadPitchLeagueStandings(my)")
        self.assertIn("&mode=db", loader)
        self.assertIn("&mode=pitch", loader)
        self.assertIn("const missingIndexes", loader)
        self.assertIn("const workerCount=Math.min(3,missingIndexes.length)", loader)
        self.assertIn("found.retryable===true", loader)
        self.assertNotIn("await Promise.all([worker(),worker()])", loader)

        history = self.section(self.worker, "async function pitchLeagueChampionsForCode(", "async function pitchTeamHistoryForCode(")
        self.assertIn('mode==="pitch"?new Map():await tmChampionsFromDb', history)
        self.assertIn('mode==="db"?[]:allYears.filter', history)
        self.assertIn("retryable", history)
        route = self.worker[self.worker.index('p === "/pitch-league-history"'):]
        self.assertIn('["all","db","pitch"]', route)
        self.assertIn('pitch:league-history:v5:', route)
        self.assertIn("body.champions&&body.champions.some(item=>item.retryable)?1:60", route)

    def test_live_standings_have_a_pitchapi_fallback_and_retain_knockout_rounds(self):
        self.assertIn("async function loadPitchLeagueStandings(my)", self.html)
        self.assertIn("/pitch-team-standings?code=", self.html)
        self.assertIn("competitionRoundsHTML(rounds)", self.html)
        self.assertIn("cur.pitchStandingsRounds", self.html)

    def test_copyable_sources_are_exact_mirrors_of_the_deploy_sources(self):
        self.assertEqual(self.html_copy, self.html)
        self.assertEqual(self.worker_copy, self.worker)
        self.assertEqual(self.html_copy_legacy, self.html)
        self.assertEqual(self.worker_copy_legacy, self.worker)


if __name__ == "__main__":
    unittest.main()
