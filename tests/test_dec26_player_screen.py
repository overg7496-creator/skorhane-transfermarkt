"""Madde 17 ve 23 (26 Ara): yeni oyuncu ve teknik direktör ekranı.

Kök nedenler (canlıda görüldü): bağlantısı olmayan oyuncularda "MEVKİ BİLİNMİYOR" ve boş sekmeler; takvim yılı liglerinde sezon adı bir yıl geri ve satır kaybı; arşiv oyuncularında
transferlerin tarihi, türü ve bedeli kayıp; kelime kelime çevrilen ödül adları; İngilizce arayüzde Türkçe kalan metinler. Gerçek yanıtlar tests/fixtures/player_screen.json içindedir;
beklenen adlar (honour_titles.json, player_names.json) tek tek okunmuş listelerdir."""
import json
import os
import re
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGE = ROOT / "public/index.html"
WORKER = ROOT / "SkorHane-Worker.js"
# Arayüzde çevrilmesi gereken Türkçe sözcükler; özel ad olarak kalanlar (Süper Lig, Konferans Ligi, sakatlık adları) bu listede yoktur.
TR_UI = re.compile(r"(?<!\w)(Maç|Maçlar|maç|Gol|gol|Asist|asist|Dakika|dakika|dk|Puan|puan|Sezon|sezon|sezonu|Yaş|yaş|Boy|Ayak|Forma|forma|Kulüp|kulüp|Kariyer|Özet|Analiz|Kupa|kupa|Kupalar|"
                   r"Başarılar|Sakatlık|Sakatlıklar|Transferler|Kaynak|kaynakta|beri|kadar|gün|Gün|galibiyet|Galibiyet|Beraberlik|Mağlubiyet|Takip|Karşılaştır|Doğum|Uyruk|Bonservis|Bedelsiz|Kiralık|"
                   r"kulübünden|takımından|kayıtları|kayıt|görev|müsabaka|Tümü|Geçmiş|eskiye|Altyapı|yedek|Millî|millî|Toplam|Profil|Teknik|direktör|aç|göster|seç|veya|ve|ile|için)(?!\w)")
# Çeviride kalmaması gereken İngilizce sözcükler; yalnız özel adların içindekiler ayıklanır.
EN = re.compile(r"(?<![^\W\d_])(of|the|year|month|season|players?|coach|manager|winners?|runners?|third|second|first|best|young|awards?|trophy|league|cup|championship|team|goal|golden|boot|shoe|glove|man|match|"
                r"tournament|promotion|division|world|national|european|youth|hall|fame|record|most|scorer)(?![^\W\d_])", re.I)
EN_NAMES = re.compile(r"The Best FIFA|The Athletic|World Soccer|Golden (?:Boy|Foot)|Goal NXGN|Leagues Cup|Joy Awards|EFL Trophy|K League(?: \d)?|USL (?:Championship|League (?:One|Two))|Match of the Day|Division d'Honneur")


def run(script, *args, playwright=False, timeout=150):
    env = dict(os.environ)
    if playwright and not env.get("NODE_PATH"):
        env["NODE_PATH"] = subprocess.run(["npm", "root", "-g"], capture_output=True, text=True).stdout.strip()
    p = subprocess.run(["node", "--no-warnings", str(ROOT / "tests/js" / script), *map(str, args)], capture_output=True, text=True, timeout=timeout, env=env)
    if p.returncode:
        raise AssertionError(p.stderr[-3000:])
    return json.loads(p.stdout.strip().splitlines()[-1])


def has_playwright():
    if not shutil.which("node") or not shutil.which("npm"):
        return False
    root = os.environ.get("NODE_PATH") or subprocess.run(["npm", "root", "-g"], capture_output=True, text=True).stdout.strip()
    return subprocess.run(["node", "-e", "require('playwright')"], env=dict(os.environ, NODE_PATH=root), capture_output=True).returncode == 0


