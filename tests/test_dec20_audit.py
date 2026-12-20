"""20 Aralık ekran denetimi: yan menü ekranları, takım ekranı durumları, lig logosu yoklaması, dokunma hedefleri."""
import json
import os
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKER = ROOT / "SkorHane-Worker.js"
HTML = ROOT / "public" / "index.html"
JS = ROOT / "tests" / "js"


def run_node(script, *args, playwright=False):
    env = dict(os.environ)
    if playwright:
        env["NODE_PATH"] = subprocess.run(["npm", "root", "-g"], capture_output=True, text=True).stdout.strip()
    out = subprocess.run(["node", str(JS / script), *map(str, args)], capture_output=True, text=True,
                         timeout=900, check=True, env=env).stdout
    return json.loads(out.strip().splitlines()[-1])


def has_playwright():
    if not shutil.which("node"):
        return False
    root = subprocess.run(["npm", "root", "-g"], capture_output=True, text=True).stdout.strip()
    return (Path(root) / "playwright").exists()


@unittest.skipUnless(shutil.which("node"), "node gerekli")
class LeagueLogosPendingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r = run_node("league_logos_pending.mjs", WORKER)

    def test_pending_reaches_zero(self):
        # Eski sürüm 95'te takılı kalıyordu (her uygulama açılışı 8 ek istek).
        self.assertEqual(self.r["pendingEnd"], 0)
        self.assertLessEqual(self.r["calls"], 16)
        self.assertEqual(self.r["rounds"], sorted(self.r["rounds"], reverse=True))

    def test_each_call_stays_under_subrequest_limit(self):
        # 28 lig × 2 ESPN sunucusu = 56 alt istek, ücretsiz plan sınırı 50'yi aşıyordu.
        self.assertLessEqual(self.r["maxEspn"], 24)

    def test_no_bookkeeping_keys_leak_into_logos(self):
        self.assertEqual(self.r["bogus"], 0)
        self.assertGreater(self.r["logos"], 100)


@unittest.skipUnless(has_playwright(), "playwright gerekli")
class TeamScreenStatesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r = run_node("team_screen_states.cjs", HTML, playwright=True)

    def test_no_js_error_and_no_rejected_request(self):
        self.assertFalse(self.r.get("error"))
        self.assertEqual(self.r["errs"], [])
        self.assertEqual(self.r["emptyCodeTmCalls"], 0)

    def test_team_without_league_shows_honest_states(self):
        o = self.r["olimpia"]
        self.assertEqual(o["Puan Durumu"], "Bu takımın lig puan tablosu kaynaklarda bulunamadı.")
        self.assertEqual(o["İstatistikler"], "Bu takımın sezon istatistikleri kaynaklarda bulunamadı.")
        self.assertEqual(o["En İyi Oyuncular"], "Bu takımın sezon istatistikleri kaynaklarda bulunamadı.")
        self.assertIn("lig sıralama geçmişi kaynaklarda bulunamadı", o["history"])

    def test_five_season_history_loads(self):
        g = self.r["gs"]
        # 21 Ara: istek başlamadan önce yazısız iskelet, istek sürerken "yükleniyor" görünür.
        self.assertTrue(g["beforePending"])
        self.assertNotIn("bulunamadı", g["before"])
        self.assertEqual(g["seasons"], 5)
        self.assertIn("2023/2024 1. sıra 33G 3B 2M", g["after"])


class StaticChecks(unittest.TestCase):
    def test_lazy_cards_are_observable(self):
        html = HTML.read_text(encoding="utf-8")
        self.assertIn('data-team-lazy="history"', html)
        self.assertIn('data-team-lazy="stats"', html)
        self.assertIn("$('#shBody [data-team-lazy=\"history\"]')", html)

    def test_crawler_covers_drawer_screens(self):
        src = (ROOT / "scripts" / "screen_audit.cjs").read_text(encoding="utf-8")
        for action in ("profile", "settings", "notifications", "syshealth", "simulate", "scouting", "discover", "games", "skai"):
            self.assertIn(f"'{action}'", src)
        self.assertIn("'compare'", src)


