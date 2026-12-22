"""22 Aralık 2026 · Madde 10: liglerin eski sezonları (Wikipedia sezon sayfaları + ESPN/PitchAPI tarihleri).

Kök nedenler: eski sezonun gol kralları yalnız bugünkü oyuncuların tablosundan geliyordu (LaLiga 2015/16'da Suárez 40 yerine Aspas 14),
ESPN Süper Lig 2010/11 tablosunda herkese 0 puan veriyordu, fikstür 2022 öncesinde hiç yoktu.
"""
import json
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def run(script, *args):
    r = subprocess.run(["node", str(ROOT / "tests/js" / script), *args], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr[-3000:]
    return json.loads(r.stdout.strip().splitlines()[-1])


class SeasonArchiveTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.o = run("season_archive.mjs", str(ROOT / "SkorHane-Worker.js"))

    def test_table_matches_page_with_deduction(self):
        s = self.o["s25"]
        self.assertEqual([[r[0], r[1], r[2], r[3]] for r in s["rows"]], s["expected"])
        self.assertEqual([r[4] for r in s["rows"] if r[0] == "Fenerbahçe"], [-3])
        self.assertEqual(s["rows"][0][5:], ["Şampiyonlar Ligi grup aşaması", "C"])
        self.assertEqual(s["rows"][-1][5], "Küme düşme")
        self.assertEqual(s["chk"], [[6, 0, 0]])                       # tablo ile sonuç çizelgesi birbirini tutuyor

    def test_matches_keep_scores_and_get_dates_and_ids(self):
        s = self.o["s25"]
        self.assertEqual((s["m"], s["dated"], s["pitchIds"], s["crests"], s["scores"]), (30, 30, 30, 6, True))
        self.assertEqual(self.o["s15"], {"m": 30, "dated": 30, "ids": 30, "crest": 6})   # 2022 öncesi: tarih ve kimlik ESPN'den

    def test_scorers_and_awards_come_from_the_season_page(self):
        s = self.o["s25"]
        self.assertEqual(s["lead"], [["Mário Jardel", "BRA", "Galatasaray", 22], ["Serhat Akın", "TUR", "Fenerbahçe", 18], ["Ahmet Dursun", "TUR", "Beşiktaş", 18]])
        self.assertEqual(s["aw"][0], ["Sezonun Oyuncusu", "Mário Jardel", "Galatasaray"])
        self.assertEqual(self.o["awards"], ["Sezonun Oyuncusu", "Sezonun Yardımcı Hakemi", "Sezonun Çıkış Yapan Teknik Direktörü", "Altın Eldiven", "Gol Kralı", "", "Sezonun Teknik Direktörü"])

    def test_zero_point_table_is_never_shown(self):
        self.assertEqual((self.o["s24"]["tables"], self.o["s24"]["m"]), (0, 30))
        self.assertEqual(self.o["s22"][1:3], [0, 0])
        self.assertFalse(self.o["old"]["zero"])

    def test_playoffs_are_removed_when_page_has_no_results_grid(self):
        self.assertEqual(self.o["s23"], {"m": 30, "msrc": "ESPN", "chk": [[6, 0, 0]], "dated": 30})

    def test_unrelated_redirect_is_not_a_season(self):
        self.assertNotIn(2009, self.o["list"]["years"])
        self.assertEqual(self.o["s09"], [200, None])
        self.assertEqual(self.o["bad"], [200, None])

    def test_filling_is_slow_and_stops_on_429(self):
        self.assertLessEqual(self.o["maxWikiPerStep"], 3)              # dakikada en çok üç Wikipedia isteği
        self.assertLessEqual(self.o["maxTitles"], 30)
        self.assertIn("429", self.o["limited"]["chain"])
        self.assertEqual((self.o["paused"]["chain"], self.o["wikiWhilePaused"]), ("bekliyor", 1))
        self.assertEqual(self.o["ranges"], 0)                          # ESPN tarih aralığını reddediyor

    def test_season_list_and_history(self):
        self.assertEqual(self.o["first"], [200, 0, False, 1958, 2025])  # dolmadan önce hangi yılların geleceğini söyler
        self.assertTrue(self.o["list"]["done"])
        self.assertEqual(self.o["list"]["years"], list(range(2025, 2009, -1)))
        self.assertEqual(self.o["old"]["hist"], [True, 16, "Galatasaray", {"name": "Mário Jardel", "goals": 22}])

    def test_old_routes_use_the_archive(self):
        self.assertEqual((self.o["old"]["fx"], self.o["old"]["lg"]), (30, [1, 30]))
        self.assertEqual(self.o["old"]["tm"][0], "archive")

    def test_empty_page_does_not_erase_a_full_record(self):
        self.assertEqual(self.o["keep"], 30)

    def test_champion_field_shapes(self):
        c = self.o["champs"]
        self.assertEqual([x[0] for x in c[0]], ["Torneo Inicial", "Torneo Final", "Süper Final"])
        self.assertEqual([x[0] for x in c[1]], ["Metropolitano", "Nacional"])
        self.assertEqual([x[0] for x in c[2]], ["AFA", "AAmF"])
        self.assertEqual(c[3], [["", "Fenerbahçe", 18]])

    def test_match_written_twice_by_the_source_is_one_match(self):
        u = self.o["uniq"]
        self.assertEqual(u["provisional"], "g1 g2 g3 g4 g5 g6 g7 k")   # haftanın geçici saati değil, kesinleşen saat kalır
        self.assertEqual(u["postponed"], "y z")                         # ertelenen kayıt, oynanan maç varsa düşer
        self.assertEqual(u["fourRound"], "e q r w")                     # dört devreli ligin gerçek tekrarları korunur
        self.assertEqual(u["waiting"], "m n")                           # yeni tarihi olmayan ertelenmiş maç kalır


class SeasonScreenTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.o = run("season_client.mjs", str(ROOT / "public/index.html"))

    def test_home_away_form_equal_hand_calculation(self):
        self.assertTrue(self.o["ready"] and self.o["general"] and self.o["form"])
        for k in ("h", "hSorted", "a", "aSorted"):
            self.assertTrue(self.o["split"][k], k)
        self.assertNotEqual(self.o["split"]["hOrder"], self.o["split"]["aOrder"])

    def test_views_stay_closed_when_results_do_not_fit(self):
        self.assertIsNone(self.o["wrong"])
        self.assertTrue(self.o["undatedForm"])

    def test_match_weeks(self):
        self.assertEqual(self.o["weeks"], [True, 10, "1111111111"])
        self.assertEqual(self.o["postponed"], [True, 10, "1111111111"])  # ertelenen maç kendi haftasında kalır
        self.assertEqual(self.o["undated"], [True, 10, "1111111111"])
        self.assertFalse(self.o["partial"])                              # hafta numarası uydurulmaz

    def test_history_list(self):
        h = self.o["history"]
        self.assertEqual((h["rows"], h["more"], h["vacant"], h["bad"]), (20, True, True, False))
        self.assertEqual(h["top"], ["Galatasaray 16", "Fenerbahçe 7"])
        self.assertEqual(h["eras"], ["2020'ler", "2010'lar", "2000'ler"])
        self.assertEqual(self.o["past"], [True, False])


if __name__ == "__main__":
    unittest.main()
