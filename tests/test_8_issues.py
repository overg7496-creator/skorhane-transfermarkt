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
        self.assertEqual(self.r["og_live_lag"], exp)
        self.assertEqual(self.r["og_live_lag_lineup"], exp)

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
        self.assertEqual(r["code"], "__multi__")
        self.assertEqual(r["byLeague"], {"eng.1": 60, "esp.1": 60, "ger.1": 60, "tur.1": 60})
        self.assertEqual(r["single_ger"], [60, "ger.1"])
        self.assertIn("Premier Lig: 60", r["split"])

    def test_ai_opens_clean_and_keeps_history(self):
        r = node_json("ai_fresh.js", HTML)
        self.assertFalse(r["open_text_has_old"])
        self.assertTrue(r["resume_button"])
        self.assertEqual(r["chat_call"], ["chat:∅"])
        self.assertFalse(r["reopen_has_old"])
        self.assertTrue(r["resume_loads"])

    def test_player_sections_race_and_errors(self):
        r = node_json("player_sections.js", HTML)
        self.assertTrue(r["race"]["last"] and r["race"]["traits"] and r["race"]["analysis"])
        self.assertEqual(r["race"]["recentCount"], 8)
        self.assertTrue(r["race_matches_tab"])
        self.assertFalse(r["switch_b_has_a_data"])
        self.assertFalse(r["error"]["stillLoadingForever"])
        self.assertEqual(r["empty"]["msg"], "doğrulanmış son maç verisi bulunamadı")

    def test_national_career(self):
        r = node_json("national_career.js", HTML)
        self.assertEqual(len(r["milli"]), 3)
        self.assertIn("Maç52Gol35", r["milli"][0])
        self.assertIn("52 maç · 35 gol", r["toplam_nat"])
        self.assertFalse(r["kulup_has_nigeria"])

    def test_league_skeleton_and_parallel_standings(self):
        r = node_json("league_open.js", HTML)
        self.assertEqual(r["after80ms"], "iskelet çizildi")
        self.assertTrue(0 < r["standings_visible_ms"] < 1200, r)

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


class StaticContractTests(unittest.TestCase):
    def test_cron_budget_and_swr(self):
        w = WORKER.read_text(encoding="utf-8")
        self.assertIn("used() > BUDGET - 8", w)
        self.assertIn('cachedPersistSWR(env, "league:v10:"', w)
        self.assertIn('cachedPersistSWR(env,"pitch:team-standings:v11:"', w)
        self.assertIn("attachNationalCareer(env, tmId, body)", w)


if __name__ == "__main__":
    unittest.main()
