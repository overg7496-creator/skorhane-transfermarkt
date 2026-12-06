import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKER = (ROOT / "SkorHane-Worker.js").read_text(encoding="utf-8")
HTML = (ROOT / "public" / "index.html").read_text(encoding="utf-8")
CLUB_WORKFLOW = (ROOT / ".github" / "workflows" / "sync-club-profile-details.yml").read_text(encoding="utf-8")
DEPLOY_WORKFLOW = (ROOT / ".github" / "workflows" / "deploy-cloudflare-worker.yml").read_text(encoding="utf-8")


class SkorHaneFeatureCompletionTests(unittest.TestCase):
    def test_player_trophies_use_documented_provider_endpoints_and_safe_matching(self):
        self.assertIn('p === "/tm-player-achievements"', WORKER)
        self.assertIn('"/players/"+encodeURIComponent(id)+"/achievements"', WORKER)
        self.assertIn('"/clubs/"+encodeURIComponent(id)+"/achievements"', WORKER)
        self.assertIn("playerAchievementsWithFallback(env,playerName,tmId,afId,teamHint,posHint)", WORKER)
        self.assertIn("tm:player-achievements:v2:", WORKER)
        self.assertIn("return {body,ttl:quota?21600:body&&body.error?60:body&&body.available?86400:300}", WORKER)
        self.assertIn('apiFootballJSON(env, "/players/profiles", { player:suppliedId })', WORKER)
        self.assertIn('apiFootballJSON(env, "/trophies", { player:playerId })', WORKER)
        self.assertIn('apiFootballJSON(env, "/players/teams", { player:id })', WORKER)
        self.assertIn("Aynı isimli oyuncular arasında güvenilir takım eşleşmesi yapılamadı", WORKER)
        self.assertIn("Bu oyuncu için API-Football üzerinde doğrulanmış profil eşleşmesi bulunamadı", WORKER)

    def test_transfermarkt_proxy_is_optional_and_injected_as_worker_secret(self):
        self.assertNotIn("transfermarkt-api.fly.dev", WORKER)
        self.assertIn("env.FELIPE_API_BASE||env.TRANSFERMARKT_API_BASE", WORKER)
        self.assertIn('return base.startsWith("https://")?base:""', WORKER)
        self.assertIn("secrets.FELIPE_API_BASE", DEPLOY_WORKFLOW)
        self.assertIn("secrets.TRANSFERMARKT_API_BASE", DEPLOY_WORKFLOW)
        self.assertIn("FELIPE_API_BASE: ${{ secrets.FELIPE_API_BASE || secrets.TRANSFERMARKT_API_BASE }}", DEPLOY_WORKFLOW)
        self.assertIn("Check optional Transfermarkt achievements proxy", DEPLOY_WORKFLOW)
        self.assertIn("TRANSFERMARKT_API_BASE_PRESENT", DEPLOY_WORKFLOW)

    def test_player_achievement_tab_loads_on_demand_and_can_retry(self):
        self.assertIn("async function loadPlayerAchievements(view,force=false)", HTML)
        self.assertIn("api('/tm-player-achievements?'+params.toString(),45000)", HTML)
        self.assertIn("if(tm)params.set('tm',tm)", HTML)
        self.assertIn("const detailRows=Array.isArray(item.details)?item.details.slice(0,12)", HTML)
        self.assertIn("if(cur.tab==='basarilar'&&!cur.playerAchievementsLoaded&&!cur.playerAchievementsLoading)loadPlayerAchievements(cur)", HTML)
        self.assertIn("data-player-achievement-retry", HTML)
        self.assertIn("j.achievementSource", HTML)
        self.assertIn("j.achievementMessage", HTML)

    def test_scouting_rows_are_enriched_with_verified_transfermarkt_metadata(self):
        self.assertIn("async function tmEnrichScoutingRows(env, rows)", WORKER)
        self.assertIn('profileDbRows(env,"tm_players?"+params.toString())', WORKER)
        self.assertIn("current_market_value_eur,current_market_value_text,profile_payload", WORKER)
        self.assertIn("row.age=tmScoutingAge(profile)", WORKER)
        self.assertIn('row.positionGroup=tmScoutingPositionGroup(position,positionData.group||"")', WORKER)
        self.assertIn("teamParts.length?(teamMatches.length===1?teamMatches[0]:null):(candidates.length===1?candidates[0]:null)", WORKER)
        self.assertIn('marketRaw==null||marketRaw===""', WORKER)
        self.assertIn("await tmEnrichScoutingRows(env, rows)", WORKER)
        self.assertIn("Math.min(8, Number(requestedLimit) || 8)", WORKER)
        self.assertIn("offset+=60", WORKER)

    def test_scouting_filters_are_client_side_and_keep_player_identity(self):
        self.assertIn('data-scout-filter="position"', HTML)
        self.assertIn('data-scout-filter="ageMin"', HTML)
        self.assertIn('data-scout-filter="ageMax"', HTML)
        self.assertIn('data-scout-filter="maxMarketValue"', HTML)
        self.assertIn("row.tmId||''", HTML)
        self.assertIn("playerLink.dataset.playerTmId||''", HTML)
        self.assertIn("if(key==='position')cur.position=value", HTML)
        self.assertIn("else if(key==='maxMarketValue')cur.maxMarketValue=value", HTML)

    def test_unclassified_provider_cards_are_not_defaulted_to_yellow(self):
        self.assertIn('detail=/RED/.test(card)?"Red Card":/YELLOW/.test(card)?"Yellow Card":"Card"', WORKER)
        self.assertIn('detail:/red/.test(raw)?"Red Card":/yellow/.test(raw)?"Yellow Card":"Card"', WORKER)
        self.assertIn("yellow?'yellow':'unknown'", HTML)
        self.assertIn("yellow?'Sarı kart':'Kart'", HTML)

    def test_goal_shot_coordinates_accept_provider_aliases_and_shot_pass_sequences(self):
        self.assertIn("value.shot_x", HTML)
        self.assertIn("value.coord_x", HTML)
        self.assertIn("shot.shot_y", HTML)
        self.assertIn("shotDetails.pass_sequence", HTML)
        self.assertIn("eventDetails.pass_sequence", HTML)

    def test_event_photos_merge_partial_team_rosters_from_all_sources(self):
        self.assertIn('if(pitchApiKey(env)){', WORKER)
        self.assertIn("for(const [name,url] of Object.entries(pitchPhotos||{}))if(!photos[name])photos[name]=url", WORKER)
        self.assertIn("loadMatchEventPhotos(cur)", HTML)

    def test_match_statistics_use_known_api_football_fixture_id_first(self):
        self.assertIn("apiFootballMatchStatsById(env,apiFixtureId,home,away", WORKER)
        self.assertIn("fixture:String(source&&source.fixture&&source.fixture.id||'')", HTML)
        self.assertIn('pitch:match-statistics:v5:', WORKER)

    def test_live_advanced_analytics_are_lazy_and_refresh_the_active_panel(self):
        self.assertIn("my.pitchAnalyticsAt=Date.now()", HTML)
        self.assertIn("if(kv&&cur&&cur.kind==='match')", HTML)
        self.assertIn("loadPitchLiveAnalytics(cur,false,cur.kview)", HTML)
        self.assertIn("refreshWindow=section==='network'?60000:45000", HTML)
        self.assertIn("loadPitchLiveAnalytics(view,true,section)", HTML)
        self.assertNotIn("if(liveS(stat(m)))loadPitchLiveAnalytics(cur,false);", HTML)

    def test_club_achievements_are_fetched_live_without_database_import(self):
        self.assertIn('"/clubs/"+encodeURIComponent(id)+"/achievements"', WORKER)
        self.assertIn('cached("tm:club-achievements:transfermarkt:v1:"+id', WORKER)
        self.assertIn('tm:club-details:v5:', WORKER)
        self.assertIn('achievementSource:achievementSource||"Transfermarkt"', WORKER)
        self.assertIn('tm_storage_budget_status', CLUB_WORKFLOW)
        self.assertIn('workflow_dispatch:', CLUB_WORKFLOW)
        self.assertNotIn('schedule:', CLUB_WORKFLOW)
        self.assertNotIn('push:', CLUB_WORKFLOW)

    def test_production_deploy_smoke_tests_cover_new_routes(self):
        self.assertIn('["Player career achievements", "/tm-player-achievements?tm=132098', DEPLOY_WORKFLOW)
        self.assertIn('["Scouting player metadata", "/pitch-stat-leaders?', DEPLOY_WORKFLOW)
        self.assertIn('Array.isArray(body.trophies)', DEPLOY_WORKFLOW)
        self.assertIn('Array.isArray(body.rows)', DEPLOY_WORKFLOW)

    def test_club_achievement_empty_state_and_cache_allow_sync_retries(self):
        self.assertIn('cached("tm:club-details:v5:"+id', WORKER)
        self.assertIn('ttl:achievements.length?86400:/HTTP 429|rate limit|too many requests/i.test(achievementLoadError)?21600:300', WORKER)
        self.assertIn("achievementMessage:clubDetails.achievementError", WORKER)
        self.assertIn("d.team&&d.team.achievementMessage", HTML)
        self.assertIn("tm-team-data:v9:", WORKER)


    def test_player_comparison_uses_same_season_pitch_metrics_and_reports_coverage(self):
        self.assertIn("const PLAYER_COMPARE_METRICS=", HTML)
        self.assertIn("async function fetchComparisonPlayerMetrics", HTML)
        self.assertIn("pitch-player-recent?'+params.toString()", HTML)
        self.assertIn("selectedRow=seasonText?rows.find", HTML)
        self.assertIn("metricCoverage", HTML)
        self.assertIn("maçta mevcut", HTML)
        self.assertIn("tüm oyuncularda ortak en az üç doğrulanmış metrik", HTML)
        self.assertIn("fetchComparisonPlayerMetrics(data,item,season", HTML)
        self.assertIn("row.rating!=null&&row.rating!==''", HTML)
        self.assertIn("row.skorHaneRating!=null&&row.skorHaneRating!==''", HTML)
        self.assertIn("const hasIdentity=!!tmId||!!(code&&team&&item.name)", HTML)

    def test_player_profile_exposes_skorhane_rating_and_strengths_in_overview_and_analysis_tab(self):
        self.assertIn("['analiz','Analiz']", HTML)
        self.assertIn("function playerTraitAnalysis(matches,position)", HTML)
        self.assertIn("function renderPlayerAnalysisHTML(matches,position)", HTML)
        self.assertIn("h+=renderPlayerAnalysisHTML(recent,bio['Mevki']||it.pos)", HTML)
        self.assertIn("h+=renderPlayerMetricDetailsHTML", HTML)
        self.assertIn("SKORHANE OYUNCU PUANI", HTML)
        self.assertIn("skorHaneRating", WORKER)
        self.assertIn("skorHaneRatingSource", WORKER)

    def test_scouting_exposes_advanced_metrics_and_market_value_floor_without_zero_filling(self):
        for metric in ("xg", "xa", "shotsOnTarget", "dribbles", "interceptions", "clearances", "recoveries", "aerials", "saves"):
            self.assertIn(metric, HTML)
        for metric in ("xg", "xa", "shotsOnTarget", "dribbles", "interceptions", "clearances", "recoveries", "aerials", "saves"):
            self.assertIn(metric+":", WORKER)
        self.assertIn('data-scout-filter="minMarketValue"', HTML)
        self.assertIn("if(value==null||!Number.isFinite(value)||value<=0)return null;", WORKER)
        self.assertIn("tarama sonucu kısmi olarak işaretlendi", HTML)
        self.assertIn("pitchExpectedMissingAnalytics(error)", WORKER)

    def test_player_recent_cache_version_refreshes_new_skorhane_rating_fields(self):
        self.assertIn('"player-recent:v15:"', WORKER)
        self.assertIn("pitchCalculatedPlayerRating({raw:row},false)", WORKER)
        self.assertIn("ratingSource:rating!=null?\"PitchAPI\":null", WORKER)
        self.assertIn("skorHaneRatingSource:skorHaneRating!=null?\"SkorHane\":null", WORKER)

    def test_copyable_sources_stay_identical_to_deploy_sources(self):
        self.assertEqual(HTML, (ROOT / "SkorHane-HTML-kopyalanabilir.txt").read_text(encoding="utf-8"))
        self.assertEqual(HTML, (ROOT / "SkorHane-HTML-kodu-kopyalanabilir.txt").read_text(encoding="utf-8"))
        self.assertEqual(WORKER, (ROOT / "SkorHane-Worker-kopyalanabilir.txt").read_text(encoding="utf-8"))
        self.assertEqual(WORKER, (ROOT / "SkorHane-Worker-kodu-kopyalanabilir.txt").read_text(encoding="utf-8"))

    def test_notification_center_reuses_favorite_match_updates_and_persists_preferences_history(self):
        self.assertIn('id="notificationBtn"', HTML)
        self.assertIn("drawerRow('🔔','Bildirim Merkezi','Bildirim tercihlerini ve geçmişini yönet','notifications')", HTML)
        self.assertIn("skorhane.notificationPreferences.v1", HTML)
        self.assertIn("skorhane.notificationHistory.v1", HTML)
        self.assertIn("function getNotificationPreferences()", HTML)
        self.assertIn("function isNotificationQuietHours", HTML)
        self.assertIn("function addNotificationHistory", HTML)
        self.assertIn("function openNotificationCenter()", HTML)
        self.assertIn("data-notif-toggle=\"'+key+'\"", HTML)
        self.assertIn("eventRow('goal','Gol bildirimi'", HTML)
        self.assertIn("eventRow('kickoff','Maç başlangıcı'", HTML)
        self.assertIn("eventRow('halftime','Devre arası'", HTML)
        self.assertIn("eventRow('fulltime','Maç sonu'", HTML)
        self.assertIn("data-notif-time=\"quietStart\"", HTML)
        self.assertIn("data-notif-time=\"quietEnd\"", HTML)
        self.assertIn("markNotificationHistoryRead()", HTML)
        self.assertIn("silent:quiet||!prefs.sound||!soundsEnabled()", HTML)
        self.assertIn("const delivered=notifyFavoriteMatchEvent(id,kind,match)", HTML)
        self.assertIn("Tarayıcı kapalıyken bildirim için ayrıca Web Push sunucu aboneliği gerekir.", HTML)
        self.assertNotIn("state.favs.add(id);requestFavoriteNotificationPermission()", HTML)


if __name__ == "__main__":
    unittest.main()
