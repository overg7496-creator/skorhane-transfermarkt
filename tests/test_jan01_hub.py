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


if __name__ == "__main__":
    unittest.main()
