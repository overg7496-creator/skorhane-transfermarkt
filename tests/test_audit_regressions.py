"""Denetim (Aralık 2026) sonrası regresyon testleri.

Her test, bulunan bir hatanın kök nedeninin geri gelmediğini doğrular.
"""
import json
import re
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKER = (ROOT / "SkorHane-Worker.js").read_text(encoding="utf-8")
HTML = (ROOT / "public" / "index.html").read_text(encoding="utf-8")


def extract_function(src, name):
    """Kaynak koddan üst düzey bir function bildirimini süslü parantez dengesine göre çıkarır."""
    start = src.index("function " + name + "(")
    i = src.index("{", start)
    depth = 0
    for j in range(i, len(src)):
        if src[j] == "{":
            depth += 1
        elif src[j] == "}":
            depth -= 1
            if depth == 0:
                return src[start:j + 1]
    raise AssertionError("function not closed: " + name)


def run_node(script):
    node = shutil.which("node")
    if not node:
        raise unittest.SkipTest("node yok")
    out = subprocess.run([node, "-e", script], capture_output=True, text=True, timeout=30)
    if out.returncode != 0:
        raise AssertionError(out.stderr)
    return json.loads(out.stdout)


class WorkerAuditRegressionTests(unittest.TestCase):
    def test_match_summary_cache_key_has_single_writer(self):
        # Aynı anahtar 10/90/1800 sn ile farklı yerlerde yazılınca canlı skor 30 dk donabiliyordu.
        self.assertEqual(WORKER.count('"pitch:match-summary:"'), 1)
        self.assertIn("function pitchMatchSummaryCached(", WORKER)

    def test_ratings_race_timer_has_real_delay(self):
        self.assertNotIn("resolve([],live?900:1100)", WORKER)
        self.assertIn("skRace(apiRatingsPromise,live?900:1100,[])", WORKER)

    def test_sportscore_fallback_is_lazy_in_match_route(self):
        start = WORKER.index('} else if (p === "/match") {')
        route = WORKER[start:WORKER.index('} else if (p === "/search") {', start)]
        self.assertNotIn("const altP", route)
        # 21 Ara Madde 1.b: SportScore yalnız basketbol; ESPN ayrıntısı alınamazsa futbolda SportScore'a düşülmez.
        self.assertNotIn("ssFindByTeams", route)

    def test_fixtures_track_failed_leagues_and_status_ttl(self):
        self.assertIn("out.failedLeagues = failedLeagues;", WORKER)
        self.assertIn("fixturesListTtl(list, date, todayTR, incomplete)", WORKER)

    def test_refresh_tokens_are_time_bucketed(self):
        self.assertNotIn('String(q.get("refresh")||"").slice(0,40)', WORKER)

    def test_ingest_can_be_protected_by_token(self):
        self.assertIn('request.headers.get("x-skorhane-ingest")', WORKER)

    def test_ttl_functions_behave(self):
        src = "\n".join([
            extract_function(WORKER, "pitchMatchStatus"),
            re.search(r"^const pitchNorm = .*$", WORKER, re.M).group(0),
            extract_function(WORKER, "pitchSummaryTtl"),
            extract_function(WORKER, "nsMatchTtl"),
            extract_function(WORKER, "fixturesListTtl"),
        ])
        script = src + r"""
const now=Date.now(),iso=ms=>new Date(now+ms).toISOString();
const m=(short,ms)=>({fixture:{status:{short},date:iso(ms)}});
const r={
  liveSummary:pitchSummaryTtl({data:{status:"2H"}},1800),
  ftSummary:pitchSummaryTtl({data:{status:"FT"}},1800),
  nearKick:pitchSummaryTtl({data:{status:"NS",time_utc:iso(5*60e3)}},1800),
  farKick:pitchSummaryTtl({data:{status:"NS",time_utc:iso(5*3600e3)}},1800),
  nsSoon:nsMatchTtl(m("NS",10*60e3).fixture?{fixture:{date:iso(10*60e3)}}:null,300),
  nsFar:nsMatchTtl({fixture:{date:iso(6*3600e3)}},300),
  incomplete:fixturesListTtl([m("FT",-3600e3)],"2026-01-01","2026-01-02",true),
  pastDone:fixturesListTtl([m("FT",-30*3600e3)],"2026-01-01","2026-01-02",false),
  pastLive:fixturesListTtl([m("2H",-3600e3)],"2026-01-01","2026-01-02",false),
  pastOpenRecent:fixturesListTtl([m("NS",-2*3600e3)],"2026-01-01","2026-01-02",false),
  futureSoon:fixturesListTtl([m("NS",15*60e3)],"2026-01-03","2026-01-02",false)
};
process.stdout.write(JSON.stringify(r));
"""
        r = run_node(script)
        self.assertEqual(r["liveSummary"], 10)
        self.assertEqual(r["ftSummary"], 1800)
        self.assertLessEqual(r["nearKick"], 15)
        self.assertEqual(r["farKick"], 120)
        self.assertEqual(r["nsSoon"], 15)
        self.assertEqual(r["nsFar"], 300)
        self.assertEqual(r["incomplete"], 20)
        self.assertEqual(r["pastDone"], 21600)
        self.assertEqual(r["pastLive"], 7)
        self.assertEqual(r["pastOpenRecent"], 30)
        self.assertLessEqual(r["futureSoon"], 300)


