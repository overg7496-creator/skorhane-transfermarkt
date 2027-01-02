"""2 Ocak 2027: arama – kendi arama dizinimiz (sunucu) ve yeni arama ekranı."""
import re
import unittest
from test_dec26_player_screen import PAGE, ROOT, has_playwright, run

WORKER = str(ROOT / "SkorHane-Worker.js")


class SearchIndexTests(unittest.TestCase):
    """Takım araması yalnız bize kapalı bir sunucuya ve sık sınırlanan bir kaynağa bağlıydı: canlıda "Galatasaray" takım olarak bulunmuyordu."""

    @classmethod
    def setUpClass(cls):
        cls.r = run("find_book.mjs", WORKER)

    def q(self, text, kind):
        return self.r["q:" + text][kind]

    def test_known_players_come_first(self):
        # Aynı önadı taşıyanlar arasında değeri, millî maçı ve ligi yüksek olan önce gelir; yedek ligdeki adaş sonra
        self.assertEqual(self.q("arda", "player"), ["Arda Guler", "Arda Ünyay", "Arda Altun"])
        self.assertEqual((self.q("arda g", "player"), self.q("guler", "player")), (["Arda Guler"], ["Arda Guler"]))
        self.assertEqual(self.r["row"], {"name": "Arda Guler", "pitchId": "p_3", "team": "Real Madrid", "code": "esp.1", "teamId": "86", "teamLogo": "https://a.espncdn.com/i/teamlogos/soccer/500/86.png", "pos": "AM",
                                         "born": "2005-02-25", "nation": "Türkiye", "photo": "https://commons.wikimedia.org/wiki/Special:FilePath/Arda_G%C3%BCler_2024.jpg?width=120", "wiki": "Arda Güler", "tm": "861410"})

    def test_other_spellings_and_typos(self):
        self.assertEqual((self.q("vinicius", "player"), self.q("heungmin", "player")), (["Vini Jr"], ["Son Heung-min"]))  # madde adı ve bitişik yazım
        self.assertEqual((self.q("osimen", "player"), self.r["near"]), (["Victor Osimhen"], True))  # yazım yanlışı yalnız hiç sonuç yoksa düzeltilir
        self.assertEqual((self.q("galata", "team"), self.q("gs", "team"), self.q("kizilyildiz", "team")), (["Galatasaray"], ["Galatasaray"], ["Crvena zvezda"]))
        self.assertEqual((self.q("turkiye", "team"), self.q("brazil", "team")), (["Türkiye"], ["Brezilya"]))  # millî takım iki dilde de bulunur

    def test_unrelated_people_are_not_offered(self):
        # "Arda" yazınca maddesinde Arda geçen Diego Simeone, "Fenerbahçe" yazınca teknik direktörü çıkıyordu
        for text in ("arda", "galata", "gs"):
            self.assertEqual(self.q(text, "coach"), [], text)
        self.assertEqual(self.r["q:zzqx"], {"player": [], "team": [], "coach": [], "referee": []})
        self.assertEqual((self.q("mourinho", "coach"), self.q("montella", "coach")), (["José Mourinho"], ["Vincenzo Montella"]))

    def test_national_team_only_player(self):
        self.assertEqual((self.r["nation"]["team"], self.r["nation"]["code"]), ("Türkiye", "fifa.world"))

    def test_book_lists_each_club_once(self):
        t = self.r["book"]["t"]
        self.assertEqual([x[0] for x in t], ["Real Madrid", "Galatasaray", "Fenerbahçe", "Antalyaspor", "Crvena zvezda", "Astana", "Kızılordalı", "Yeni Kulup"])
        self.assertEqual(self.r["book"]["n"][2], ["Türkiye", "Turkey", 20, "Avrupa"])
        self.assertEqual(self.r["after"], [["Fenerbahçe", "tur.1", "436", 1], ["AFC Hornchurch", "eng.5", "10167", 0], ["Boston United", "eng.5", "3256", 1], ["Arsenal", "eng.w.1", "19973", 1]])

    def test_building_needs_no_outside_request(self):
        self.assertEqual(self.r["outside"], 0)
        self.assertEqual(self.r["empty"], {"none": True})  # dizin kurulmadan boş sonuç "bulunamadı" sanılmaz

    def test_background_budget(self):
        r = self.r
        self.assertEqual(r["steps"], ["lists", "portraits", "faces", "players", 0])
        self.assertEqual(r["asked"], [True, True, 1, 1])  # lig başına tek istek, hakem portreleri tek sorgu, teknik direktörler tek istek
        self.assertEqual((r["same"], r["daily"], r["wait"]), ([0, 0], 8, 6))  # aynı gün yeniden kurulmaz, nesne uyansa da istek gitmez; ertesi gün kurulur

    def test_people_have_pictures(self):
        self.assertEqual(self.r["coach"], {"name": "Okan Buruk", "wiki": "Okan Buruk", "team": "Galatasaray", "code": "tur.1", "photo": "https://upload.wikimedia.org/x/Buruk.jpg"})
        self.assertEqual(self.r["meler"]["photo"], "https://commons.wikimedia.org/wiki/Special:FilePath/Meler.jpg?width=120")
        self.assertEqual(self.r["smith"], {"name": "Jack Smith", "country": "İngiltere", "matches": 9})  # adaşı olan Avustralyalı hakemin fotoğrafı ona verilmez

    def test_scouting_gets_age_and_nationality_from_the_player_centre(self):
        # Aktarılmamış oyuncularda yaş ve uyruk yoktu; Keşif Merkezi'nin süzgeci artık 77 ligde çalışır.
        a = self.r["ages"]
        self.assertEqual(a["lines"], ["1|1998-12-29|Nijerya", "2|2007-01-01|Türkiye", "3|2005-02-25|Türkiye"])
        self.assertEqual((a["osimhen"], a["known"], a["again"]), (["p_1", "", "1998-12-29", "", "", "Nijerya"], a["all"], True))

    def test_routes(self):
        r = self.r
        self.assertEqual(r["api"], {"player": ["Arda Guler", "Arda Ünyay", "Arda Altun"], "team": [], "coach": [], "referee": []})
        self.assertEqual((r["more"], r["bookApi"]), ({"referee": True}, [True, 16, 3]))
        self.assertEqual((r["old1"]["team"], r["old1"]["coach"], r["old2"]), (["Galatasaray"], [], [["Crvena zvezda", "2290", "srb.1"]]))  # eski uygulama sürümleri de aynı diziden yararlanır


