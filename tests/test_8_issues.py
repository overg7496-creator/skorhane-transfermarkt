"""8 kritik sorun regresyon testleri (15 Aralık 2026).
Maç olayı senaryoları GERÇEK sağlayıcı verisinden alınmıştır (Gaziantep FK 1-3 Beşiktaş: ESPN 401888228 / PitchAPI m_4EXqjt;
Ipswich 0-3 Newcastle: ESPN 401878744 / PitchAPI m_3jkanD). Tarayıcı testleri masaüstü Chromium'dadır (Android cihaz değil)."""
import json
import os
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HTML = ROOT / "public" / "index.html"
WORKER = ROOT / "SkorHane-Worker.js"


def node_json(script, target, *, playwright=True):
    env = dict(os.environ)
    if playwright:
        env["NODE_PATH"] = subprocess.run(["npm", "root", "-g"], capture_output=True, text=True).stdout.strip()
    out = subprocess.run(["node", str(ROOT / "tests" / "js" / script), str(target)], capture_output=True, text=True,
                         timeout=600, check=True, env=env).stdout
    return json.loads(out.strip().splitlines()[-1])


@unittest.skipUnless(shutil.which("node"), "node gerekli")
class MatchEventTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r = node_json("match_events_8.js", HTML)

    def test_goal_scores_after_pitchapi_merge_are_running_scores(self):
        expected = ["74' DEP 0–1", "78' DEP 0–2", "87' EV 1–2", "90+3' DEP 1–3"]
        self.assertEqual(self.r["gaz_espn_only"], expected)
        self.assertEqual(self.r["gaz_after_pitch_merge"], expected)
        self.assertEqual(self.r["shuffled"], expected)

    def test_live_lag_does_not_shift_scores(self):
        self.assertEqual(self.r["gaz_live_lag"], ["74' DEP 0–1", "78' DEP 0–2", "87' EV 1–2"])

    def test_no_duplicate_goals(self):
        self.assertEqual(self.r["gaz_after_pitch_merge_count"], 4)
        self.assertEqual(self.r["repeat50_goals"], 4)
        self.assertEqual(self.r["repeat50_total"], 7)
        self.assertEqual(self.r["diff_score_dup"], 4)
        self.assertEqual(self.r["og_merge_pitch"], 3)

    def test_same_player_two_goals_not_collapsed(self):
        self.assertEqual(self.r["same_player_two_goals"], 2)

    def test_live_stream_raw_card_stays_yellow_and_turkish(self):
        self.assertEqual(self.r["stream_cards"][0], "26' yellow Sarı Kart · Aşırı gol sevinci")
        self.assertTrue(all(" yellow " in c for c in self.r["stream_cards"]))
        self.assertEqual(self.r["tr_unknown"], ["Aşırı gol sevinci", "Faul", ""])

    def test_own_goal_only_credited_to_opponent(self):
        exp = ["1' DEP 0–1", "7' DEP 0–2", "9' DEP 0–3"]
        self.assertEqual(self.r["og_final"], exp)
        # Madde 5 (21 Ara): skor henüz 0-2 iken üçüncü gol doğru tarafta görünür, satır skoru ancak maç skoru doğrulayınca yazılır.
        lag = exp[:2] + ["9' DEP -"]
        self.assertEqual(self.r["og_live_lag"], lag)
        self.assertEqual(self.r["og_live_lag_lineup"], lag)

    def test_order_and_minutes(self):
        self.assertEqual(self.r["order_45_2"], "45+2,46")
        self.assertEqual(self.r["minutes"], ["90+3", "90+4", "45+2", "45+3", "105+2", "120+2", "60", "46"])
        self.assertEqual(self.r["live_minute"], "90+3")
        self.assertEqual(self.r["status_cell"], "90+3")
        self.assertEqual(self.r["event_93_label"], "90+3'")
        self.assertEqual(self.r["card_kinds"], ["sarı", "kırmızı", "kırmızı"])


@unittest.skipUnless(shutil.which("node"), "node gerekli")
class WorkerEventTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r = node_json("worker_events_8.mjs", WORKER, playwright=False)

    def test_pitch_score_converted_to_after_goal(self):
        self.assertEqual(self.r["goal_scores_after"], ["74 0-1 after credit=t_0QAIlC", "78 0-2 after credit=t_0QAIlC",
                                                       "87 1-2 after credit=t_13kqMs", "90+3 1-3 after credit=t_0QAIlC"])
        self.assertEqual(self.r["own_goal"], "Own Goal 0-3 credit=t_2eQl9k")
        self.assertEqual(self.r["missed_pen"], "Missed Penalty credit=yok score=null")

    def test_card_reason_separated(self):
        self.assertEqual(self.r["card"], "Card|Yellow Card|Excessive celebration")

    def test_status_and_final_guard(self):
        st = self.r["espn_status"]
        self.assertEqual((st["ft"], st["ft_in_state"], st["aet"], st["pen"], st["susp"]), ("FT", "FT", "AET", "PEN", "SUSP"))
        self.assertIn('"base":90,"extra":3', st["live2h"])
        self.assertIn('"base":45,"extra":2', st["live1h"])
        self.assertEqual(self.r["final_guard"], "FT 2-1 stale=false")
        self.assertEqual(self.r["other_live_untouched"], "2H")
        self.assertEqual(self.r["espn_og"], "Own Goal credit=361 team=361")


@unittest.skipUnless(shutil.which("node"), "node gerekli")
class ScreenTests(unittest.TestCase):
    def test_scouting_four_leagues(self):
        r = node_json("scout_multi.js", HTML)
        self.assertEqual(r["selected"], "eng.1,esp.1,ger.1,tur.1")
        self.assertEqual(r["calls"], ["tur.1", "eng.1,esp.1,ger.1,tur.1"])      # dört lig için tek istek
        self.assertEqual(r["byLeague"], {"eng.1": 60, "esp.1": 60, "ger.1": 60, "tur.1": 60})
        self.assertEqual(r["rows"], [240, 240, {"eng.1": 60, "esp.1": 60, "ger.1": 60, "tur.1": 60}, False])
        self.assertIn("Aramanla eşleşen oyuncu yok", r["empty_filter"])
        self.assertEqual(r["single_ger"], [60, "ger.1"])
        self.assertIn("Premier Lig (İngiltere): 60", r["split"])

    def test_ai_opens_clean_and_keeps_history(self):
        r = node_json("ai_fresh.js", HTML)
        self.assertFalse(r["open_text_has_old"])
        self.assertTrue(r["resume_button"])
        self.assertEqual(r["chat_call"], ["chat:∅"])
        self.assertFalse(r["reopen_has_old"])
        self.assertTrue(r["resume_loads"])

    def test_player_sections_race_and_errors(self):
        r = node_json("player_sections.js", HTML)
        race = r["race"]
        self.assertEqual((race["last"], race["recentCount"], race["rows"]), (8, 8, 8))   # Özet'teki form şeridi ve Maçlar sekmesi
        self.assertGreaterEqual(race["averages"], 5)
        self.assertTrue(race["strong"])
        self.assertFalse(race["waiting"])
        self.assertFalse(r["switch_b_has_a_data"])
        self.assertEqual(r["switch_b_count"], 3)
        self.assertFalse(r["error"]["stillLoadingForever"])
        self.assertEqual(r["error"]["msg"], "Maçlar alınamadı")
        self.assertEqual(r["empty"], {"loading": False, "msg": "Maç kaydı yok"})

    def test_national_career(self):
        r = node_json("national_career.js", HTML)
        self.assertEqual(len(r["milli"]), 3)
        self.assertTrue(r["milli"][0].startswith("NijeryaA millî takım"), r["milli"][0])
        self.assertTrue(r["milli"][0].endswith("5235"), r["milli"][0])   # 52 maç, 35 gol sütunları
        self.assertIn("A millî takım52 maç · 35 gol", r["toplam"])
        self.assertIn("A millî takımNijerya · 52 maç · 35 gol", r["ozet"])
        self.assertEqual(len(r["kulup"]), 2)
        self.assertFalse(r["kulup_has_nigeria"])
        self.assertEqual(r["source"], ["Kaynak: Transfermarkt kayıtları"])

    def test_league_skeleton_and_parallel_standings(self):
        r = node_json("league_open.js", HTML)
        self.assertEqual(r["after80ms"], "iskelet çizildi")
        self.assertTrue(0 < r["standings_visible_ms"] < 1200, r)
        self.assertTrue(0 <= r["stats_request_ms"] < 400, r)          # istatistikler öbür bölümleri beklemeden istenir
        self.assertEqual(r["old_request_ms"], -1)

    def test_reels_viewer(self):
        r = node_json("reels_viewer.js", HTML)
        self.assertTrue(r["valid_video"]["revealed"])
        self.assertTrue(r["no_video_url"]["noplay"])
        self.assertTrue(r["embed_has_fallback"])
        self.assertEqual(r["broken_url"]["overlay"], "error")
        self.assertEqual(r["audio_only"]["overlay"], "error")
        self.assertFalse(r["audio_only"]["revealed"])
        self.assertEqual(r["fast_switch_active_videos"], 1)
        self.assertEqual(r["after_close_videos_in_dom"], 0)


@unittest.skipUnless(shutil.which("node"), "node gerekli")
class IngestLineTests(unittest.TestCase):
    def test_lines_starters_duplicates_cards_extended_and_calendar_season(self):
        r = node_json("ingest_lines.mjs", WORKER, playwright=False)
        self.assertEqual(r["ingest"], "ingested 1 season 2026")
        self.assertEqual(r["seasonsAsked"], ["2026"])
        self.assertEqual((r["startersHome"], r["startersAway"]), (11, 11))
        self.assertEqual(r["guzmanHomeStarter"], [0])
        self.assertEqual(r["eastLines"], 1)
        self.assertEqual(r["eastShots"], 3)
        self.assertEqual(r["cardsAwayGuzman"], 1)
        self.assertEqual(r["cardsEv2"], [2, 1])
        self.assertEqual(r["extended"], [40, 28, 20, 2, 1])


