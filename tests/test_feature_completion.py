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
        self.assertIn("Math.min(10, Number(requestedLimit) || 10)", WORKER)
        self.assertIn("offset+=60", WORKER)

    def test_scouting_filters_are_client_side_and_keep_player_identity(self):
        self.assertIn('data-scout-filter="position"', HTML)
        self.assertIn('data-scout-filter="ageMin"', HTML)
        self.assertIn('data-scout-filter="ageMax"', HTML)
        self.assertIn('data-scout-filter="maxMarketValue"', HTML)
        self.assertIn("row.tmId||''", HTML)
        self.assertIn("playerLink.dataset.playerTmId||''", HTML)
        self.assertIn("if(key==='position'){const selected=Array.from(scoutFilter.selectedOptions||[]).map(option=>option.value).filter(Boolean);cur.positions=selected.includes('all')?[]:selected.filter(item=>item!=='all');}", HTML)
        self.assertIn("selectedPositions.includes(scoutPositionCode(row.position))", HTML)
        self.assertIn("else if(key==='maxMarketValue')cur.maxMarketValue=value", HTML)

    def test_scouting_waits_for_complete_season_and_77_league_totals(self):
        self.assertIn("skorhane-scouting-v2", HTML)
        self.assertIn("const complete=view.failedMatches===0", HTML)
        self.assertIn("view.rows=pitchMetricRowsFromMap(view.map,metric)", HTML)
        self.assertIn("result&&result.complete!==true", HTML)
        self.assertIn("rows.length!==77", HTML)
        self.assertIn('cur.code=value', HTML)
        self.assertIn("scanAll?catalogue.slice()", HTML)
        self.assertIn("scoutLeagueSearchTimer=setTimeout", HTML)
        self.assertIn("loadScoutingBatch(view,true)", HTML)
        self.assertIn("Math.min(10, Number(requestedLimit) || 10)", WORKER)

    def test_match_own_goal_running_score_and_stats_tab_loading_are_explicit(self):
        self.assertIn("const runningScoreOf=event=>", HTML)
        self.assertIn("item.providerCreditSide", HTML)
        self.assertIn("matchEventActorSide(m,e)", HTML)
        self.assertIn("source.score.home??source.score.home_score", WORKER)
        self.assertIn("loadMatchStatistics(cur,true)", HTML)
        self.assertIn("await loadPitchMatchEnrichment(view,true)", HTML)
        self.assertIn("match-pressure-axis", HTML)
        self.assertIn('stop-color="#4fd38c"', HTML)
        self.assertIn('stop-color="#ef646b"', HTML)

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


if __name__ == "__main__":
    unittest.main()
