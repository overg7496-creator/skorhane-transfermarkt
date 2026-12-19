"""19 Aralık 2026 kalan işler: Madde 47 (basketbol profilleri), Madde 11 (arama), Madde 31 (API-Football kullanım azaltma).
Ağ sahte; tarayıcı testleri masaüstü Chromium'da 360/430 px (gerçek Android cihaz testi değildir)."""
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
class BasketballProfileWorkerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r = node_json("basketball_profiles.mjs", WORKER, playwright=False)

    def test_sponsor_named_team_matches_verified_record(self):
        g = self.r["gs"]
        self.assertTrue(g["ok"])
        self.assertEqual(g["qid"], "Q100")
        self.assertEqual((g["venue"], g["coach"], g["founded"], g["city"]), ("Sinan Erdem Dome", "Yakup Sekizkök", "1911", "İstanbul"))
        self.assertEqual(g["honours"], [["Turkish Super League", 5]])
        self.assertEqual(g["squad"], 2)

    def test_no_wrong_team(self):
        self.assertFalse(self.r["wrongCountry"])
        self.assertEqual(self.r["ambiguous"], {"ok": False, "msg": True})
        self.assertFalse(self.r["women"])
        self.assertFalse(self.r["noCountry"])
        # Galatasaray MCT Technic, Anadolu Efes, Bayern Munchen/Munich eşleşir; yalnız şehir adı (Madrid) Real Madrid'e bağlanmaz.
        self.assertEqual(self.r["score"], [101, 102, 102, 0, 101, 102])

    def test_player_identity(self):
        self.assertEqual(self.r["p1"]["qid"], "Q200")
        self.assertEqual(self.r["p1"]["by"], "club")
        self.assertEqual(self.r["p1"]["clubs"], [["Old Club", "2019", "2024"], ["Galatasaray Basketbol", "2024", ""]])
        self.assertEqual(self.r["p1"]["awards"], [["EuroLeague MVP", ["2023"]]])
        self.assertEqual(self.r["p2"], {"ok": True, "qid": "Q201", "by": "country+height"})
        self.assertFalse(self.r["p3"])
        self.assertFalse(self.r["p4"])
        self.assertEqual(self.r["pj"], {"ok": True, "qid": "Q210"})
        self.assertFalse(self.r["notBasketball"])
        self.assertEqual([x[0] for x in self.r["search"]], ["Q200", "Q201"])

    def test_match_detail_quarters(self):
        m = self.r["match"]
        self.assertTrue(m["ok"])
        self.assertEqual(m["periods"], ["Q1:22-23", "Q2:18-13", "Q3:14-23", "Q4:26-19"])
        self.assertEqual(m["score"], [80, 78])
        self.assertEqual(m["status"], "FT")
        self.assertFalse(self.r["otherMatch"])
        self.assertTrue(self.r["ssCalls"])
        self.assertTrue(self.r["noAF"])


@unittest.skipUnless(shutil.which("node"), "node gerekli")
class BasketballAndSearchUiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r = node_json("basketball_ui.js", HTML)

    def test_both_widths(self):
        for w in ("w360", "w430"):
            r = self.r[w]
            self.assertEqual(r["errors"], [], w)
            self.assertEqual(r["teamKind"], "bbteam")
            self.assertIn("slug=galatasaray-sk", r["teamCall"])
            self.assertIn("Salon Sinan Erdem Dome", r["teamBio"])
            self.assertEqual(r["honours"][0].split(" 1968")[0], "Turkish Super League 5")
            self.assertEqual(r["playerKind"], "bbplayer")
            self.assertIn("teamQid=Q100", r["playerCall"])
            self.assertTrue(r["verified"])
            self.assertEqual(r["matchKind"], "bbmatch")
            self.assertEqual(r["quarters"], ["", "1. Ç", "2. Ç", "3. Ç", "4. Ç", "T"])
            self.assertEqual(r["qRow"][1:], ["22", "18", "14", "26", "80"])
            self.assertIn("bulunamadı", r["unmatchedMsg"])
            for k in ("teamOverflow", "squadOverflow", "matchOverflow", "pageOverflow"):
                self.assertFalse(r[k], (w, k))

    def test_search_all_basketball_and_recent(self):
        r = self.r["w360"]
        self.assertEqual(r["defaultType"], "all")
        self.assertTrue(r["chipsOneRow"])
        self.assertEqual(r["allSections"], ["FUTBOLCULAR", "TAKIMLAR"])
        self.assertEqual(r["bbRows"], ["John Smith Galatasaray Basketbol · ABD · 1995 doğumlu ›"])
        self.assertEqual(r["searchCall"], "/bb-player?qid=Q200")
        self.assertEqual(r["recent"], ["John Smith Basketbolcu"])
        self.assertTrue(r["recentCleared"])


class ApiFootballUsageTests(unittest.TestCase):
    """Madde 31: sakatlık dışı API-Football kullanımları azaltıldı (kaynak düzeyi denetim)."""

    @classmethod
    def setUpClass(cls):
        cls.src = WORKER.read_text(encoding="utf-8")

    def test_floor_and_season_memo(self):
        self.assertIn("AF_OTHER_FLOOR = 60", self.src)
        self.assertIn('if (AF_NOSEASON.years.has(season)) throw', self.src)
        self.assertIn('monRecord("af:" + category', self.src)

    def test_search_does_not_call_api_football(self):
        start = self.src.index("async function searchAll(env, term, type, fast = false) {")
        body = self.src[start:start + 6000]
        self.assertNotIn("apiFootballPlayerSearch(env, term)", body)
        self.assertNotIn("apiFootballTeamSearch(env, term)", body)
        self.assertNotIn("apiFootballLeagueSearch(env, term)", body)
        self.assertIn("!fast && term.length >= 4) jobs.push(run(\"api_football\", () => apiFootballCoachSearch", body)

    def test_league_mode_falls_back_on_turkish_season_error(self):
        self.assertIn("e.seasonBlocked || /date|league|season|sezon|parameter/i", self.src)


if __name__ == "__main__":
    unittest.main()
