"""Madde 22 (23 Ara): hakem istatistikleri kendi maç kayıtlarımızdan.

Kök neden: hakem istatistiği yalnız API-Football'dan geliyordu; o kaynak sakatlıklara ayrılınca ekranda "ücretsiz ve izinli bir kaynak yok"
yazıyordu. Artık maç deposundaki her biten maçın hakemi, kartları, verilen penaltısı, faulü ve sonucu hakem defterine küçük bir satır olarak yazılır.
Worker'ın gerçek kodu, gerçek üç maçın PitchAPI yanıtlarından üretilen liglerle çalıştırılır; beklenen sayılar maç planından bağımsız hesaplanır."""
import json
from datetime import date
import os
import re
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKER = ROOT / "SkorHane-Worker.js"


@unittest.skipUnless(shutil.which("node"), "node gerekli")
class RefereeBookTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        p = subprocess.run(["node", "--no-warnings", str(ROOT / "tests/js/referee_book.mjs"), str(WORKER)], capture_output=True, text=True, timeout=120)
        if p.returncode:
            raise AssertionError(p.stderr[-3000:])
        cls.r = json.loads(p.stdout.strip().splitlines()[-1])

    def test_totals_equal_the_match_plan(self):
        o = self.r["one"]
        self.assertFalse(self.r["empty"])                       # kayıt yokken "yok" denir, sıfır gösterilmez
        self.assertEqual(o["got"], o["ex"])                      # 17 maç: kart, penaltı, ev/beraberlik/deplasman bağımsız hesapla aynı
        self.assertEqual((o["got"]["matches"], o["got"]["cardMatches"], o["got"]["penaltyMatches"]), (17, 16, 16))
        self.assertEqual(o["per"], [3.94, 0.13, 0.63])
        self.assertEqual((o["name"], o["country"], o["sample"]), ("Michael Oliver", "İngiltere", "Son 17 maçtan hesaplandı"))
        self.assertEqual([x[:3] for x in o["leagues"]], [["eng.1", 2026, 9], ["uefa.champions", 2026, 2], ["eng.1", 2025, 6]])   # lig ve sezon bazında ayrım
        self.assertEqual((o["last"], o["lastSorted"], o["teams"], o["pending"]), (15, True, True, False))
        self.assertEqual((o["err"], o["stepErr"]), ([], 0))

    def test_unknown_is_never_zero(self):
        # [sarı, kırmızı, verilen penaltı, atılan penaltı]: olay listesi yayımlanmamış maçta kart, oyuncu ayrıntısı olmayan maçta penaltı bilinmez
        self.assertEqual(self.r["unknown"], {"noEvents": [None, None, 2, None], "noDetail": [4, 0, None, 0]})

    def test_two_people_are_never_added_together(self):
        i = self.r["id"]
        self.assertEqual(i["wikidata"], ["İngiltere", 17, [["Suudi Arabistan", 1]]])                     # Birleşik Krallık → İngiltere; konuk maç ayrıca bildirilir
        self.assertEqual(i["ucl"], ["İngiltere", 17, [["Suudi Arabistan", 1]]])
        self.assertEqual(i["guest"], ["Suudi Arabistan", 1, [["İngiltere", 15], ["Avrupa kupaları", 2]]])   # kanıt yoksa İngiltere'deki maçlar eklenmez
        self.assertEqual(i["twin"][0], [["Fernando Hernández", "İspanya", 3], ["Fernando Hernández", "Türkiye", 2]])   # iki ülkede aynı ad: seçim sorulur
        self.assertEqual((i["twinTur"][:2], i["twinEsp"][:2]), (["Türkiye", 2], ["İspanya", 3]))
        self.assertIn(["Avrupa kupaları", 1], i["twinTur"][2])                                             # Avrupa maçı hangisinin belli değil: hiçbirine eklenmez
        self.assertEqual(i["sameDay"], ["İngiltere", 3, [["Avrupa kupaları", 1]]])                         # aynı gün iki maç yönetilemez
        self.assertEqual(i["abroad"], ["", 1, []])                                                         # ligi depoda olmayan ülkenin hakemi: yalnız Avrupa maçları
        self.assertEqual(i["other"][1], [["İngiltere", 3], ["Avrupa kupaları", 1]])                        # başka ülkenin hakemi: istatistik yok, kayıt bildirilir
        self.assertTrue(i["other"][0].startswith("Bu hakemin kayıtlı maçı yok"))
        self.assertTrue(i["typo"][0].startswith("Bu hakemin kayıtlı maçı yok"))                            # bir harf farklı ad başkası olabilir

    def test_two_spellings_of_one_person(self):
        i, k = self.r["id"], self.r["rules"]
        self.assertEqual((i["long"], i["short"], i["alt"][:2]), (["İspanya", 6, []], ["İspanya", 6, []], ["İngiltere", 17]))
        self.assertEqual((k["part"], k["ambiguous"], k["kin"]), ([True, False, False], [], ["ali veli can"]))
        self.assertEqual((k["land"], k["names"]), (["tur", "usa", "ksa", "?", "", "uk"], ["", "", "thorvaldur arnason"]))

    def test_old_matches_get_their_penalties_with_one_request_each(self):
        s = self.r["scan"]
        self.assertEqual((s["known"], s["ok"]), ([6, 16], True))                  # tarama öncesi yalnız geçmiş sezon biliniyordu
        self.assertLessEqual(s["first"], s["stored"])
        self.assertTrue(s["onlyPlayers"])                                         # maç başına yedi değil tek istek
        self.assertFalse(s["thin"])                                               # ayrıntısı yayımlanmamış maç sorulmaz
        self.assertEqual((s["perMatch"], s["tur"]), (2, [3, 3]))                   # hata veren maç bir kez daha denenir, sonra bilinmiyor kalır
        self.assertEqual(s["cut"], {"more": False, "closed": 0})                   # kaynak kesintisinde hiçbir maç "bilinmiyor" diye kapatılmaz

    def test_idle_step_is_almost_free_and_corrections_replace_the_old_name(self):
        self.assertEqual(self.r["idle"], {"leagues": 0, "wrote": 0, "written": 1, "asks": 2})
        self.assertEqual(self.r["sleep"], {"next": True, "year": None})
        self.assertEqual(self.r["fix"], {"wrote": [3], "old": False, "matches": 7})
        self.assertLess(self.r["size"], 100)                                       # maç başına bayt

    def test_search_and_status(self):
        s, t = self.r["search"], self.r["status"]
        self.assertEqual(s["oliver"], [["Michael Oliver", "Q1", "Birleşik Krallık", 15, "Wikidata"]])      # iki kaynakta da olan tek satır
        self.assertEqual(s["sanch"][0], ["José María Sánchez Martínez", "İspanya", 7, "PitchAPI"])         # Wikidata'da olmayan hakem de bulunur
        self.assertEqual((t["status"], t["multi"], t["same"], t["kin"]), (200, ["fernando hernandez", "michael oliver"], [], [["jose maria sanchez", "jose maria sanchez martinez"]]))
        self.assertIn(["esp.1:2026", 9, 2, 8], t["leagues"])                      # 9 biten maçın 8'inde hakem yayımlanmış
        self.assertEqual(self.r["bad"], [400, 400])

    def test_biography_belongs_to_the_same_person(self):
        # Wikidata/Wikipedia özgeçmişi: adla açılan profilde yaş ve ülke denetimi (ağ sahte)
        p = subprocess.run(["node", "--no-warnings", str(ROOT / "tests/js/referee_person.mjs"), str(WORKER)], capture_output=True, text=True, timeout=60)
        self.assertEqual(p.returncode, 0, p.stderr[-2000:])
        r = json.loads(p.stdout.strip().splitlines()[-1])
        self.assertEqual((r["league"], r["old"], r["oldMatch"]), ("Q1", "Bu hakem için Wikidata kaydı bul", "Q8"))       # 1931 doğumlu adaşı elenir; 1970 maçında ise o kişidir
        self.assertEqual((r["own"], r["tie"], r["tieCode"], r["kingdom"], r["uk"], r["europe"]), ("Q3", "Q6", "Q7", "Q9", "Q4", "Q4"))
        self.assertEqual((r["twin"], r["other"]), ("Bu adla başka bir ülkeden bir ha",) * 2)                             # Türkiye'deki hakeme İspanyol adaşının özgeçmişi yazılmaz
        self.assertEqual((r["guest"], r["abroad"], r["qid"]), ("Q4", "Q5", "Q3"))                                         # konuk hakem; Premier Lig'deki Avustralyalı; aramadan kimliğiyle seçilen kişi
        self.assertEqual((r["noYear"], r["tieNone"], r["dated"]), ("Bu adla birden fazla hakem bulun", "Bu adla birden fazla hakem bulun", True))   # kaynak tarihi yanıtta

    def test_worker_rules(self):
        src = WORKER.read_text(encoding="utf-8")
        body = src[src.index("// REF-BEGIN"):src.index("// REF-END")]
        self.assertNotRegex(body, r"apiFootball|profileDb|persistPut|cachedPersist")   # API-Football hakkı ve Supabase deposu kullanılmaz
        self.assertIn('if (name === RF_OBJ) return rfOp(hub, env, q);', src)
        self.assertTrue(re.search(r"RF_IDLE\.until \? \[\] : \[ask\(RF_OBJ", src))