@unittest.skipUnless(shutil.which("node"), "node gerekli")
class SearchPeopleTests(unittest.TestCase):
    """"okan buruk" Tümü'nde bulunamıyordu; Wikidata 429'u 5 dk "bulunamadı" diye önbellekte kalıyordu."""
    @classmethod
    def setUpClass(cls):
        cls.r = run_node("search_people.mjs", WORKER)

    def test_all_search_includes_coach_and_referee(self):
        self.assertEqual(self.r["allSections"], ["player", "team", "league", "coach", "referee"])
        self.assertEqual([x.split(" | ")[0] for x in self.r["allCoach"]], ["Okan Buruk"])
        self.assertEqual(self.r["allReferee"], ["Cüneyt Çakır | Türkiye | 1976"])

    def test_coach_search_fast_and_never_spends_api_football(self):
        self.assertEqual(self.r["coachFast"], ["Okan Buruk"])
        self.assertEqual(self.r["coachFull"], ["Okan Buruk"])
        self.assertEqual(self.r["apiFootballCalls"], 0)
        self.assertNotIn("hata", self.r["coachAfSource"])

    def test_referee_source_error_is_not_cached_as_not_found(self):
        self.assertTrue(self.r["downAllFailed"])
        self.assertEqual(self.r["downItems"], 0)
        self.assertEqual(self.r["downCC"], "public, max-age=20")
        self.assertEqual(self.r["okItems"], ["Cüneyt Çakır"])
        self.assertFalse(self.r["okAllFailed"])
        # Gerçekten boş sonuç kaynak hatası sayılmaz.
        self.assertEqual(self.r["noneItems"], 0)
        self.assertFalse(self.r["noneAllFailed"])


@unittest.skipUnless(has_playwright(), "playwright gerekli")
class PersistSearchUiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r = run_node("persist_search_ui.cjs", HTML, playwright=True)

    def test_no_js_error(self):
        self.assertFalse(self.r.get("error"))
        self.assertEqual(self.r["errs"], [])

    def test_stale_cached_live_match_is_marked_not_ticking(self):
        b = self.r["before"]
        self.assertIn("güncelleniyor", b["upd"])
        self.assertNotIn("kaynak yanıt vermedi", b["upd"])
        self.assertTrue(b["st"].startswith("CANLI"), b)
        self.assertTrue(b["staleMark"])
        self.assertTrue(b["scoreStale"])

    def test_fresh_data_clears_marks(self):
        a = self.r["after"]
        self.assertTrue(a["upd"].startswith("Son güncelleme"), a)
        self.assertEqual(a["st"], "70")
        self.assertFalse(a["staleMark"])
        self.assertFalse(a["scoreStale"])
        self.assertEqual(a["score"], "21")

    def test_all_search_shows_turkish_coach_and_referee_rows(self):
        joined = " ".join(self.r["search"])
        # Madde 3 (21 Ara): yeni kart düzeni; Wikipedia açıklaması Türkçe ülke · doğum yılı olarak kalır.
        self.assertIn("Okan Buruk Teknik Direktör Türkiye · 1973 doğumlu", joined)
        self.assertIn("Cüneyt Çakır Hakem Türkiye 1976 doğumlu", joined)
        self.assertNotIn("football manager", joined)


class AppShellHeaderTests(unittest.TestCase):
    def test_app_shell_revalidates_instead_of_no_store(self):
        # no-store yerine no-cache (workers.dev HTML'de ETag yok; kabuk önbelleği sw.js'de, bkz. AppShellSwTests).
        txt = (ROOT / "public" / "_headers").read_text(encoding="utf-8")
        blocks = {}
        cur = None
        for line in txt.splitlines():
            if not line.strip() or line.lstrip().startswith("#"):
                continue
            if not line.startswith((" ", "\t")):
                cur = line.strip(); blocks[cur] = []
            else:
                blocks[cur].append(line.strip())
        for path in ("/", "/index.html"):
            self.assertEqual(blocks[path], ["Cache-Control: no-cache"], path)

    def test_touch_targets_cover_aud4_leftovers(self):
        html = HTML.read_text(encoding="utf-8")
        i = html.index('id="sk-touch-targets"'); css = html[i:html.index("</style>", i)]
        for sel in ("#shBody .search-type-btn{height:44px!important", ".sk-ai-send{min-width:44px", ".scx-pc", ".match-iddaa-tab"):
            self.assertIn(sel, css)


