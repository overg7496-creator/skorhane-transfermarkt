"""2 Ocak 2027: arama – kendi arama dizinimiz (sunucu) ve yeni arama ekranı."""
import unittest
from test_dec26_player_screen import ROOT, run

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
        self.assertEqual((self.q("osimen", "player"), self.r["near"]), (["Victor Osimhen"], {"player": True}))  # yazım yanlışı yalnız hiç sonuç yoksa düzeltilir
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

    def test_routes(self):
        r = self.r
        self.assertEqual(r["api"], {"player": ["Arda Guler", "Arda Ünyay", "Arda Altun"], "team": [], "coach": [], "referee": []})
        self.assertEqual((r["more"], r["bookApi"]), ({"referee": True}, [True, 16, 3]))
        self.assertEqual((r["old1"]["team"], r["old1"]["coach"], r["old2"]), (["Galatasaray"], [], [["Crvena zvezda", "2290", "srb.1"]]))  # eski uygulama sürümleri de aynı diziden yararlanır


if __name__ == "__main__":
    unittest.main()
