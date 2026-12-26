"""Madde 17 ve 23 (26 Ara): teknik direktör ekranının verisi.

Kök neden: maç sayıları aranırken sayfadaki eşleşen ilk bölüm alınıyordu; Okan Buruk'un sekiz görevinden yalnız Galatasaray'daki lig sezonları görünüyordu. Kısa adıyla bilinen kişinin
("Marcelino") maddesi de bulunamıyordu; adaşı bulunduğunda ise onun kariyeri gösterilebiliyordu.
Artık kişi önce kulübünün maddesindeki bağlantıdan, olmazsa adıyla Wikidata'dan bulunur ve kulüp bilgi kutusunda yoksa kabul edilmez. Görevler bilgi kutusundan, sayılar tablodan gelir.
Sayfalar gerçektir (tests/fixtures/coach_pages.json); beklenen sayılar bu sayfaların tablolarından elle yazılmıştır, Worker'ın çıktısından alınmamıştır."""
import json
import re
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKER = ROOT / "SkorHane-Worker.js"
PAGES = json.loads((ROOT / "tests/fixtures/coach_pages.json").read_text(encoding="utf-8"))["pages"]

# [ilk yıl, son yıl (None = sürüyor), takım, rol, maç, galibiyet, beraberlik, mağlubiyet, başlangıç, bitiş]
BURUK = [
    [2011, 2013, "Türkiye", "Yardımcı antrenör", None, None, None, None, "", ""],   # sayısı yazmayan görev boş kalır, 0 yazılmaz
    [2013, 2013, "Türkiye U19", "", 3, 1, 0, 2, "", ""],
    [2013, 2013, "Türkiye U21", "", 3, 2, 1, 0, "", ""],
    [2013, 2014, "Elazığspor", "", 33, 11, 6, 16, "2013-10-30", "2014-06-02"],
    [2014, 2015, "Gaziantepspor", "", 42, 15, 9, 18, "2014-08-01", "2015-06-10"],
    [2015, 2016, "Sivasspor", "", 11, 2, 2, 7, "2015-10-27", "2016-02-08"],
    [2016, 2017, "Göztepe", "", 32, 14, 7, 11, "2016-08-01", "2017-03-22"],
    [2017, 2018, "Akhisarspor", "", 54, 24, 11, 19, "2017-03-28", "2018-06-30"],
    [2018, 2019, "Çaykur Rizespor", "", 32, 11, 12, 9, "2018-09-24", "2019-05-29"],
    [2019, 2021, "İstanbul Başakşehir", "", 79, 36, 18, 25, "2019-06-11", "2021-01-29"],
    [2022, None, "Galatasaray", "", 228, 162, 32, 34, "2022-06-23", ""],
]