class FrontendAuditRegressionTests(unittest.TestCase):
    def test_inflight_requests_are_shared(self):
        self.assertIn("const skInflight=new Map();", HTML)
        self.assertIn("function apiShared(path,timeoutOverride)", HTML)

    def test_volatile_cache_has_staleness_cap(self):
        self.assertIn("SK_CACHE_VOLATILE.test(path)&&Date.now()-cached.t>30*60e3", HTML)

    def test_retry_cap_for_long_routes(self):
        # 22 Ara: günün toplu listesi (part=all) tek deneme yapar; yedeği parçalı yoldur
        self.assertIn("const maxAttempts=retryable&&!/[?&]part=all(?:&|$)/.test(path)?(longRoute||/^\\/fixtures\\?/.test(path)?2:3):1", HTML)

    def test_open_live_match_polls_slower_when_hidden_or_streaming(self):
        self.assertIn("timer=setTimeout(loadMatch,document.hidden?30000:(my.liveStreamController?15000:6000));", HTML)
        self.assertIn("if(!sheetOpen)render();", HTML)

    def test_cached_match_snapshot_is_not_shown_as_confirmed(self):
        self.assertIn("sure=!!cur.data&&!cur.fromCacheOnly,live=sure&&liveS(s.short)", HTML)

    def test_substitution_row_never_repeats_same_player(self):
        self.assertIn("incoming=actor(e.sub_in_player||e.player_in||e.substitute||e.in_player||(isSub?e.assist:null))", HTML)
        self.assertIn("same=inName&&name&&matchPlayerKey(inName)===matchPlayerKey(name)", HTML)

    def test_event_minute_includes_stoppage_time(self):
        self.assertIn("return Number.isFinite(elapsed)?elapsed+extra:0;", HTML)


if __name__ == "__main__":
    unittest.main()


class Audit2RegressionTests(unittest.TestCase):
    def test_scoreboard_per_league_cache_and_budget(self):
        self.assertIn("const SB_BUDGET = 42;", WORKER)
        self.assertIn('"sbl:v1:" + code + ":" + date', WORKER)
        self.assertIn("budget.left <= budget.pending", WORKER)

    def test_scoreboard_ttl_behaves(self):
        src = extract_function(WORKER, "scoreboardTtl")
        script = "const SB_LIVE=[\"1H\",\"2H\",\"HT\",\"BT\",\"ET\",\"P\",\"LIVE\",\"INT\",\"SUSP\"],SB_DONE=[\"FT\",\"AET\",\"PEN\",\"AWD\",\"WO\",\"CANC\",\"ABD\",\"PST\"];" + src + r"""
const now=Date.now(),m=(s,ms)=>({fixture:{status:{short:s},date:new Date(now+ms).toISOString()}});
process.stdout.write(JSON.stringify({live:scoreboardTtl([m("HT",-3e6)],"2026-01-02","2026-01-02"),soon:scoreboardTtl([m("NS",2*60e3)],"2026-01-02","2026-01-02"),
later:scoreboardTtl([m("NS",3*3600e3)],"2026-01-02","2026-01-02"),done:scoreboardTtl([m("FT",-3e6)],"2026-01-02","2026-01-02"),
empty:scoreboardTtl([],"2026-01-02","2026-01-02"),past:scoreboardTtl([m("FT",-9e7)],"2026-01-01","2026-01-02")}));
"""
        r = run_node(script)
        self.assertEqual(r["live"], 7)
        self.assertEqual(r["soon"], 10)
        self.assertEqual(r["later"], 600)
        self.assertEqual(r["done"], 600)
        self.assertEqual(r["empty"], 900)
        self.assertEqual(r["past"], 21600)

    def test_team_data_resolves_domestic_league_first(self):
        self.assertIn("async function tmDomesticCompetitionsForClub(", WORKER)
        self.assertIn("year===seasonStartYear()?1800:3600", WORKER)

    def test_match_sheet_is_patched_not_rebuilt(self):
        self.assertIn("function skPatchHTML(el,html)", HTML)
        self.assertIn("skPatchHTML(bodyEl,head+", HTML)
        self.assertNotIn("bodyEl.innerHTML=head+(tabs?", HTML)

    def test_home_refresh_is_part_aware(self):
        self.assertIn("const wantPart=k=>!silent||!state.partRows[k]||hotRows(state.partRows[k])||partNow-Number(state.partAt[k]||0)>=60000;", HTML)
        self.assertIn("if(j&&j.incomplete&&Array.isArray(prev)&&prev.length)", HTML)


class ScoreboardModeRegressionTests(unittest.TestCase):
    def test_date_ranges_are_never_sent(self):
        # ESPN tarih aralığını 400 ile reddedince her lig 2 istek harcıyor, bütçe bitip ligler boş kalıyordu. 22 Ara 2026'dan beri
        # aralık hiç kabul edilmiyor: tek gün/ay biçimi kullanılır (davranış testi: tests/test_dec22_espn_dates.py).
        self.assertNotIn("rangeMode", WORKER)
        self.assertNotIn("SB_MODE", WORKER)
        self.assertIn("function espnUsDay(ms)", WORKER)