@unittest.skipUnless(has_playwright(), "playwright gerekli")
class PlayerScreenTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r = run("player_screen.js", PAGE, playwright=True, timeout=240)

    def tab(self, name, tab):
        return self.r[name]["tabs"][tab]["text"]

    def test_every_tab_is_clean_in_all_sizes_themes_and_languages(self):
        self.assertEqual(set(self.r), {"tr360", "tr430", "en390", "td360", "td412", "tden"})
        for name, r in self.r.items():
            with self.subTest(name):
                self.assertNotIn("fatal", r, r.get("fatal"))
                self.assertEqual(r["errors"], [])
                self.assertEqual(set(r["asked"].values()), {1}, r["asked"])                         # her uç bir kez sorulur
                self.assertEqual(r["sticky"], [True, 54])                                              # sekme çubuğu başlığın altında yapışık kalır
                self.assertGreaterEqual(min(r["touch"]), 44)
                want = {"profil", "kariyer", "kupalar", "basarilar"} if name.startswith("td") else {"ozet", "analiz", "maclar", "kariyer", "kariyer-milli", "kariyer-toplam", "piyasa", "basarilar", "sakatliklar", "transferler"}
                self.assertEqual(set(r["tabs"]), want)
                for tab, x in r["tabs"].items():
                    with self.subTest(tab=tab):
                        self.assertEqual([x["bad"], x["small"], x["wide"], x["flow"], x["cards"] > 0], [[], [], [], False, True])

    def test_player_tabs_show_the_source_facts(self):
        want = {
            "ozet": ["Trabzonspor Gine-Bissau · Santrfor", "Yaş 22 28 Haz 2004", "Boy 1,86 m", "Ayak Sol", "Sözleşme sonu 30 Haz 2030", "20 Maç 10 Gol 4 Asist 1.196 Dakika", "Süper Lig Trabzonspor 7 4 2 7,4",
                     "Kaynak: PitchAPI maç verisi · Wikipedia Franculino Djú (22 Ara 2026, CC BY-SA) · Transfermarkt kayıtları"],
            "analiz": ["Aynı mevkideki 79 hücum oyuncusu", "Gol Ligde 4. 0,86 96"],
            "maclar": ["Tümü 22", "Bütün müsabakalar 22 Maç 12 Gol 4 Asist", "26 Eki G Çaykur Rizespor Trabzonspor 3 4 9,0 90 dk 2 gol"],
            "kariyer": ["Kulüp kariyeri 2021/22 – 2026/27 131 Maç 66 Gol 17 Asist 7.650 Dakika", "Trabzonspor 2026’dan beri 7 4", "FC Midtjylland 2023–2026 80 40"],
            "kariyer-milli": ["Gine-Bissau A millî takım · İlk maç 11 Eyl 2023, son maç 29 Eyl 2026 · forma 10 18 3"],
            "kariyer-toplam": ["149 Maç 69 Gol", "FC Midtjylland 2023/24 – 2026/27 121 59 15", "Trabzonspor 2026/27 10 7 2"],
            "piyasa": ["9 kayıt", "En yüksek değeri 22 mn € · 15 Ara 2025", "1,2 mn € 19 Eyl 2023 · FC Midtjylland · 19 yaş +200 bin €"],
            "basarilar": ["3 kupa UEFA Gençlik Ligi Benfica Altyapı · 2021/22", "Danimarka Superliga FC Midtjylland · 2023/24", "Danimarka Superliga Ayın Golü 2025 2×", "Kupalar: Wikipedia (26 Ara 2026, CC BY-SA)"],
            "sakatliklar": ["7 Sakatlık 298 Gün 36 Kaçırdığı maç", "8 Ağu 2025 Kadro dışı", "Bitiş tarihi kaynakta yok"],
            "transferler": ["2 transfer Bilinen bonservis toplamı 25 mn €", "2 Eyl Trabzonspor FC Midtjylland kulübünden Bonservis 25 mn €", "Altyapı ve yedek takım geçişleri (2)"],
        }
        for tab, texts in want.items():
            for run_name in ("tr360", "tr430"):
                for t in texts:
                    with self.subTest(tab=tab, run=run_name, text=t):
                        self.assertTrue(t in self.tab(run_name, tab), self.tab(run_name, tab)[:900])

    def test_coach_tabs_show_verified_numbers_and_newest_club_first(self):
        t = self.tab("td360", "kariyer")
        for x in ("7 görev 632 Maç %61,7 Galibiyet 2,05 Maç başına puan", "Paris Saint-Germain 5 Tem 2023’ten beri %68,2 galibiyet 198 maç 135 G 36 B 27 M 484–191 gol 2,23 puan/maç", "Asturias Bölge karması · 1999–2000 2 0"):
            self.assertIn(x, t)
        cups = self.tab("td360", "kupalar")
        self.assertIn("23 Kupa 2 Takım Paris Saint-Germain Ligue 1 2023/24, 2024/25, 2025/26 3×", cups)          # ikincilikler sayıya girmez
        self.assertIn("FIFA Kulüpler Dünya Kupası 2025 · İkincilik", cups)
        self.assertLess(cups.index("Paris Saint-Germain Ligue 1"), cups.index("Barcelona La Liga"))
        self.assertIn("Kaynak: Wikipedia Luis Enrique (23 Ara 2026, CC BY-SA)", cups)
        for name in ("td360", "td412", "tden"):
            self.assertEqual(self.r[name]["fav"], [["Luis Enrique", "coach", "Luis Enrique"]])                      # takip edilen teknik direktör yine teknik direktör olarak açılır

    def test_english_interface_has_no_turkish_left_but_names(self):
        for name in ("en390", "tden"):
            for tab, x in self.r[name]["tabs"].items():
                text = re.sub(r"About .*?Source:", "Source:", x["text"])                                               # tanıtım metni kaynağın dilinde kalır
                with self.subTest(name, tab=tab):
                    self.assertEqual([m.group(0) for m in TR_UI.finditer(text)], [])
                    self.assertEqual([t for t in x["labels"] if TR_UI.search(t)], [])
        for tab, texts in {"ozet": ["Guinea-Bissau · Striker", "Height 1.86 m", "Market value €22m", "Nationality Guinea-Bissau, Portugal"], "maclar": ["26 Oct W Çaykur Rizespor Trabzonspor 3 4 9.0 90 min 2 goals", "1 goal 1 assist"],
                           "analiz": ["Per 90 Percentile", "75.9%"], "piyasa": ["+€200k"], "basarilar": ["3 trophies UEFA Youth League", "Danish Superliga Goal of the Month"], "sakatliklar": ["7 Injuries 298 Days 36 Matches missed"]}.items():
            for t in texts:
                with self.subTest(tab=tab, text=t):
                    self.assertIn(t, self.tab("en390", tab))
        self.assertIn("198 matches 135 W 36 D 27 L 484–191 goals", self.tab("tden", "kariyer"))
        self.assertIn("23 Trophies 2 Teams Paris Saint-Germain Ligue 1", self.tab("tden", "kupalar"))

    def test_names_fees_and_transfer_rows(self):
        r = run("player_names.js", PAGE, playwright=True)
        self.assertEqual(r["errors"], [])
        self.assertEqual(r["wrong"], [], r["wrong"][:10])
        self.assertEqual(r["money"], {"€22.50m": 22.5e6, "16,5 mil. €": 16.5e6, "16,50 mil. €": 16.5e6, "€65.0K": 65e3, "€4.00M": 4e6, "500 bin €": 5e5, "3,5 milyon €": 3.5e6, "€3.500.000": 3.5e6, "500.000 €": 5e5, "995000": 995000,
                                      "€1.2bn": 1.2e9, "1,2 mrd €": 1.2e9, "750 tsd. €": 75e4, "Bedelsiz": None, "draft": None, "": None, "null": None, "0": 0, "1250000": 1250000})
        self.assertEqual(r["till"], ["2025’e kadar", "2026’ya kadar", "2027’ye kadar", "2028’e kadar", "2029’a kadar", "2030’a kadar", "2031’e kadar", "2040’a kadar", "30 Haz 2027 tarihine kadar"])
        self.assertEqual(r["guess"], {"Inter Miami CF": "", "Inter": "ita.1", "Arsenal FC": "eng.1", "Arsenal Kyiv": "", "Galatasaray": "tur.1", "Barcelona SC": ""})
        self.assertEqual(r["region"], [["Asturias", "Bölge karması", False], ["Katalonya", "Bölge karması", False], ["İspanya", "A millî takım", True], ["İspanya", "U23 millî takımı", True]])
        self.assertEqual(r["loan"], [["2026-08-20", "Bodrum FK", "İstanbul Başakşehir", "k", None, "2099-06-30", 0], ["2024-07-01", "Altınordu FK", "Bodrum FK", "b", 400000, "", 0]])
        self.assertEqual(r["home"], [["2023-07-01", "Benfica U23", "FC Midtjylland", "s", None, "", 0], ["2022-07-01", "Benfica U19", "Benfica U23", "", None, "", 1]])
        self.assertEqual(r["about"], ["Vincenzo Montella, İtalyan teknik direktör ve eski millî futbolcudur.", "Jürgen Norbert Klopp, Alman teknik direktördür. Almanya millî futbol takımının teknik direktörlüğünü yapmaktadır.", "",
                                      "Kerem, Süper Lig kulüplerinden Fenerbahçe'de forma giyen Türk futbolcudur.", "Kerem, Galatasaray takımında forma giyen futbolcudur."])
        self.assertEqual(r["exo"], ["Bayern Münih", "Bayern Münih Altyapı", "Kızılyıldız", "Milan", "İstanbul Başakşehir", "Benfica", "Sporting Lizbon B Takımı", "AS Roma", "FC Porto"])
        self.assertEqual([r["undated"], r["unsure"]], [[["2021", "Ajax", "Fulham", "b", 5000000, "", 0]], 1])
        # Altyapıdan ya da yedek takımdan yükselmek transfer sayılmaz (190 canlı kartın 89'unda sayılıyordu)
        self.assertEqual(r["youth"], {"side": "3 transfer", "rows": [["2025", "Gent", "Club Brugge kulübünden · 2026’ya kadar", "Kiralık", 0], ["2024", "Lugo", "Club Brugge kulübünden", "Kiralık", 0], ["2023", "Club Brugge", "Club NXT takımından yükseldi", "", 0],
                                      ["2022", "Club NXT", "Betis kulübünden", "Bonservis", 0], ["2021", "Betis", "B takımından yükseldi", "", 0], ["2018", "Betis B Takımı", "Altyapısından", "", 1]]})
        self.assertEqual(r["first"], {"side": "1 transfer", "rows": [["2013", "Litex Lovech", "Horizonte kulübünden", "Bedel bilinmiyor", 0], ["2012", "Horizonte", "Altyapısından yükseldi", "", 0]]})

    def test_newer_club_than_the_article(self):
        """Maddesi yeni transferi yazmayan oyuncu (Stênio Júnior): yeni kulüp maç kayıtlarımızdan gelir; belirsiz durumda hiçbir şey eklenmez."""
        r = run("player_names.js", PAGE, playwright=True)["newer"]
        self.assertEqual(r["moved"], {"n": ["Chonburi FC", 2026, 13, 4, "Rayong"], "moves": [[2026, "Rayong", "Chonburi FC", 1]],
                                      "spans": [["Chonburi FC", 2026, None, 1, 0, 13], ["Rayong", 2024, 2026, 0, 0, 58], ["Chiangmai", 2023, 2024, 0, 0, 9]]})
        self.assertEqual({k: v for k, v in r.items() if k != "moved"}, {"spelling": None, "same": None, "fresh": None, "known": None, "empty": None})


