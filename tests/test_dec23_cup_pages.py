"""Kupa ve PitchAPI dışı lig sayfaları (23 Ara, madde 1 eki). Kök neden: 233 yarışmanın sayfası 12 aylık ESPN isteğiyle besleniyor, tur adı taşınmıyor,
ESPN'in tanımadığı 46 yarışmada (Türkiye Kupası dahil) liste boş kalıyor, ekrana "ESPN HTTP 400" gibi metin gidiyordu. Artık sezonun bütün maçları turu,
penaltısı, rövanşı ve grup tablosuyla hazır defterden gelir. Worker'ın gerçek kodu, 23 Ara 2026'da kaydedilen gerçek yanıtlarla çalıştırılır."""
import json
import os
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKER = ROOT / "SkorHane-Worker.js"


class CupPageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        r = subprocess.run(["node", str(ROOT / "tests/js/cup_pages.mjs"), str(WORKER)], capture_output=True, text=True, env={**os.environ, "NODE_NO_WARNINGS": "1"}, timeout=170)
        assert r.returncode == 0, r.stderr[-1500:]
        cls.r = json.loads(r.stdout.strip().splitlines()[-1])

    def test_every_competition_has_a_source(self):
        self.assertEqual(self.r["kinds"], {"depo": 77, "e": 173, "t": 36, "w": 22, "o": 4, "s": 626})  # 2 Oca: 626 ek lig SportScore'dan; İtalya kadınlar ligi hem SportScore hem Wikipedia'da
        self.assertEqual(self.r.get("none", []), [])                                              # yılda 1.000'den çok maç oynanan üç yarışma da defterde (25 Ara)
        self.assertEqual(self.r["order"], [True, 287, 287])                                          # maç deposunun 77 ligi önce, hiçbir defter iki kez yok

    def test_round_names_are_turkish(self):
        r = self.r["rounds"]
        self.assertEqual((r["n"], r["foreign"]), (185, []))                                          # ESPN'in kullandığı bütün aşama adları
        self.assertEqual([x for x in r["empty"] if not x[:4].isdigit()], ["non-fifa-friendly", "regular-season"])
        self.assertEqual(r["sample"]["round-of-16"], "Son 16 Turu")
        self.assertEqual(r["sample"]["clausura---quarterfinals"], "Clausura · Çeyrek Final")
        self.assertEqual(r["sample"]["2026-27-english-national-league"], "")                         # yarışmanın kendi adı tur sayılmaz
        self.assertEqual(self.r["groups"], ["Batı Grubu", "B Ligi · 2. Grup", "B Grubu", "", "Doğu Bölgesi"])
        self.assertEqual(self.r["seats"][:6], ["Belli değil", "C Grubu birincisi", "D Grubu ikincisi", "A Grubu üçüncüsü", "Çeyrek Final 1. maç galibi", "Son 16 Turu 3. maç galibi"])
        self.assertEqual(self.r["seats"][6:], ["Winner FC", "Real Potosí"])                          # gerçek takım adı değişmez

    def test_fa_cup_full_season(self):
        f = self.r["fa"]
        self.assertEqual((f["status"], f["by"], f["rounds"]), (200, {"1. Tur": 40, "2. Tur": 20, "3. Tur": 32}, ["1. Tur", "2. Tur", "3. Tur"]))
        self.assertEqual((f["season"], f["kind"], f["source"]), ("2026/27", "cup", "ESPN"))
        self.assertIn(["Port Vale - Leyton Orient", "2-2", "3-5", "PEN"], f["pen"])
        self.assertTrue(f["next"] and f["same"] and f["ids"] and f["sorted"])
        self.assertLessEqual(f["requests"], 3)                                                       # iki yıl listesi + tablo sorusu
        self.assertEqual(f["again"], 0)

    def test_no_technical_text_reaches_the_app(self):
        o = self.r["faOld"]
        self.assertFalse(o["tech"])
        self.assertEqual(o["league"], [200, 92, "2026/27", {"tables": "", "fixtures": "", "goals": "", "assists": ""}, 0])
        self.assertEqual(o["table"], [200, "knockout", "Bu yarışma eleme usulüyle oynanıyor; maçlar turlara göre gösteriliyor.", False])
        self.assertEqual(o["std"][0], 200)

    def test_two_legs_groups_and_official_tables(self):
        x = self.r["lib"]
        self.assertEqual(x["by"], {"1. Aşama": 6, "2. Aşama": 16, "3. Aşama": 8, "Grup Aşaması": 96, "Son 16 Turu": 16, "Çeyrek Final": 8, "Yarı Final": 4, "Final": 1})
        self.assertEqual(x["legs"], [1, 1, 1, 1, 2, 2, 2, 2])
        self.assertEqual((x["groups"], x["tables"], x["type"], x["season"], x["top"]), (8, 8, "groups", "2026", ["Flamengo", 16]))
        self.assertTrue(x["same"])                                                                   # her satır resmî tabloyla birebir
        self.assertEqual(x["winInGroup"], 0)                                                         # grup maçında "tur geçen" işareti yok

    def test_seasons_crossing_the_year_and_open_seats(self):
        self.assertEqual(self.r["unl"]["by"], {"Lig Aşaması": 156, "Yükselme/Düşme Play-off": 16, "Çeyrek Final": 8})
        self.assertEqual((self.r["unl"]["season"], self.r["unl"]["tables"], self.r["unl"]["names"]), ("2026/27", 14, ["A1 Grubu", "D2 Grubu"]))
        a = self.r["asia"]
        self.assertEqual((a["season"], a["foreign"], a["ids"]), ("2027", [], True))
        self.assertIn("C Grubu birincisi - A Grubu üçüncüsü", a["seats"])
        self.assertEqual(self.r["euro"], {"status": 200, "n": 0, "latest": 2024, "pending": False})  # bu yıl oynanmayan turnuva: son sezon bildirilir

    def test_league_without_rounds_keeps_table_and_form(self):
        s = self.r["sco2"]
        self.assertEqual((s["by"], s["kind"], s["rows"], s["top"], s["form"]), ({"-": 180}, "league", 10, ["Partick Thistle", 41], 5))

    def test_turkish_cup_and_other_wikipedia_cups(self):
        t = self.r["tur"]
        self.assertEqual((t["by"], t["season"], t["old"]), ({"1. Tur": 20, "2. Tur": 31, "3. Tur": 36, "4. Tur": 27, "5. Tur": 16}, "2026/27", 2026))
        self.assertEqual(t["pen"], ["Karacabey Belediyespor - Galata", {"home": 5, "away": 3}, "PEN"])
        self.assertTrue(t["ids"])
        self.assertIn("Wikipedia – 2026–27 Turkish Cup", t["credit"])
        s = self.r["sui"]
        self.assertEqual((s["by"], s["undated"], s["marks"]), ({"2. Tur": 16, "3. Tur": 8}, 32, 0))  # günü yazmayan 32 sonuç ayrı liste; adlarda (SL), (2I) kalmaz
        self.assertEqual(s["sample"][0], ["FC Tuggen", 1, 2, "FC Zürich", "1. Tur", None, "FT"])
        self.assertEqual((s["home"], self.r["cze"]["n"], self.r["cze"]["home"]), (3, 150, 12))       # ana sayfa listesi yalnız ilk iki kademenin maçlarını taşır

    def test_turkish_super_cup_has_the_right_year_and_hour(self):
        k = self.r["sk"]
        self.assertEqual(k["rows"], [["2027-01-04T17:30:00Z", "Galatasaray - Konyaspor", "Yarı Final", "NS"], ["2027-01-05T17:30:00Z", "Fenerbahçe - Trabzonspor", "Yarı Final", "NS"]])
        self.assertEqual((k["kind"], k["season"], k["wrongYear"]), ("cup", "2026/27", 0))
        self.assertIn("Wikipedia – 2026 Turkish Super Cup", k["credit"])
        self.assertEqual(k["home"], [["Galatasaray - Konyaspor", "Türkiye Süper Kupası", "Türkiye", "https://media.api-sports.io/football/leagues/551.png"]])

    def test_table_template_without_the_word_table(self):
        self.assertEqual(self.r["idn"], {"found": True, "rows": 18, "top": ["Persija", 16, 35], "undated": 143})

    def test_openligadb_league_gets_a_table(self):
        w = self.r["frauen"]
        self.assertEqual((w["n"], w["kind"], w["rounds"], w["credit"]), (182, "league", [26, "1. Hafta", "26. Hafta"], "OpenLigaDB"))
        self.assertTrue(w["found"] and w["sum"])
        self.assertEqual((w["rows"], w["top"], w["notice"]), (14, ["FC Bayern München Frauen", 13, 39], "Tablo, yayımlanan maç sonuçlarından hesaplandı."))

    def test_wikipedia_league_page(self):
        h = self.r["hun"]
        self.assertEqual((h["found"], h["rows"], h["top"], h["undated"], h["dated"], h["season"]), (True, 12, ["Ferencváros", 18, 36], 108, 0, "2026/27"))
        self.assertIn("Wikipedia – 2026–27 Nemzeti Bajnokság I", h["credit"])
        self.assertEqual(h["league"], {"tables": "", "fixtures": "", "goals": "", "assists": ""})    # eskiden "ESPN HTTP 400"

    def test_live_score_and_outage(self):
        self.assertEqual(self.r["live"], ["1H", 2, 1, "public, max-age=60"])                         # günün listesindeki canlı skor
        self.assertEqual(self.r["down"], [200, 92])                                                  # kaynak kapalıyken eldeki liste
        self.assertEqual(self.r["cold"], [200, 0, True, "public, max-age=15"])                       # hiç kurulmamış defter: "hazırlanıyor", hata değil
        self.assertEqual(self.r["next"], {"none": 3, "ttl": [15, 600, 60, 180]})

    def test_background_fill_stays_small(self):
        b = self.r["budget"]
        self.assertEqual(b["rows"], 287)
        self.assertLessEqual(b["books"], 2)
        self.assertLessEqual(b["espn"], 8)
        self.assertLessEqual(b["wiki"], 3)
        self.assertGreaterEqual(b["done"], 60)

    def test_league_without_player_stats_is_not_pending(self):
        self.assertEqual(self.r["nostats"], ["nostats", "filling", "ready", 1, 1])

    def test_continental_cup_names_and_no_outside_crest_search(self):
        self.assertEqual(self.r["zones"], ["CAF Şampiyonlar Ligi", "CAF Konfederasyon Kupası", "Körfez Kulüpler Şampiyonlar Ligi grup aşaması", "Arap Kulüpler Şampiyonlar Kupası", "Şampiyonlar Ligi 1. ön eleme turu", "AFC Şampiyonlar Ligi 2 grup aşaması", "CAF Şampiyonlar Ligi", "Küme düşme"])
        self.assertEqual(self.r["outside"], 0)

    def test_half_filled_result_grid_is_kept(self):
        self.assertEqual(self.r["grid"], {"full": [6, 30], "half": [6, 20], "other": [6, 0]})


if __name__ == "__main__":
    unittest.main()