class StaleLiveCrossCheckTests(unittest.TestCase):
    def test_stale_live_match_finishes_only_with_official_pitch_result(self):
        r = node_json("stale_live_crosscheck.mjs", WORKER, playwright=False)
        self.assertEqual(r["finished"], "FT 2-0 stale=false src=PitchAPI calls=1")
        self.assertEqual(r["still_live"], "2H")
        self.assertEqual(r["no_request_when_not_needed"], 0)
        self.assertEqual(r["no_match"], "2H")
        self.assertEqual(r["null_score_kept"], "2H 1-0")
        self.assertEqual(r["provider_error"], "2H")
        self.assertEqual(r["no_key_calls"], 0)
        self.assertTrue(r["final_seen"])


class PitchBreakerTests(unittest.TestCase):
    def test_rate_limit_and_outage_stop_blind_retries(self):
        r = node_json("pitch_breaker.mjs", WORKER, playwright=False)
        self.assertEqual(r["r400"], "BAD:400")
        self.assertEqual(r["afterBad"], "ok")  # 400 devreyi açmaz
        self.assertEqual(r["r429"], ":429")
        self.assertEqual(r["blocked"], "CIRCUIT_OPEN:429")
        self.assertEqual(r["calls429"], 1)  # bekleme süresince sağlayıcıya istek yok
        self.assertEqual(r["cooldownSec"], 20)  # Retry-After'a uyuldu
        self.assertEqual(r["fiveXX"][-1], "CIRCUIT_OPEN:503")
        self.assertEqual(r["calls5xx"], 5)


class CronQueueTests(unittest.TestCase):
    def test_cron_pointer_moves_only_past_processed_leagues(self):
        r = node_json("cron_queue.mjs", WORKER, playwright=False)
        self.assertTrue(r["allVisitedWorstCase"], r)
        self.assertEqual(r["ticksWorstCase"], 77)
        self.assertTrue(r["allVisitedNoIngest"], r)
        self.assertEqual(r["ticksNoIngest"], 20)
        self.assertTrue(r["backlogNotDuplicated"])
        self.assertEqual(r["wrap"], 0)

    def test_legacy_rows_refresh_safely_and_unknown_cards_are_not_zero(self):
        w = open(WORKER, encoding="utf-8").read()
        self.assertIn('"sk_pitch_legacy"', w)
        self.assertIn("if (after < Math.ceil(before * 0.8)) { failed0[String(rows[k].match_id)] = nowMs; rows.splice(k, 1); refreshSkipped++; }", w)
        self.assertIn("for (const id of want.keys()) if (!inBatch.has(id)) { failed0[id] = nowMs; notListed++; }", w)
        self.assertIn('metric("yellow_cards", "Yellow cards", l.length > 28 ? num(l[10]) : null)', w)
        self.assertIn("if (rrPos.has(code)) state.i = rrPos.get(code);", w)
        self.assertIn("const PITCH_DB_STOP_BYTES = 460 * 1024 * 1024;", w)
        # Kullanıcı kararı: yeni lig işlenmez; tüm yazım yolları izinli 49 lig ile sınırlı.
        allowed = w.split("const PITCH_STORE_ALLOWED = new Set([", 1)[1].split("]);", 1)[0]
        self.assertEqual(allowed.count('"'), 98)
        self.assertIn("if (!PITCH_STORE_ALLOWED.has(code)) return { code, year: Number(year), completed: 0", w)
        self.assertIn('if (!PITCH_STORE_ALLOWED.has(code)) return { code, ingested: 0, skipped: "not-allowed" };', w)
        self.assertIn("filter(code => META[code] && PITCH_STORE_ALLOWED.has(code))", w)
        self.assertIn('await profileDbRpc(env, "sk_db_size", {})', w)


class NameIdentityTests(unittest.TestCase):
    def test_turkish_letters_and_same_name_players(self):
        r = node_json("name_identity.mjs", WORKER, playwright=False)
        self.assertEqual(r["norm"], ["firatcan uzum", "martin odegaard", "irfan can kahveci", "baris alper yilmaz", "kasimpasa"])
        self.assertEqual(r["firat"], "508994")
        self.assertEqual(r["twinsWithTeam"], "1")
        self.assertIsNone(r["twinsNoTeam"])  # takım bilinmiyorsa aynı adlı iki oyuncudan biri tahmin edilmez
        self.assertEqual(r["pickByTeam"], ["p_A"])
        self.assertEqual(r["pickByLeague"], ["p_B"])
        self.assertEqual(r["pickNewest"], ["p_B"])
        self.assertEqual(r["singlePidKept"], 2)

    def test_team_season_summary_uses_team_data_and_league_rank(self):
        r = node_json("team_season.mjs", WORKER, playwright=False)
        self.assertTrue(r["gsAvail"])
        self.assertEqual(r["gsTeam"], "Galatasaray")
        self.assertIn("goals_pm:1/6", r["gsStrengths"])
        self.assertEqual(r["gsWeak"], 0)
        self.assertFalse(r["passAccOnlyWhenCovered"])
        self.assertIn("conceded_pm", r["samWeak"])
        self.assertFalse(r["noneAvail"])

    def test_client_name_only_recent_and_comparison_search(self):
        html = open(HTML, encoding="utf-8").read()
        self.assertIn("const nameOnly=!tmId&&!pitchId&&!!String(my.it.name||'').trim();", html)
        self.assertIn("compareFetchWithRetry('/tm-search?q='", html)
        self.assertIn("if(!comparisonState||comparisonState.request!==request)return;overlay.querySelector", html)
        self.assertIn("COMPARE_POSITION_METRICS", html)
        self.assertIn("h+=renderTeamSeasonSummaryHTML(cur);", html)
        # Türkçe ı ve benzeri harfler hiçbir ad anahtarında boşluğa dönüşmemeli
        self.assertNotIn(".toLocaleLowerCase('tr-TR').replace(/[^a-z0-9]+/g,' ')", html)


class TeamSummaryBrowserTests(unittest.TestCase):
    def test_team_summary_renders_team_stats_without_render_loop(self):
        r = node_json("team_summary.js", HTML)
        self.assertEqual(r["errors"], [])  # eskiden: Maximum call stack size exceeded (renderTeam <-> teamTab)
        self.assertTrue(r["hasSeason"]); self.assertTrue(r["hasRecord"]); self.assertTrue(r["hasSides"]); self.assertTrue(r["hasStrength"])
        self.assertFalse(r["oldBox"]); self.assertTrue(r["noPossession"]); self.assertFalse(r["overflow"])


class UserProfileTests(unittest.TestCase):
    def test_profile_redesign_keeps_features_and_persists_photo(self):
        r = node_json("user_profile.js", HTML)
        for w in ("360", "412"):
            x = r[w]
            self.assertEqual(x["errors"], [])
            self.assertTrue(x["hero"]); self.assertEqual(x["chips"], 4); self.assertTrue(x["login"]); self.assertTrue(x["favs"])
            self.assertTrue(x["img"]); self.assertTrue(x["isJpeg"]); self.assertLess(x["savedLen"], 12000)
            self.assertTrue(x["persistedAfterReload"]); self.assertFalse(x["overflow"])


class ReopenRaceTests(unittest.TestCase):
    def test_stale_responses_errors_and_fast_switching_keep_correct_data(self):
        r = node_json("reopen_race.js", HTML)
        self.assertEqual(r["race"], {"name": "Oyuncu B", "recent": 9, "team": "Takım B"})
        self.assertTrue(r["afterError"]["info"]); self.assertEqual(r["afterError"]["recent"], 9)
        self.assertTrue(r["tabsOk"])
        self.assertEqual(r["season"], {"season": 2026, "group": "Lig 2026"})
        self.assertEqual(r["league"], {"code": "eng.1", "top": "EN Takım"})
        self.assertEqual(r["errors"], [])


class FixturePartBudgetTests(unittest.TestCase):
    def test_small_fixture_parts_stay_under_half_the_cloudflare_limit(self):
        r = node_json("fixtures_subrequests.mjs", WORKER, playwright=False)
        # Eski HTML (size yok) 4 parça × 40 lig almaya devam eder: geriye uyumlu.
        self.assertEqual([x["parts"] for x in r["legacy"]], [4, 4, 4, 4])
        self.assertTrue(all(x["partSize"] == 40 for x in r["legacy"]))
        # Yeni HTML size=20: 8 parça, her biri 30 alt isteğin altında.
        self.assertEqual(len(r["small"]), 8)
        self.assertTrue(all(x["parts"] == 8 and x["sub"] < 30 for x in r["small"]), r["small"])
        self.assertEqual(r["outOfRange"]["sub"], 0)

    def test_home_page_loads_eight_parts_and_survives_one_failing(self):
        # 22 Ara: liste önce tek istekle istenir; liste merkezi "parçalı iste" derse bu yol çalışır.
        r = node_json("home_parts.js", HTML)
        self.assertEqual(r["partCount"], 10)
        self.assertTrue(r["allSized"])
        self.assertEqual(r["dupOnce"], 1)
        self.assertTrue(r["failedPartMissing"])
        self.assertTrue(r["othersShown"])
        self.assertFalse(r["overflow"])
        self.assertEqual(r["errors"], [])

    def test_client_requests_twenty_league_parts_everywhere(self):
        html = open(HTML, encoding="utf-8").read()
        self.assertIn("const FIXTURE_PART_SIZE=20;", html)
        self.assertIn("let PARTS=8;", html)
        self.assertNotIn("[0,1].map(part=>api('/fixtures", html)


class LeagueSubrequestBudgetTests(unittest.TestCase):
    def test_cold_lite_league_stays_well_under_cloudflare_limit(self):
        r = node_json("league_subrequests.mjs", WORKER, playwright=False)
        for code in ("tur.1", "ger.1"):
            self.assertEqual(r[code]["status"], 200)
            self.assertEqual(r[code]["rows"], 18)
            self.assertLess(r[code]["sub"], 40, r)