@unittest.skipUnless(shutil.which("node"), "node gerekli")
class HonourNameTests(unittest.TestCase):
    def test_1228_real_titles(self):
        data = json.loads((ROOT / "tests/fixtures/honour_titles.json").read_text(encoding="utf-8"))
        r = run("honour_titles.mjs", PAGE, ROOT / "tests/fixtures/honour_titles.json")
        self.assertEqual(len(r), len(data["titles"]))
        self.assertGreaterEqual(len(data["expected"]), 160)
        for t, want in data["expected"].items():
            with self.subTest(t):
                self.assertEqual(r[t][1], want)
        left = sorted(t for t, v in r.items() if v[2])
        self.assertLessEqual(len(left), 9, left)                                                                       # yalnız adı çevrilemeyen yerel yarışma ve rekor cümleleri
        for t in left:
            self.assertRegex(r[t][1], r"\((?:adı|ayrıntısı) kaynakta İngilizce\)$")                                   # yarım çeviri gösterilmez; durum dürüstçe yazılır
        for t, v in r.items():
            if not v[2]:
                with self.subTest(t):
                    self.assertEqual(EN.findall(EN_NAMES.sub(" ", v[1])), [], v[1])
                    self.assertNotRegex(v[1], r"undefined|\bLigi Ligi\b|\bKupası Kupası\b|  |^\s*$")

    def test_place_year_record_and_period_of_page_honours(self):
        r = run("honours_roles.mjs", WORKER)
        self.assertEqual(r["emre"], [["player", "İstanbul Başakşehir", False, "Turkish Cup|runner-up|2016–17|", "Süper Lig|runner-up|2016–17,2018–19|", "Süper Lig|third|2015–16,2017–18|"],
                                     ["player", "Turkey", False, "FIFA World Cup|third|2002|", "UEFA Euro|semifinalist|2008|"], ["player", "Individual", True, "FIFA 100|||", "Pirata d'Oro (Inter Milan Player of the Year)||2002–03|"],
                                     ["player", "Orders", True, "Turkish State Medal of Distinguished Service||2002|"], ["manager", "İstanbul Başakşehir", False, "Turkish Cup|runner-up|2022–23|"]])
        self.assertEqual([[g[0], g[2]] for g in r["gunes"]], [["manager", False], ["manager", True]])                 # ödüller takım kupası sayılmaz
        self.assertEqual([[g[0], g[1], g[2]] for g in r["zidane"]], [["manager", "Real Madrid", False], ["manager", "Records", True], ["player", "Records", True], ["player", "", False]])
        self.assertIn("Longest unbeaten run in Real Madrid history|||40 games", r["zidane"][1])
        # "Records" başlığının altındaki "Manager" bölümü (canlıda Zidane 11 yerine 13 kupa görünüyordu); başlık hangi biçimde yazılırsa yazılsın sonuç aynı, sonraki bölüm etkilenmez
        self.assertEqual([[g[:3] + [len(g) - 3] for g in x] for x in r["rekor"]], [[["manager", "Real Madrid", False, 1], ["manager", "Records", True, 3], ["player", "Cannes", False, 2]]] * 3)
        self.assertEqual(r["kocaman"], [["player", "", False, "Turkish Cup||1987–88,1988–89|"], ["manager", "", False, "Turkish Cup||2016–17,2017|", "Süper Kupa|||"]])
        self.assertEqual(r["diger"], [["unknown", "Turkey national under-17 football team", False, "FIFA U-17 World Championship|fourth|2005|"], ["unknown", "Mainz 05", False, "2. Bundesliga promotion|third|2003–04|"],
                                      ["unknown", "Individual", True, "The Best FIFA Men's Coach|runner-up|2017|", "Football Extravaganza's League of Legends||2011|", "UEFA Cup Winners' Cup top scorer||1997|"]])
        # Sayfa dönemleri ayırmıyorsa yıl ve kulüp karşılaştırılır; ayrılamayan satır "unknown" kalır
        self.assertEqual(r["korkmaz"], [["player", "Galatasaray", False, "Süper Lig||1987–88,2001–02|", "UEFA Super Cup||2000|"], ["manager", "Galatasaray", False, "Turkish Super Cup||2008|"], ["player", "Turkey", False, "FIFA World Cup|third|2002|"],
                                        ["unknown", "Order", True, "Turkish State Medal of Distinguished Service|||"]])
        self.assertEqual(r["kis"], [["manager", "Porto", False, "UEFA Cup||2004–05|"], ["unknown", "Porto", False, "UEFA Cup||2003–04|"], ["player", "Porto", False, "UEFA Cup||1999–2000|"]])


