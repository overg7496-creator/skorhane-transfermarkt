import json
import re
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HTML = ROOT / "public" / "index.html"
WORKER = ROOT / "SkorHane-Worker.js"


def run_node(script):
    out = subprocess.run(["node", str(ROOT / "tests" / "js" / script), str(HTML)], capture_output=True, text=True, timeout=60, check=True)
    return json.loads(out.stdout.strip().splitlines()[-1])


class LiveAnalyticsTests(unittest.TestCase):
    def test_sections_load_independently_and_merge_keeps_old_data(self):
        r = run_node("pitch_analytics_live.js")
        self.assertEqual(r["parallelCalls"], 2)  # heat+momentum parallel, duplicate heat deduped
        self.assertTrue(r["heatSet"] and r["momentumSet"] and r["shotsKept"])
        self.assertTrue(r["promisesCleared"])
        self.assertEqual(r["perSectionTimes"], "heat,momentum")
        self.assertEqual(r["ftCalls"], 0)
        self.assertTrue(r["mergeGuardPresent"] and r["mergeKeepsHeat"])

    def test_live_interval_refreshes_ozet_momentum_and_stops_after_ft(self):
        r = run_node("pitch_analytics_interval.js")
        self.assertEqual(r, ["momentum:false", "momentum:true", "heat:false"])

    def test_final_whistle_forces_enrichment_retry(self):
        s = HTML.read_text(encoding="utf-8")
        self.assertIn("my.wasLiveSeen=true", s)
        self.assertRegex(s, r"finalTry\(\);setTimeout\(finalTry,3\*60e3\);setTimeout\(finalTry,12\*60e3\)")

    def test_unavailable_marker_short_ttl_for_recent_match(self):
        w = WORKER.read_text(encoding="utf-8")
        self.assertRegex(w, r"forceRefresh \? 10 : recent \? 900 : 2592000")


class KesfetPlayerTests(unittest.TestCase):
    def setUp(self):
        self.s = HTML.read_text(encoding="utf-8")

    def test_player_helpers_exist(self):
        for name in ("function kdOverlay(", "function mountEmbed(", "function mountVideo(", "let reelMuted=true"):
            self.assertIn(name, self.s)

    def test_embed_has_timeout_and_measure_detection(self):
        self.assertIn("Instagram oynatıcısı yanıt vermedi", self.s)
        self.assertIn("MEASURE", self.s)

    def test_autoplay_rejection_shows_poster_and_tap_not_black(self):
        m = re.search(r"function mountVideo\(box,p,opts\)\{.*?\n\}", self.s, re.S)
        self.assertIsNotNone(m)
        body = m.group(0)
        self.assertIn("kd-poster", body)
        self.assertIn("kdOverlay(box,'tap',p)", body)
        self.assertIn("STALL_RS", body)

    def test_reels_embed_uses_measured_card_and_feed_can_close(self):
        self.assertIn("function reelEmbed(sec,p)", self.s)
        self.assertIn("data-kd-stop", self.s)

    def test_feed_box_height_locked_before_swap(self):
        self.assertIn("kd-active", self.s)
        self.assertIn('id="sk-kd-player"', self.s)


if __name__ == "__main__":
    unittest.main()


class RedesignRegressionTests(unittest.TestCase):
    def setUp(self):
        self.s = HTML.read_text(encoding="utf-8")

    def test_scouting_keeps_all_filter_hooks(self):
        for hook in ('data-scout-query', 'data-scout-metric-chip', 'data-scout-filter="season"', 'data-scout-filter="ageMin"',
                     'data-scout-filter="ageMax"', 'data-scout-filter="minMarketValue"', 'data-scout-filter="maxMarketValue"',
                     'data-scout-position', 'data-scout-position-clear', 'data-scout-refresh', 'data-scout-show-more', 'class="scx-row'):
            self.assertIn(hook, self.s)

    def test_ai_keeps_controls_and_adds_prefill(self):
        for hook in ('id="skAiAnswerLength"', 'data-sk-ai-prefill', 'data-skx-len', 'skx-welcome', 'skx-src', 'id="skAiNew"', 'id="skAiSend"'):
            self.assertIn(hook, self.s)

    def test_player_screen_keeps_every_section(self):
        self.assertIn('class="px-head"', self.s)
        for tab in ("['ozet','Özet']", "['analiz','Analiz']", "['basarilar','Başarılar']", "['maclar','Maçlar']", "['kariyer','Kariyer']", "['piyasa','Piyasa Değeri']", "['sakatliklar','Sakatlıklar']", "['transferler','Transferler']"):
            self.assertIn(tab, self.s)

    def test_prefetch_is_shared_not_duplicated(self):
        self.assertIn("function skPrefetch(path)", self.s)
        self.assertNotIn("fetch(WORKER_URL+'/pitch-match-fast?'+q.toString())", self.s)
        self.assertIn('<link rel="preconnect" href="https://skor3.overg7496.workers.dev" crossorigin>', self.s)


class Audit3RegressionTests(unittest.TestCase):
    def setUp(self):
        self.h = HTML.read_text(encoding="utf-8")
        self.w = WORKER.read_text(encoding="utf-8")

    def test_player_recent_runs_store_and_tm_in_parallel_without_waiting_cache_write(self):
        best = None
        for _ in range(4):  # yüklü makinede tek ölçüm şaşar; eski sıralı akış hiçbir ölçümde ~660 ms'nin altına inemez
            out = subprocess.run(["node", str(ROOT / "tests" / "js" / "player_recent_timing.mjs"), str(WORKER), "tm"],
                                 capture_output=True, text=True, timeout=60, check=True).stdout
            self.assertIn("maç: 1", out)
            ms = int(re.search(r"yanıt ms: (\d+)", out).group(1))
            best = ms if best is None else min(best, ms)
            if best < 450:
                break
        self.assertLess(best, 450, out)

    def test_cache_write_is_backgrounded(self):
        self.assertIn("function backgroundTask(promise)", self.w)
        self.assertIn("CUR_CTX = executionCtx || null;", self.w)

    def test_diagnostic_routes_require_token(self):
        for route in ("/pitch-advanced-sample", "/ig-embed-check"):
            i = self.w.index('p === "%s"' % route)
            self.assertIn("x-skorhane-ingest", self.w[i:i + 400])

    def test_frontend_robust_to_partial_responses(self):
        self.assertIn("function normalizeFavs(j)", self.h)
        self.assertNotIn("FAVS=j;", self.h)
        self.assertIn("if(j&&j.team&&typeof j.team==='object')", self.h)   # takımsız yanıtta ekran çökmez; "Tekrar dene" çıkar (davranış: test_dec26_team_page)
        self.assertIn("my.profileFetchFailed", self.h)          # bağlantı hatasında ekran boş kalmaz, "Yeniden dene" çıkar
        self.assertIn('px-down">Sunucuya ulaşılamadı', self.h)
