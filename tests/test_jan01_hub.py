"""1 Ocak 2027: Futbol Merkezi (arşiv, millî takımlar, ödüller, rekorlar), UEFA, FIFA ve Medya sayfaları."""
import unittest

from test_dec26_player_screen import PAGE, ROOT, has_playwright, run

WORKER = str(ROOT / "SkorHane-Worker.js")


class HubServerTests(unittest.TestCase):
    """Ödül, rekor ve katsayı sayfaları merkez nesnesinde hazır durur; günde bir kez arka planda okunur."""

    @classmethod
    def setUpClass(cls):
        cls.r = run("hub_pages.mjs", WORKER)

    def test_award_lists_are_complete(self):
        a = self.r["a1"]
        self.assertEqual((a["ok"], a["title"], a["url"], a["updated"]), (True, "Ballon d'Or", "https://en.wikipedia.org/wiki/Ballon_d'Or", "2026-12-30"))
        # Açıklama tablosu, ara başlık ve iptal edilen yıl kazanan sayılmaz; ad, ülke (Türkçe), kulüp ve fotoğraf birlikte gelir.
        self.assertEqual(a["w"][0], [2026, "Harry Kane", "Harry Kane", "İngiltere", "Bayern Munich", True])
        self.assertEqual([x[0] for x in a["w"]], [2026, 2023, 2019, 2018, 2017, 1956])
        self.assertEqual(a["podium"], {"2023": [[2, "Erling Haaland"]], "1956": [[2, "Alfredo Di Stéfano"], [3, "Raymond Kopa"]]})
        # Paylaşılan ödülde herkes kendi kulübüyle; değer sütunu (gol) da okunur; kadınlar bölümü karışmaz.
        self.assertEqual(self.r["gerd"][:3], [[2025, "Viktor Gyökeres", "Sporting CP", 54], [2024, "Harry Kane", "Bayern Munich", 52], [2024, "Kylian Mbappé", "Paris Saint-Germain", 52]])
        # Puskás: her yılın ayrı tablosu; millî takım golünde takım ülke adıdır.
        self.assertEqual((self.r["puskas"][0], self.r["puskas"][-1]), ([2013, "Hamit Altıntop", "Türkiye", "Türkiye", "Kazakistan"], [2009, "Cristiano Ronaldo", "Manchester United", "Portekiz", "Porto"]))
        self.assertEqual((self.r["wcball"][0], self.r["wcboot"][0]), (["2022", "Lionel Messi"], ["2022", "Kylian Mbappé", 8]))
        self.assertFalse(self.r["bad"]["available"])
        self.assertEqual(self.r["missing"], [False, "Kazananlar listesi şu anda okunamadı."])

    def test_record_lists_carry_photo_country_and_article(self):
        n, asof, first, second = self.r["goals"]
        self.assertEqual((n, asof, first["total"], first["active"], first["country"], first["wiki"], bool(first["photo"])), (14, "23 December 2026", 992, True, "Portekiz", "Cristiano Ronaldo", True))
        self.assertEqual((second["player"], second["active"]), ("Oyuncu 1", False))
        n, asof, first, second = self.r["apps"]
        # Aynı oyuncunun kulüp satırları tek satırdır; son kulüp kalır, U23 takımı kulüp sayılmaz.
        self.assertEqual((n, asof, first["total"], first["extra"], first["team"], first["wiki"], second), (12, "13 December 2026", 1461, "GK", "Fluminense", "Fábio (footballer, born 1980)", "Şili"))
        n, first, third, fourth, active = self.r["intl"]
        self.assertEqual((n, first["total"], first["span"], first["active"], third, fourth, active), (70, 146, "234", False, "ABD Virjin Adaları", "Gürcistan", True))
        self.assertLessEqual(self.r["most"], 50)  # fotoğraflar 50'şer sorulur
        self.assertEqual(self.r["asOf"], ["13 December 2026", "13 December 2026", "24 September 2026", ""])

    def test_uefa_page(self):
        u = self.r["uefa"]
        self.assertEqual((u["n"], u["asOf"], u["next"]), ([22, 12], "17 December 2026", "2028/29"))
        self.assertEqual({k: u["tr"][k] for k in ("rank", "prev", "name", "tr", "code", "teams", "cl", "el", "ecl")}, {"rank": 9, "prev": 9, "name": "Turkey", "tr": "Türkiye", "code": "tur.1", "teams": [4, 5], "cl": 4, "el": 2, "ecl": 1})
        self.assertEqual([s["season"] for s in u["tr"]["seasons"]], ["2022–23", "2023–24", "2024–25", "2025–26", "2026–27"])
        self.assertEqual((u["last"]["tr"], u["last"]["code"]), ("Kosova", ""))
        self.assertEqual((u["c0"]["name"], u["c0"]["prev"], u["c0"]["total"], u["c0"]["code"], u["c0"]["logo"]), ("Bayern Munich", 3, 133.5, "ger.1", ""))
        self.assertTrue(u["c1"]["logo"].endswith("a" * 64 + ".webp"))  # kulübün arması kendi defterimizden, madde bağlantısıyla

    def test_fifa_members_and_names(self):
        self.assertEqual(self.r["conf"], {"UEFA": 55, "AFC": 46, "CAF": 54, "CONCACAF": 35, "CONMEBOL": 10, "OFC": 11})
        self.assertEqual((self.r["confs"], self.r["codes"]), (["UEFA", "OFC", ""], []))
        self.assertEqual(self.r["names"], ["Hong Kong", "Yeni Zelanda", "Saint Vincent ve Grenadinler", "Sovyetler Birliği"])

    def test_pages_are_read_once_a_day_and_never_lost(self):
        self.assertEqual(self.r["second"], 0)  # ikinci istek kaynağa gitmez
        seen = self.r["steps"]["seen"]
        self.assertEqual((self.r["steps"]["keys"], len(seen), len(set(seen))), (19, 9, 9))  # kalan dokuz sayfa dakikada bir, birer kez
        self.assertEqual(self.r["quiet"], 0)
        self.assertEqual(self.r["kept"], [True, 6, True, True])  # kaynak bozulunca son doğru liste durur; öteki sayfalar tazelenir

    def test_first_screen_summary(self):
        h = self.r["home"]
        self.assertEqual(h["aw"], ["ballon", "gerdmuller", "puskas", "wcboot", "wcgoldenball"])
        self.assertEqual((h["ballon"][0]["name"], h["ballon"][0]["label"], h["gerd"][0]["name"]), ("Harry Kane", "2026", "Viktor Gyökeres"))
        self.assertEqual({k: (v["name"], v["total"]) for k, v in h["rec"].items()}, {"goals": ("Cristiano Ronaldo", 992), "apps": ("Fábio", 1461), "intl": ("Cristiano Ronaldo", 146)})