@unittest.skipUnless(shutil.which("node"), "node gerekli")
class PlayerMoveTests(unittest.TestCase):
    """Kariyer satırlarından türetilen transferler. Beklenenler gerçek maddelerin bilgi kutularından elle çıkarıldı (tests/fixtures/player_boxes.json)."""
    @classmethod
    def setUpClass(cls):
        cls.r = run("player_moves.mjs", WORKER)

    def test_real_careers(self):
        real = self.r["real"]
        self.assertEqual(real["Ilyes Hamache"], [[2021, "Valenciennes", "Valenciennes", "a", 0, 1], [2024, "Valenciennes", "Schalke 04", "", 0, 0], [2025, "Schalke 04", "Amiens", "k", 2026, 0], [2026, "Schalke 04", "Cambuur", "", 0, 0]])
        self.assertEqual(real["Cristiano Ronaldo"], [[2002, "Sporting CP", "Sporting CP B", "a", 0, 1], [2002, "Sporting CP B", "Sporting CP", "a", 0, 0], [2003, "Sporting CP", "Manchester United", "", 0, 0], [2009, "Manchester United", "Real Madrid", "", 0, 0],
                                                     [2018, "Real Madrid", "Juventus", "", 0, 0], [2021, "Juventus", "Manchester United", "", 0, 0], [2023, "Manchester United", "Al-Nassr", "", 0, 0]])
        self.assertEqual(real["Michael Olise"], [[2019, "Reading", "Reading", "a", 0, 1], [2021, "Reading", "Crystal Palace", "", 0, 0], [2024, "Crystal Palace", "Bayern Munich", "", 0, 0]])
        self.assertEqual(real["Tiago Dantas"][:4], [[2018, "Benfica", "Benfica B", "a", 0, 1], [2019, "Benfica B", "Benfica", "a", 0, 0], [2020, "Benfica", "Bayern Munich", "k", 2021, 0], [2021, "Benfica", "Tondela", "k", 2022, 0]])
        # Altyapıda Morelia yılları A takım kariyerinden sonra: ilk kulübün çıkışı Morelia değildir
        self.assertEqual(real["Ariel Uribe"][:3], [[2017, "Santiago Wanderers", "Santiago Wanderers", "a", 0, 1], [2017, "Santiago Wanderers", "Morelia", "", 0, 0], [2020, "Morelia", "Deportes Antofagasta", "k", 2020, 0]])
        self.assertEqual([m[1:4] for m in real["Dylan Louiserre"]], [["Le Havre", "Le Havre II", "a"], ["Le Havre II", "Le Havre", "a"], ["Le Havre", "Avranches", "k"], ["Le Havre", "Niort", ""], ["Niort", "Guingamp", ""]])
        self.assertEqual([m[1:4] for m in real["Ángel Baena"]], [["Betis", "Betis B", "a"], ["Betis B", "Lugo", ""], ["Lugo", "Wisła Kraków", ""], ["Wisła Kraków", "Widzew Łódź", ""], ["Widzew Łódź", "Sabadell", ""]])
        self.assertEqual([m[1:5] for m in real["Jacopo Segre"]][1:3], [["Torino", "Piacenza", "k", 2017], ["Torino", "Piacenza", "k", 2018]])   # iki ayrı kiralık
        self.assertEqual([(k, m) for k, l in real.items() for m in l if m[1] == m[2] and m[3] != "a"], [])

    def test_reserve_teams_namesakes_and_split_rows(self):
        r = self.r
        self.assertEqual(r["names"], [[2018, "Valencia", "Valencia Mestalla", "a", 0, 1], [2020, "Valencia Mestalla", "Valencia", "a", 0, 0], [2023, "Valencia", "Club NXT", "", 0, 0], [2024, "Club NXT", "Club Brugge", "a", 0, 0]])
        self.assertEqual(r["north"], [[2019, "Athletic Bilbao", "Bilbao Athletic", "a", 0, 1], [2021, "Bilbao Athletic", "Athletic Bilbao", "a", 0, 0]])
        self.assertEqual(r["namesake"], [[2015, "", "Nacional", "", 0, 0], [2018, "Nacional", "Nacional", "", 0, 0]])   # Uruguay ve Portekiz
        self.assertEqual(r["down"], [[2015, "", "Kulüp", "", 0, 0], [2020, "Kulüp", "Kulüp II", "a", 0, 0], [2022, "Kulüp II", "Başka", "", 0, 0]])
        self.assertEqual(r["split"], [[2015, "", "Kulüp", "", 0, 0], [2020, "Kulüp", "Başka", "", 0, 0]])
        self.assertEqual(r["loan"], [[2019, "", "Benfica", "", 0, 0], [2020, "Benfica", "Bayern Munich", "k", 2021, 0]])
        self.assertEqual(r["detail"], [[2024, "", "Schalke 04", "b", 0, 0, "2024-07-01", 1000000], [2026, "Schalke 04", "Cambuur", "s", 0, 0, "2026-07-10", 0]])

    def test_reserve_teams_known_by_name(self):
        kinds = {a: k for a, b, k in self.r["marks"]}
        self.assertEqual({a for a, k in kinds.items() if k == "a"}, {"Perth Glory NPL", "Kairat-Zhastar", "Red Bull Juniors", "Galatasaray A2", "Portland Timbers 2", "MNUFC2", "Dynamo-3 Kyiv", "Real Madrid Castilla", "Jong PSV"})
        self.assertEqual({a for a, k in kinds.items() if k == ""}, {"Kairat Moscow", "Boca Juniors", "Atlético Madrid", "Inter Milan"})   # başka kulüpler
        self.assertEqual(kinds["Schalke 04"], "aynı")

    def test_positions_written_with_list_templates(self):
        self.assertEqual(self.r["positions"], [["W", "AM"], ["CB", "RB"], ["MF", "FW"], ["MF", "LW"], ["GK"]])
        self.assertEqual({k: self.r["pos"][k] for k in ("Michael Olise", "Ariel Uribe", "Ilyes Hamache")}, {"Michael Olise": ["W", "AM"], "Ariel Uribe": ["AM", "W"], "Ilyes Hamache": ["W"]})