@unittest.skipUnless(os.environ.get("SK_CHAOS") == "1", "uzun süren kaos testi; SK_CHAOS=1 ile çalışır")
class ChaosScreenTests(unittest.TestCase):
    def test_screens_survive_provider_errors_and_widths(self):
        r = node_json("chaos_screens.js", HTML)
        self.assertEqual(r["failed"], 0, r["failures"])


class StaticContractTests(unittest.TestCase):
    def test_cron_budget_and_swr(self):
        w = WORKER.read_text(encoding="utf-8")
        self.assertIn("used() > BUDGET - 8", w)
        self.assertIn('cachedPersistSWR(env, "league:v11:"', w)
        self.assertIn('cachedPersistSWR(env,"pitch:team-standings:v13:"', w)
        self.assertIn("attachNationalCareer(env, tmId, body)", w)
        self.assertIn("await crossCheckStaleLive(env, out, date);", w)
        self.assertIn('"X-Subrequests"', w)


if __name__ == "__main__":
    unittest.main()


@unittest.skipUnless(shutil.which("node"), "node gerekli")
class SeasonStatsBackgroundTests(unittest.TestCase):
    """Görev 14: arka plan sezon toplamı adımı (veritabanı/R2 sahte; simülasyon)."""

    def test_step_order_r2_and_errors(self):
        r = node_json("season_step.mjs", WORKER, playwright=False)
        self.assertEqual(r["order"], ["eng.1", "tur.1", "aus.1"])
        for k in ("skipsUnknownYear", "idleWhenFresh", "r2OnlyFromLeagueFolder", "noR2ForUnmappedLeague", "errorRecorded", "errorKeepsDoneTime"):
            self.assertTrue(r[k], k)

    def test_worker_routes_present(self):
        src = WORKER.read_text(encoding="utf-8")
        self.assertIn('p === "/player-season-pitch"', src)
        self.assertIn('p === "/version"', src)
        self.assertIn("await pitchSeasonStatsStep(env, state)", src)
        tick = src[src.index("async function pitchCronTick(env)"):]
        self.assertLess(tick.index("try { await persistPut(env, key, state, 7 * 86400); } catch (_) {}\n  if (state.tick % 2 === 1"), tick.index("await pitchSeasonStatsStep(env, state)"))
        self.assertIn("ss.r2done[code]", src)


@unittest.skipUnless(shutil.which("node"), "node gerekli")
class RosterIdentityTests(unittest.TestCase):
    """Görev 3: kadro yanlış takım kimliğiyle alınmaz; kimliksiz girişte takım adıyla istenir (ESPN yanıtı sahte)."""

    def test_roster_identity(self):
        r = node_json("roster_identity.mjs", WORKER, playwright=False)
        for k, v in r.items():
            self.assertTrue(v, k)

    def test_client_roster_rules(self):
        src = HTML.read_text(encoding="utf-8")
        self.assertIn("if(!tid&&!cd&&!af&&!(my.raw||my.name))", src)
        self.assertIn("(cur.tab==='maclar'||cur.tab==='ozet'))h+='<div class=\"pnote\">Bu takımın maç ve fikstür verisi", src)
        self.assertIn("data-roster-retry", src)


@unittest.skipUnless(shutil.which("node"), "node gerekli")
class ScoutKeyboardTests(unittest.TestCase):
    """Görev 11: Keşif Merkezi arama kutuları yazarken yeniden oluşturulmaz (masaüstü Chromium, çevrimdışı)."""

    def test_inputs_kept_while_typing(self):
        r = node_json("scout_keyboard.js", HTML)
        self.assertEqual(r["errors"], [])
        for k in ("leagueInputKept", "leagueFocusKept", "playerInputKept", "playerFocusKept", "showMoreSingle"):
            self.assertIs(r[k], True, k)
        self.assertEqual(r["playerValue"], "osimhen")
        self.assertTrue(any("Süper Lig" in x for x in r["leagueList"]))


@unittest.skipUnless(shutil.which("node"), "node gerekli")
class PeerAnalysisTests(unittest.TestCase):
    """Görev 7: akran yüzdeliğine dayalı güçlü/gelişime açık yönler; mevkiyle ilgisiz ölçüt kullanılmaz."""

    def test_peer_traits(self):
        r = node_json("peer_analysis.js", HTML)
        self.assertEqual(r["errors"], [])
        self.assertEqual(r["strong"], ["Gol", "Beklenen gol (xG)", "Şut"])
        # Hücum oyuncusunda top kapma "geride kaldığı alan" sayılmaz, ama bütün listede durur.
        self.assertEqual(r["weak"], ["Kazanılan ikili mücadele", "Başarılı çalım"])
        for k in ("tacklesInFullList", "savesIgnored", "htmlHasPeers", "lowMinutesMsg", "noCardWhenNoData", "rosterQuota", "rosterMissing"):
            self.assertTrue(r[k], k)

    def test_compare_result_markup_and_sample_labels(self):
        src = HTML.read_text(encoding="utf-8")
        self.assertIn('<span class="sk-cr-text"><b>', src)
        self.assertIn("['detailMatches','Ayrıntılı istatistikli maç']", src)
        self.assertIn("matchesSource:appearances!=null?'Transfermarkt · tüm turnuvalar'", src)


@unittest.skipUnless(shutil.which("node"), "node gerekli")
class HomeCupOrderTests(unittest.TestCase):
    """Madde 4 (18 Ara): Süper Lig en üstte, sonra Premier Lig, büyük ligler, UEFA, Türkiye Kupası, Suudi; önemsiz kupalar altta (simülasyon)."""

    def test_cup_order(self):
        r = node_json("home_cups.js", HTML)
        self.assertEqual(r["errors"], [])
        self.assertEqual(r["order"][:8], ["tur.1", "eng.1", "ger.1", "uefa.champions", "tur.cup", "ksa.1", "ita.coppa_italia", "eng.league_cup"])
        # Tayland ve Bulgaristan kupaları Süper Lig'in ve Bulgaristan liginin üstüne çıkmaz.
        self.assertLess(r["order"].index("bul.1"), r["order"].index("bul.cup"))
        self.assertGreater(r["order"].index("s:Thai FA Cup"), r["order"].index("ksa.1"))
        self.assertEqual(r["order"][-2:], ["s:Women's FA Cup", "s:UEFA Youth League"])
        self.assertIn("tur.cup", r["badges"])
        self.assertNotIn("s:Women's FA Cup", r["badges"])
        self.assertFalse(r["noCupHasBadge"])
        self.assertEqual(r["noCup"], ["tur.1", "eng.1", "uefa.champions"])
        # Önemli lig yokken önemli kupa üste çıkar, önemsiz kupa birinci olmaz.
        self.assertEqual(r["cupDay"][0], "ita.coppa_italia")
        self.assertLess(r["cupDay"].index("bul.1"), r["cupDay"].index("bul.cup"))


@unittest.skipUnless(shutil.which("node"), "node gerekli")
class LeagueCountTests(unittest.TestCase):
    """Görev 5: lig özeti — aynı maç iki kez gelse de bir kez sayılır; oynanan/kalan/ertelenen ayrı; maç listesi yoksa sayı uydurulmaz (simülasyon)."""

    def test_counts(self):
        r = node_json("league_counts.js", HTML)
        self.assertEqual(r["errors"], [])
        self.assertIsNone(r["none"])
        n = r["nums"]
        self.assertEqual((n["done"], n["total"], n["post"], n["goals"], n["home"], n["draw"], n["away"]), (3, 5, 1, 8, 2, 1, 0))
        self.assertIn("3 / 5 maç oynandı", r["league"])
        self.assertIn("1 maç kaldı · 1 ertelendi", r["league"])
        self.assertRegex(r["league"], r"8\s*Gol 2,67\s*Maç başı gol")
        self.assertNotIn("oynandı", r["cup"])                  # kupada toplam maç sayısı kura çekilmeden bilinmez: yalnız biten maç yazılır
        self.assertRegex(r["cup"], r"3\s*Biten maç")


@unittest.skipUnless(shutil.which("node"), "node gerekli")
class MatchStatsShapeTests(unittest.TestCase):
    """Görev 10: İstatistik sekmesi farklı veri biçimlerinde ve kısmi maç önü verisinde çökmez (simülasyon)."""

    def test_shapes(self):
        r = node_json("match_stats_shapes.js", HTML)
        self.assertEqual(r.pop("errors"), [])
        for k, v in r.items():
            self.assertTrue(v.get("ok"), (k, v))
            self.assertFalse(v.get("obj", False), k)


@unittest.skipUnless(shutil.which("node"), "node gerekli")
class InstagramErrorTests(unittest.TestCase):
    """Görev 1: uygulama düzeyi Instagram engeli tek hesap hatasından ayrılır; anahtar hata metnine girmez (Meta yanıtı sahte)."""

    def test_classification(self):
        r = node_json("ig_errors.mjs", WORKER, playwright=False)
        self.assertTrue(r["blocked"]["appLevel"])
        self.assertTrue(r["expired"]["appLevel"])
        self.assertFalse(r["badUser"]["appLevel"])
        self.assertFalse(r["notBusiness"]["appLevel"])
        self.assertTrue(r["tokenNotInMessage"])

    def test_feed_keeps_last_good(self):
        src = WORKER.read_text(encoding="utf-8")
        self.assertIn('"ig:acc:last:v1:"', src)
        self.assertIn("first.appLevel ? [] : await Promise.all(IG_SOURCES.slice(1).map(one))", src)