class NationFactTests(unittest.TestCase):
    """211 millî takımın 160'ında teknik direktör ve künye boştu: madde ekranı açan kullanıcıda tek tek okunuyor, kaynağın hız sınırına takılıyordu."""

    @classmethod
    def setUpClass(cls):
        cls.r = run("nation_facts.mjs", WORKER)

    def test_real_boxes(self):
        n = self.r["nt"]
        self.assertEqual(n["Turkey"], {"nk": "Ay-Yıldızlılar", "as": "TFF", "fx": [5, "2004-06"], "fn": [67, "1993-10"], "g1": ["Romanya", "2-2", "1923-10-26"], "gw": ["Suriye", "7-0", "1949-11-20"],
                                       "gl": ["Polonya", "0-8", "1968-04-24"], "wc": [3, 1954, "Üçüncü", [2002]], "rc": ["Avrupa Şampiyonası", 6, 1996, "Yarı final", [2008]]})
        # Selefinin (SSCB) sonucu Rusya'ya yazılmaz; ortak sayıda hangi adla alındığı söylenir.
        self.assertEqual((n["Russia"]["wc"], n["Serbia"]["wc"]), ([4, 1994, "Çeyrek final", [2018]], [13, 1930, "Dördüncü", [1930, 1962], "Yugoslavya"]))
        self.assertEqual(len(n["Argentina"]["rc"][4]), 16)  # bütün şampiyonluklar; liste yarıda kesilmez
        self.assertEqual(n["United States"]["rc"], ["Altın Kupa", 20, 1985, "Şampiyon", [1991, 2002, 2005, 2007, 2013, 2017, 2021]])  # ilk sırada Olimpiyat yazsa da kıta kupası okunur
        self.assertNotIn("rc", n["Slovakia"])  # karışık yazılmış alan yanlış okunmaz, boş kalır

    def test_background_reading_asks_each_article_once(self):
        r = self.r
        self.assertEqual((r["first"], r["days"], r["again"]), ([[4, 0], 1], {"t_arg": 14, "t_bos": 3, "t_tur": 14, "t_yok": 3}, [[0], 0]))  # dört takım tek istek; nesne yeniden uyanınca istek yok
        self.assertEqual((r["later"], r["miss"]), ([[2, 0], 1], [{"x": 1}, {"x": 1}]))
        self.assertEqual((r["lost"], r["kept"]), ([[4, 0], 1], [[3, 1954, "Üçüncü", [2002]], 3, 14]))  # madde okunamayınca eldeki kayıt durur
        self.assertEqual((r["old"], r["oldKept"]), ([[1, 0], 1], {"t": "Argentina national football team", "r": "2026-12-01", "nt": 0}))
        self.assertEqual((r["down"], r["read"]), ([True, 4, 3], [None, True]))

    def test_squad_from_article_section(self):
        q = self.r["squad"]
        self.assertEqual((q["n"], q["at"], q["plaque"], self.r["few"]), (13, "2026-11-20T08:00:00Z", "", 0))  # yinelenen oyuncu sayılmaz, anma levhası fotoğraf olmaz, yarım liste gösterilmez
        self.assertEqual(q["third"], ["", "Liam Walker", 10, "MF", 0, "https://upload.wikimedia.org/x/Walker.jpg", "1988-04-13", "", 0, "", 80, "", 0, 0, "Lincoln Red Imps", "Liam Walker (footballer, born 1988)"])