@unittest.skipUnless(shutil.which("node"), "node gerekli")
class PlayerRecordTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r = run("player_records.mjs", WORKER)

    def test_archive_rows_keep_date_kind_and_fee(self):
        want = [["2027-06-30", "SC Heerenveen", "Pogon Szczecin", "Kiralıktan dönüş", None, "26/27", "", 0], ["2025-09-18", "Without Club", "Pogon Szczecin", "Transfer", None, "25/26", "", 0],
                ["2025-07-01", "SC Heerenveen", "Without Club", "Transfer", None, "25/26", "", 0], ["2022-07-19", "Örebro SK", "SC Heerenveen", "Kiralık", 500000, "22/23", "2023-06-30", 0],
                ["", "Tarihsiz A", "Örebro SK", "Bedelsiz", None, "20/21", "", 0], ["2018-01-01", "Malmö FF U17", "Malmö FF U19", "Transfer", None, "17/18", "", 1]]
        for source in ("raw", "db"):
            rows = [[*x[:4], int(re.sub(r"\D", "", x[4])) if x[4] else None, *x[5:]] for x in self.r[source]]
            with self.subTest(source):
                self.assertEqual(rows, want)

    def test_twin_season_rows_become_one(self):
        self.assertEqual(self.r["twin"], [["2026/27", "Orlando Pirates", 12, 3, 2, 11, 980]])
        self.assertEqual(self.r["newer"], [["2026/27", "Orlando Pirates", 12, 3, None, None, None]])                  # eski satırın dakikası yeni maç sayısına yazılmaz

    def test_league_name_alone_does_not_choose_a_country(self):
        d = self.r["div"]
        self.assertEqual({k: d[k] for k in ("Primera División", "2. Liga", "2. Liga (Slovakia)", "Regionalliga", "Championnat National")}, dict.fromkeys(("Primera División", "2. Liga", "2. Liga (Slovakia)", "Regionalliga", "Championnat National"), ""))
        self.assertEqual([d["Uruguayan Primera División"], d["Chilean Primera División"], d["Argentine Primera División"], d["2025 Campeonato Brasileiro Série A"], d["TFF Second League"], d["TFF First League"], d["Eerste Divisie"]],
                         ["uru.1", "chi.1", "arg.1", "bra.1", "tur.3", "tur.2", "ned.2"])


class PageStyleTests(unittest.TestCase):
    def test_every_style_block_is_closed_and_balanced(self):
        html = PAGE.read_text(encoding="utf-8")
        self.assertEqual(len(re.findall(r"<style\b", html)), html.count("</style>"))
        for m in re.finditer(r"<style\b([^>]*)>(.*?)</style>", html, re.S):
            css = re.sub(r"/\*.*?\*/", "", m.group(2), flags=re.S)
            with self.subTest(m.group(1).strip() or css[:40]):
                self.assertEqual(css.count("{"), css.count("}"))
                self.assertNotIn("<style", css)


if __name__ == "__main__":
    unittest.main()
