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
class LeagueLogosTests(unittest.TestCase):
    """22 Ara: 310 lig kodunun 176'sında amblem adresi ("soccer/500/<kod>.png") 404 veriyordu; artık doğrulanmış sabit tablo."""

    @classmethod
    def setUpClass(cls):
        cls.r = run_node("league_logos.mjs", WORKER)

    def test_static_answer_without_outside_requests(self):
        self.assertEqual((self.r["status"], self.r["pending"], self.r["calls"]), (200, 0, 0))
        self.assertEqual(self.r["cc"], "public, max-age=21600")

    def test_every_league_has_a_checked_crest(self):
        # Amblemi doğrulanamayan 11 yarışma amblemsiz kalır (başka yarışmanın amblemi bağlanmaz).
        self.assertEqual(self.r["missing"], ["campeones.cup", "club.friendly", "concacaf.confederations_playoff", "concacaf.u23", "concacaf.w.gold", "global.arnold.clark_cup",
                                             "global.club_challenge", "global.pinatar_cup", "global.u20.intercontinental_cup", "global.w.finalissima", "nonfifa"])
        self.assertEqual((self.r["logos"], self.r["odd"]), (self.r["leagues"] - 11, []))

    def test_wrong_crests_found_by_eye_are_not_used(self):
        # API-Football'da 698 Lig Kupası'nı, 359 St Patrick's kulübünü, 199 Yunan ligini; ESPN'de 2243 Asya Kupası'nı gösteriyor.
        x = self.r["some"]
        self.assertEqual((x["eng.w.fa"], x["irl.cup"], x["gre.cup"]), tuple("https://flagcdn.com/w40/%s.png" % c for c in ("gb-eng", "ie", "gr")))
        self.assertEqual(x["afc.cup"], "https://a.espncdn.com/i/leaguelogos/soccer/500/2246.png")
        self.assertEqual([x[c].rsplit("/", 1)[1] for c in ("tur.1", "tur.2", "tur.3", "tur.cup", "ger.w.1")], ["203.png", "204.png", "205.png", "206.png", "82.png"])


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
        self.assertEqual(o["Puan Durumu"], "Puan durumu yok Bu takımın oynadığı bir lig ya da grup bulunamadı.")
        self.assertEqual(o["En İyi Oyuncular"], "Oyuncu istatistiği yok Takımın oynadığı yarışmalarda oyuncu istatistiği yayımlanmıyor.")
        self.assertNotIn("yükleniyor", " ".join(o.values()))

    def test_old_routes_fill_the_same_screen_when_the_centre_is_silent(self):
        # 26 Ara: takım ekranı tek yanıtla (/team-screen) dolar; o yanıt yoksa eski uçlar aynı kartları doldurur.
        g = self.r["gs"]
        self.assertFalse(g["wait"])
        for card in ("Sıradaki maç", "Son maçlar", "Puan durumu", "Kulvarlar", "Sezon istatistikleri", "Öne çıkan oyuncular", "Lig geçmişi", "Kadro değeri"):
            self.assertIn(card, g["cards"])
        self.assertEqual(len(g["form"]), 5)
        self.assertEqual(g["comps"][0], "Süper Lig 16 maç · 12G 3B 1M · 38-20 1./ 18")
        self.assertEqual(g["history"][-2:], ["2023/24 38 33 3 2 +66 102 1.", "2022/23 34 26 4 4 +50 82 1."])
        self.assertGreater(len(g["squad"]), 25)
        self.assertEqual((g["Maçlar"], g["İstatistikler"], g["En İyi Oyuncular"], g["Kadro"]), ("", "", "", ""))



class StaticChecks(unittest.TestCase):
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
            self.assertEqual(blocks[path], ["Cache-Control: no-cache", "Access-Control-Allow-Origin: *"], path)  # telefon paketi yeni sayfayı buradan okur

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
        self.assertIn("notice:j.notice||''", html)
        self.assertIn("r.points,0,r.note||'',''])", html)   # "Lig geçmişi" satırı sezon notunu taşır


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