class VideoListTests(unittest.TestCase):
    """Canlı, 1 Oca 2027: Süper Lig'in son videosu beş ay, Millî Takımlar'ınki bir yıl, Ligue 1'inki üç yıl öncesindendi; üç UEFA kupası aynı videoları gösteriyordu."""

    @classmethod
    def setUpClass(cls):
        cls.r = run("media_fresh.mjs", WORKER)

    def test_silent_channel_is_refreshed_from_federation_and_clubs(self):
        t = self.r["tur.1"]
        self.assertEqual((t["ok"], t["via"], t["old"]), (True, "mixed", 0))
        self.assertIn("Trendyol Süper Lig’de ayın golleri", t["t"])
        self.assertEqual(sum(x in t["t"] for x in ["Galatasaray idmanından kareler", "Florya günlüğü", "Maç sonu", "Yunus Akgün röportajı", "Hafta içi idmanı"]), 4)  # kulüp başına en çok dört
        for other in ["Kadın Futbol Süper Ligi goller", "Kadın Basketbol maç önü", "U19 maç özeti", "Gazze Bir Yer Değil", "Eski yaz videosu"]:
            self.assertNotIn(other, t["t"])
        self.assertEqual(self.r["tur.nt"]["t"], ["#BizimÇocuklar yılın golü", "Ümit Millî Takımımızın golleri", "Yeni formayla ilk A Millî Takım maçları"])
        self.assertEqual(self.r["tur.2"]["t"], ["Konyaspor kampı", "Transfer: yeni oyuncumuz"])

    def test_every_uefa_cup_shows_its_own_videos(self):
        named = {c: [x for x in self.r[c]["t"] if x != "This volley!"] for c in ["uefa.champions", "uefa.europa", "uefa.europa.conf"]}
        both = "The BEST Goals From Matchday 6 | Champions League, Europa League & Conference League"
        self.assertEqual(named, {"uefa.champions": ["BEST Champions League Goals From 2026", both], "uefa.europa": ["BEST Europa League Goals From 2026", both],
                                 "uefa.europa.conf": ["Best Conference League Saves From Matchday 6", both]})
        self.assertEqual(self.r["wikiDown"]["t"], named["uefa.europa"])  # Wikidata yanıt vermese de liste gelir

    def test_one_highlight_per_match_and_second_tier_highlights(self):
        self.assertEqual(self.r["once"], ["a", "d", "e", "f"])  # Türkiye'de kapalı olan değil, izlenebilen kalır
        self.assertEqual(self.r["l2"]["t"], ["Maç Özeti I Nesine 2. Lig 17. Hafta I Somaspor - Kastamonuspor", "Maç Özeti I Nesine 2. Lig 17. Hafta I Muş Spor Kulübü - Şanlıurfaspor"])
        self.assertEqual(self.r["l2one"], ["Maç Özeti I Nesine 2. Lig 17. Hafta I Somaspor - Kastamonuspor"])
        self.assertEqual(self.r["sides"], ["Somaspor", "GMG Kastamonuspor"])


