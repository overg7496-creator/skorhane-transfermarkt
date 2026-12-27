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
        self.assertIn("playerAchievementsWithFallback(env,playerName,tmId,teamHint,posHint,born)", WORKER)
        self.assertIn('"player-honours:v7:"', WORKER)
        # Madde 3 (21 Ara): başarı yolu API-Football'a gitmez (kota yalnız sakatlıklar); hazır yanıt 7 gün saklanır.
        path = WORKER[WORKER.index("async function playerAchievementsWithFallback("):]
        self.assertNotIn("apiFootballJSON", path[:path.index("\n}\n")])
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
        self.assertIn("(Array.isArray(x.details)?x.details:[]).slice(0,12)", HTML)
        self.assertIn("if(tab==='basarilar'&&my.it.role!=='coach'&&!my.playerAchievementsLoaded&&!my.playerAchievementsLoading&&!my.playerAchievementsError)loadPlayerAchievements(my)", HTML)
        self.assertIn("data-player-achievement-retry", HTML)
        self.assertIn("my.playerAchievementsSourceUrl", HTML)     # kaynak bağlantısı ve okuma tarihi ekranda yazar
        self.assertIn("my.playerAchievementsDate", HTML)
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

    def test_scouting_filters_reach_the_server_and_keep_player_identity(self):
        # Madde 7 (22 Ara): süzme ve sıralama maç deposunda yapılır; bütün süzgeçler tek adrestedir.
        for part in ("p.set('pos'", "p.set('ageMin'", "p.set('ageMax'", "p.set('mvMin'", "p.set('mvMax'", "p.set('q'"):
            self.assertIn(part, HTML)
        self.assertIn('data-scout-filter="position"', HTML)
        self.assertIn('data-scout-filter="ageMin"', HTML)
        self.assertIn('data-scout-filter="ageMax"', HTML)
        self.assertIn('data-scout-filter="maxMarketValue"', HTML)
        self.assertIn("row.tmId||''", HTML)
        self.assertIn("playerLink.dataset.playerTmId||''", HTML)
        self.assertIn("else if(key==='maxMarketValue'){cur.maxMarketValue=value;", HTML)

    def test_unclassified_provider_cards_are_not_defaulted_to_yellow(self):
        self.assertIn('detail=/RED/.test(card)?"Red Card":/YELLOW/.test(card)?"Yellow Card":"Card"', WORKER)
        self.assertIn('detail:/red/.test(raw)?"Red Card":/yellow/.test(raw)?"Yellow Card":"Card"', WORKER)
        # Ekranda da: türü bilinmeyen kart sarı sayılmaz (davranış: tests/js/match_events_8.js card_kinds)
        self.assertIn("if(t==='card')return matchEventCardKind(e)||'card'", HTML)

    def test_goal_shot_coordinates_accept_provider_aliases_and_shot_pass_sequences(self):
        # Davranış: tests/js/match_screen.js "points" (x/y, shot_x, coord_x, coordinates.x, [x, y]; konumu olmayan şut haritaya konmaz)
        for name in ("v.shot_x", "v.coord_x", "v.shot_y", "e.pass_sequence", "shot.sh.pass_sequence"):
            self.assertIn(name, HTML)

    def test_event_photos_merge_partial_team_rosters_from_all_sources(self):
        self.assertIn('if(pitchApiKey(env)){', WORKER)
        self.assertIn("for(const [name,url] of Object.entries(pitchPhotos||{}))if(!photos[name])photos[name]=url", WORKER)
        self.assertIn("loadMatchEventPhotos(cur)", HTML)

    def test_match_statistics_use_known_api_football_fixture_id_first(self):
        self.assertIn("apiFootballMatchStatsById(env,apiFixtureId,home,away", WORKER)
        self.assertIn("fixture:String(source&&source.fixture&&source.fixture.id||'')", HTML)
        self.assertIn('pitch:match-statistics:v6:', WORKER)

    def test_live_advanced_analytics_are_lazy_and_refresh_the_active_panel(self):
        self.assertIn("my.pitchAnalyticsAt=Date.now()", HTML)
        self.assertIn("if(kv&&cur&&cur.kind==='match')", HTML)
        self.assertIn("loadPitchLiveAnalytics(cur,false,cur.kview)", HTML)
        self.assertIn("refreshWindow=section==='network'?60000:45000", HTML)
        self.assertIn("loadPitchLiveAnalytics(view,!!last,section)", HTML)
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
        self.assertIn("tm-team-data:v10:", WORKER)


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
        self.assertIn("const hasIdentity=!!tmId||!!item.name||!!pitchId", HTML)

    def test_player_profile_exposes_skorhane_rating_and_strengths_in_overview_and_analysis_tab(self):
        self.assertIn("['analiz','Analiz']", HTML)
        self.assertIn("function playerTraitAnalysis(matches,position)", HTML)
        # Özet'te "Ligdeki yeri", Analiz'de bütün karşılaştırma, özellikler ve maç başına ortalamalar (davranış: PeerAnalysisTests)
        for name in ("function pxPeerBrief(", "function pxAnalysis(", "function pxTraits(", "function pxAverages("):
            self.assertIn(name, HTML)
        self.assertIn("Hesaplanan", HTML)          # kendi puan tahminimiz resmî puan gibi gösterilmez
        self.assertIn("skorHaneRating", WORKER)
        self.assertIn("skorHaneRatingSource", WORKER)

    def test_scouting_exposes_advanced_metrics_and_market_value_floor_without_zero_filling(self):
        for metric in ("xg", "xa", "shotsOnTarget", "dribbles", "interceptions", "clearances", "recoveries", "aerials", "saves"):
            self.assertIn(metric, HTML)
        for metric in ("xg", "xa", "shotsOnTarget", "dribbles", "interceptions", "clearances", "recoveries", "aerials", "saves"):
            self.assertIn(metric+":", WORKER)
        self.assertIn('data-scout-filter="minMarketValue"', HTML)
        self.assertIn("if(value==null||!Number.isFinite(value)||value<=0)return null;", WORKER)
        self.assertIn("pitchExpectedMissingAnalytics(error)", WORKER)

    def test_player_recent_cache_version_refreshes_new_skorhane_rating_fields(self):
        self.assertIn('"player-recent:v16:"', WORKER)
        self.assertIn("pitchCalculatedPlayerRating({raw:row},false)", WORKER)
        self.assertIn("ratingSource:rating!=null?\"PitchAPI\":null", WORKER)
        self.assertIn("skorHaneRatingSource:skorHaneRating!=null?\"SkorHane\":null", WORKER)

    def test_copyable_sources_stay_identical_to_deploy_sources(self):
        self.assertEqual(HTML, (ROOT / "SkorHane-HTML-kopyalanabilir.txt").read_text(encoding="utf-8"))
        self.assertEqual(HTML, (ROOT / "SkorHane-HTML-kodu-kopyalanabilir.txt").read_text(encoding="utf-8"))
        self.assertEqual(WORKER, (ROOT / "SkorHane-Worker-kopyalanabilir.txt").read_text(encoding="utf-8"))
        self.assertEqual(WORKER, (ROOT / "SkorHane-Worker-kodu-kopyalanabilir.txt").read_text(encoding="utf-8"))

    def test_notification_center_reuses_favorite_match_updates_and_persists_preferences_history(self):
        # Bildirim Merkezi artık üst bardaki zil yerine Ayarlar içinde.
        self.assertNotIn('id="notificationBtn"', HTML)
        self.assertIn('data-drawer-action=\"notifications\"><span class=\"ico\">${DRAWER_ICONS[\"🔔\"]}</span><span>Bildirim Merkezi', HTML)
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


    def test_match_identity_is_league_scoped_and_age_group_safe(self):
        # Madde 1.a (21 Ara): aynı kesin eşleşme, CPU için iç içe some yerine for/includes ile.
        self.assertIn("for (const left of a) if (b.includes(left)) return true;", WORKER)
        self.assertIn("function pitchFixtureBelongsToLeague(fixture,league)", WORKER)
        self.assertIn(".filter(match=>pitchFixtureBelongsToLeague(match,league))", WORKER)
        self.assertIn("Never merge a similar-looking youth/reserve fixture into the senior match", HTML)
        self.assertIn("pitchHomeTarget===pitchAwayTarget)return false", HTML)
        self.assertIn('const PITCH_MATCH_CACHE_VERSION = "v67-league-fixture-side-assist-stat-coverage"', WORKER)

    def test_goal_score_orientation_is_preserved_when_provider_home_away_is_reversed(self):
        self.assertIn("const reversed=pitchHomeTarget===currentSides[1]", HTML)
        self.assertIn("home:score.away", HTML)
        self.assertIn("current.goals=reversed?{home:pm.goals.away??null,away:pm.goals.home??null}", HTML)
        self.assertIn("scoreHome", HTML)
        self.assertIn("is_own_goal:ownGoal", WORKER)

    def test_assist_fields_support_nested_provider_shapes(self):
        for field in ("source.assist_player", "source.assisted_by", "source.goalAssist",
                      "details.assist_player", "details.assisted_by", "metadata.assist_player",
                      "goalObject.assist_player", "goalObject.assists"):
            self.assertIn(field, WORKER)
        self.assertIn("display_name", WORKER)
        self.assertIn("ev.goal&&[ev.goal.assist,ev.goal.assist_player", WORKER)
        self.assertIn("flat().find(Boolean)", HTML)

    def test_finished_match_stats_support_provider_variants_and_new_cache(self):
        for field in ("teamStatistics", "team_statistics", "match_stats", "matchStats", "statistics_by_team"):
            self.assertIn(field, WORKER)
        self.assertIn('cached("pitch:match-statistics:v6:"+PITCH_MATCH_CACHE_VERSION+', WORKER)
        self.assertIn('"/v1/matches/"+encodeURIComponent(id)+"/stats"', WORKER)
        self.assertIn("apiFootballMatchStatsById(env,apiFixtureId,home,away", WORKER)

    def test_player_metric_match_count_uses_total_appearances_and_shows_metric_coverage(self):
        self.assertIn("matches:appearanceCount,availableMatches:values.length", WORKER)
        self.assertIn("matches:(Array.isArray(matches)?matches.length:0),availableMatches:metric.values.length", HTML)
        self.assertIn("normalizePlayerMetricSummaryForAppearances", HTML)
        # Veri maçların bir kısmındaysa satırda "(N maçta)" yazar; üçte birinden azında varsa ortalama gösterilmez.
        self.assertIn("least=Math.max(1,Math.ceil(l.length/3))", HTML)
        self.assertIn("x[2]+' maçta'", HTML)

    def test_scouting_turkish_league_aliases_and_fast_partial_scan(self):
        for alias in ("Trendyol Süper Lig", "Turkish Super Lig", "Turkey Super Lig"):
            self.assertIn(alias, WORKER)
        # Madde 7 (22 Ara): telefon artık maç taramaz; tek istek atar ve teknik/kısmi tarama uyarısı yoktur.
        self.assertIn("return '/pitch-scout?'+p.toString();", HTML)
        for old in ("requestPage(league,0,2)", "view.failedPageRequests", "Maç listesi isteği doğrulanamadı", "tarama tamamlanmadan sonuç", "loadScoutingBatch"):
            self.assertNotIn(old, HTML)

    def test_coach_photos_are_normalized_from_pitchapi_photo_variants(self):
        self.assertIn("coach.photo_url", WORKER)
        self.assertIn("coach.imageUrl", WORKER)
        self.assertIn("coach.profile_image", WORKER)
        self.assertIn("photo:String(coachPhoto||\"\")", WORKER)

    def test_player_comparison_table_fits_mobile_and_marks_best_values(self):
        self.assertIn(".sk-ai-compare-table{border-collapse:separate;border-spacing:0;width:100%;max-width:100%;min-width:0;table-layout:fixed", HTML)
        self.assertIn(".sk-ai-compare-value.is-best", HTML)
        self.assertIn("lowerIsBetter.has(key)?Math.min(...numeric):Math.max(...numeric)", HTML)
        self.assertIn("overflow-x:hidden", HTML)


if __name__ == "__main__":
    unittest.main()