@unittest.skipUnless(shutil.which("node"), "node gerekli")
class TeamSummaryV3Tests(unittest.TestCase):
    """Görev 4: Takım Özeti yeni kartları 360/412 px'te taşmaz; gelecekteki maç seçilir; eksik sezon uydurulmaz (simülasyon)."""

    def test_cards(self):
        r = node_json("team_summary_v3.js", HTML)
        for w in ("360", "412"):
            x = r[w]
            self.assertEqual(x["errors"], [], w)
            for k in ("nextIsFuture", "missingSeason", "criteria", "value"):
                self.assertTrue(x[k], (w, k))
            self.assertFalse(x["overflow"], w)
            self.assertFalse(x["cardOverflow"], w)
            self.assertEqual((x["hist"], x["leaders"], x["top3"], x["trophies"]), (5, 9, 3, 3), w)


@unittest.skipUnless(shutil.which("node"), "node gerekli")
class SearchV2Tests(unittest.TestCase):
    """Görev 12: arama kutusu korunur, temizle, türe göre başlık, ad/takım/mevki ayrı, boş ve hata durumları (simülasyon)."""

    def test_search_page(self):
        r = node_json("search_v2.js", HTML)
        self.assertEqual(r["errors"], [])
        self.assertTrue(r["r1"]["kept"])
        self.assertTrue(r["r1"]["clearShown"])
        self.assertFalse(r["r1"]["overflow"])
        self.assertIn("Real | Madrid", r["r1"]["row"])
        self.assertTrue(r["r2"]["focus"] and r["r2"]["empty"] and r["r2"]["value"] == "")
        self.assertIn("bulunamadı", r["r3"])
        self.assertTrue(r["r4"]["retry"])
        self.assertTrue(r["r5"].startswith("Takım Arama"))


@unittest.skipUnless(shutil.which("node"), "node gerekli")
class GamesPlaythroughTests(unittest.TestCase):
    """Görev 2: 10 oyun yapay zekâya karşı sonuna kadar oynanır; hata ve 360 px taşma yok (rastgele hamle, simülasyon)."""

    def test_all_games_finish(self):
        r = node_json("games_play.js", HTML)
        self.assertEqual(len(r), 10)
        for g in r:
            self.assertTrue(g["ended"], g["id"])
            self.assertEqual(g["newErrors"], [], g["id"])
            self.assertFalse(g["overflow"], g["id"])


@unittest.skipUnless(shutil.which("node"), "node gerekli")
class DiscoverBlockedTests(unittest.TestCase):
    """Görev 1: Instagram uygulama düzeyi engelinde Keşfet doğru açıklamayı gösterir (yanıt sahte)."""

    def test_blocked_message(self):
        r = node_json("discover_blocked.js", HTML)
        self.assertEqual(r["errors"], [])
        self.assertTrue(r["blocked"], r["text"])

    def test_feed_has_no_top_level_error_key(self):
        src = WORKER.read_text(encoding="utf-8")
        self.assertIn('status: blocked ? "ig_app_blocked" : "ok"', src)
        self.assertNotIn('error: blocked ? "ig_app_blocked"', src)

    def test_cup_exclusions(self):
        src = HTML.read_text(encoding="utf-8")
        self.assertIn("premier league international", src)
        self.assertIn("qatar uae", src)


@unittest.skipUnless(shutil.which("node"), "node gerekli")
class CareerInRowMergeTests(unittest.TestCase):
    """Kariyer kuralı: PitchAPI aynı TM sezon satırının alanlarını günceller; ayrı kart yok, toplama yok (simülasyon)."""

    @classmethod
    def setUpClass(cls):
        cls.r = node_json("career_merge.js", HTML)

    def test_no_errors(self):
        self.assertEqual(self.r["errors"], [])

    def test_replace_not_add(self):
        c = self.r["case1"]
        # TM lig 12 → PitchAPI 13: satır 12+6+1=19 iken 13+6+1=20 olur (25+... değil)
        self.assertEqual((c["matches"], c["goals"], c["minutes"], c["yellow"], c["rows"]), (20, 13, 1680, 2, 3))
        self.assertEqual((c["past"], c["youth"], c["inputUntouched"]), (30, 3, 19))

    def test_field_rules(self):
        self.assertEqual(self.r["case2"], {"yellow": 1, "matches": 20, "cardSrc": "transfermarkt"})
        self.assertEqual(self.r["case3"], {"matches": 19, "goals": 12, "status": "tm_newer"})
        self.assertEqual(self.r["case4"]["assists"], 3)
        self.assertEqual(self.r["case5"], {"matches": 20, "goals": 13, "tr1": 12})

    def test_transfer_and_safety(self):
        self.assertEqual(self.r["case6"]["kasimpasa"], [5, 1])
        self.assertEqual(self.r["case6"]["fener"], [6, 2])
        self.assertEqual(self.r["case7"], {"rows": 2, "status": "team_mismatch"})
        self.assertEqual(self.r["case8"], {"rows": 2, "label": "2026", "matches": 20, "status": "added_row"})
        self.assertEqual(self.r["case9"]["status"], "tm_detail_missing")
        self.assertEqual(self.r["case10"], {"status": "past_season", "same": True})
        self.assertTrue(self.r["case11"])

    def test_render(self):
        r = self.r["render"]
        self.assertFalse(r["separateCard"])
        self.assertFalse(r["syncNote"])  # Madde 16: teknik kaynak metni arayüzde gösterilmez
        self.assertEqual(r["rows"], 3)                     # iki A takımı sezonu ve U19 satırı
        self.assertEqual(r["first"], ["20", "13", "3"])    # 13 + 6 + 1
        self.assertIn("Süper Lig 13 9 2 –", r["parts"])
        self.assertEqual(r["total"][:3], ["50", "39", "8"])   # U19 maçları kulüp toplamına girmez
        self.assertEqual(r["err"], "")

    def test_calendar_labels_and_split_seasons(self):
        # Takvim yılı liginde lig satırı "2026", UEFA satırı "2026/27" kalır; ikisi de kendi satırını günceller.
        self.assertEqual(self.r["case13"], {"rows": 2, "uefa": 7, "league": 20, "status": ["updated", "updated"]})
        # MLS + play-off ve Apertura + Clausura parçaları iki kez sayılmaz.
        self.assertEqual(self.r["case14"], {"rows": 1, "matches": 34, "goals": 24, "minutes": 2940, "status": "updated"})
        self.assertEqual(self.r["case15"], {"rows": 1, "matches": 36, "goals": 9, "status": "updated"})
        # J1 2026 listesi iki yarışmayı birlikte tutar: aktarılmış satır olduğu gibi kalır.
        self.assertEqual(self.r["case16"], {"matches": 18, "status": "two_competitions"})

    def test_calendar_year_league_label(self):
        self.assertEqual(self.r["seasonText"], {"swe": "2026", "nor": "2026", "tur": "26-27", "eng": "2026/27"})

    def test_worker_carries_competition_detail(self):
        src = WORKER.read_text(encoding="utf-8")
        self.assertIn("r.comps.push({ id: rawCompId", src)
        self.assertIn("tmCompId: tmCompetitionIdForCode(r && r.league)", src)
        self.assertIn("TM_LEAGUE_PARTS.has(rawCompId) ? { lg: TM_LEAGUE_PARTS.get(rawCompId) }", src)   # play-off ve Apertura/Clausura parçaları lig koduyla gelir

    def test_unknown_fields_show_dash(self):
        r = self.r["unknown"]
        self.assertEqual(r["first"], ["20", "3", "–"])
        self.assertEqual(r["total"], ["30", "4", "2+", "800+"])   # bir kısmı bilinen toplam "en az" diye yazılır
        self.assertTrue(r["note"])


@unittest.skipUnless(shutil.which("node"), "node gerekli")
class CronHistoryTests(unittest.TestCase):
    """Bölüm 8: cron iş geçmişi (başlangıç/bitiş, aşama, hata, sınır) — sahte veritabanıyla (simülasyon)."""

    def test_history(self):
        r = node_json("cron_history.mjs", WORKER, playwright=False)
        for k, v in r.items():
            self.assertTrue(v, k)

@unittest.skipUnless(shutil.which("node"), "node gerekli")
class GamesRedesignTests(unittest.TestCase):
    """P1-5: 10 oyun — tema, bitiş ekranı, tekrar oyna, geri tuşu, geçersiz hamle, 360/412 px (masaüstü Chromium, simülasyon)."""

    @classmethod
    def setUpClass(cls):
        cls.r = node_json("games_v2.js", HTML)

    def test_each_game(self):
        for width, data in self.r["widths"].items():
            self.assertTrue(data["closed"], width)
            self.assertEqual(len(data["games"]), 10, width)
            for g in data["games"]:
                for key in ("lobbyHowto", "lobbyTheme", "theme", "again", "back1", "back2"):
                    self.assertTrue(g[key], (width, g["id"], key))
                self.assertIn(g["ended"], ("win", "lose", "draw"), (width, g["id"]))
                self.assertFalse(g["overflow"], (width, g["id"]))
                self.assertEqual(g["newErrors"], [], (width, g["id"]))
        self.assertEqual(self.r["errors"], [])

    def test_invalid_moves(self):
        s = self.r["sealedInvalid"]
        for k in ("neg", "over", "empty", "frac"):
            self.assertTrue(s[k]["err"] and s[k]["still"], k)
        self.assertFalse(s["ok"]["still"])


@unittest.skipUnless(shutil.which("node"), "node gerekli")
class FavoritesTests(unittest.TestCase):
    """P2: favoriler ekle/kaldır/yeniden aç; aynı oyuncu iki kez eklenmez; aynı ad farklı kimlik ayrı kalır (simülasyon)."""

    def test_favorites(self):
        r = node_json("favorites.js", HTML)
        self.assertEqual(r["errors"], [])
        self.assertEqual(r["add"], {"count": 1, "viaName": True, "viaTm": True})
        self.assertEqual(r["reopen"], {"count": 1, "fav": True})
        self.assertEqual(r["remove"], 0)
        self.assertEqual(r["legacyDedupe"], ["Victor Osimhen", "Mauro Icardi"])
        self.assertEqual(r["sameNameDifferentTm"], 2)
        self.assertEqual(r["league"], {"twice": True, "after": 0})