@unittest.skipUnless(has_playwright(), "playwright yok")
class HubScreenTests(unittest.TestCase):
    """Menüdeki Futbol Merkezi, UEFA, FIFA ve Medya sayfaları: dört genişlik, iki tema, kesinti, geç yanıt, İngilizce (masaüstü Chromium, telefon boyutu taklidi)."""

    @classmethod
    def setUpClass(cls):
        cls.r = run("hub_ui.js", str(PAGE), playwright=True, timeout=300)

    def test_no_script_errors(self):
        self.assertEqual((self.r["err"], [k for k in self.r if k.endswith("Hata")]), ([], []))

    def test_every_page_fits_every_width(self):
        self.assertEqual(self.r["pages"], {"360dark": {}, "320light": {}, "430light": {}, "820": {}})

    def test_first_screen_opens_each_section(self):
        n = self.r["nav"]
        self.assertEqual(n["heads"], ["Geçmiş Sezon Arşivi", "Millî Takımlar", "Ödüller Merkezi", "Rekorlar Merkezi"])
        self.assertEqual(n["champ"], ["Galatasaray Süper Lig 2025/26", "Arsenal Premier Lig 2025/26"])
        self.assertEqual((n["people"][0], n["people"][4]), ("HK Ballon d'Or · 2026 Harry Kane", "CR Kariyerinde en çok gol atanlar Cristiano Ronaldo 992 gol"))
        self.assertEqual(n["asked"], ["/hub-home"])  # ilk ekran tek istekle dolar
        self.assertEqual((n["arc"], n["back"], n["award"]), (["archive", "eng.1", "", "Geçmiş Sezon Arşivi"], ["hub", "home", "", "Futbol Merkezi"], ["hub", "awards", "ballon", "Ballon d'Or"]))
        self.assertEqual((n["rec"], n["first"]), (["hub", "records", "", "Rekorlar Merkezi", "apps"], ["hub", "home", "", "Futbol Merkezi"]))
        # Kişi, adıyla değil listenin bağlantısındaki maddeyle açılır.
        self.assertEqual([(m["name"], m["wiki"]) for m in (n["man"], n["man2"])], [("Kylian Mbappé", "Kylian Mbappé"), ("Cristiano Ronaldo", "Cristiano Ronaldo")])

    def test_fifa_and_uefa_tables(self):
        r = self.r["ranks"]
        self.assertEqual(r["first"], ["1 İspanya 2.004,48", "2 Arjantin 1.966,13"])
        self.assertEqual(r["me"], "Türkiye 33. Dünya sırası 14. Avrupa sırası 1.556,22 Puan Üstünde Mısır (24,27 puan önde), altında Demokratik Kongo Cumhuriyeti (53,14 puan geride)")
        self.assertEqual(r["chips"], ["Tümü 40", "Avrupa 18", "Güney Amerika 5", "Kuzey ve Orta Amerika 6", "Afrika 5", "Asya 5", "Okyanusya 1"])
        self.assertEqual((r["south"], r["find"], r["focus"], r["none"], r["all"]), (["1 Arjantin Dünya 2. 1.966,13", 0], ["33 2 Türkiye 1.556,22"], True, True, 40))
        self.assertEqual(r["team"], ["team", "Türkiye"])
        self.assertEqual(r["uefa"], ["1 İngiltere 9 takım yarışta 11,416 109,935", "9 Türkiye 4 takım yarışta 10,900 56,075"])
        self.assertEqual(r["uefaMe"], "Türkiye 9. Sıra 56,075 Puan 10,900 Bu sezon 4/5 Kalan takım Üstünde Hollanda (3,112 puan önde), altında Yunanistan (7,563 puan geride) 2028/29 kontenjanı: Şampiyonlar Ligi 2 · Avrupa Ligi 2 · Konferans Ligi 1")
        self.assertEqual((r["open"], r["club"]), ([["Süper Lig", "Millî takım"], 5], ["1 Bayern Münih Almanya 133,500 12,000"]))
        self.assertEqual(r["src"], ["Son beş sezonun UEFA katsayısı, ilk 12 kulüp. Kaynak: Wikipedia · 17 Aralık 2026"])

    def test_award_and_record_lists(self):
        r = self.r["lists"]
        self.assertEqual((r["win"], r["pod"]), ("HK 2026 kazananı Harry Kane İngiltere · Bayern Münih", ["KM 2. sıra Kylian Mbappé", "LY 3. sıra Lamine Yamal"]))
        self.assertEqual(r["most"], ["LM Lionel Messi 2010, 2011, 2012, 2015, 2019, 2021, 2023 7 kez", "CR Cristiano Ronaldo 2013, 2014, 2016, 2017 4 kez"])
        self.assertEqual((r["years"][0], r["heads"], r["shoe"]), ("2026 HK Harry Kane İngiltere · Bayern Münih", ["En çok kazananlar", "Yıllara göre"], "HK 2025/26 kazananı Harry Kane İngiltere · Bayern Münih 36 gol"))
        self.assertEqual((r["goals"], r["intl"], r["land"]), (["1 CR Cristiano Ronaldo Portekiz · 2002 – bugün 992 gol"], [50, 70], ["61 O6 Oyuncu 60 Gürcistan · 90 maç 30 gol"]))

    def test_unreadable_list_keeps_its_tabs_and_late_answers_stay_out(self):
        r = self.r["lists"]
        # [sekme sayısı, açık sekme, yeniden dene düğmesi, satır]
        self.assertEqual((r["wait"], r["fail"], r["again"]), ([3, "apps", False, 0], [3, "apps", True, 0], [3, "apps", False, 8]))
        self.assertEqual(r["race"], [[3, "goals", False, 8], True])
        self.assertEqual(r["miss"], "Kazananlar listesi şu anda okunamadı. Biraz sonra yeniden deneyebilirsin. Yeniden dene")
        f = self.r["fail"]
        for k in ("fifa", "uefa", "nt", "ballon", "archive"):
            self.assertEqual(f[k], [True, [], True], k)  # kesintide açık ileti, düğmeyle aynı yerde geri gelir
        self.assertEqual((f["home"][0], f["home"][2]), (28, []))  # özet gelmese de giriş ekranı bütün bölümleriyle durur
        self.assertGreater(f["wait"], 0)

    def test_archive_finds_every_competition(self):
        a = self.r["archive"]
        self.assertEqual((a["head"], a["top"]), ("S Süper Lig Türkiye · 33 sezon", ["Fenerbahçe 9", "Beşiktaş 8", "Galatasaray 8", "Trabzonspor 8"]))
        self.assertEqual((a["rows"], a["all"]), (["2026/27 Sezon sürüyor", "2025/26 Fenerbahçe 2. Galatasaray · 3. Beşiktaş Gol kralı: Golcü 2025 (20)"], 34))
        self.assertEqual((a["find"], a["none"]), (["P Premier Lig İngiltere", "C Championship İngiltere", "L League One İngiltere"], "Lig bulunamadı Lig ya da ülke adı yazabilirsin."))
        self.assertEqual(a["pick"], ["D DFB Pokal Almanya · 33 sezon", "", 1])  # seçimden sonra arama kutusu boşalır, seçilen lig şeritte işaretlidir
        self.assertEqual((a["season"], a["league"]), (["DFB Pokal", "ger.dfb_pokal", 2024], ["DFB Pokal", "ger.dfb_pokal", None]))
        self.assertEqual(a["text"], ["2022", "2022/23", "2024"])
        # Kodu gösterilen ("ger.w.Kupası") yarışma kalmadı: her yarışmanın adı ve ülkesi var.
        self.assertEqual(a["names"], [257, 0, "Kadınlar DFB Pokal", "Emirates Kupası", "Macaristan NB I"])
        self.assertEqual(a["search"], {"laliga": ["esp.1", "esp.2"], "SUPER LIG": ["tur.1", "gre.1"], "premier league": ["eng.1", "irl.1"], "devler ligi": ["uefa.champions"], "germany cup": ["ger.dfb_pokal", "ger.super_cup"], "x": []})

    def test_media_page(self):
        m = self.r["media"]
        self.assertEqual((m["picks"], m["videos"], m["closed"]), (19, 3, True))
        self.assertTrue(m["frame"].startswith("https://www.youtube-nocookie.com/embed/AAAAAAAAAAA?"))
        self.assertEqual(m["asked"], ["/media?code=tur.1", "/media?code=eng.1", "/highlights?code=eng.1"])

    def test_national_team_cards(self):
        n = self.r["nation"]
        self.assertIn("20.", n["fifa"])
        self.assertIn("1.672 Puan", n["fifa"])
        self.assertEqual(n["cups"], ["Dünya Kupası 3 katılım · ilki 1954 Üçüncü 2002", "Avrupa Şampiyonası 6 katılım · ilki 1996 Yarı final 2008"])
        for line in ["En iyi sırası 5. Haziran 2004", "İlk maç Romanya 2 – 2 26 Eki 1923", "En farklı galibiyet Suriye 7 – 0 20 Kas 1949", "Lakabı Ay-Yıldızlılar"]:
            self.assertIn(line, n["lines"])
        self.assertEqual((n["bad"], n["go"]), (False, ["hub", "fifa", "", "FIFA Dünya Sıralaması"]))
        self.assertIn("Wikipedia", n["squad"])
        self.assertEqual((n["man"]["name"], n["man"]["wiki"]), ("Arda Güler", "Arda Güler"))

    def test_english(self):
        self.assertEqual(self.r["english"], {})


if __name__ == "__main__":
    unittest.main()
