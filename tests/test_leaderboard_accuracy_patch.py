import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class LeaderboardAccuracyPatchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sql = (ROOT / "database" / "008_profile_leaderboard_accuracy_v3.sql").read_text(encoding="utf-8").lower()
        cls.sql007 = (ROOT / "database" / "007_leaderboard_accuracy_and_profile_read.sql").read_text(encoding="utf-8").lower()
        cls.worker = (ROOT / "SkorHane-Worker.js").read_text(encoding="utf-8")
        cls.worker_copy = (ROOT / "SkorHane-Worker-kodu-kopyalanabilir.txt").read_text(encoding="utf-8")
        cls.requested_worker_copy = (ROOT / "SkorHane-Worker-kopyalanabilir.txt").read_text(encoding="utf-8")
        cls.html = (ROOT / "SkorHane-HTML-kodu-kopyalanabilir.txt").read_text(encoding="utf-8")
        cls.html_copy = (ROOT / "SkorHane-HTML-kopyalanabilir.txt").read_text(encoding="utf-8")
        cls.sync = (ROOT / "sync" / "sync_transfermarkt.py").read_text(encoding="utf-8")
        cls.league_sync = (ROOT / "sync" / "sync_league_statistics.py").read_text(encoding="utf-8")
        cls.verify_sql = (ROOT / "database" / "verify_leaderboard_profile_read.sql").read_text(encoding="utf-8")
        cls.source_truth_sql = (ROOT / "database" / "verify_leaderboard_source_truth.sql").read_text(encoding="utf-8")
        cls.leaderboard_sql = (ROOT / "database" / "009_leaderboard_from_player_season_stats.sql").read_text(encoding="utf-8").lower()
        cls.cache_sql = (ROOT / "database" / "010_indexed_league_season_cache.sql").read_text(encoding="utf-8").lower()
        cls.detail_dashboard_sql = (ROOT / "database" / "013_player_detail_completion_dashboard.sql").read_text(encoding="utf-8").lower()
        cls.detail_dashboard_verify_sql = (ROOT / "database" / "verify_player_detail_completion_dashboard.sql").read_text(encoding="utf-8").lower()

    def test_migration_007_has_valid_season_function_dollar_quotes(self):
        self.assertIn("as $$\n  select case", self.sql007)
        self.assertIn("\n$$;", self.sql007)
        self.assertNotIn("\nas $\n", self.sql007)
        self.assertNotIn("\n$;\n", self.sql007)

    def test_migration_008_is_self_contained_for_007_helpers(self):
        self.assertIn("create or replace function public.tm_leader_season_start_year", self.sql)
        self.assertIn("create or replace function public.tm_leader_normalize_name", self.sql)
        self.assertIn("create or replace function public.tm_upsert_season_stat", self.sql)
        self.assertIn("revoke all on function public.tm_upsert_season_stat(jsonb)", self.sql)
        self.assertIn("grant execute on function public.tm_upsert_season_stat(jsonb) to service_role", self.sql)

    def test_migration_promotes_provider_ids_and_nested_sync_ids(self):
        self.assertIn("add column if not exists competition_id text", self.sql)
        self.assertIn("add column if not exists club_id text", self.sql)
        self.assertIn("payload#>>'{league_stats_sync,competition_id}'", self.sql)
        self.assertIn("payload#>>'{league_stats_sync,club_id}'", self.sql)

    def test_leaderboard_join_is_season_and_identity_aware(self):
        self.assertIn("tm_leader_season_start_year(s.season_id)", self.sql)
        self.assertIn("then s.competition_id = q.competition_id", self.sql)
        self.assertIn("then s.club_id = q.club_id", self.sql)
        self.assertIn("s.competition_id ~ '^[0-9]+$'", self.sql)
        self.assertIn("s.club_id ~ '^[0-9]+$'", self.sql)
        self.assertIn("left join lateral", self.sql)
        self.assertIn("select distinct on (competition_id, season_start_year, club_key, tm_id)", self.sql)
        self.assertIn("max(s.goals)", self.sql)
        self.assertNotIn("sum(s.goals)", self.sql)
        self.assertIn("group by competition_id, season_id, tm_id", self.sql)

    def test_leaderboards_group_players_once_and_preserve_ties(self):
        self.assertIn("dense_rank() over", self.sql)
        self.assertIn("where goals > 0", self.sql)
        self.assertIn("where assists > 0", self.sql)
        self.assertIn("sum(goals)::bigint", self.sql)
        self.assertIn("sum(assists)::bigint", self.sql)

    def test_profile_rpc_returns_full_history_and_typed_season_ids(self):
        self.assertIn("create or replace function public.tm_player_profile_bundle", self.sql)
        self.assertIn("'appearances', coalesce((", self.sql)
        self.assertIn("'recent_appearances', coalesce((", self.sql)
        self.assertIn("distinct on (", self.sql)
        self.assertIn("match_id", self.sql)
        self.assertIn("'transfers'", self.sql)
        self.assertIn("'market_values'", self.sql)
        self.assertIn("'injuries'", self.sql)
        self.assertIn("'absences'", self.sql)
        self.assertIn("max(nullif(s.competition_id, '')) as competition_id", self.sql)
        self.assertIn("max(nullif(s.club_id, '')) as club_id", self.sql)

    def test_worker_uses_the_dedicated_profile_roster_and_season_stats(self):
        self.assertIn("async function profileDbRowsPaged", self.worker)
        self.assertIn("tm_profile_seed_memberships?select=tm_id,player_name,club_id,club_name,position,photo_url", self.worker)
        self.assertIn("tm_player_season_stats?select=tm_id,club_id,club_name,appearances,starts,goals,assists,minutes", self.worker)
        self.assertIn("tm_appearances?select=game_id,played_at,club_name,opponent_name,competition_name,payload", self.worker)
        self.assertIn("tm-league-data:v7:", self.worker)
        self.assertIn("tm-team-data:v10:", self.worker)
        self.assertIn("team:v16:", self.worker)
        self.assertIn("tm-league-achievements:v4:", self.worker)
        self.assertIn("match-absences-transfermarkt:v5:", self.worker)
        self.assertIn("match-h2h:transfermarkt:v5:", self.worker)
        self.assertIn("player-recent:v16:", self.worker)
        self.assertIn("lineIsArray:Array.isArray(sample)", self.worker)
        self.assertIn("diagnostics.playerLines+=rows.length", self.worker)
        self.assertIn('metricSummary:pitchPlayerMetricSummary(pitchRows)', self.worker)
        self.assertIn("team-player-photos:v6:", self.worker)
        self.assertIn("tm-team-data:v10:", self.worker)
        self.assertIn("normalizedStatsScope", self.worker)
        self.assertIn("statsSeasonFilter", self.worker)
        self.assertIn("appearancesCompetitionFilter", self.worker)
        self.assertIn("Transfermarkt mevki ve portrelerini oyuncu adıyla eşleştir", self.worker)
        self.assertIn("tmPositionRole(tmPlayer.position) || roleByPlayer.get(id)", self.worker)
        self.assertIn("const profilePositionById=", self.worker)
        self.assertIn("const missingTmPositionIds=", self.worker)
        self.assertIn('"af-39":"GB1"', self.worker)
        self.assertIn('"af-140":"ES1"', self.worker)
        self.assertIn('"af-78":"L1"', self.worker)
        self.assertIn('"af-135":"IT1"', self.worker)
        self.assertIn('"af-61":"FR1"', self.worker)
        self.assertIn("async function tmHeadToHead", self.worker)
        h2h = self.worker.split("async function tmHeadToHead", 1)[1].split("async function tmPlayer(", 1)[0]
        self.assertIn("payload->club->>id=eq.", h2h)
        self.assertIn("payload->opponent->>id=eq.", h2h)
        self.assertNotIn("season_id=eq.", h2h)
        self.assertIn('await enrichStandingsTeamLogos(env,data.tables||[],META[code]&&META[code][3]||"",code)', self.worker)
        self.assertIn("minutes,goals,assists,yellow_cards,red_cards,payload&tm_id=eq.", self.worker)
        absences = self.worker.split("async function tmMatchAbsences", 1)[1].split("async function tmHeadToHead", 1)[0]
        self.assertIn("absences_payload,injuries_payload", absences)
        self.assertIn("tmPayloadArray(player.absences_payload", absences)
        self.assertIn("tmPayloadArray(player.injuries_payload", absences)
        self.assertIn("tm_injuries?select=tm_id", absences)
        self.assertIn("const PROFILE_EDGE_VERSION = \"v8\";", self.worker)
        self.assertIn("tm-player-profile-bundle:v10:", self.worker)
        self.assertIn("function tmPayloadArray", self.worker)
        self.assertIn("const parseJson = value", self.worker)
        self.assertIn("const mergedStats = new Map()", self.worker)
        self.assertIn("tmPositionRole(tmPlayer.position)", self.worker)
        self.assertIn('apiFootballJSON(env,"/fixtures",{league:id,season:String(year),date:String(date)})', self.worker)

    def test_cup_and_european_match_preview_falls_back_to_domestic_tm_roster(self):
        start = self.worker.index('async function tmTeamData(env, code, year, teamName, statsScope = "all") {')
        end = self.worker.index("async function tmPlayer(env, id, preparedBundle = null) {", start)
        team_reader = self.worker[start:end]
        self.assertIn('const domesticCompetitionIds = new Set(["TR1","TR2","GB1","GB2","ES1","ES2","L1","L2","IT1","IT2","FR1","FR2"])', team_reader)
        self.assertIn('if (!domesticCompetitionIds.has(String(requestedCompetitionId||"")))', team_reader)
        self.assertIn('const priorityIds=["TR1","TR2","GB1","GB2","ES1","ES2","L1","L2","IT1","IT2","FR1","FR2"]', team_reader)
        self.assertIn("statsBasisCompetition:domestic.code", team_reader)
        self.assertIn("istatistikleri tüm müsabakalar", team_reader)
        self.assertIn("unique.set(clubId,result)", team_reader)

    def test_transfermarkt_wingers_are_forward_roles_for_weekly_xi(self):
        start = self.worker.index("function tmPositionRole(position)")
        end = self.worker.index("async function tmPlayerRecentMatches", start)
        role_helper = self.worker[start:end]
        self.assertIn("winger|inside forward|wide forward|centre forward", role_helper)
        self.assertLess(role_helper.index("return \"FW\""), role_helper.index("return \"MF\""))

    def test_leaderboards_include_stats_without_requiring_a_player_squad_row(self):
        self.assertIn("from public.tm_player_season_stats s", self.leaderboard_sql)
        self.assertIn("left join lateral", self.leaderboard_sql)
        self.assertIn("tm_team_season_squads q", self.leaderboard_sql)
        self.assertIn("having count(distinct q.competition_id) = 1", self.leaderboard_sql)
        self.assertIn("select distinct on (", self.leaderboard_sql)
        self.assertIn("dense_rank() over", self.leaderboard_sql)
        self.assertNotIn("from public.tm_team_season_player_stats", self.leaderboard_sql)
        self.assertIn("hasSupabaseLeaderboardData", self.worker)
        # Madde 9 (23 Ara): lig ekranı donmuş aktarımı beklemez; sıralamalar maç deposundan tek yanıtta gelir
        self.assertNotIn("'/tm-league-data?", self.html)
        self.assertIn("'/league-stats?code='", self.html)

    def test_worker_cache_versions_are_bumped_and_copies_match(self):
        self.assertIn('"pf55:"', self.worker)
        self.assertIn("tm-player-profile-bundle:v10:", self.worker)
        self.assertIn("tm-league-data:v7:", self.worker)
        self.assertIn("tm-team-data:v10:", self.worker)
        self.assertIn("player-recent:v16:", self.worker)
        self.assertIn("async function pitchAllSettledLimit(items, concurrency, mapper)", self.worker)
        self.assertIn("pitchAllSettledLimit(relevant, 6", self.worker)
        self.assertIn("match-h2h:transfermarkt:v5:", self.worker)
        self.assertIn("match-absences-transfermarkt:v5:", self.worker)
        self.assertIn("team-player-photos:v6:", self.worker)
        # v7 (16 Ara): sezon satırlarına organizasyon kırılımı eklendi; eski profil önbelleği bunu taşımıyordu.
        self.assertIn('PROFILE_EDGE_VERSION = "v8"', self.worker)
        self.assertEqual(self.worker, self.worker_copy)
        self.assertEqual(self.worker, self.requested_worker_copy)
        self.assertEqual(self.html, self.html_copy)

    def test_fixture_date_navigation_avoids_nested_retries_and_prefetches_adjacent_days(self):
        fetch_part = self.html.split("async function fetchFixturePart(day,part){", 1)[1].split("async function prefetchFixtureDay", 1)[0]
        self.assertIn("api('/fixtures?date='+day+'&part='+part+(part==='s'?'':'&size='+FIXTURE_PART_SIZE))", fetch_part)
        self.assertNotIn("for(let attempt=0;attempt<3;attempt++)", fetch_part)
        adjacent = self.html.split("function prefetchAdjacentFixtureDays(day){", 1)[1].split("const esc=", 1)[0]
        self.assertIn("prefetchFixtureDay(key)", adjacent)
        self.assertNotIn("setTimeout", adjacent)
        self.assertIn("const maxAttempts=retryable?(longRoute?2:3):1", self.html)
        self.assertIn("Number(view.matchPreviewAttempts||0)>=2", self.html)
        self.assertIn("Number(view.absencesAttempts||0)>=2", self.html)


    def test_html_profile_cache_uses_transfermarkt_id_not_name(self):
        self.assertIn("playerCacheTmId", self.html)
        self.assertIn("store.put({key:'tm:'+id,tmId:id,", self.html)
        self.assertIn("resolvedTmId", self.html)
        self.assertNotIn("playerstats.legacy.v13.", self.html)
        self.assertIn("fetchPlayerProfile(my.it).then(j=>{", self.html)
        self.assertIn("TFF 1. Lig", self.html)
        self.assertIn("home-league-shortcuts", self.html)
        self.assertIn("TFF 1. Lig", self.html)
        self.assertIn('data-ls="list" data-ls-v="', self.html)     # Madde 9 (23 Ara): "Tümünü gör" tam listeyi açar
        self.assertIn("team:db.teamStats||db.team||{}", self.html)
        self.assertIn("async function loadMatchLineupPhotos(view)", self.html)
        self.assertIn("skorhane-lineup-sofascore-size-20261202", self.html)
        self.assertIn("clamp(920px,230vw,1180px)", self.html)
        self.assertIn("eventTeamPhotoMaps", self.html)
        self.assertIn("scope='+encodeURIComponent(scope)", self.html)
        self.assertIn("match-pre-absence-note", self.html)
        self.assertIn("Transfermarkt oyuncu sakatlık ve ceza kayıtları", self.html)
        self.assertNotIn("Transfermarkt · '+season+' sezonunda kaydedilen maç", self.html)

    def test_league_sync_writes_canonical_ids_and_versions_checkpoints(self):
        self.assertIn('"competition_id": str(target.get("competition_id") or "")', self.league_sync)
        self.assertIn('"club_id": str(target.get("club_id") or "")', self.league_sync)
        self.assertIn('return "v3_" + "-".join(COMPETITIONS)', self.league_sync)
        self.assertIn('"coverage_version": 3', self.league_sync)
        self.assertIn("completed_scope_keys", self.league_sync)
        self.assertIn("zero_stat_payload", self.league_sync)
        self.assertIn("tm_upsert_season_stats_batch", self.league_sync)
        self.assertIn("tm_refresh_player_league_season_totals_cache", self.league_sync)
        self.assertIn("unmatched_scope_keys", self.league_sync)
        self.assertIn("identity_conflict_scope_keys", self.league_sync)
        self.assertIn("competition_ids_share_namespace", self.league_sync)
        self.assertIn("def require_cache_schema_ready", self.league_sync)
        self.assertIn("tm_upsert_season_stats_batch", self.league_sync)
        self.assertIn("database/010_indexed_league_season_cache.sql", self.league_sync)


    def test_indexed_cache_migration_adds_bulk_upsert_and_player_refresh(self):
        self.assertIn("create table if not exists public.tm_league_player_season_totals_cache", self.cache_sql)
        self.assertIn("primary key (competition_id, season_id, tm_id)", self.cache_sql)
        self.assertIn("create or replace function public.tm_upsert_season_stats_batch", self.cache_sql)
        self.assertIn("create or replace function public.tm_refresh_player_league_season_totals_cache", self.cache_sql)
        self.assertIn("excluded.payload#>>'{league_stats_sync,zero_fill}' = 'true'", self.cache_sql)
        self.assertIn("grant select on public.tm_league_player_season_totals_cache to service_role", self.cache_sql)
        self.assertIn("grant execute on function public.tm_refresh_player_league_season_totals_cache(text) to service_role", self.cache_sql)

    def test_team_data_requests_exact_club_roster_before_fuzzy_league_fallback(self):
        start = self.worker.index('async function tmTeamData(env, code, year, teamName, statsScope = "all") {')
        end = self.worker.index("function tmJsonObject", start)
        team_reader = self.worker[start:end]
        self.assertIn("const membershipSelect =", team_reader)
        self.assertIn("&club_name=ilike.", team_reader)
        self.assertIn("if (!memberships.length)", team_reader)
        # 19 Ara: bulanık geri dönüş artık önce yalnız kulüp adlarını tarar (payload'suz), sonra eşleşen kulübün satırlarını okur.
        self.assertIn("tm_profile_seed_memberships?select=club_id,club_name\" + baseFilter", team_reader)
        self.assertIn("membershipSelect + baseFilter + \"&club_name=\" + encodeURIComponent(inList)", team_reader)
        self.assertLess(team_reader.index("&club_name=ilike."), team_reader.index("select=club_id,club_name"))
        self.assertIn("teamSearchKey(group.name)===nameKey", team_reader)


    def test_team_summary_can_use_current_tm_player_rosters_without_seed_memberships(self):
        start = self.worker.index('async function tmTeamData(env, code, year, teamName, statsScope = "all") {')
        end = self.worker.index("function tmJsonObject", start)
        team_reader = self.worker[start:end]
        self.assertIn("tmPlayerCurrentTeamRoster(env,teamName,exactClubName)", team_reader)
        self.assertIn("tm_players?select=tm_id,name,team_name,position,photo_url,current_market_value_eur", self.worker)
        self.assertIn("priority_league_roster", self.worker)
        self.assertIn("domesticLeagueIds", team_reader)
        self.assertIn("tmSeasonStatsPaged(env,", team_reader)
        self.assertIn("totalsByCompetition", team_reader)

    def test_team_summary_splits_league_table_from_all_competition_stats_and_market_value(self):
        start = self.worker.index('async function tmTeamData(env, code, year, teamName, statsScope = "all") {')
        end = self.worker.index("function tmJsonObject", start)
        team_reader = self.worker[start:end]
        self.assertIn("marketHistoryQuery", team_reader)
        self.assertIn("squadMarketValueChangePercent", team_reader)
        self.assertIn("leagueStats:{matches:leagueMatches.length", team_reader)
        self.assertIn("competitionId:gameCompetitionId", team_reader)
        self.assertIn("teamMatches.slice(0,5)", team_reader)

    def test_worker_reads_canonical_transfermarkt_season_stats(self):
        start = self.worker.index("async function tmLeagueData(env, code, year) {")
        end = self.worker.index('async function tmTeamData(env, code, year, teamName, statsScope = "all") {', start)
        league_reader = self.worker[start:end]
        self.assertIn("tm_player_season_stats?select=tm_id,club_id,club_name,appearances,starts,goals,assists,minutes", league_reader)
        self.assertIn("tm_profile_seed_memberships?select=tm_id,player_name,club_id,club_name,position,photo_url,competition_id,season_id", league_reader)
        self.assertIn('tmLeaderRows(totals,"goals")', league_reader)
        self.assertIn('tmLeaderRows(totals,"assists")', league_reader)


    def test_profile_verification_is_compact_and_calls_profile_bundle_once(self):
        self.assertIn("completed_scope_keys", self.verify_sql)
        self.assertIn("tm_player_profile_bundle", self.verify_sql)
        self.assertEqual(self.verify_sql.count("tm_player_profile_bundle("), 1)
        self.assertLess(len(self.verify_sql.splitlines()), 100)
        self.assertNotIn("same_name_different_id_candidates", self.verify_sql)

    def test_source_truth_verification_scans_league_totals_once(self):
        self.assertIn("scoped_totals as materialized", self.source_truth_sql.lower())
        self.assertIn("from public.tm_league_player_season_totals", self.source_truth_sql.lower())
        self.assertEqual(self.source_truth_sql.lower().count("from public.tm_league_player_season_totals"), 1)
        self.assertIn("duplicate_player_groups", self.source_truth_sql)
        self.assertIn("'goals'", self.source_truth_sql)
        self.assertIn("'assists'", self.source_truth_sql)
        self.assertIn("dense_rank() over", self.source_truth_sql.lower())
        self.assertLess(len(self.source_truth_sql.splitlines()), 140)


    def test_per_league_player_detail_completion_dashboard(self):
        sql = self.detail_dashboard_sql
        self.assertIn("create or replace view public.tm_league_player_detail_sync_dashboard", sql)
        self.assertIn("tm_leader_season_start_year(q.season_id) between 2022 and 2026", sql)
        self.assertIn("'tr1', 'tr2', 'tr3a', 'tr3b'", sql)
        self.assertIn("distinct on (r.external_id, r.record_type)", sql)
        self.assertIn("player_market_values", sql)
        self.assertIn("player_stats", sql)
        self.assertIn("player_transfers", sql)
        self.assertIn("player_injuries", sql)
        self.assertIn("refresh_cutoff", sql)
        self.assertIn("players_with_all_four_core_sections_completed", sql)
        self.assertIn("players_missing_at_least_one_core_section", sql)
        self.assertIn("players_remaining_market_value", sql)
        self.assertIn("players_remaining_career_stats", sql)
        self.assertIn("players_remaining_transfers", sql)
        self.assertIn("players_remaining_injuries", sql)
        self.assertIn("grant select on public.tm_league_player_detail_sync_dashboard to service_role", sql)
        self.assertIn("from public.tm_league_player_detail_sync_dashboard", self.detail_dashboard_verify_sql)



    def test_recent_player_metrics_cards_and_names_are_provider_shape_safe(self):
        self.assertIn("line.player_stats,line.playerStats,line.stat_groups", self.worker)
        self.assertIn("player.stats,player.statistics,person.stats", self.worker)
        self.assertIn("function pitchIstanbulDay(match)", self.worker)
        self.assertIn('"tur.2":["1. Lig","First League","TFF 1. Lig","Trendyol 1. Lig","Trendyol First League"]', self.worker)
        self.assertIn("async function pitchTff1Diagnostics(env,date)", self.worker)
        fixtures_branch = self.worker.split('if (p === "/fixtures")', 1)[1].split('} else if (p === "/match")', 1)[0]
        self.assertIn('if(q.get("debugTff")==="1")', fixtures_branch)
        debug_branch = fixtures_branch.split('if(q.get("debugTff")==="1"){', 1)[1].split('}else if (q.get("part") === "s")', 1)[0]
        self.assertIn('pitchTff1Diagnostics(env,debugDate)', debug_branch)
        self.assertNotIn("dayList(env", debug_branch)
        self.assertNotIn("pitchTurkeyFirstLeagueFixturesForDay", debug_branch)
        self.assertIn("yellow_cards,red_cards,payload", self.worker)
        self.assertIn("yellowCards:yellow+secondYellow,secondYellowCards:secondYellow,redCards:red", self.worker)
        recent_query = self.worker.split("async function tmPlayerRecentMatches", 1)[1].split("function pitchPlayerStatsGroupsFromLine", 1)[0]
        self.assertIn("select=tm_id,game_id,played_at,competition_name", recent_query)
        self.assertNotIn("competition_id,competition_name", recent_query)
        self.assertIn("player-recent:v16:", self.worker)
        # Sarı ve kırmızı kart sezon satırlarından gelir; bilinmeyen kart sayısı 0 yazılmaz (davranış: CareerInRowMergeTests)
        self.assertIn("'Sarı Kart'", self.html)
        self.assertIn("'Kırmızı Kart'", self.html)

    def test_foundation_year_uses_verified_api_football_team_fallback(self):
        self.assertIn("tmClubProfileDetails(env,clubId,club.name)", self.worker)
        self.assertIn("af-team-founded:v1:", self.worker)
        self.assertIn("resolveApiFootballTeam(env,lookupName)", self.worker)
        self.assertIn("foundedSource||", self.worker)
        self.assertIn("founded:team.founded||null", self.worker)

    def test_tff_first_league_date_duplicates_and_requested_league_order(self):
        self.assertIn("filter(match=>pitchIstanbulDay(match)===String(date))", self.worker)
        self.assertIn("pitchTeamNameMatches(home,oldHome)", self.worker)
        self.assertIn("Math.abs(date-oldDate)>6*60*60*1000", self.worker)
        self.assertIn("Math.abs(date-oldDate)>6*60*60*1000", self.html)
        self.assertIn("const FIXTURE_DAY_CACHE_KEY='skorhane.fixtures.day-cache.v3'", self.html)
        self.assertIn("['por.1','Liga Portugal'],['ned.1','Eredivisie'],['bel.1','Belçika Pro Lig'],['ksa.1','Suudi Pro Lig']", self.html)
        self.assertIn("'bel.1':999", self.html)

    def test_search_examples_have_images_and_typed_search_hides_showcase_and_dedupes(self):
        self.assertIn("async function loadSearchShowcaseEntities(view)", self.html)
        self.assertIn("searchShowcaseEntityCard(type,name)", self.html)
        self.assertIn("const showcase=cur.q?'':searchQuickPicksHTML(T)+searchFavoriteShelfHTML()", self.html)
        self.assertIn("dedupeSearchItems(findPlayers(fast),type)", self.html)
        self.assertIn("dedupeSearchItems(mergeSearchPhotos(findPlayers(full),my.fastItems||[]),type)", self.html)

    def test_standings_logos_have_verified_api_football_fallback_and_lineup_sizes_are_equal(self):
        self.assertIn("standings-team-af:v2:", self.worker)
        self.assertIn('"amed sk":"amed sportif"', self.worker)
        self.assertIn('"caykur rizespor":"rizespor"', self.worker)
        self.assertIn('!(foundLogos.get(lookupKey(name)) || []).length', self.worker)
        self.assertIn('const PART_SIZE = 40;', self.worker)
        self.assertIn('"f:v3:" + date + ":" + part', self.worker)
        self.assertIn('{id:"12382",names:["amed sportif"', self.worker)
        self.assertIn('{id:"10484",names:["kasimpasa"', self.worker)
        self.assertIn('careerTeamLogoLookupName(name).replace(/[ıİ]/g,"i")', self.worker)
        self.assertIn('{id:"126",names:["rizespor"', self.worker)
        self.assertIn('await resolveApiFootballTeam(env,name,known,countryHint||ref.row.team.country||"")', self.worker)
        self.assertIn("pitch:team-standings:v8:", self.worker)
        self.assertIn("#shBody .pitch .pp .dot,#shBody .pitch .pp.compact .dot", self.html)
        self.assertIn("width:56px!important;height:56px!important", self.html)



    def test_tff1_daily_and_diagnostics_requests_are_bounded(self):
        # The date-filtered endpoint avoids whole-season page fan-out in one Worker request.
        daily = self.worker.split("async function apiFootballTurkeyLowerDivisionFixturesForDay", 1)[1].split("function dayFixtureQuality", 1)[0]
        self.assertIn('apiFootballJSON(env,"/fixtures",{league:id,season:String(year),date:String(date)})', daily)
        self.assertNotIn('apiFootballLeagueFixtures(env,"tur.2",', daily)
        diagnostics = self.worker.split("async function pitchTff1Diagnostics", 1)[1].split("async function pitchTurkeyFirstLeagueFixturesForDay", 1)[0]
        self.assertIn('apiFootballJSON(env,"/fixtures",{league:"204",season:String(year),date:String(date)})', diagnostics)
        self.assertNotIn("apiFootballLeagueFixtures(env,", diagnostics)

    def test_turkish_team_logo_lookup_uses_ascii_query_and_country_aware_aliases(self):
        self.assertIn("const raw=String(q).trim(),ascii=nkp(raw)", self.worker)
        self.assertIn('"amed sportif":["amed sportif faaliyetler","amedspor","amed sfk","amedspor sfk"]', self.worker)
        self.assertIn('"rizespor":["caykur rizespor","caykur rizespor sk","rizespor"]', self.worker)
        self.assertIn('async function enrichStandingsTeamLogos(env,tables,countryHint="",leagueCode="") {', self.worker)
        self.assertIn("country:team.country||\"\"", self.worker)
        self.assertIn('META[code]&&META[code][3]||""', self.worker)

    def test_pitch_league_alias_object_has_no_duplicate_england_league_one_key(self):
        aliases = self.worker.split("const PITCH_LEAGUE_ALIASES = {", 1)[1].split("\n};", 1)[0]
        self.assertEqual(aliases.count('"eng.3":'), 1)
        self.assertIn('"eng.3":["League One","EFL League One"]', aliases)



    def test_tff1_daily_and_diagnostics_requests_are_bounded(self):
        daily = self.worker.split("async function apiFootballTurkeyLowerDivisionFixturesForDay", 1)[1].split("function dayFixtureQuality", 1)[0]
        self.assertIn('apiFootballJSON(env,"/fixtures",{league:id,season:String(year),date:String(date)})', daily)
        self.assertNotIn('apiFootballLeagueFixtures(env,"tur.2",', daily)
        diagnostics = self.worker.split("async function pitchTff1Diagnostics", 1)[1].split("async function pitchTurkeyFirstLeagueFixturesForDay", 1)[0]
        self.assertIn('apiFootballJSON(env,"/fixtures",{league:"204",season:String(year),date:String(date)})', diagnostics)
        self.assertNotIn("apiFootballLeagueFixtures(env,", diagnostics)

    def test_turkish_team_logo_lookup_uses_ascii_query_and_country_aware_aliases(self):
        self.assertIn("const raw=String(q).trim(),ascii=nkp(raw)", self.worker)
        self.assertIn('"amed sportif":["amed sportif faaliyetler","amedspor","amed sfk","amedspor sfk"]', self.worker)
        self.assertIn('"rizespor":["caykur rizespor","caykur rizespor sk","rizespor"]', self.worker)
        self.assertIn('async function enrichStandingsTeamLogos(env,tables,countryHint="",leagueCode="") {', self.worker)
        self.assertIn('resolveApiFootballTeam(env,name,known,countryHint||ref.row.team.country||"")', self.worker)
        self.assertIn('META[code]&&META[code][3]||""', self.worker)

    def test_pitch_league_alias_object_has_no_duplicate_england_league_one_key(self):
        aliases = self.worker.split("const PITCH_LEAGUE_ALIASES = {", 1)[1].split("\n};", 1)[0]
        self.assertEqual(aliases.count('"eng.3":'), 1)
        self.assertIn('"eng.3":["League One","EFL League One"]', aliases)


if __name__ == "__main__":
    unittest.main()