class Error1102Tests(unittest.TestCase):
    """Error 1102: ağır takım istatistiği depodan (PostgreSQL) gelir; ESPN kadrosunda gereksiz Wikipedia araması yapılmaz."""

    def test_store_first(self):
        src = WORKER.read_text(encoding="utf-8")
        route = src[src.index('p === "/pitch-team-stats"'):]
        route = route[:route.index('p === "/pitch-player-photo"')]
        self.assertLess(route.index('"sk_pitch_team_player_stats"'), route.index('pitchTeamStatsBatch('))
        self.assertIn('source:"store"', route)
        self.assertIn("const ph = names.length ? await wikiPhotos(names) : {};", src)

    def test_client_unknown_cards(self):
        html = HTML.read_text(encoding="utf-8")
        self.assertIn("function teamCardText(p,key)", html)
        self.assertIn("if(apps>0&&known===0)return '—';", html)


class OpenItemsDec18Tests(unittest.TestCase):
    """Teknik direktör başlığı, gelişim analizi mevki parametresi, Keşfet hesap bazında teşhis ucu."""

    def test_coach_header(self):
        html = HTML.read_text(encoding="utf-8")
        self.assertIn("M.posText=coach?'Teknik direktör':", html)

    def test_peer_position_param(self):
        html = HTML.read_text(encoding="utf-8")
        src = WORKER.read_text(encoding="utf-8")
        self.assertIn("'&pos='+encodeURIComponent(pos)", html)
        self.assertIn('{ p_tm_id: tmId, p_position: pos }', src)

    def test_ig_diagnose(self):
        src = WORKER.read_text(encoding="utf-8")
        route = src[src.index('p === "/ig-diagnose"'):src.index('p === "/ig-feed"')]
        self.assertIn('cached("ig:diag:v1"', route)
        self.assertIn("ttl: 1800", route)
        self.assertNotIn("IG_ACCESS_TOKEN,", route.split("accounts")[0][200:])


class MatchEventsDec18Tests(unittest.TestCase):
    """Maç olayları: gol başına skor (gölge adsız goller, tekrar dönüştürme), uzun ad hizası, asist satırı."""

    def test_goal_scores_layout_assist(self):
        data = node_json("match_events.js", HTML)
        for width, r in data["widths"].items():
            self.assertEqual(r["errors"], [], width)
            self.assertFalse(r["overflow"], width)
            self.assertEqual(r["once"], ["1-0", "2-0", "2-1", "3-1"])
            self.assertEqual(r["twice"], r["once"])
            self.assertEqual(r["thrice"], r["once"])
            self.assertEqual([x["score"] for x in r["layout"]], ["1–0", "2–0", "2–1", "3–1"])
            self.assertTrue(all(x["scoreInMiddle"] for x in r["layout"]))  # Madde 4 (21 Ara): skor orta sütunda, dakikanın altında
            self.assertLessEqual(max(x["nameLines"] for x in r["layout"]), 2)
            self.assertEqual([x["sub"] for x in r["layout"]], ["Asist · Lucas Torreira", "Asist bilgisi yok", "Penaltı golü", "Asist · Barış Alper Yılmaz"])
            self.assertEqual(r["gaz"], ["0–1", "0–2", "1–2", "1–3"])
            self.assertEqual(r["keptAnon"], 6)  # 90+3 golünün adsız kopyası elenir, zincirde olmayan adsız goller kalır


class HomeAndMatchDec18Tests(unittest.TestCase):
    """18 Ara görevi: ilk açılış sırası (5), kırmızı kart (6), kayan sekmeler (7), dakika rozeti (8), Türkçe eksikler (9)."""

    def test_first_paint_and_day_switch(self):
        r = node_json("home_first_paint.js", HTML)
        self.assertEqual(r["errors"], [])
        self.assertEqual(r["first"][0].split(",")[:2], ["tur.1", "eng.1"])
        self.assertTrue(all(x.startswith("tur.1") for x in r["first"]))
        self.assertTrue(all(i.endswith("2026-12-21") for i in r["ids21"]))
        self.assertEqual(r["final21"][:2], ["tur.1", "eng.1"])

    def test_match_tabs_swipe(self):
        r = node_json("match_tabs_swipe.js", HTML)
        self.assertEqual(r["errors"], [])
        self.assertTrue(r["ghostDuring"]) ; self.assertTrue(r["paneMoving"])
        self.assertEqual(r["tabAfterTap"], "kadro")
        self.assertFalse(r["ghostAfter"])
        self.assertTrue(r["headSameNode"]) ; self.assertFalse(r["headMoved"])
        self.assertTrue(r["inkOnActive"])
        self.assertEqual((r["afterSwipeLeft"], r["afterSwipeRight"], r["afterVertical"], r["afterSmall"]), ("stat", "kadro", "kadro", "kadro"))
        self.assertFalse(r["overflow"])

    def test_absence_reasons_turkish(self):
        r = node_json("absence_tr.js", HTML)
        res = r["res"]
        self.assertEqual(res["minor knock"], "Hafif darbe")
        self.assertEqual(res["torn lateral ankle ligament"], "Ayak bileği dış bağı yırtığı")
        self.assertEqual(res["Yellow card suspension"], "Sarı kart cezası")
        self.assertEqual(res["some totally new english thing"], "Sakatlık")
        import re
        for k, v in res.items():
            self.assertFalse(re.search(r"\b(injury|problems?|torn|broken|bruise|ankle|knee|card|suspension|virus|minor)\b", v, re.I), (k, v))
        self.assertIn("P1 Cezalı", r["html"])

    def test_red_cards_and_minutes_source(self):
        src = WORKER.read_text(encoding="utf-8")
        html = HTML.read_text(encoding="utf-8")
        self.assertIn("listRedCards: listReds.home", src)
        self.assertIn('d.redCard === true || /red card|second yellow/i.test(text)', src)
        self.assertIn("country: m.country || \"\"", src)
        self.assertIn("Number(team.listRedCards||0)", html)
        self.assertIn("match-ht-score", html)
        self.assertIn("${parts[1]?`<i>+${parts[1]}</i>`:''}", html)


class UefaMatchLookupDec18Tests(unittest.TestCase):
    """Madde 10: UEFA maçında ESPN 'TSG Hoffenheim' ↔ PitchAPI 'Hoffenheim' eşleşmesi; yaş/kadın ekleri korunur."""

    def test_team_name_variants(self):
        script = r"""
import fs from 'fs';
const src=fs.readFileSync(process.argv[2],'utf8');
const grab=name=>{const i=src.indexOf('function '+name+'(');let depth=0,j=src.indexOf('{',i);for(let k=j;k<src.length;k++){if(src[k]==='{')depth++;else if(src[k]==='}'){depth--;if(!depth)return src.slice(i,k+1)}}};
let code='const TEAM_VARIANTS_MEMO=new Map();\n';for(const n of ['pitchTeamTextNorm','pitchTeamNameVariantsRaw','pitchTeamNameVariants','pitchTeamNameMatches'])code+=grab(n)+'\n';
const f=new Function(code+'return pitchTeamNameMatches;')();
const cases=[['TSG Hoffenheim','Hoffenheim'],['TSG 1899 Hoffenheim','Hoffenheim'],['VfB Stuttgart','Stuttgart'],['Galatasaray','Galatasaray U19'],['Hoffenheim','Hoffenheim II'],['RSC Anderlecht','Anderlecht'],['AC Milan','Inter Milan'],['FK Austria Wien','SK Austria Klagenfurt'],['Hoffenheim Women','Hoffenheim'],['Wolfsburg W','VfL Wolfsburg']];
console.log(JSON.stringify(cases.map(([a,b])=>f(a,b))));
"""
        path = ROOT / "tests" / "js" / "team_name_variants.mjs"
        path.write_text(script, encoding="utf-8")
        out = subprocess.run(["node", str(path), str(WORKER)], capture_output=True, text=True, check=True).stdout
        self.assertEqual(json.loads(out), [True, True, True, False, False, True, False, False, False, False])

    def test_error_detail_sanitized(self):
        src = WORKER.read_text(encoding="utf-8")
        self.assertIn('replace(/https?:\\/\\/\\S+/g,"[adres]")', src)
        self.assertIn("route,requestId,detail},502", src)


class InjuryArchiveDec18Tests(unittest.TestCase):
    """Madde 31: API-Football merkezi kota, KV sakatlık arşivi (simülasyon) ve Sakatlıklar sekmesi birleştirmesi."""

    def test_injury_kv_simulation(self):
        out = subprocess.run(["node", str(ROOT / "tests" / "js" / "injury_kv.mjs"), str(WORKER)], capture_output=True, text=True, check=True).stdout
        r = json.loads(out.strip().splitlines()[-1])
        self.assertEqual(r["quota"], {"otherBlocked": True, "injuryAllowed": True, "persisted": True})
        self.assertEqual(r["otherPolicy"], {"otherPolicy": True, "otherNetworkCalls": 0})
        self.assertTrue(r["cron"]["fixtureFilter"])
        self.assertEqual(r["cron"]["r1"]["calls"], 2)
        self.assertLessEqual(max(r["cron"][k]["calls"] for k in ("r1", "r2", "r3")), 2)
        self.assertEqual(r["cron"]["p50"], [["active", "2026-12-15", "sidelined"], ["completed", "2025-03-01", "sidelined"]])
        self.assertEqual(r["noChangeWrites"], 0)
        self.assertEqual(r["recovered"], [["completed", "end"]])
        self.assertEqual(r["emptyKeeps"], 2)
        self.assertEqual(r["reinjury"], [["active", "2027-02-20"], ["completed", "2026-12-20"]])
        self.assertEqual(r["lookup"], {"matched": True, "n": 2})
        self.assertFalse(r["lookupWrongTeam"])
        self.assertEqual(r["reset"], {"blockedOther": True, "probe": True, "otherAfterReset": False, "remainingAfter": 95, "tooSoon": True, "legacyProbe": True})
        self.assertEqual(r["rate"], {"phase": "fixtures", "errorCount": 0, "retryInMin": 5})
        self.assertEqual(len(r["league"]), 2)
        self.assertTrue(all("league=" in q and "season=2026" in q and "date=" in q for q in r["league"]))
        self.assertIn("league=203", r["league"][0])
        self.assertEqual(r["abbr"], {"full": True, "noTeam": False, "wrongTeam": False, "otherInitial": False})

    def test_profile_does_not_call_provider(self):
        src = WORKER.read_text(encoding="utf-8")
        self.assertIn('if (minute % 5 === 2 && env.SKORHANE_KV) {', src)
        self.assertNotIn('apiFootballJSON(env, "/sidelined", { player: playerId })', src)
        self.assertIn('"kv_namespaces"', (ROOT / "wrangler.jsonc").read_text(encoding="utf-8"))

    def test_injury_tab_merge(self):
        r = node_json("injury_tab.js", HTML)
        self.assertEqual(r["errors"], [])
        self.assertEqual((r["n"], r["first"], r["firstActive"], r["dupSkipped"]), (2, "Knee Injury", "active", 1))