class SearchMirrorTests(unittest.TestCase):
    """Cihazdaki takım araması ile sunucudaki dizin aynı puanı verir: eşleştirme satırları iki dosyada birebir aynıdır."""

    def test_page_and_server_use_the_same_matching(self):
        page, worker = (ROOT / "public/index.html").read_text(encoding="utf-8"), (ROOT / "SkorHane-Worker.js").read_text(encoding="utf-8")
        block = page[page.index("/*SX-AYNI-BAS*/") + 15:page.index("/*SX-AYNI-SON*/")].strip().split("\n")
        plain = re.sub(r"\s+//[^\n\"']*$", "", worker, flags=re.M)
        self.assertGreater(len(block), 6)
        for line in block:
            self.assertIn(line, plain)
        self.assertEqual(re.search(r"^const SX_CHAR = .*$", page, re.M).group(0), re.search(r"^const SX_CHAR = .*$", worker, re.M).group(0))


@unittest.skipUnless(has_playwright(), "playwright gerekli")
class SearchScreenTests(unittest.TestCase):
    """Yeni arama ekranı: takım, lig ve günün maçları anında; oyuncu, teknik direktör ve hakem tek istekle (masaüstü Chromium, ağ taklit)."""

    @classmethod
    def setUpClass(cls):
        cls.r = run("search_screen.js", PAGE, playwright=True, timeout=300)

    def test_no_script_error(self):
        self.assertEqual({k: v for k, v in self.r.items() if k.startswith("hata") or k == "fatal"}, {})

    def test_opening_costs_one_request(self):
        r = self.r["typing"]
        self.assertEqual((r["title"], r["home"]), ("Arama", ["Popüler oyuncular", "Takımlar", "Ligler", "Millî takımlar", "Teknik direktörler", "Hakemler"]))
        self.assertEqual(r["openCalls"], ["/find-book"])  # eski ekran açılışta ≈40 vitrin araması gönderiyordu
        self.assertTrue(r["focus"])

    def test_teams_appear_while_typing(self):
        r = self.r["typing"]
        self.assertEqual((r["instant"][0], r["instantCalls"]), ("Galatasaray Süper Lig · Türkiye", 0))
        self.assertEqual(r["kept"], "galatasaray")  # yazarken kutu yeniden kurulmaz, klavye kapanmaz
        self.assertEqual((r["calls"][0], r["calls"][-1]), ("/search~own all gal", "/search~own all galatasaray"))
        self.assertLessEqual(len(r["calls"]), 4)  # her harfte değil, yazma durunca istek (yavaş makinede harf arası uzayınca araya bir iki istek daha girebilir)
        self.assertEqual((r["best"], r["heads"]), (["Galatasaray Takım Süper Lig · Türkiye"], ["Galatasaray kadrosu", "Maçlar"]))  # geç gelen eski "gal" yanıtı ekrana basılmaz
        self.assertEqual(r["squad"], ["LS Leroy Sané Galatasaray", "VO Victor Osimhen Galatasaray"])

    def test_clear_button(self):
        r = self.r["typing"]
        self.assertEqual((r["clear"], r["cleared"], r["clearedHome"]), ([True, 44, 44], ["", "psq", True], 6))

    def test_results(self):
        r = self.r["typing"]
        a = r["arda"]
        self.assertEqual((a["heads"], a["calls"], a["mark"]), (["Oyuncular", "Hakemler", "Takımlar"], ["/search~own all arda"], ["Arda"] * 4))
        self.assertRegex(a["best"][0], r"^AG Arda Güler Real Madrid Sağ kanat · \d\d yaş$")
        self.assertRegex(a["rows"][1], r"^AÜ Arda Ünyay Galatasaray · Defans · \d\d yaş$")
        self.assertEqual(a["rows"][3], "Arda Bulgaristan 1. Ligi")
        self.assertEqual((r["nation"], r["league"]), (["Türkiye Millî takım · FIFA sıralamasında 33."], ["P Premier Lig Lig İngiltere"]))

    def test_near_none_archive_error(self):
        r = self.r["typing"]
        self.assertEqual(r["near"][0], "“osimen” bulunamadı; benzer adlar gösteriliyor.")
        self.assertIn("Victor Osimhen", r["near"][1][0])
        self.assertEqual(r["none"], "“zzqxw” için sonuç yok Daha kısa yaz ya da yalnız soyadını dene.")
        self.assertTrue(r["noneTab"].endswith("Tümünde ara"))
        self.assertEqual(r["archive"], ["GH Gheorghe Hagi Romanya · 1965 doğumlu"])  # kadrolarda olmayan kişi arşivden gelir
        self.assertEqual(r["error"], "Sonuçlar alınamadı Bağlantını denetleyip yeniden dene. Yeniden dene")
        self.assertIn("Harry Kane", r["retry"][0])
        self.assertEqual(r["oneLetter"], 0)

    def test_each_result_opens_its_own_profile(self):
        self.assertEqual(self.r["opening"]["go"], {
            "player": ["openPlayer", "Arda Güler", "p_3mrDnB", ""], "team": ["openTeam", "432", "tur.1", "Galatasaray", "Galatasaray"], "nation": ["openNationalTeam", "Turkey", "Türkiye"],
            "league": ["openLeague", "Süper Lig", "tur.1"], "coach": ["openPlayer", "Okan Buruk", "Okan Buruk", "coach"], "referee": ["openRefereeProfile", "Halil Umut Meler", "Q1", ""],
            "match": ["openMatch", "e:eng.1:2", ""], "basketball": ["openBbPlayer", "John Smith", "Q200", ""]})

    def test_tabs_recents_and_back(self):
        r = self.r["opening"]
        self.assertEqual(r["tabs"], ["Tümü", "Oyuncular", "Takımlar", "Ligler", "Teknik direktörler", "Hakemler", "Maçlar", "Basketbol"])
        self.assertEqual(r["recent"], ["JS John Smith Galatasaray Basketbol", "HM Halil Umut Meler Türkiye", "OB Okan Buruk Galatasaray", "S Süper Lig Türkiye", "Türkiye FIFA 33.", "Galatasaray Süper Lig", "AG Arda Güler Real Madrid"])
        self.assertTrue(all(r["stored"]))
        self.assertEqual((r["again"], r["emptied"]), ("openBbPlayer", [True, None]))
        self.assertEqual(r["back"], ["league", 900, "league"])  # geri dönüşte sekme ve kaydırma yerinde
        self.assertEqual(r["tabKeeps"], [["arda", "Takımlar"], ["Arda Bulgaristan 1. Ligi"]])
        self.assertEqual(r["keys"], ["pg-row sx-r", "psq"])

    def test_works_without_the_list(self):
        r = self.r["broken"]
        self.assertTrue(r["text"].startswith("Liste alınamadı"))
        self.assertEqual((r["tries"], r["later"], r["fixed"]), (1, 1, True))  # başarısız istek döngüye girmez
        self.assertIn("Arda Güler", r["typed"][0])

    def test_matches_and_basketball(self):
        r = self.r["day"]
        self.assertEqual(r["list"], ["63' Galatasaray 2 Kasımpaşa 1 Türkiye · Süper Lig", "23:00 Arsenal Chelsea İngiltere · Premier Lig"])
        self.assertEqual((r["land"], r["team"], r["calls"]), (r["list"][1:], r["list"][:1], []))
        self.assertIn("Yalnız seçili günün maçlarında aranır.", r["none"])
        self.assertEqual((r["bb"], r["bbRows"]), ("basketball", ["JS John Smith Galatasaray Basketbol · ABD · 1995 doğumlu"]))

    def test_english(self):
        self.assertEqual(self.r["english"], {})

    def test_layout(self):
        self.assertEqual(self.r["layout"], {k: {} for k in ("360", "390a", "412g", "430en", "320", "820")})



if __name__ == "__main__":
    unittest.main()
