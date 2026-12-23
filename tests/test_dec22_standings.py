"""22 Aralık 2026 · Madde 15: puan durumunda Genel / İç Saha / Deplasman / Form.

Görünümler ana tabloyla aynı maçlardan hesaplanır. Tablosu yalnız ESPN'den gelen liglerde ESPN'in sonuç listesi tabloyla
örtüşen aşama için kullanılır; örtüşmüyorsa seçenek pasif ve açıklamalı kalır, yanlış tablo gösterilmez.
"""
import json
import os
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def run(script, target):
    env = dict(os.environ)
    if script.endswith("_ui.js"):  # Playwright CI'da küresel kurulu
        env["NODE_PATH"] = subprocess.run(["npm", "root", "-g"], capture_output=True, text=True).stdout.strip()
    r = subprocess.run(["node", str(ROOT / "tests/js" / script), str(target)], capture_output=True, text=True, timeout=180, env=env)
    assert r.returncode == 0, r.stderr[-3000:]
    return json.loads(r.stdout.strip().splitlines()[-1])


class StandingSplitWorkerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.o = run("standing_splits.mjs", ROOT / "SkorHane-Worker.js")

    def test_home_away_and_form_equal_hand_count(self):
        self.assertTrue(self.o["pitch"])                       # 24 maç, 6 takım: her satır maç maç sayılan değerle aynı
        self.assertTrue(self.o["sums"])                        # iç saha + deplasman = ana tablo (maç, puan, atılan, yenilen)
        self.assertTrue(self.o["ids"] and self.o["five"])

    def test_missing_date_hides_only_the_form(self):
        self.assertEqual(self.o["undated"], [True, True])

    def test_espn_only_league_uses_the_stage_of_the_table(self):
        self.assertEqual(self.o["stage"], [True, "Clausura", True])   # Apertura maçları karışmaz, ertelenen maç sayılmaz
        self.assertEqual(self.o["years"], ["2026"])                   # henüz başlamamış yıl sorulmaz
        self.assertEqual(self.o["newYear"], [True, True, "2026,2027"])

    def test_results_that_do_not_match_the_table_are_not_used(self):
        self.assertEqual(self.o["mismatch"], [False, 0, True])

    def test_route(self):
        self.assertEqual(self.o["route"], [200, True, 6, True])
        self.assertEqual(self.o["bad"], [400, 400, 400])


class StandingViewsScreenTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runs = run("standings_ui.js", ROOT / "public/index.html")

    def each(self):
        for r in self.runs:
            with self.subTest(width=r["w"], theme=r["theme"]):
                yield r

    def test_all_screens_show_the_four_views_correctly(self):
        for r in self.each():
            now = r["want"]["now"]
            for place in ("league", "team", "done", "st"):     # lig sekmesi, takım profili, biten maç, Puan Durumu ekranı
                self.assertEqual(r[place], now, place)
            self.assertEqual([r["over"]["g"], r["over"]["f"]], [now["g"][:5], now["f"][:5]])     # lig özeti: ilk beş
            self.assertEqual(r["old"], r["want"]["old"])       # geçmiş sezonun maçı: arşivdeki tablo
            self.assertTrue(r["credit"])
            self.assertEqual((r["teamMe"], r["doneMe"]), (["Trabzonspor"], ["Fenerbahçe", "Galatasaray"]))

    def test_running_match_changes_home_side_and_away_side_only(self):
        for r in self.each():
            live = r["want"]["live"]
            self.assertEqual([r["live"][m] for m in "gha"], [live[m] for m in "gha"])
            self.assertEqual(r["live"]["f"], r["want"]["now"]["f"])    # süren maç forma girmez
            self.assertEqual(r["delta"], ["Fenerbahçe+3"])             # iç saha tablosunda yalnız ev sahibi değişir

    def test_league_with_espn_table_gets_views_from_one_request(self):
        for r in self.each():
            self.assertEqual(r["asked"], ["eng.5", "uru.1"])
            self.assertEqual(r["espn"], r["want"]["e5"])
            self.assertIn("hesaplanıyor", r["waiting"][1][0])
            self.assertTrue(all(x.endswith("/true") for x in r["waiting"][0][1:]))

    def test_unavailable_views_are_passive_with_a_reason(self):
        for r in self.each():
            self.assertEqual([x.split("/")[2] for x in r["passive"][0]], ["", "true", "true", "true"])
            self.assertIn("yayımlamıyor", r["passive"][1][0])
            self.assertEqual((r["passiveSame"][0], r["passiveSame"][2]), ("Genel/true/", "Clausura"))
            self.assertEqual([x.split("|")[:2] for x in r["passiveSame"][1]], [x.split("|")[:2] for x in r["want"]["e5"]["g"]])

    def test_leagues_with_stages_show_one_stage_at_a_time(self):
        source = "Resmî sıra, puan silmeleri ve bölgeler: Wikipedia – 2026–27 Liga MX season (22.12.2026, CC BY-SA 4.0)"
        for r in self.each():
            now, old = r["want"]["now"], r["want"]["e5"]
            top, first, other, screen = r["stOver"], r["stNow"], r["stOld"], r["stScreen"]
            self.assertEqual((top[0]["chips"], top[0]["notes"], top[1]), ([], [], now["g"][:5]))                 # özet: yalnız geçerli aşama
            self.assertEqual(first[0]["chips"], [["Apertura", "false", True], ["Clausura", "true", True]])      # 44 piksel, geçerli aşama seçili
            self.assertEqual((first[0]["names"], first[1]), (["A Grubu"], {k: now[k] for k in "ghf"}))
            self.assertEqual(first[0]["notes"], ["Berabere biten maçta penaltıları kazanan takım 1 ek puan alır.", "Puan düzeltmesi: Konyaspor −3", source])
            self.assertTrue(first[0]["link"].startswith("https://en.wikipedia.org/wiki/"))
            self.assertEqual((other[0]["chips"][0][1], other[0]["notes"], other[1]), ("true", [source], {k: old[k] for k in "gaf"}))
            self.assertEqual(screen, [first[0], now["g"]])                                                       # Puan Durumu ekranı aynı bilgiyi gösterir
            lines, legend = first[0]["lines"], first[0]["legend"]                                               # iki ayrı bölge iki ayrı renk; açıklama satırla aynı renkte
            self.assertEqual([x[0] for x in legend], ["Üst lige yükselme", "Çeyrek final"])
            self.assertNotEqual(legend[0][1], legend[1][1])
            self.assertEqual((lines[0], lines[1], lines[2], lines[3]), (legend[0][1],) * 2 + (legend[1][1],) * 2)

    def test_texts_and_colours(self):
        for r in self.each():
            self.assertEqual(r["legend"], ["cl:Şampiyonlar Ligi", "cq:Şampiyonlar Ligi elemeleri", "co:Konferans Ligi elemeleri", "rl:Küme düşme"])
            self.assertEqual(r["badge"][1:], ["rgb(21, 128, 61)", "rgb(107, 114, 128)", "rgb(220, 38, 38)"])
            self.assertRegex(r["badge"][0], r"^(Galibiyet|Beraberlik|Mağlubiyet) · (İç saha|Deplasman): .+ \d-\d · \d\d\.\d\d\.2026$")
            self.assertEqual((r["errors"], r["bad"]), ([], []))        # hata, taşma, kesik sayı, 44 pikselden küçük düğme yok


if __name__ == "__main__":
    unittest.main()