class SearchIconDec18Tests(unittest.TestCase):
    """Madde 12: üst menüde büyüteç, 'Maçlar' arama türü. 21 Ara (yeni Madde 2): dokunma alanı 44×44 ve günün maç süzme kutusu geri geldi."""

    def test_search_icon_and_match_search(self):
        r = node_json("search_icon.js", HTML)
        self.assertEqual(r["errors"], [])
        self.assertEqual((r["btnW"], r["btnH"]), (44, 44))
        self.assertFalse(r["qHidden"])
        self.assertEqual(len(r["rows"]), 1)
        self.assertIn("Galatasaray", r["rows"][0])
        self.assertEqual(r["byCountry"], 1)
        self.assertEqual(r["opened"], "e:eng.1:2")
        self.assertFalse(r["overflow"])


class PlayerMatchesTabDec18Tests(unittest.TestCase):
    """Madde 15: Maçlar sekmesinde [object Object] yok (trLeague nesnesi), 'Diğer müsabakalar' yok, aynı lig tek başlık."""

    def test_source(self):
        html = HTML.read_text(encoding="utf-8")
        self.assertNotIn("return 'Diğer müsabakalar'", html)
        r = node_json("player_match_filter.js", HTML)["w360"]
        # Lig adı nesne ({name,code}) ya da düz metin gelebilir; aynı lig tek düğmedir.
        self.assertEqual(r["chips"], ["Tümü 11", "Süper Lig 6", "Şampiyonlar Ligi 3", "Türkiye Kupası 1", "UEFA Uluslar Ligi A 1"])


class PositionAttributesDec18Tests(unittest.TestCase):
    """Madde 14: mevkiye özel özellikler, akran yüzdelik dilimlerinden; ölçülemeyenler puanlanmaz."""

    def test_position_attributes(self):
        r = node_json("position_attrs.js", HTML)
        self.assertEqual(r["errors"], [])
        self.assertEqual([x[0] for x in r["rows"]], ["Bitiricilik", "Şut", "Pozisyon alma (xG)", "Hava topu", "Fizik (ikili mücadele)"])
        self.assertEqual(r["rows"][0][1], "99")
        self.assertIn("gol, isabetli şut", r["rows"][0][2])
        self.assertIn("Topsuz koşu", r["missing"])
        self.assertEqual(r["roles"], ["GK", "CB", "FB", "DM", "CM", "AM", "AM", "ST", "CB", "AM"])
        self.assertEqual(r["radar"], 5)
        self.assertTrue(r["lowEmpty"] and r["few"])   # süresi yetmeyen oyuncuda puan yok, nedeni yazıyor
        self.assertEqual(r["gk"], ["Şut kurtarma", "Hava topları", "Pas ve oyun kurma"])


class ProfilePollEndDec18Tests(unittest.TestCase):
    """Madde 13: hazır profili olmayan kimlikte 5 yoklamadan sonra ekran bekletmez; her sekme dürüst boş durumunu yazar."""

    def test_poll_end(self):
        r = node_json("profile_poll_end.js", HTML)
        self.assertEqual(r["errors"], [])
        self.assertEqual((r["calls"], r["pending"], r["exhausted"]), (5, False, True))
        for tab, v in r["tabs"].items():
            self.assertEqual(v["wait"], 0, tab)
            self.assertEqual(len(v["text"]), 1, tab)
        self.assertFalse(r["technical"])


class CoachProfileDec19Tests(unittest.TestCase):
    """Madde 19: teknik direktör sekmeleri, MBPO, tutarsız satır, kupalar/başarılar ayrımı (simülasyon)."""

    def test_coach_profile(self):
        r = node_json("coach_profile.js", HTML)
        self.assertEqual(r["errors"], [])
        self.assertEqual(r["tabNames"], ["Profil", "Kariyer", "Kupalar", "Başarılar"])
        self.assertEqual(r["sub"], "Türkiye · Teknik direktör")
        self.assertEqual(r["spells"][0], "Galatasaray 2022’den beri %79,9 galibiyet 159 maç 127 G 20 B 12 M 2,52 puan/maç")
        self.assertIn("maç sayısını tutmuyor; oran hesaplanmadı", r["spells"][1])
        self.assertNotIn("puan/maç", r["spells"][1])
        self.assertEqual(r["spells"][2], "Sivasspor 2017–2018")   # sayıları bilinmeyen görevde 0 yazılmaz
        self.assertIn("159 Maç %79,9 Galibiyet 2,52 Maç başına puan", r["total"][0])
        self.assertIn("2 görevin maç sayıları kaynakta eksik ya da tutarsız", r["total"][0])
        self.assertIn("4 Kupa 1 Takım", r["kupalar"])
        self.assertIn("Süper Lig 2022/23, 2023/24, 2024/25 3×", r["kupalar"])
        self.assertIn("Türkiye Süper Kupası 2023", r["kupalar"])
        self.assertNotIn("1992/93", r["kupalar"])
        self.assertIn("Futbolculuk dönemi Süper Lig 1992/93, 1993/94 2×", r["basarilar"])
        self.assertIn("Sezonun Teknik Direktörü", r["basarilar"])

    def test_worker_honours_parser(self):
        script = r"""
import fs from 'fs';
const src=fs.readFileSync(process.argv[2],'utf8');
const i=src.indexOf('function wikiHonoursParse(html)'),j=src.indexOf('async function wikiHonours(title');
const f=new Function(src.slice(i,j)+';return wikiHonoursParse;')();
const html='<div class="mw-heading3"><h3 id="Player">Player</h3></div><p><b>Galatasaray</b></p><ul><li>Süper Lig: <a>1992–93</a>, 1993–94<sup>[1]</sup></li></ul><div class="mw-heading3"><h3>Manager</h3></div><p><b>Galatasaray</b></p><ul><li>Süper Lig: 2022–23, 2023–24</li><li>Turkish Super Cup: 2023</li></ul><p><b>Individual</b></p><ul><li>Süper Lig Manager of the Season: 2022–23</li></ul>';
console.log(JSON.stringify(f(html).map(g=>[g.role,g.group,g.individual,g.items.map(x=>x.title+'|'+x.years.join(','))])));
"""
        path = ROOT / "tests" / "js" / "honours_parse.mjs"
        path.write_text(script, encoding="utf-8")
        out = subprocess.run(["node", str(path), str(WORKER)], capture_output=True, text=True, check=True).stdout
        self.assertEqual(json.loads(out), [["player", "Galatasaray", False, ["Süper Lig|1992–93,1993–94"]], ["manager", "Galatasaray", False, ["Süper Lig|2022–23,2023–24", "Turkish Super Cup|2023"]], ["manager", "Individual", True, ["Süper Lig Manager of the Season|2022–23"]]])

    def test_honours_real_shapes(self):
        # Gerçek sayfa biçimleri (Guardiola/Mourinho/Sergen Yalçın): kapanmayan <p><b>, h4 kulüp başlığı, "Player" kalın paragraf, ikincilik.
        script = r"""
import fs from 'fs';
const src=fs.readFileSync(process.argv[2],'utf8');
const i=src.indexOf('function wikiHonoursParse(html)'),j=src.indexOf('async function wikiHonours(title');
const f=new Function(src.slice(i,j)+';return wikiHonoursParse;')();
const html='<div class="mw-heading3"><h3>Manager</h3></div><p><b><a>Barcelona</a></b><br></p><ul><li>La Liga: 2008–09, 2009–10</li><li>Copa del Rey: 2008–09, 2011–12; runner-up: 2010–11</li></ul><p><b>Bayern Munich</b></p><ul><li>Bundesliga: 2013–14</li></ul><p><b>Player</b></p><p><b>Beşiktaş</b></p><ul><li>Süper Lig: 1991–92</li></ul><div class="mw-heading4"><h4>Porto</h4></div><ul><li>UEFA Cup: 2002–03</li></ul>';
console.log(JSON.stringify(f(html).map(g=>[g.role,g.group,g.items.map(x=>x.title+(x.place?'('+x.place+')':'')+'|'+x.years.join(','))])));
"""
        path = ROOT / "tests" / "js" / "honours_parse2.mjs"
        path.write_text(script, encoding="utf-8")
        out = subprocess.run(["node", str(path), str(WORKER)], capture_output=True, text=True, check=True).stdout
        self.assertEqual(json.loads(out), [["manager", "Barcelona", ["La Liga|2008–09,2009–10", "Copa del Rey|2008–09,2011–12", "Copa del Rey(runner-up)|2010–11"]], ["manager", "Bayern Munich", ["Bundesliga|2013–14"]], ["player", "Beşiktaş", ["Süper Lig|1991–92"]], ["player", "Porto", ["UEFA Cup|2002–03"]]])
        html2 = '<h3>Assistant manager</h3><h4>Porto</h4><ul><li>Primeira Divisão: 1994–95</li></ul><h3>Manager</h3><p><b>AC Milan</b></p><ul><li>Intercontinental Cup runner-up: 2003</li><li>Coach of the team that scored 5 goals in the first half of a match in the Süper Lig in Beşiktaş history.</li></ul>'
        script2 = script.replace(script[script.index("const html='"):script.index("console.log")], "const html=" + json.dumps(html2) + ";\n")
        path.write_text(script2, encoding="utf-8")
        out2 = subprocess.run(["node", str(path), str(WORKER)], capture_output=True, text=True, check=True).stdout
        self.assertEqual(json.loads(out2), [["assistant", "Porto", ["Primeira Divisão|1994–95"]], ["manager", "AC Milan", ["Intercontinental Cup(runner-up)|2003"]]])


