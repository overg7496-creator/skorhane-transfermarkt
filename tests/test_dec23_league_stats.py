"""Madde 9 (23 Ara): lig İstatistikler ve En İyi Oyuncular sekmeleri tek yanıttan çizilir. Gerçek yanıt örnekleri tarayıcıda denenir
(sunucu hesabı: test_dec22_store.py ve test_dec23_league_book.py)."""
import json
import os
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HTML = ROOT / "public" / "index.html"
FEATURED = ["rating", "goals", "assists", "goalContributions", "xg", "keypasses", "shotsOnTarget", "dribbles", "tacklesInterceptions", "cleanSheets", "saves", "yellow"]


@unittest.skipUnless(shutil.which("node"), "node gerekli")
class LeagueStatsScreenTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        env = dict(os.environ)
        env.setdefault("NODE_PATH", subprocess.run(["npm", "root", "-g"], capture_output=True, text=True).stdout.strip())
        p = subprocess.run(["node", str(ROOT / "tests/js/league_stats_ui.js"), str(HTML), str(ROOT / "tests/fixtures/league_stats.json.gz")], capture_output=True, text=True, timeout=240, env=env)
        if p.returncode:
            raise AssertionError(p.stderr[-3000:])
        o = json.loads(p.stdout.strip().splitlines()[-1])
        cls.sizes, cls.s = o["sizes"], o["states"]

    def test_clean_on_every_phone_size(self):
        self.assertEqual([(r["w"], r["theme"]) for r in self.sizes], [(360, "dark"), (390, "light"), (412, "dark"), (430, "light")])
        for r in self.sizes:
            self.assertEqual((r["errors"], r["bad"]), ([], []), r["w"])   # taşma, bozuk metin, 44 px'ten küçük düğme, küçük ya da kesik yazı yok

    def test_statistics_are_requested_with_the_league_not_with_the_tab(self):
        for r in self.sizes:
            self.assertEqual(r["early"], [1, "ozet"])                 # sekme açılmadan istendi
            self.assertEqual(r["tab"][0], 12)                         # sekme dokunuşuyla aynı işlemde çizilir, ağ beklenmez (yerelde 30–50 ms)
            self.assertEqual(r["again"], 0)                           # liste, oyuncu ve geri dönüş yeni istek üretmez

    def test_values_come_from_the_answer(self):
        for r in self.sizes:
            self.assertEqual(r["cards"], FEATURED)
            self.assertEqual(r["goals"], [["Gift Orban", "p_1AHSpF", "16"], ["Dušan Vlahović", "p_0M0VTT", "15"], ["Mohamed Salah", "p_1reWwN", "11"], ["Mason Greenwood", "p_2ASvp8", "10"], ["Adrian Benedyczak", "p_0rggHl", "9"]])
            self.assertIn("Victor Osimhen Galatasaray 8 maç · 555 dk 8,24", r["rating"])
            self.assertEqual(r["p90"], ["Gol Gol / 90 dk", "1,46", "8,24"])      # puan 90 dakikaya bölünmez
            self.assertIn("144 biten maç.", r["foot"])
            self.assertIn("Kaynak: PitchAPI.", r["foot"])
            self.assertEqual(r["groups"], [["one", 12], ["genel", 4], ["hucum", 16], ["kurma", 11], ["surme", 5], ["savunma", 12], ["kaleci", 5], ["disiplin", 3]])
            self.assertEqual(r["podium"], [["goals", "assists", "goalContributions", "rating", "cleanSheets"], ["Gift Orban 16", "Dušan Vlahović 15", "Mohamed Salah 11"]])

    def test_team_mode(self):
        for r in self.sizes:
            self.assertEqual(r["team"][0], ["points_pm", "goals", "conceded", "possession", "xg_pm", "shots_pm", "clean_sheets", "run_unbeaten"])
            self.assertEqual(r["team"][1], "2,98 Maç başı gol 2,84 Maç başı xG %49 Karşılıklı gol %59 2,5 gol üstü 3,95 Sarı kart 0,15 Kırmızı kart 9,4 Korner 26,0 Faul")
            self.assertEqual(r["team"][2], "Ev sahibi %46 Beraberlik %19 Konuk %35")  # toplam 100
            self.assertEqual(r["team"][3], "GAL 1 Galatasaray 16 maç 2,44")   # arması açılmayan kulübün yerinde baş harfleri
            self.assertEqual(r["teamRows"], [17, 4])                  # "Tümünü gör" açar, aynı dokunuş takım profilini açmaz; "Daha az göster" kapatır
            self.assertEqual(r["teamGroups"], [["one", 8], ["sonuc", 13], ["hucum", 13], ["kurma", 6], ["savunma", 15], ["disiplin", 3], ["egilim", 2]])
            self.assertEqual(r["series"], ["Süren galibiyet serisi", "En uzun galibiyet serisi", "Süren yenilmezlik serisi", "En uzun yenilmezlik serisi"])
            self.assertEqual(r["rec"], [["BUTTON", "p:m_1xtgsw", "En farklı skor · 20 Eyl Fenerbahçe 8 - 0 Eyüpspor"], ["BUTTON", "p:m_2BctrW", "En gollü maç · 31 Ağu Beşiktaş 6 - 2 Çorum FK"]])
            self.assertEqual(r["match"], ["match", ["league", "istat", "team"]])      # rekor satırı maçı açar, geri tuşu aynı görünüme döner

    def test_full_list(self):
        base = "/pitch-scout?season=2026&metric="
        for r in self.sizes:
            self.assertEqual(r["instant"], ["lslist", 10, "Asist"])   # ilk on kişi beklemeden
            self.assertEqual(r["list"], [50, base + "assists&codes=tur.1&limit=50"])
            self.assertEqual(r["more"], [100, base + "assists&codes=tur.1&limit=50&offset=50"])
            self.assertEqual(r["pos"], [12, base + "assists&codes=tur.1&pos=GK&limit=50"])
            self.assertEqual(r["metric"], ["Gol", base + "goals&per=p90&codes=tur.1&limit=50", "1,46"])
            self.assertEqual(r["player"][0][0], "player")
            self.assertTrue(r["player"][0][1].startswith("p_"))
            self.assertEqual(r["player"][1], ["lslist", 50])
            self.assertEqual(r["back"], ["league", "liderler", True, True])           # aynı sekme, aynı kaydırma

    def test_filling_league_updates_itself_and_stops(self):
        f = self.s["fill"]
        self.assertIn("%43 hazır", f[0])
        self.assertEqual(f[1:], [True, 1, True, 2, False, 3, 3])      # sıralama görünür; 20 sn'de bir sorulur; dolunca uyarı kalkar, istek durur

    def test_source_error_is_retried_then_waits_for_the_user(self):
        self.assertEqual(self.s["err"], [True, True, True, True, True, False])
        self.assertEqual(self.s["kept"], [True, False])               # bağlantı yokken telefonda saklanan son yanıt çizilir
        self.assertEqual(self.s["errors"], [])

    def test_scope_is_written_when_play_offs_are_included(self):
        cards, foot = self.s["mex"]
        self.assertEqual(cards, [["goals", True], ["assists", True], ["goalContributions", True], ["rating", False], ["cleanSheets", False]])
        self.assertIn("167 biten maç (Apertura 153, eleme turları 14).", foot)

    def test_only_published_statistics_are_shown(self):
        cards, chips, per, foot, lst, asked = self.s["espn"]
        self.assertEqual((cards, chips, per), (["goals", "assists"], False, False))  # yalnız gol ve asist yayımlayan kaynak
        self.assertIn("267 biten maç.", foot)
        self.assertIn("Kaynak: ESPN.", foot)
        self.assertEqual((lst, asked), ([50, False], 0))
        self.assertEqual(self.s["past"], ["En uzun galibiyet serisi", "En uzun yenilmezlik serisi"])  # biten sezonda "süren seri" olmaz
        # Oyuncu verisi olmayan kupa: boş "Oyuncu" bölümü yerine biten maçlardan takım sıralaması; kupada maç başı puan anlamsızdır, gösterilmez.
        self.assertEqual(self.s["cup"], [False, ["goals", "conceded", "clean_sheets"], "TA\n1\nTakım A\n2 maç\n5", "Kupa ortalamaları\n3 maç"])
        self.assertIn("maclar", self.s["empty"])                       # hiç maçı oynanmamış sezon: karşılığı olmayan sekmeler çizilmez
        self.assertFalse({"istat", "liderler"} & set(self.s["empty"]))

    def test_old_serial_requests_are_gone(self):
        h = HTML.read_text(encoding="utf-8")
        for name in ("loadPitchLeaders", "loadPitchStatLeaders", "loadLeagueTeamTable", "mergePitchMetricBatch", "'/tm-league-data?", "'/pitch-stat-leaders?", "'/pitch-league-team-table?"):
            self.assertNotIn(name, h)


if __name__ == "__main__":
    unittest.main()
