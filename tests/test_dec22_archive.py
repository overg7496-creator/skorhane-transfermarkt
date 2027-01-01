"""22 Aralık 2026 · Madde 10: liglerin eski sezonları (Wikipedia sezon sayfaları + ESPN/PitchAPI tarihleri).

Kök nedenler: eski sezonun gol kralları yalnız bugünkü oyuncuların tablosundan geliyordu (LaLiga 2015/16'da Suárez 40 yerine Aspas 14),
ESPN Süper Lig 2010/11 tablosunda herkese 0 puan veriyordu, fikstür 2022 öncesinde hiç yoktu.
"""
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def run(script, *args):
    env = dict(os.environ)
    if script.endswith("_ui.js"):  # Playwright CI'da küresel kurulu
        env["NODE_PATH"] = subprocess.run(["npm", "root", "-g"], capture_output=True, text=True).stdout.strip()
    r = subprocess.run(["node", str(ROOT / "tests/js" / script), *args], capture_output=True, text=True, timeout=120, env=env)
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

    def test_leader_of_the_running_season_is_not_a_champion(self):
        """1 Oca 2027: 45 ligde 2026/27 lideri şampiyon sayılıyor, kulübün şampiyonluk sayısı bir fazla çıkıyordu."""
        r = self.o["run"]
        self.assertEqual(r["leader"][:3], [None, True, False])          # lider var, şampiyon yok; gol krallığı da kesinleşmedi
        self.assertTrue(r["leader"][3])                                 # biten sezon aynen kalır
        self.assertTrue(r["written"][0]); self.assertEqual(r["written"][1:3], [False, True])
        self.assertEqual(r["back"][:2], [None, True])
        self.assertEqual(r["july"][:2], [None, False])                  # sezon bitmeden okunmuş kayıttan şampiyon çıkarılmaz
        self.assertEqual([x for x in r["steps"] if x.startswith("biten sezon")], ["biten sezon tur.1"])   # bir kez yeniden okunur
        self.assertEqual(r["after"][0], r["written"][0])

    def test_champions_of_seasons_already_read_are_used_while_the_archive_fills(self):
        h = self.o["half"]
        self.assertEqual((h["archive"], h["filling"]), (False, True))
        self.assertGreater(len(h["rows"]), 2)
        self.assertEqual({r[2] for r in h["rows"]}, {"Wikipedia"})
        self.assertEqual(h["rows"][0][:2], ["2025/26", "Galatasaray"])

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

    def test_women_and_men_clubs_with_the_same_name_are_kept_apart(self):
        self.assertEqual(self.o["ledger"], ["eng", "eng.w", "usa", "usa.w", "ksa.w", "ksa"])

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


class SeasonBrowserTests(unittest.TestCase):
    """Masaüstü Chromium'da dokunmatik benzetim; gerçek Android cihaz değildir."""

    @classmethod
    def setUpClass(cls):
        sample = run("season_archive.mjs", str(ROOT / "SkorHane-Worker.js"))["sample"]
        with tempfile.TemporaryDirectory() as d:
            f = os.path.join(d, "ornek.json")
            Path(f).write_text(json.dumps(sample), encoding="utf-8")
            cls.o = run("season_ui.js", str(ROOT / "public/index.html"), f)

    def test_all_widths_and_themes(self):
        self.assertEqual([(r["w"], r["theme"]) for r in self.o], [(360, "dark"), (390, "light"), (412, "dark"), (430, "light")])
        for r in self.o:
            self.assertEqual((r["errors"], r["bad"]), ([], []), r["w"])
            self.assertEqual(r["tabs"], ["Özet", "Maçlar", "Puan Durumu", "İstatistikler", "En İyi Oyuncular", "Tarihçe"])
            self.assertEqual(r["seasonReqs"], ["/season-archive"])    # sezonun tamamı tek istekle açılır
            self.assertIn("Kaynak: Wikipedia", r["overview"])
            self.assertEqual((r["history"], r["opened"], r["openReqs"]), (16, [2012, "ozet"], 1))
            self.assertTrue(r["playerTab"])

    def test_standings_views_differ_and_sum_up(self):
        for r in self.o:
            cells = {k: [x.split("|") for x in r[k]] for k in ("general", "h", "a", "f")}
            self.assertEqual([len(v) for v in cells.values()], [6, 6, 6, 6])
            total = {c[1]: int(c[2]) for c in cells["general"]}
            for c in cells["h"]:
                away = next(x for x in cells["a"] if x[1] == c[1])
                self.assertEqual(int(c[2]) + int(away[2]), total[c[1]])
            self.assertTrue(all(len(c[2].split()) == 5 for c in cells["f"]))

    def test_matches_open_on_the_last_week(self):
        for r in self.o:
            self.assertTrue(r["week"][0].startswith("10. Hafta"), r["week"])
            self.assertEqual(r["week"][1:], [11, 3])
            self.assertEqual(r["leaders"][0], "1 Mário Jardel Galatasaray 22")


if __name__ == "__main__":
    unittest.main()