class PlayerWikiHonoursDec19Tests(unittest.TestCase):
    """Madde 18: Transfermarkt'ta kayıt yoksa Wikipedia başarıları; takım tutmazsa veri alınmaz (simülasyon)."""

    def test_player_wikipedia_honours(self):
        script = r"""
import fs from 'fs';
const src=fs.readFileSync(process.argv[2],'utf8');
const i=src.indexOf('async function playerWikipediaHonours('),j=src.indexOf('async function playerAchievementsWithFallback(');
const groups=[{role:'player',group:'Galatasaray',individual:false,items:[{title:'Süper Lig',years:['2022–23','2023–24']},{title:'Turkish Cup',place:'runner-up',years:['2024']}]},{role:'player',group:'Individual',individual:true,items:[{title:'Süper Lig top scorer',years:['2023–24']}]},{role:'manager',group:'X',individual:false,items:[{title:'Y',years:['2030']}]}];
const pitchNorm=v=>String(v||'').toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g,'').replace(/[^a-z0-9]+/g,' ').trim();
// Madde 3 (21 Ara): eşleşme artık kulüp adıyla değil doğum tarihiyle doğrulanır.
const hp=src.match(/^const honPlace = .*$/m)[0];
const f=new Function('wikiTitle','wikiHonours','wikiBirthIso','wikidataFootballerByBirth','pitchNorm','nkp',hp+src.slice(i,j)+';return playerWikipediaHonours;')(async()=> 'Mauro Icardi',async()=>({available:true,groups,url:'u'}),async()=>'1993-02-19',async()=>null,pitchNorm,pitchNorm);
const ok=await f({},'Mauro Icardi','Galatasaray','1993-02-19');const bad=await f({},'Mauro Icardi','Galatasaray','1990-01-01');const noTeam=await f({},'Mauro Icardi','','');
console.log(JSON.stringify({ok:ok&&ok.trophies.map(t=>[t.title,t.team,t.count,t.type]),bad,noTeam:!!(noTeam&&noTeam.available)}));
"""
        path = ROOT / "tests" / "js" / "player_wiki_honours.mjs"
        path.write_text(script, encoding="utf-8")
        out = subprocess.run(["node", str(path), str(WORKER)], capture_output=True, text=True, check=True).stdout
        r = json.loads(out)
        self.assertEqual(r["ok"], [["Süper Lig", "Galatasaray", 2, ""], ["Turkish Cup", "Galatasaray", None, "İkinci"], ["Süper Lig top scorer", "", 1, "Bireysel ödül"]])
        self.assertEqual((r["bad"]["available"], r["bad"]["reason"]), (False, "born-mismatch"))
        self.assertFalse(r["noTeam"])  # doğum tarihi yoksa kimlik doğrulanamaz, kayıt gösterilmez


class RefereeSearchDec19Tests(unittest.TestCase):
    """Madde 11/20: arama ekranında Hakem türü; hakem araması ve profili Wikidata/Wikipedia'dan (API-Football kotası harcanmaz)."""

    def test_worker_wikidata(self):
        r = node_json("referee_wikidata.mjs", WORKER)
        self.assertEqual(r["search"], [["Q1", "Halil Umut Meler", "Türkiye", "1986"]])
        self.assertEqual(r["profile"]["born"], "1986-08-01")
        self.assertEqual(r["profile"]["t"], ["2024 Avrupa Futbol Şampiyonası"])
        self.assertIsNone(r["profile"]["height"])
        self.assertFalse(r["notReferee"])
        self.assertFalse(r["ambiguous"])
        self.assertEqual(r["byName"], "Q1")
        self.assertTrue(r["noAF"])

    def test_client(self):
        r = node_json("referee_search.js", HTML)
        self.assertEqual(r["errors"], [])
        self.assertIn("referee", r["types"])
        self.assertEqual(r["examples"], 12)
        # Madde 3 (21 Ara): yeni kart — baş harf yer tutucu, ad, tür etiketi, ülke, doğum yılı.
        self.assertEqual(r["rows"], ["HM Halil Umut Meler Hakem Türkiye 1986 doğumlu"])
        self.assertTrue(r["oneRow"])
        self.assertTrue(r["labelsFit"])
        self.assertEqual(r["kind"], "referee")
        self.assertEqual(r["profileCall"], "/referee-profile?qid=Q1")
        self.assertIn("Doğum yeri İzmir", r["bio"])
        self.assertNotIn("Uyruk Türkiye", r["bio"])
        self.assertTrue(r["about"])
        self.assertTrue(r["noZero"])
        self.assertFalse(r["overflow"])


class PlayerWikiBioDec19Tests(unittest.TestCase):
    """Madde 17: oyuncu biyografisi Wikidata + Wikipedia; doğum tarihiyle doğrulama, yalnız eksik alan doldurulur."""

    def test_worker(self):
        r = node_json("referee_wikidata.mjs", WORKER)
        self.assertEqual(r["playerBio"], {"m": True, "qid": "Q10", "bp": "Ankara", "h": 176, "lang": "tr", "by": "birthDate"})
        self.assertFalse(r["playerWrongBirth"])
        self.assertFalse(r["playerNoBirthAmbiguous"])
        self.assertFalse(r["refereeAsPlayer"])
        self.assertEqual(r["awards"], [{"id": "Q70", "title": "Golden Boy", "years": ["2024"], "count": 1}])
        self.assertEqual([c["team"] for c in r["clubs"]], ["Fenerbahçe", "Real Madrid"])
        self.assertIsNone(r["clubs"][1]["apps"])

    def test_client(self):
        r = node_json("player_wiki_bio.js", HTML)
        self.assertEqual(r["errors"], [])
        self.assertEqual(r["dates"], ["2005-02-25"] * 5 + [""])
        self.assertEqual(r["call"], "/player-wiki-bio?name=Arda+G%C3%BCler&born=2005-02-25")
        self.assertIn("Doğum yeri Ankara", r["kv"])
        self.assertIn("Boy 1,75 m", r["kv"])       # profildeki değer; Wikidata'nın 176'sı onu ezmez
        self.assertEqual(r["about"], "Arda Güler Türk futbolcudur.")
        self.assertEqual(r["awards"], ["Golden Boy 2024", "Ayın Oyuncusu"])
        # Bilgi kutusu yoksa Wikidata takım kayıtları: bitişi yazmayan kayıt "sürüyor" sayılmaz, bilinmeyen sayı 0 yazılmaz.
        self.assertEqual(r["clubs"], ["Real Madrid 2023–? – –", "Fenerbahçe 2021–2023 51 9"])
        self.assertEqual(r["calls"], 1)


class TeamHonoursDec19Tests(unittest.TestCase):
    """Madde 23: takım başarıları Wikipedia tablosundan; kulüp kimliği Wikidata (futbol kulübü + lig ülkesi)."""

    def test_worker(self):
        r = node_json("team_honours.mjs", WORKER)
        self.assertTrue(r["tr"]["ok"])
        self.assertEqual(r["tr"]["qid"], "Q1")
        self.assertEqual(r["tr"]["groups"][0]["items"][0], {"title": "Süper Lig", "count": 25, "years": ["1961–62", "1962–63", "2023–24", "2024–25"]})
        self.assertEqual(r["tr"]["groups"][1]["group"], "Continental")
        self.assertFalse(r["noCountryAmbiguous"])
        self.assertEqual(r["nested"], [{"group": "Leagues", "items": [{"title": "1. Lig", "count": 2, "years": ["1987–88", "2002–03"]}]}, {"group": "Cups", "items": [{"title": "Turkish Super Cup", "count": 1, "years": ["2017"]}]}])
        self.assertEqual(r["sibling"], [{"group": "Domestic", "items": [{"title": "Turkish Cup", "count": 7, "years": ["1967–68", "1973–74"]}]}])
        self.assertEqual(r["dl"], [{"group": "Domestic competitions", "items": [{"title": "Süper Lig", "count": 19, "years": ["1959", "1960–61"]}]}])

    def test_client_source(self):
        html = HTML.read_text(encoding="utf-8")
        self.assertIn("api('/team-honours?'+new URLSearchParams({name:view.name||view.raw||'',code:view.code||''})", html)


class LeagueWinnersWikidataDec19Tests(unittest.TestCase):
    """Madde 24-25: lig tarihçesi Wikidata şampiyonlarıyla tamamlanır; belirsiz sezonlar alınmaz."""

    def test_worker(self):
        r = node_json("league_winners_wd.mjs", WORKER)
        self.assertTrue(r["ok"])
        self.assertTrue(r["usesQid"])
        self.assertEqual(r["seasons"], [[2023, "Galatasaray"], [2010, "A Takımı"], [1959, "Fenerbahçe"]])
        self.assertFalse(r["noMap"])


