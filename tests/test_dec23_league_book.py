"""Lig defteri (23 Ara 2026): PitchAPI'nin eksik bıraktığı maçlar, resmî puan durumu (aşama, bölge, puan silme) ve maç deposunun tamamlanması.
Bütün beklentiler 23 Ara 2026'da kaydedilen gerçek ESPN, PitchAPI ve Wikipedia yanıtlarına dayanır."""
import json
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class LeagueBookTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        r = subprocess.run(["node", "--no-warnings", str(ROOT / "tests/js/league_book.mjs"), str(ROOT / "SkorHane-Worker.js")], capture_output=True, text=True, timeout=120)
        assert r.returncode == 0, r.stderr[-1500:]
        cls.o = json.loads(r.stdout.strip().splitlines()[-1])
        cls.l = cls.o["leagues"]

    def test_every_row_equals_the_official_table(self):
        # 15 lig-sezon, 364 satır: O, G, B, M, A, Y, P ve sıra resmî tabloyla aynı; iç saha + deplasman = genel
        self.assertEqual(len(self.l), 15)
        self.assertEqual(sum(v["all"] for v in self.l.values()), 364)
        for k, v in self.l.items():
            self.assertEqual((v["same"], v["split"], v["bad"]), (v["all"], v["all"], []), k)

    def test_missing_matches_are_completed_once(self):
        self.assertEqual({k: v["added"] for k, v in self.l.items() if v["added"]}, {"por.1:2026": 8, "mex.1:2026": 27, "sco.1:2026": 1, "arg.1:2026": 3, "jpn.1:2026": 1})
        self.assertEqual({k: v["fixed"] for k, v in self.l.items() if v["fixed"]}, {"ksa.wpl:2026": 24})   # sağlayıcıda "oynanmadı" kalan sonuçlar
        self.assertEqual({k: v["twice"] for k, v in self.l.items() if v["twice"]}, {})
        a = self.l["arg.1:2026"]
        self.assertEqual((a["listed"], a["unique"]), (512, 507))                                           # sağlayıcının iki kez yazdığı 5 maç

    def test_stages_groups_and_point_deductions(self):
        self.assertEqual(self.l["arg.1:2026"]["tables"], ["Clausura – A Grubu", "Clausura – B Grubu", "Apertura – A Grubu", "Apertura – B Grubu"])
        self.assertEqual(self.l["arg.1:2026"]["cur"], [1, 1, 0, 0])
        self.assertEqual(self.l["usa.1:2026"]["tables"], ["Doğu Konferansı", "Batı Konferansı"])
        self.assertEqual(self.l["fin.1:2026"]["tables"], ["Final Grupları – Şampiyonluk Grubu", "Final Grupları – Küme Düşme Grubu", "Normal Sezon"])
        self.assertEqual(self.l["bel.1:2025"]["notes"], ["half", "half", "", ""])                          # puanlar yarıya bölünerek taşınmış
        self.assertEqual(self.l["gre.1:2025"]["notes"], ["", "carry", "", ""])
        self.assertEqual(self.l["eng.2:2026"]["adjust"], [["Southampton", -4, 35]])
        self.assertEqual(self.l["tur.2:2026"]["adjust"], [["Vanspor", -2, 17]])
        self.assertEqual(self.l["isr.1:2026"]["adjust"], [["Ironi Tiberias", -9, 6]])
        self.assertEqual([x[1] for x in self.l["chn.1:2026"]["adjust"]], [-5, -6, -5, -10, -5, -10, -6, -5, -7])
        for k in ("eng.1:2026", "por.1:2026", "mex.1:2026"):
            self.assertEqual((self.l[k]["adjust"], self.l[k]["notes"]), ([], [""]), k)

    def test_shootout_bonus_is_not_shown_as_a_deduction(self):
        # ESPN Vissel Kobe satırında "deductions: 1" yazıyor; J.Lig'in resmî tablosunda ceza yok, 35 puan penaltı puanlarıyla çıkıyor.
        j = self.l["jpn.1:2026"]
        self.assertEqual((j["adjust"], j["notes"]), ([], ["", "pen", "pen"]))

    def test_source_is_named_only_where_it_must_be(self):
        for k, v in self.l.items():
            self.assertEqual(bool(v["credit"]), v["src"] == "Wikipedia", k)
        c = self.o["wiki"]["credit"]
        self.assertEqual((c["title"], c["license"], c["date"]), ("2026–27 TFF 1. Lig", "CC BY-SA 4.0", "2026-12-22"))

    def test_routes_serve_the_official_table_and_all_matches(self):
        h, f = self.o["http"], self.o["fixtures"]
        self.assertEqual((h["status"], h["official"], h["teams"], h["benfica"]), (200, "ESPN", 18, [2, 15, 13, 1, 1, 40]))
        self.assertEqual((f["status"], f["ext"], f["ids"], f["done"], f["sum"]), (200, 8, True, 134, 134))   # fikstür ile tablo aynı maçları sayar
        self.assertEqual(f["sample"], ["e:por.1:401885484", "", "Vitória de Guimarães", 0, 1, "Arouca"])
        self.assertEqual((self.o["standings"]["official"], len(self.o["standings"]["names"])), ("ESPN", 4))
        w = self.o["wiki"]
        self.assertEqual((w["official"], w["van"]), ("Wikipedia", [17, 17, -2]))
        self.assertEqual([z[1:] for z in w["zones"]][:3] + [w["zones"][7][1:], w["zones"][19][1:]], [["Üst lige yükselme", "Champions League"]] * 2 + [["Play-off", "Promotion playoffs"], ["", ""], ["Küme düşme", "Relegation"]])

    def test_match_screen_agrees_with_the_league_list(self):
        f = self.o["final"]
        self.assertEqual(f["fast"], ["FT"] + f["list"])                                                    # sağlayıcı aynı maça "ertelendi" diyor
        self.assertEqual((f["next"], f["left"]), ("NS", 0))

    def test_league_stats_route(self):
        """Madde 9: aşamalı ligde kapsam yazılır; depoda olmayan yarışmada ESPN listesi ve sonuçlar kullanılır, hata saklanmaz."""
        r = self.o["leagueStats"]
        self.assertEqual(r["mex"], [200, [["Apertura", 153, 1], ["Apertura", 8, 0], ["Apertura", 4, 0], ["Apertura", 2, 0]], False])
        self.assertEqual(r["por"], [200, False, False])               # tek aşamalı, puan silinmemiş lig: ek not yok
        self.assertEqual(r["chn"], [200, 1])                          # puan silme cezası olan lig işaretlenir
        # İngiltere Ulusal Lig: 267 biten maç, 24 takım; önceki sezonun maçları girmez; ilk 50 gol ve asist aynı sırada; goller ve maçlar toplamı tutar
        self.assertEqual(r["eng5"], [200, "ESPN", "ready", 267, 267, True, 24, ["goals", "assists"], True, True, True, True, True])
        self.assertEqual(r["down"], [200, 1, 0, 200, 0])              # oyuncu listesi alınamazsa ekran kapanmaz; yanıt eksik işaretlenir, kısa saklanır, sonraki istek düzelir
        self.assertEqual(r["cup"], [200, "ready", 0, None])           # kaynakta hiç olmayan yarışma boş döner, hata değil

    def test_source_outage_keeps_the_screen_working(self):
        d = self.o["down"]
        self.assertEqual((d["status"], d["official"], d["teams"], d["ben"]), (200, "", 18, 14))

    def test_minute_step_is_paced_and_errors_keep_the_book(self):
        s = self.o["step"]
        self.assertEqual([x[0] for x in s["log"][:3]], [["por.1", "tur.2"], ["arg.1"], []])                 # dakikada en çok iki defter
        self.assertEqual(s["log"][0][1], "bekliyor")                                                       # Wikipedia okunan dakikada arşiv bekler
        self.assertTrue(all(c[0] <= 6 and c[1] <= 1 for c in s["calls"]), s["calls"])
        self.assertEqual((s["books"]["total"], s["books"]["ready"], s["books"]["due"], s["books"]["missing"]), (3, 3, 0, []))
        self.assertEqual((self.o["stepFail"]["kept"], self.o["stepFail"]["retry"]), (True, 10))

    def test_background_limit_stops_the_archive_but_not_the_book(self):
        l = self.o["limits"]
        self.assertEqual(l["stop"], [None, "do-row-write"])
        self.assertEqual((l["go"][0], l["go"][1]), (["bel.1"], "do-row-write"))  # arşiv duruyor, defter ilerliyor

    def test_past_season_is_queued_not_waited_for(self):
        p = self.o["past"]
        self.assertEqual((p["first"], p["queued"], p["did"], p["ready"], p["days"]), ("", True, ["bel.1"], 4, 60))

    def test_store_fills_missing_matches_from_the_open_summary(self):
        s = self.o["store"]
        self.assertEqual((s["st1"][0], s["st2"][0]), (126, 134))
        self.assertEqual(s["ids"], ["e:por.1:401885485", "e:por.1:401885487", "e:por.1:401885492"])
        self.assertEqual(s["goals"], s["score"])                                                           # oyuncu golleri + kendi kalesine = skor
        self.assertEqual((s["starters"], s["gk"], s["minutes"]), ([22] * 3, [2] * 3, [[990, 990]] * 3))
        self.assertEqual((s["pens"], s["refs"]), ([0, 2, 0], ["David Silva", "Luís Godinho", "João António Ferreira Gonçalves"]))   # madde 22: ESPN satırında verilen penaltı ve hakem
        self.assertEqual((s["est"], s["unknown"]), ([-1], [",,"]))                                          # verilmeyen değer boş kalır, puan üretilmez

    def test_players_keep_one_identity(self):
        a = self.o["adopt"]
        self.assertEqual((a["twice"], a["wrongClub"], a["mapped"]), (False, 0, 66))
        self.assertIn(["Vangelis Pavlidis", 1, True], a["goals"])
        self.assertEqual(a["events"][0], ["Vangelis Pavlidis", True])

    def test_late_listing_replaces_the_borrowed_row(self):
        self.assertEqual(self.o["late"], {"completed": 134, "rows": ["m_gec"], "asked": True})

    def test_screen_keeps_deduction_note_and_credit(self):
        h = (ROOT / "public/index.html").read_text(encoding="utf-8")
        self.assertIn("Puan düzeltmesi: ", h)
        self.assertIn("my.pitchTableMeta={official", h)                                                    # /league yanıtı my.data'yı değiştirse de kaynak satırı kalır
        self.assertIn("tables:local.tables&&local.tables.length?local.tables:(j.tables||[])", h)            # sonradan gelen /league yanıtı resmî tablonun önüne geçmez


    def test_match_rows_carry_stage_names(self):
        s = self.o["stages"]
        self.assertEqual(s["arg.1"], {"Apertura": 240, "Apertura · Son 16 Turu": 8, "Apertura · Çeyrek Final": 4, "Apertura · Yarı Final": 2, "Apertura · Final": 1,
                                      "Clausura": 240, "Clausura · Son 16 Turu": 8, "Clausura · Çeyrek Final": 4, "Clausura · Yarı Final": 2, "Clausura · Final": 1})
        self.assertEqual(s["mex.1"], {"Apertura": 153, "Apertura · Çeyrek Final": 8, "Apertura · Yarı Final": 4, "Apertura · Final": 2, "Clausura": 153})  # kaynağın henüz listelemediği 153 maç finale yazılmaz
        self.assertEqual((s["usa.1"]["-"], s["usa.1"]["Doğu Konferansı · 1. Tur"], s["usa.1"]["MLS Kupası Finali"]), (510, 9, 1))
        self.assertEqual(s["por.1"], {"-": 306})                                                       # tek aşamalı ligde alan eklenmez


if __name__ == "__main__":
    unittest.main()
