"""22 Aralık 2026 · Madde 10 ve 16: takımların eski sezonları ve Transferler sekmesi (Wikipedia sezon sayfaları, iki dil + Wikidata dizini).

Kök nedenler: /team eski sezonda yalnız TheSportsDB'nin birkaç maçını veriyor, /roster 404 dönüyordu; transfer listesi hiç yoktu.
"""
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FILES = "https://upload.wikimedia.org/wikipedia/commons/thumb/"


def run(script, *args):
    env = dict(os.environ)
    if script.endswith("_ui.js"):  # Playwright CI'da küresel kurulu
        env["NODE_PATH"] = subprocess.run(["npm", "root", "-g"], capture_output=True, text=True).stdout.strip()
    r = subprocess.run(["node", str(ROOT / "tests/js" / script), *args], capture_output=True, text=True, timeout=120, env=env)
    assert r.returncode == 0, r.stderr[-3000:]
    return json.loads(r.stdout.strip().splitlines()[-1])


class TeamSeasonTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.o = run("team_season_archive.mjs", str(ROOT / "SkorHane-Worker.js"))

    def test_league_matches_match_the_results_grid_and_keep_page_details(self):
        t, names = self.o["tra"], {"GAL": "Galatasaray", "FEN": "Fenerbahçe", "ANK": "Ankaragücü"}
        expected = sorted([names[a if h == "TRA" else h], int(h == "TRA"), x if h == "TRA" else y, y if h == "TRA" else x] for h, a, x, y in t["expect"])
        league = [m for m in t["m"] if m[5] == "L"]
        self.assertEqual(sorted([m[2], m[1], m[3], m[4]] for m in league), expected)
        self.assertEqual(t["jn"], [6, 6])                                  # sayfadaki altı lig maçının altısı da arşivdeki maçla birleşti
        self.assertTrue(all(m[0] and m[6].endswith(". hafta") for m in league))
        self.assertEqual([t["label"], t["lt"], t["ct"], t["years"]], ["2010/11", "Süper Lig", "Türkiye", 17])

    def test_table_row_equals_hand_calculation(self):
        rank = [r[0] for r in self.o["tra"]["row"]].index("TRA") + 1
        self.assertEqual((self.o["tra"]["lg"][0][1], self.o["tra"]["lg"][0][9]), (rank, dict(self.o["tra"]["row"])["TRA"]))

    def test_cups_friendlies_and_second_language_are_not_duplicated(self):
        rest = [m for m in self.o["tra"]["m"] if m[5] != "L"]
        self.assertEqual([[m[2], m[3], m[4], m[5], m[6]] for m in rest], [["Red Bull Salzburg", 1, 0, "Hazırlık maçları", ""], ["Boluspor", 3, 1, "Hazırlık maçları", ""], ["Ankaragücü", 2, 2, "Türkiye Kupası", "Grup aşaması"]])
        self.assertEqual(self.o["tra"]["src"], ["2010–11 Süper Lig", "2010–11 Trabzonspor season", "Trabzonspor 2010-11 sezonu"])

    def test_scorers_are_counted_from_fully_written_matches(self):
        t = self.o["tra"]
        self.assertEqual(t["sk"], "maç")
        self.assertEqual(sum(r[3] for r in t["sc"]), t["gol"])             # hazırlık maçı golleri sayılmaz
        self.assertEqual(sum(r[2] for r in t["sc"]), t["gol"] + 2)         # + iki kupa golü
        self.assertEqual(self.o["score"]["ok"]["k"], "maç")
        self.assertEqual(self.o["score"]["clash"], {"k": "künye", "r": [["Ronaldo", "", 42, None]]})

    def test_transfers_follow_the_page_and_never_guess_a_fee(self):
        rows = {r[1]: r for r in self.o["tra"]["tr"]}
        self.assertEqual(rows["Onur Kıvrak"][:10], [1, "Onur Kıvrak", "", "KL", "Karşıyaka", "Karşıyaka S.K.", "2010-07-01", "b", 1250000, "€"])
        self.assertEqual(rows["Serkan Balcı"][7:9], ["", 0])               # bedel yazılmamış → "Bedel açıklanmadı"
        self.assertEqual([rows["Jajá"][7], rows["Arkadiusz Głowacki"][7], rows["Gökdeniz Karadeniz"][7]], ["k", "s", "d"])
        self.assertEqual(rows["Gökdeniz Karadeniz"][0], 0)                 # giden
        self.assertEqual(rows["Arkadiusz Głowacki"][6], "")                # sezonun dışındaki (yanlış yazılmış) yıl gösterilmez
        self.assertEqual(self.o["moved"], ["", "2016-08-30", "2016-01-10", "2015-12-20", ""])
        self.assertEqual(self.o["fee"], [["b", 1250000, "€"], ["b", 200000, "€"], ["b", 3500000, "£"], ["s", 0, ""], ["k", 0, ""], ["d", 0, ""], ["u", 0, ""], ["", 0, ""], ["b", 1500000, "€"], ["a", 0, ""], ["k", 2000000, "€"]])

    def test_wrong_page_other_sport_and_womens_team_are_refused(self):
        self.assertEqual((self.o["fen"]["found"], self.o["fen"]["tr"], self.o["fen"]["m"], self.o["fen"]["src"]), (True, None, 6, ["2010–11 Süper Lig"]))
        self.assertEqual(self.o["gal"], [])                                # yalnız kadın futbol ve voleybol sayfası var
        self.assertEqual(self.o["tra"]["pages"], [2010])                   # basketbol sezonu dizine girmedi
        self.assertFalse(self.o["none"]["found"] or self.o["bad"]["found"] or self.o["future"]["found"])

    def test_relegated_club_keeps_its_history_across_leagues(self):
        years = self.o["ank"]["years"]
        self.assertEqual([[y, c] for y, c, _ in years if y in (2011, 2012)], [[2012, "tur.2"], [2011, "tur.1"]])
        self.assertEqual((len(years), self.o["ank"]["cn"]), (17, {"tur.1": "Süper Lig", "tur.2": "TFF 1. Lig"}))
        self.assertEqual((self.o["down"]["code"], self.o["down"]["lt"], self.o["down"]["m"]), ("tur.2", "TFF 1. Lig", 6))

    def test_crests_are_not_mixed_between_clubs(self):
        self.assertEqual(self.o["tra"]["e"], "e997")
        self.assertRegex(self.o["tra"]["m"][-1][7], r"^e2d6f896[0-9a-f]{56}$")   # "e2…" ile başlayan dosya adı ESPN kimliği sanılmaz
        self.assertEqual(self.o["same"], [False, False, True, False])

    def test_squad_figures_are_used_only_when_consistent(self):
        s, none = self.o["squad"], [[None, None]] * 3
        self.assertEqual((s["ok"], s["abandoned"], s["career"], s["sure"][0]), ([[30, 15], [28, 8], [20, 5]], none, none, [30, 15]))
        self.assertEqual(self.o["nation"], ["Türkiye", "Hırvatistan", "Brezilya", "", "İspanya"])

    def test_old_league_names_and_rounds_are_turkish(self):
        self.assertEqual(self.o["lt"], ["Millî Lig", "Türkiye 1. Ligi", "First Division", "Second Division", "Premier Lig", "Premier Division"])
        self.assertEqual(self.o["round"], ["Çeyrek final · 1. maç", "Son 16", "H Grubu", "7. hafta", "2. eleme turu", "", "5. hafta", "Yarı final · 2. maç"])

    def test_pages_are_read_once_and_index_is_asked_once(self):
        self.assertEqual((self.o["reread"], self.o["index"]), (0, 1))
        self.assertEqual(self.o["faces"]["Burak Yılmaz"], ["Burak Y.jpg", "1985-07-15"])


class TeamSeasonScreenTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "s.json"
            f.write_text(json.dumps(run("team_season_archive.mjs", str(ROOT / "SkorHane-Worker.js"))["sample"]), encoding="utf-8")
            cls.o = run("team_season_ui.js", str(ROOT / "public/index.html"), str(f))
        cls.runs = cls.o["runs"]

    def test_no_errors_overflow_or_small_buttons(self):
        self.assertEqual([(r["w"], r["errors"], r["bad"]) for r in self.runs], [(w, [], []) for w in (360, 390, 412, 430)])

    def test_transfers_tab_shows_counts_and_rows(self):
        for r in self.runs:
            self.assertIn("Transferler", r["tabsNow"])
            self.assertEqual([s[:2] for s in r["now"]["sums"]], [["Gelen", "4"], ["Giden", "1"]])
            green, red = ([int(v) for v in s[2][4:-1].split(",")] for s in r["now"]["sums"])
            self.assertTrue(green[1] > green[0] and red[0] > red[1])      # gelen yeşil, giden kırmızı
            self.assertEqual(len(r["now"]["rows"]), 4)
            self.assertIn("SB Serkan Balcı Orta Saha Fenerbahçe Bedel açıklanmadı 5 Oca 2011", r["now"]["rows"])
            self.assertEqual(r["nowOut"]["rows"], ["GK Gökdeniz Karadeniz Orta Saha Rubin Kazan Kiralıktan dönüş 10 Tem 2010"])

    def test_past_season_opens_with_one_request(self):
        for r in self.runs:
            self.assertEqual(len(r["seasonReqs"]), 1)
            self.assertEqual(r["seasons"], [18, "2026/27", "2009/10"])
            self.assertEqual(r["tabs"], ["Özet", "Maçlar", "Puan Durumu", "İstatistikler", "En İyi Oyuncular", "Kadro", "Transferler", "Başarılar"])
            self.assertIn("4. sırada tamamladı", r["overview"])
            self.assertEqual(r["histNow"], 17)

    def test_matches_table_and_leaders(self):
        for r in self.runs:
            self.assertEqual((len(r["matches"]), r["chips"], r["cup"]), (7, ["Resmî maçlar", "Süper Lig 6", "Türkiye Kupası 1", "Hazırlık maçları 2"], 1))
            self.assertEqual([x.split("|")[1] for x in r["table"]], ["Galatasaray", "MKE Ankaragücü", "Fenerbahçe", "Trabzonspor"])
            self.assertEqual([x.endswith("*") for x in r["table"]], [False, False, False, True])
            self.assertEqual(r["leaders"][0], "1 Burak Yılmaz Ligde 4 gol 4")
            self.assertIn("Burak Yılmaz Türkiye · 24 yaş 4 gol 17", r["squad"])

    def test_photos_use_the_direct_address_and_are_credited(self):
        self.assertTrue(self.o["thumb"].startswith(FILES))
        for r in self.runs:
            self.assertIn(self.o["thumb"], r["faces"])                     # Special:FilePath (üç istek) yerine tek istek
            self.assertFalse([u for u in r["imgs"] if "Special:FilePath" in u])
            self.assertEqual(r["credit"], "Fotoğraf: Wikimedia Commons (Burak Yılmaz, Umut Bulut)")

    def test_failure_and_missing_season_are_told_apart(self):
        for r in self.runs:
            self.assertEqual(r["fail"], ["err", "Sezon şu anda alınamadı.\nTekrar dene"])
            self.assertIn("Bu takımın 2015/16 sezonu kaynaklarda bulunamadı.", r["none"])


if __name__ == "__main__":
    unittest.main()