@unittest.skipUnless(shutil.which("node"), "node gerekli")
class CoachTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        p = subprocess.run(["node", "--no-warnings", "--experimental-sqlite", str(ROOT / "tests/js/coach_book.mjs"), str(WORKER)], capture_output=True, text=True, timeout=120)
        if p.returncode:
            raise AssertionError(p.stderr[-3000:])
        cls.r = json.loads(p.stdout.strip().splitlines()[-1])

    def job(self, page, club, year):
        found = [j for j in self.r["pages"][page]["jobs"] if j[2] == club and j[0] == year]
        self.assertEqual(len(found), 1, (page, club, year))
        return found[0][1:2] + found[0][3:]

    def test_every_job_is_read_not_only_the_last_club(self):
        self.assertEqual(self.r["buruk"]["career"], BURUK)
        self.assertEqual(self.r["buruk"]["sources"], ["tr", "tr", "tr"] + [""] * 8)   # Türkçe maddenin daha eski görevleri kaynağıyla işaretlenir

    def test_sums_equal_the_totals_printed_on_the_page(self):
        # Tablonun son satırı ({{WDLtot|…}}) sayfanın kendi toplamıdır; satırların toplamı onunla aynı olmalıdır.
        checked = 0
        for page in PAGES:
            m = re.search(r"\{\{\s*(?:WDLtot|Win draw lose totals)\s*\|\s*(\d+)\s*\|\s*(\d+)\s*\|\s*(\d+)\s*\|\s*(\d+)", page["text"])
            if not m:
                continue
            jobs = [j for j in self.r["pages"][page["lang"] + ":" + page["title"]]["jobs"] if len(j) > 6]
            got, want = [sum(j[6 + i] for j in jobs) for i in range(4)], [int(x) for x in m.groups()]
            if page["title"] == "Okan Buruk" and page["lang"] == "en":
                self.assertEqual([got, want], [[511, 275, 97, 139], [512, 276, 97, 139]])   # sayfanın toplam satırı kendi satırlarından bir maç fazla; satırlar esas alınır
            else:
                self.assertEqual(got, want, page["title"])
            checked += 1
        self.assertGreaterEqual(checked, 8)

    def test_rows_split_or_named_differently(self):
        self.assertEqual(self.job("en:İsmail Kartal", "Ankaragücü", 2017), [2018, "", "2017-06-21", "2018-12-17", 53, 25, 11, 17, None, None])   # tablo iki lige bölmüş: 34 + 19 maç
        self.assertEqual(self.job("en:İsmail Kartal", "Karabükspor", 2000), [2001, "", "2000-11-16", "2001-01-31", 4, 2, 0, 2, None, None])     # kutudaki madde "Kardemir Karabükspor", tablodaki "Karabükspor"
        self.assertEqual(self.job("en:İsmail Kartal", "Fenerbahçe", 2010), [2014, "Yardımcı antrenör", "", ""])                                 # yardımcılık dönemine baş antrenörlük maçları yazılmaz
        self.assertEqual(self.job("en:Marcelino García Toral", "Villarreal", 2013)[4:8], [177, 87, 44, 46])                                      # aynı kulüpte iki dönem karışmaz
        self.assertEqual(self.job("en:Marcelino García Toral", "Villarreal", 2023), [2026, "", "2023-11-13", "2026-05-24", 121, 59, 28, 34, 221, 172])
        self.assertEqual(self.job("en:Fatih Tekke", "İstanbulspor", 2020)[4:8], [46, 20, 11, 15])
        self.assertEqual(self.job("en:Vincenzo Montella", "Roma", 2011)[:2], [2011, "Geçici"])
        self.assertEqual(self.job("en:Mikel Arteta", "Arsenal", 2019), [0, "", "2019-12-22", "", 378, 229, 74, 75, None, None])                 # {{Win draw lose}} ve hücre içindeki dipnot
        self.assertEqual(self.job("tr:Okan Buruk", "Galatasaray", 2022)[4:8], [200, 143, 28, 29])

    def test_facts(self):
        p = self.r["pages"]
        self.assertEqual({k: v["nat"] for k, v in p.items() if k.startswith("en:")}, {
            "en:Okan Buruk": ["Türkiye"], "en:Marcelino García Toral": ["İspanya"], "en:Fatih Tekke": ["Türkiye"], "en:Domenico Tedesco": ["İtalya", "Almanya"], "en:İsmail Kartal": ["Türkiye"],
            "en:Mikel Arteta": ["İspanya"], "en:Pep Guardiola": [], "en:Vincenzo Montella": ["İtalya"]})
        self.assertEqual([p["en:Okan Buruk"]["at"], p["tr:Okan Buruk"]["at"], p["en:Vincenzo Montella"]["bp"]], ["2026-12-23", "2026-03-29", "Pomigliano d'Arco, Italy"])
        b = self.r["buruk"]
        self.assertEqual([b["bio"]["born"], b["bio"]["birthPlace"], b["bio"]["nations"], b["statsAt"], b["article"]["date"], b["article"]["title"]], ["1973-10-19", "Istanbul, Türkiye", ["Türkiye"], "2026-12-23", "2026-12-24", "Okan Buruk"])
        self.assertEqual([b["club"]["id"], b["club"]["name"], b["club"]["start"]], ["t_gs", "Galatasaray", "2022-06-23"])
        self.assertEqual(self.r["pep"], [["İspanya"], None, 8, [["İspanya", "U21", 2], ["İspanya", "U23", 12], ["İspanya", "", 47], ["Katalonya", "", 7]]])   # "Catalan" uyruk değildir: Wikidata'daki ülke

    def test_only_the_verified_person_is_shown(self):
        self.assertEqual(self.r["of"], [[["Okan Buruk", "Okan Buruk"]], [["Marcelino", "Marcelino García Toral"]], [], [], [["Bir Kişi", "Bir Kişi"], ["Öbür Kişi", "Öbür Kişi"]]])
        self.assertEqual(self.r["buruk"]["verified"], "kulüp")
        self.assertEqual(self.r["byId"][:2], ["Okan Buruk", "kulüp"])
        self.assertEqual(self.r["noName"][:2], ["Mikel Arteta", "kulüp"])
        self.assertEqual(self.r["vacant"], [False, "teknik direktör yazılmamış"])
        self.assertEqual(self.r["who"], {
            "tekke": ["Fatih Tekke", "ad ve kulüp"],                 # kulüpten ayrılmış: kulüp bilgi kutusunda
            "terimTs": [None, "madde yok"],                          # Trabzonspor'da çalışmamış: Fatih Tekke'nin maddesi de açılmaz
            "terim": ["Fatih Terim", "ad ve kulüp"],
            "marcelino": ["Marcelino García Toral", "ad ve kulüp"],  # iki adaştan bu kulüpte çalışan
            "marcelinoAlone": [None, "belirsiz"],                    # kulüp bilinmiyorsa seçim yapılmaz
            "kartal": ["İsmail Kartal", "ad ve kulüp"],
            "local": ["Yerel Hoca", "ad ve kulüp"],                  # yalnız Türkçe maddesi olan
            "nobody": [None, "madde yok"], "noPage": [None, "madde yok"],
            "title": ["Pep Guardiola", "madde"]})
        self.assertEqual(self.r["fresh"]["bio"], {"born": "1970-01-02", "nation": "İtalya", "nations": ["İtalya", "Arjantin"]})
        self.assertEqual([x[2:4] for x in self.r["fresh"]["career"]], [["Villarreal", "Yardımcı antrenör"], ["Some Town FC", ""], ["Villarreal", ""]])
        self.assertEqual(self.r["local"], ["tr", [[2024, None, "Trabzonspor", "", None, None, None, None, "", ""]]])

    def test_few_requests_and_calm_when_the_source_rests(self):
        self.assertEqual(self.r["cost"], [["en madde Okan Buruk", "tr madde Okan Buruk"], 1])
        self.assertEqual(self.r["again"], [0, 0])
        self.assertEqual(self.r["reread"], ["kulüp", ["en madde Galatasaray S.K. (football)", "en madde Okan Buruk", "tr madde Okan Buruk"]])
        self.assertEqual(self.r["kept"], [True, 11, 1])              # 429: eldeki kart kalır
        self.assertEqual(self.r["wait"], [False, True, True])        # elde kart yoksa "bekle" ve kısa süreli yanıt
        self.assertEqual(self.r["back"], [True, [[2019, None, "Arsenal", "", 378, 229, 74, 75, "2019-12-22", ""]]])
        self.assertEqual(self.r["bad"], [400, 400])

    def test_old_route_uses_the_same_person(self):
        o = self.r["old"]
        self.assertEqual([r["Takım"] for r in o["rows"]], ["Galatasaray", "İstanbul Başakşehir", "Çaykur Rizespor", "Akhisarspor", "Göztepe", "Sivasspor", "Gaziantepspor", "Elazığspor", "Türkiye U21", "Türkiye U19", "Türkiye (Yardımcı antrenör)"])
        self.assertEqual({k: o["rows"][0][k] for k in ("Dönem", "O", "G", "B", "M")}, {"Dönem": "2022 – Devam", "O": "228", "G": "162", "B": "32", "M": "34"})
        self.assertIsNone(o["rows"][-1]["O"])
        self.assertEqual(o["bio"], {"b": "19 Ekim 1973", "u": "Türkiye", "c": "Galatasaray", "h": "1,69 m"})
        self.assertEqual([o["about"], o["lang"], o["hon"][:2], o["other"]], ["Okan Buruk, Türk teknik direktör.", "tr", [True, "2026-12-24"], []])   # başarıların kaynak tarihi; API-Football'a istek yok
        self.assertEqual(self.r["oldWrong"], [0, "", False])         # doğrulanamayan kişinin yerine adaşı gösterilmez

    def test_dead_paths_stay_removed(self):
        w = WORKER.read_text(encoding="utf-8")
        for name in ("apiFootballCoachCareer", "apiFootballCoachSearch", "wikiManagerRows", "wikiManagerStats", "wikiTrAbout", "wikiInfobox("):
            self.assertNotIn(name, w)


if __name__ == "__main__":
    unittest.main()