class ArchiveChampionsDec19Tests(unittest.TestCase):
    """Madde 25: arşiv ekranında şampiyonlar kartı; tek yıllık turnuvalarda sezon etiketi tek yıl."""

    def test_client(self):
        r = node_json("archive_champions.js", HTML)
        self.assertEqual(r["errors"], [])
        self.assertEqual(r["list"], ["1 Galatasaray 3", "2 Fenerbahçe 1", "3 Beşiktaş JK 1"])
        self.assertEqual(r["sub"], "5 sezon · 1959/60 – 2025/26")
        self.assertIn("Wikidata", r["note"])
        self.assertEqual((r["wc"], r["lig"], r["nations"]), ("2022", "2022/23", "2024"))
        self.assertFalse(r["overflow"])
        self.assertEqual(r["opened"], ["Süper Lig", "tur.1"])
        self.assertEqual(r["tab"], "tarihce")


class RankingsDec19Tests(unittest.TestCase):
    """Madde 26-27: UEFA katsayıları ve FIFA sıralaması Wikipedia tablolarından (çok satırlı başlık)."""

    def test_parse(self):
        r = node_json("rankings_parse.mjs", WORKER)
        self.assertTrue(r["ua"])
        self.assertEqual(r["asOf"], "5 November 2026")
        self.assertEqual(r["a0"]["name"], "England")
        self.assertEqual(r["a0"]["total"], 100)
        self.assertEqual(r["na"], 25)
        self.assertEqual(r["c0"], {"rank": 1, "name": "Bayern Munich", "country": "Germany", "total": 133.5})
        self.assertEqual(r["f0"], {"rank": 1, "team": "Spain", "points": 1995.98, "change": None})
        self.assertEqual(r["fAsOf"], "20 July 2026")


class HubRankingsDec19Tests(unittest.TestCase):
    """Madde 26-27: Futbol Merkezi girişi, FIFA/UEFA sıralama ekranları."""

    def test_client(self):
        r = node_json("hub_rankings.js", HTML)
        self.assertEqual(r["errors"], [])
        # Madde 4 (21 Ara): UEFA, FIFA ve Medya Futbol Merkezi'nden yan menüye taşındı.
        # 25 Ara: "Kariyer maçları" listesi kaynakta okunamayınca sekmeler de kayboluyor, kullanıcı öteki listelere geçemiyordu.
        self.assertEqual((r["recWait"], r["recNone"], r["recAfter"], r["recRace"]), ([3, True, False], [3, True, "apps"], True, ["intl", 1, False]))
        self.assertEqual(r["cards"], ["Geçmiş Sezon Arşivi", "Millî Takımlar", "Ödüller Merkezi", "Rekorlar Merkezi"])
        self.assertEqual(r["fifa"][0], "1 İspanya ▲1 1.995,98")
        self.assertEqual(r["fifaMeta"], "FIFA sıralaması · 20 Temmuz 2026 itibarıyla")
        self.assertEqual(r["backKind"], "hub:home")
        self.assertEqual(r["uefa"][1], "9 Türkiye 56,075")
        self.assertEqual(r["me"], 1)
        self.assertFalse(r["overflow"])
        self.assertEqual(r["ntChips"], 18)
        self.assertEqual(r["nt"], ["Teknik direktör Vincenzo Montella", "Kaptan Hakan Çalhanoğlu", "En çok forma giyen Rüştü Reçber (120)", "Güncel FIFA sırası 25 (20 Temmuz 2026)", "Dünya Kupası en iyi derece Üçüncü (2002)"])
        self.assertEqual(r["aw"], ["2024 Rodri Manchester City ›", "2023 Lionel Messi ›", "2021 Lionel Messi ›"])
        self.assertIn("2022", r["awNote"])
        self.assertEqual(r["awTitle"], "Ballon d'Or")
        self.assertEqual(r["opened"], "Rodri")
        self.assertEqual(r["rec"], ["1 Cristiano Ronaldo aktif 2002–günümüz 985 gol", "3 Pelé 1957–1977 762 gol"])
        self.assertEqual(r["recMeta"], "Resmî maçlarda 500+ gol · 31 Ekim 2026 itibarıyla")
        self.assertEqual(r["intl"], ["1 Cristiano Ronaldo aktif Portekiz · 234 maç 146 gol"])

    def test_worker_records(self):
        r = node_json("records_parse.mjs", WORKER)
        self.assertTrue(r["g"])
        self.assertEqual(r["asOf"], "31 October 2026")
        self.assertEqual(r["g0"], {"rank": 1, "player": "Cristiano Ronaldo", "active": True, "total": 985, "span": "2002–present", "extra": ""})
        self.assertEqual(r["an"], 11)
        self.assertEqual(r["a0"]["total"], 1445)
        # 25 Ara: sayfa yeniden adlandırılıp 317.000 karaktere çıkınca HTML'e çevirme süreyi aşıyordu; ham metin tek istekte okunur.
        self.assertEqual(r["raw"], [True, "List of men's footballers with 1,000 or more official appearances", "https://en.wikipedia.org/wiki/List_of_men's_footballers_with_1%2C000_or_more_official_appearances", "13 December 2026", 12])
        self.assertEqual(r["raw0"], {"rank": 1, "player": "Fábio", "active": True, "total": 1461, "span": "1997–", "extra": "GK"})
        self.assertEqual((r["raw1"]["player"], r["raw24"], r["n1"]), ("Peter Shilton", [1354, "Oyuncu 4"], 1))
        self.assertEqual((r["down"][0], r["down"][2]), (False, ["query:", "parse:0"]))  # kaynak "çok istek" derse ısrar edilmez
        self.assertFalse(r["bad"])

    def test_an_empty_answer_never_replaces_good_data(self):
        r = node_json("keep_good.mjs", WORKER)
        self.assertEqual(r["kept"], [True, [1, 2], 1800, True, ["a", True, 1800]])
        self.assertEqual(r["fresh"], [[3], [3]])
        self.assertEqual((r["none"], r["none2"]), ([False, "okunamadı"], False))
        self.assertEqual(r["swr"], [True, 1, True])
        self.assertEqual(r["other"], 0)

    def test_worker_national_awards(self):
        r = node_json("national_awards.mjs", WORKER)
        self.assertTrue(r["ok"])
        self.assertEqual(r["qid"], "Q1")
        self.assertEqual(r["coach"], "Vincenzo Montella")
        self.assertIn({"group": "FIFA ranking", "label": "Current", "value": "25 (20 July 2026)"}, r["box"])
        self.assertEqual(r["aw"], [[2024, "Rodri", "Manchester City"], [2023, "Lionel Messi", ""]])
        self.assertEqual(r["at"], [[2023, "Lionel Messi", "Inter Miami"], [2019, "Lionel Messi", "Barcelona"], [2018, "Luka Modrić", "Real Madrid"], [2017, "Cristiano Ronaldo", "Real Madrid"], [2016, "Cristiano Ronaldo", "Real Madrid"], [1956, "Stanley Matthews", "Blackpool"]])
        self.assertFalse(r["bad"])


class MediaDec19Tests(unittest.TestCase):
    """Madde 35-39: resmî kanal RSS (Wikidata P2397), anahtar/kota yok; yalnız YouTube gömülü oynatıcı."""

    def test_worker(self):
        r = node_json("media_feed.mjs", WORKER)
        self.assertTrue(r["ok"])
        self.assertEqual(r["channels"], ["UCabcdefghijklmnopqrstuv"])
        self.assertEqual(r["items"][0], ["BBBBBBBBBBB", "Matchweek", "Premier League"])
        self.assertEqual(r["items"][1][1], "Goals & Highlights")
        self.assertTrue(r["feedUrl"])
        self.assertTrue(r["noKey"])
        self.assertFalse(r["noMap"])

    def test_client(self):
        r = node_json("hub_rankings.js", HTML)
        self.assertEqual(r["pills"], 19)
        self.assertEqual(len(r["videos"]), 1)
        self.assertTrue(r["iframe"].startswith("https://www.youtube-nocookie.com/embed/AAAAAAAAAAA?"))
        self.assertTrue(r["closed"])


class OddsQuotaDec19Tests(unittest.TestCase):
    """Madde 44: OddsPapi ücretsiz ayda 250 istek; KV sayaç, günlük pay, 240 güvenlik sınırı, 429 kilidi."""

    def test_quota(self):
        r = node_json("odds_quota.mjs", WORKER)
        self.assertEqual(r["afterOne"], ["1", "1"])
        self.assertEqual(r["freeNotCounted"], "1")
        self.assertEqual(r["at239"], "ok")
        self.assertEqual(r["at240"], "quota")
        self.assertTrue(r["noCallAt240"])
        self.assertEqual(r["limit"], "quota")
        self.assertTrue(r["lockedAfterLimit"])


class BasketballDec19Tests(unittest.TestCase):
    """Madde 46-48: branş değiştirme, basketbol listesi; SportScore günlük koruması sunucuda."""

    def test_client(self):
        r = node_json("basketball_home.js", HTML)
        self.assertEqual(r["errors"], [])
        self.assertEqual(r["initial"], "football")
        self.assertEqual((r["sport"], r["saved"]), ("basketball", "basketball"))
        self.assertEqual(r["leagues"], ["Basketbol Süper Ligi", "EuroLeague", "NBA"])  # 22 Ara: Türkiye ligleri, EuroLeague, NBA
        self.assertIn("3. Periyot Fenerbahçe Beko 61 Real Madrid 58", r["rows"])
        self.assertEqual(r["live"], 1)
        self.assertTrue(r["credit"])
        self.assertFalse(r["overflow"])
        self.assertEqual(r["back"], "football")
        self.assertTrue(r["bbGone"])

    def test_worker_source(self):
        src = WORKER.read_text(encoding="utf-8")
        self.assertIn('const SS_CAP = { basketball: 8300 };', src)  # 21 Ara: SportScore yalnız basketbol (hedef ≤ 8.500)
        self.assertIn('ssGet(env,"v1/fixtures/",{sport:"basketball",date,limit:300})', src)
        self.assertIn('monRecord("sportscore"', src)