@unittest.skipUnless(shutil.which("node"), "node gerekli")
class SeasonNoteTests(unittest.TestCase):
    """2022/23 Süper Lig: PitchAPI 34 maç 82 p (Galatasaray), resmî tablo 36 maç 88 p (3-0 hükmen maçlar)."""
    @classmethod
    def setUpClass(cls):
        cls.r = run_node("season_note.mjs", WORKER)

    def test_only_2022_super_lig_is_annotated(self):
        self.assertEqual(self.r["historyNotes"], [2022])
        self.assertIn("3-0 hükmen", self.r["st2022"])
        self.assertEqual(self.r["st2023"], "")
        self.assertEqual(self.r["eng2022"], "")

    def test_client_renders_notes(self):
        html = HTML.read_text(encoding="utf-8")
        self.assertIn("tableNotice:data.notice||''", html)
        self.assertIn("my.stNotice=j.notice||''", html)
        self.assertIn("rows.map(row=>row&&row.note)", html)


class CompareTeamLeagueTests(unittest.TestCase):
    def test_team_without_league_is_not_looked_up_in_super_lig(self):
        # FC Tiamo Hirakata (Japonya) karşılaştırmada code=tur.1 ile aranıyordu (3 boşa istek, ~3,5 sn).
        html = HTML.read_text(encoding="utf-8")
        i = html.index("const fetchCompareItem=async(type,item,season,code)=>{")
        body = html[i:html.index("const renderMultiComparison=", i)]
        code_lines = [ln for ln in body.splitlines() if not ln.strip().startswith("//")]
        self.assertNotIn("'tur.1'", "\n".join(code_lines))
        self.assertIn("if(!teamCode)return compareTeamMetrics({},item);", body)
        self.assertIn("code:cur.code||''};", html)



@unittest.skipUnless(has_playwright(), "playwright gerekli")
class AppShellSwTests(unittest.TestCase):
    """workers.dev HTML'de ETag vermediği için index.html (~455 KB br) her açılışta yeniden iniyordu."""
    @classmethod
    def setUpClass(cls):
        cls.r = run_node("app_shell_sw.cjs", playwright=True)

    def test_shell_cached_after_first_open(self):
        self.assertFalse(self.r.get("error"))
        self.assertTrue(self.r["controlled"])
        self.assertEqual(self.r["stored"], "sha-1")

    def test_same_release_does_not_download_shell(self):
        self.assertEqual(self.r["sameVersion"], {"text": "v1", "shellDownloads": 0, "versionChecks": 1})
        self.assertEqual(self.r["deepLink"], {"text": "v1", "shellDownloads": 0, "url": "?m=123"})

    def test_new_release_is_shown_immediately_and_cached(self):
        self.assertEqual(self.r["newRelease"], {"text": "v2", "shellDownloads": 1})
        self.assertEqual(self.r["storedAfter"], "sha-2")
        self.assertEqual(self.r["afterRelease"], {"text": "v2", "shellDownloads": 0})

    def test_offline_opens_cached_shell_and_api_untouched(self):
        self.assertEqual(self.r["offline"], {"text": "v2"})
        self.assertTrue(self.r["apiThroughNetwork"])

    def test_app_registers_service_worker_after_load(self):
        html = HTML.read_text(encoding="utf-8")
        i = html.index('<script id="sk-shell-sw">')
        block = html[i:html.index("</script>", i)]
        self.assertIn("navigator.serviceWorker.register('/sw.js')", block)
        self.assertIn("addEventListener('load'", block)


if __name__ == "__main__":
    unittest.main()