@unittest.skipUnless(shutil.which("node"), "node gerekli")
class RefereeScreenTests(unittest.TestCase):
    """Maç ekranındaki hakem kartı, hakem profili ve arama satırı (360/390/412/430 px, koyu ve açık tema)."""

    @classmethod
    def setUpClass(cls):
        env = dict(os.environ)
        env.setdefault("NODE_PATH", subprocess.run(["npm", "root", "-g"], capture_output=True, text=True).stdout.strip())
        p = subprocess.run(["node", str(ROOT / "tests/js/referee_ui.js"), str(ROOT / "public" / "index.html")], capture_output=True, text=True, timeout=240, env=env)
        if p.returncode:
            raise AssertionError(p.stderr[-3000:])
        o = json.loads(p.stdout.strip().splitlines()[-1])
        cls.sizes, cls.s = o["sizes"], o["states"]

    def test_clean_on_every_phone_size(self):
        self.assertEqual([(r["w"], r["theme"]) for r in self.sizes], [(360, "dark"), (390, "light"), (412, "dark"), (430, "light")])
        for r in self.sizes:
            self.assertEqual((r["errors"], r["bad"]), ([], []), r["w"])   # taşma, bozuk metin, 44 px'ten küçük düğme, küçük ya da kesik yazı yok
        self.assertEqual((self.s["errors"], self.s["bad"]), ([], []))

    def test_match_card_and_profile_show_the_same_numbers(self):
        for r in self.sizes:
            tiles = ["4,18 Sarı ort. 4,42", "0,21 Kırmızı ort. 0,24", "0,37 Penaltı 30 maçtan", "23,9 Faul ort. 24,8"]
            result = ["%47 Ev sahibi ort. %44", "%24 Beraberlik ort. %25", "%29 Deplasman ort. %31"]
            self.assertEqual(r["card"], ["HM Halil Umut Meler Hakem · Türkiye Son 34 maçtan ›", tiles, result])
            self.assertEqual((r["tiles"], r["result"]), (tiles, result))
            self.assertEqual(r["asked"], ["/referee-stats?name=Halil Umut Meler&code=tur.1", "/referee-profile?name=Halil Umut Meler&code=tur.1&year=2026"])
            self.assertEqual(r["head"][:2], ["HM Halil Umut Meler Hakem · Türkiye", "Hakem istatistikleri Son 34 maçtan"])   # örnek sayısı yazılır
            self.assertIn("10 Ağu 2025 – 15 Ara 2026", r["head"][2])

    def test_league_breakdown_last_matches_and_biography(self):
        for r in self.sizes:
            self.assertEqual(r["leagues"], ["Maç Sarı Kırmızı Pen.", "Süper Lig 30 4,30 0,23 0,37", "2026/27 10 4,10 0,20 0,40", "2025/26 20 4,40 0,25 0,35", "UEFA Şampiyonlar Ligi 2026/27 4 3,25 0,00 –"])   # bilinmeyen penaltı sıfır değil çizgi
            self.assertEqual((len(r["closed"]), r["reopened"]), (3, 5))
            self.assertEqual((r["last"][0], r["last"][2]), (5, 15))
            self.assertEqual(r["last"][1][0], "15 Ara 2026 · Süper Lig Galatasaray 2 Fenerbahçe 0 4 0 1")   # 14 Aralık 22.00 UTC: Türkiye saatiyle 15 Aralık
            self.assertTrue(r["last"][1][2].endswith("kart bilgisi yok"))
            self.assertEqual((r["bio"], r["about"], r["chips"]), (["Doğum tarihi 1 Ağustos 1986 (40 yaşında)", "Doğum yeri İzmir"], "Halil Umut Meler Türk futbol hakemidir.", ["2024 Avrupa Futbol Şampiyonası"]))
            self.assertEqual(r["foot"], ["Kaynak: maç kayıtları PitchAPI, ESPN · özgeçmiş Wikidata, Wikipedia (CC BY-SA), 23 Ara 2026"])   # kaynak ve tarih
            self.assertEqual(r["others"], [["Avrupa kupaları · 3 maç"], ["Suudi Arabistan · 2 maç"]])

    def test_match_opens_and_back_returns_to_the_same_place(self):
        for r in self.sizes:
            self.assertEqual(r["opened"], ["p:m_100008", "Galatasaray", "Fenerbahçe", 2, "Süper Lig", "2026-11-04T17:00:00.000Z"])
            self.assertEqual((r["returned"], r["again"], r["first"]), ([15, True], 0, ["match", "p:m_zzzzz1"]))

    def test_search_rows_say_how_many_matches_are_recorded(self):
        for r in self.sizes:
            self.assertEqual(r["rows"], ["HM Halil Umut Meler Hakem Türkiye 1986 doğumlu · 1.034 maç kaydı", "YA Yiğit Arslan Hakem Türkiye 41 maç kaydı"])
            self.assertEqual(r["bySearch"], [f"/referee-profile?name=Yiğit Arslan&country=Türkiye&year={date.today().year}", "/referee-stats?name=Yiğit Arslan&country=Türkiye"])

    def test_unknown_ambiguous_missing_and_failed_states(self):
        s = self.s
        self.assertEqual(s["unknown"][:3], [["3,33 Sarı 9 maçtan", "0,11 Kırmızı 9 maçtan", "0,22 Pen. golü 9 maçtan"], ["Maç Sarı Kırmızı Pen.", "Tayland Ligi 2026/27 12 3,33 0,11 –"], True])   # faul kaynakta yok: kutusu çizilmez
        self.assertEqual(s["few"], "0,38 Penaltı 8 maçtan")
        self.assertEqual(s["choice"], ["Hangi hakem?", ["İspanya · 12 maç", "Türkiye · 9 maç"], 2])
        self.assertEqual(s["chosen"], ["FH Fernando Hernández Hakem · İspanya", "Hakem istatistikleri Son 12 maçtan", ["/referee-profile?name=Fernando Hernández&country=İspanya&year=2026", "/referee-stats?name=Fernando Hernández&country=İspanya"]])
        self.assertEqual(s["guest"][:2], ["MO Michael Oliver Hakem · İngiltere", "Hakem istatistikleri Son 15 maçtan"])   # Suudi liginde konuk: kendi ülkesindeki kaydı gösterilir
        self.assertEqual(s["none"], ["Bu hakemin kayıtlı maçı yok.", False])
        self.assertEqual(s["down"], ["Hakem istatistikleri şu anda alınamadı Yeniden dene", True, False])
        self.assertEqual(s["unnamed"], ["Hakem Henüz açıklanmadı", "Hakem Kaynakta yayımlanmamış"])
