"""2 Ocak 2027: 11 Oluştur – kullanıcı kendi ilk 11'ini kurar, kaydeder, görsel ve bağlantı olarak paylaşır."""
import re
import unittest
from test_dec26_player_screen import PAGE, ROOT, has_playwright, run

WORKER = ROOT / "SkorHane-Worker.js"
XI = ["Arda Kale", "Arda Solcan", "Arda Duvar", "Mert Duvar", "Arda Sağlam", "Arda Kilit", "Mert Kilit", "Arda Kanat", "Arda Ondört", "Arda Çizgi", "Arda Golcü"]


class ElevenServerTests(unittest.TestCase):
    """/eleven yalnız günlük arama dizininden cevap verir; /eleven-faces yalnız dizindeki oyuncunun küçük fotoğrafını demet olarak taşır."""

    @classmethod
    def setUpClass(cls):
        cls.r = run("eleven_server.mjs", WORKER)

    def test_lists_come_from_our_index(self):
        r = self.r
        self.assertEqual((r["all"], r["full"], r["other"]), ([True, 28, False], True, []))  # dış istek yok
        self.assertEqual(r["first"], ["gs9", "Victor Osimhen", "CF", "2000-02-25", "Nijerya", "P" + "a" * 64, 0, "401923", "Victor Osimhen"])
        self.assertEqual(r["clubs"], [["Galatasaray", "tur.1", "432", "T" + "f" * 64], ["Real Madrid", "esp.1", "86", "E86"]])
        self.assertEqual(r["coach"], [["Okan Buruk", "Okan Buruk", "Galatasaray", "tur.1", ""], ["José Mourinho", "José Mourinho", "Real Madrid", "esp.1", ""]])

    def test_filters(self):
        r = self.r
        self.assertEqual({x[1] for x in r["pos"]}, {"CF", "ST", "FW"})
        self.assertEqual((r["land"], r["team"], r["league"]), ([["Arda Güler", "Türkiye"]], ["Galatasaray"], ["Real Madrid"]))
        self.assertEqual((r["none"]["available"], r["none"]["p"]), (True, []))
        self.assertEqual((r["ids"], r["many"]), (["Arda Güler", "Victor Osimhen"], 0))
        self.assertEqual(r["mix"][1:], [2, 3])  # rastgele 11 için her mevkiden yeterince aday

    def test_same_list_is_one_cache_entry(self):
        # Geçersiz değerler yok sayılır, kimlikler sıralanır: aynı istek ikinci kez nesneye gitmez
        self.assertEqual((self.r["shared"], self.r["sorted"]), (0, 0))

    def test_face_bundle(self):
        r = self.r
        self.assertEqual((r["faces"]["head"], r["faces"]["rest"], r["faces"]["first"]), ([["gs0", 6], ["gs1", 9]], 15, [82, 73, 70, 70]))
        self.assertEqual((r["faces"]["type"], r["faces"]["cors"], r["faces"]["cache"]), ("application/octet-stream", "*", "public, max-age=21600"))
        self.assertEqual((r["asked"], r["reused"]), (["a", "b"], 0))  # Commons fotoğrafı ve bilinmeyen kimlik istenmez; ikinci istek bellekten
        self.assertEqual((r["bad"]["head"], r["bad"]["cache"]), ([["gs2", 0], ["gs3", 0], ["gs4", 0]], "no-store"))  # HTML, 200 KB ve 404
        self.assertEqual((r["junk"]["head"], r["junkAsked"], r["big"]), ([], 0, 3))  # açık vekil sunucu değildir

    def test_routes_are_registered(self):
        self.assertEqual(self.r["self"], [True, True])


class ElevenSourceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = PAGE.read_text(encoding="utf-8")
        cls.css = cls.html.split('<style id="sk-eleven">')[1].split("</style>")[0]
        cls.js = cls.html.split("/* ELEVEN-BEGIN */")[1].split("/* ELEVEN-END */")[0]

    def test_styles_stay_inside_the_screen(self):
        rules = re.sub(r"/\*.*?\*/|@keyframes[^{]+\{(?:[^{}]*\{[^{}]*\})*[^{}]*\}", "", self.css, flags=re.S)
        for sel in re.findall(r"([^{}]+)\{[^{}]*\}", rules):
            for s in re.sub(r"^\s*@(?:media|supports)[^{]*", "", sel).split(","):
                if s.strip() and not s.strip().startswith("@"):
                    self.assertRegex(s.strip(), r"^(?:body(?:\.light|:not\(\.light\)) )?#shBody \.el", s)
        self.assertNotIn(":has(", self.css)

    def test_storage_and_secrets(self):
        self.assertNotIn("localStorage", self.js)
        self.assertEqual(set(re.findall(r"'(skorhane\.[\w.]+)'", self.js)), {"skorhane.eleven.v1"})
        self.assertNotIn("eval(", self.js)


@unittest.skipUnless(has_playwright(), "playwright gerekli")
class ElevenScreenTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r = run("eleven_screen.js", PAGE, playwright=True, timeout=420)

    def test_no_script_errors(self):
        self.assertNotIn("errors", self.r)

    def test_opens_from_the_side_menu(self):
        m = self.r["menu"]
        self.assertEqual(m["order"][m["order"].index("games") + 1], "xi")
        self.assertEqual((m["row"], m["icon"] > 0), (["11 Oluştur", "Kendi ilk 11’ini kur ve paylaş"], True))
        self.assertEqual((m["open"], m["back"], m["stored"]), ([True, False, "eleven", "11 Oluştur"], [False, True], None))
        self.assertEqual(m["labels"], ["KL", "SLB", "STP", "STP", "SĞB", "OS", "ÖL", "OS", "SLK", "SNT", "SĞK"])
        self.assertLessEqual(m["calls"], 1)  # yalnız takım kitabı (günde bir, cihazda saklanır)

    def test_player_is_used_only_once(self):
        r = self.r["pick"]
        self.assertEqual((r["calls"], r["chip"], r["placed"]), (["/eleven?pos=RW,RM"], "Sağ kanat", "Arda Çizgi"))
        self.assertEqual((r["mark"], r["once"]), ("Sahada", [True, None, 1]))  # ikinci yerde seçilince yer değiştirir
        self.assertIn("Son seçtiklerin", r["recent"])
        self.assertEqual(r["favourites"], ["GİR", "Favori oyuncuların", "Bruno Kanatoğlu", 1])  # favori takım şeridin, favori oyuncu listenin başında

    def test_filters(self):
        r = self.r["pick"]
        self.assertEqual(r["leagues"], ["Bütün ligler", "Süper Lig|Türkiye", "Premier Lig|İngiltere", "La Liga|İspanya"])
        self.assertEqual((r["league"], r["land"]), (["/eleven?pos=RW,RM&code=esp.1", ["Real Madrid"]], "/eleven?pos=RW,RM&code=esp.1&land=Türkiye"))
        self.assertEqual(r["chips"], [["Sağ kanat", True], ["La Liga", True], ["Kulüp", False], ["Türkiye", True]])

    def test_search(self):
        r = self.r["search"]
        self.assertEqual(r["calls"], ["/search?own=1&type=player&q=golcu"])  # beş harf, tek istek
        self.assertEqual((len(r["found"]), r["found"][0]), (6, "Arda Golcü"))
        self.assertEqual(r["wide"], ["/search?own=1&type=player&q=zico", "/search?type=player&q=zico"])
        self.assertEqual((r["man"], r["figure"]), (["Zico", "", "Brezilya", ""], 1))  # kulüp yerine yazılan açıklama kulüp sayılmaz; fotoğrafsız oyuncuda standart figür
        self.assertEqual((r["fail"], r["cleared"]), ("Arama yapılamadı", True))

    def test_formations_keep_players_in_fitting_places(self):
        r = self.r["forms"]
        self.assertGreaterEqual(set(r["seen"]), {"4-3-3", "4-2-3-1", "4-4-2", "4-1-4-1", "4-3-1-2", "4-5-1", "3-5-2", "3-4-3", "3-4-2-1", "5-3-2", "5-4-1"})
        self.assertEqual((r["lost"], r["off"], r["hit"]), ([], [], []))  # kimse kaybolmaz, mevkisinden kopmaz; adlar ve yüzler çakışmaz
        self.assertEqual((r["start"]["f"], r["start"]["x"], r["start"]["c"]), ("4-2-3-1", XI, "Okan Buruk"))  # gerçek kadro: en çok başlayan 11
        self.assertEqual(r["undone"]["size"], 0)

    def test_moves(self):
        r = self.r["moves"]
        self.assertEqual((r["hint"], r["taps"], r["note"], r["undo"]), ("Yeni yerine dokun", True, "Golcü ile Solcan yer değiştirdi", True))
        self.assertEqual((r["ghost"], r["hot"], r["mouse"], r["quiet"], r["finger"]), ([True, True], "x9", True, True, True))
        self.assertEqual(r["scroll"], [True, True])  # hızlı dikey çekiş sayfayı kaydırır, oyuncuyu kaldırmaz
        self.assertEqual((list(r["fine"][0]), r["fine"][1], r["far"][0], r["reset"]), (["8"], True, 1, {}))
        self.assertIn("Buraya konamaz", r["far"][1])
        self.assertEqual((r["bench"], r["off"], r["in"]), ([10, True], [9, False], [10, True, True]))

    def test_player_menu(self):
        r = self.r["man"]
        self.assertEqual(r["acts"], ["Değiştir", "Yerini değiştir", "Kaptan yap", "Profili aç", "Yedeğe al", "Takımdan çıkar"])
        self.assertEqual((r["numbers"], r["step"], r["letters"], r["empty"], r["cap"]), ([True, True, 11], 11, "", True, [2]))  # numara ve kaptan tektir
        self.assertEqual((r["profile"], r["back"]), (["player", "eleven", False], [True, 11]))  # profil açılır, sayfa kilidi kalkar, dönünce menü yerindedir
        self.assertEqual((r["dropped"], r["restored"]), (10, 11))

    def test_saved_teams(self):
        r = self.r["save"]
        self.assertLess(r["bytes"], 5000)
        self.assertEqual((r["offline"]["n"], r["offline"]["x"]), ("Rüya Takım", XI))
        self.assertEqual(r["offlinePick"][0], "Liste alınamadı")
        self.assertEqual((r["copy"], r["renamed"], r["deleted"], r["undone"]), (["Rüya Takım", "Rüya Takım (2)"], ["Yedek Kadro", "Rüya Takım (2)"], ["Rüya Takım (2)"], ["Yedek Kadro", "Rüya Takım (2)"]))
        self.assertEqual((r["fresh"], r["added"]), ([0, 2], 3))  # boş taslak ilk oyuncuya kadar listeye girmez
        self.assertEqual(r["kept"], ["Galatasaray", "Takım 3", "Yedek Kadro", "Rüya Takım (2)"])  # hazır kadro elle kurulan takımın üzerine yazılmaz
        self.assertEqual((r["random"], r["randomUndo"]), (["Dünya karması", 11, 11, 4], "Galatasaray"))

    def test_team_limit(self):
        full = [30, "Takım 1", "En çok 30 takım saklanır; önce birini sil."]
        self.assertEqual(self.r["save"]["limit"], [full, full, [29, "Takım 31"]])  # kendiliğinden verilen ad tekrar etmez

    def test_damaged_storage(self):
        r = self.r["save"]
        self.assertEqual({k: v[1:] for k, v in r["damaged"].items()}, {k: [11, 0] for k in ("yarım", "dizi", "boş", "sayı", "tür", "içerik")})
        self.assertEqual((r["repaired"]["f"], r["repaired"]["x"][:3], r["repaired"]["size"]), ("4-4-2", ["Arda Kale", "Arda Duvar", None], 2))

    def test_share_code(self):
        r = self.r["share"]
        self.assertEqual((r["round"], r["length"] < 400), ([True] * 6, True))
        self.assertEqual(set(map(str, r["bad"])), {"None"})
        self.assertTrue(r["link"].startswith("https://skor3.overg7496.workers.dev/#xi=1.4231."))
        self.assertEqual((r["opened"]["x"], r["opened"]["f"], r["opened"]["cap"], r["opened"]["c"]), (XI, "4-2-3-1", 5, "Okan Buruk"))
        self.assertEqual((r["hash"], r["askedOnce"], r["bar"], r["saved"]), ("", 1, ["Bu takım seninle paylaşıldı.", 0], [1, True]))
        self.assertEqual(r["broken"], ["Bağlantı eksik ya da bozuk; takım açılamadı.", 11, ""])

    def test_picture(self):
        r = self.r["share"]
        self.assertEqual((r["post"], r["story"]), ([1080, 1350, True, True, True, "image/png"], [1080, 1920, True, True, True, "image/png"]))
        self.assertEqual((r["shirts"][2], r["calls"], r["faceCalls"]), (False, ["/eleven-faces"], 1))  # forma görünümünde yüz yok; yüzler bir kez istenir
        self.assertEqual((r["sent"], r["file"]), (["galatasaray-skorhane.png", "image/png", True, "Galatasaray", True], "galatasaray-skorhane.png"))
        self.assertEqual((r["noFaces"], r["apk"][0], r["full"], r["fullBack"], r["plain"]), (1080, 1, 1, [0, 1], True))

    def test_back_order(self):
        self.assertEqual(self.r["back"], [["Mevki seç", True], ["Oyuncu seç", True], ["", True], ["", True], ["", True], ["", False]])

    def test_bench_coach_kit_and_facts(self):
        r = self.r["extras"]
        self.assertEqual((r["bench"], r["full"], r["coach"], r["kit"]), (9, 0, "Okan Buruk", [2, 1, 2]))
        self.assertEqual((r["numbers"][:2], r["shirts"], r["photos"]), ([1, 11], [11, 0], 11))
        self.assertEqual((r["facts"][0], r["facts"][1]), (r["age"], "3"))

    def test_layout_contrast_and_sizes(self):
        self.assertEqual({k: v for k, v in self.r["layout"].items() if v}, {})
        self.assertEqual(len(self.r["layout"]), 9)

    def test_english(self):
        for name, text in self.r["english"]:
            self.assertNotRegex(re.sub(r"Süper Lig|Türkiye|(?:Arda|Mert|Luka|Bruno|Kaan|Jude) \w+", "", text), r"[çğışöüÇĞİŞÖÜ]", name)  # özel adlar ve oyuncular dışında
            self.assertNotRegex(text, r"\b(Oyuncu|Yedek|Forma|Takım|Kapat|Geri|Sahada|Ekle|Ara)\b", name)
        self.assertGreater(len(self.r["english"]), 30)

    def test_opens_fast(self):
        ms, men = self.r["speed"]
        self.assertEqual(men, 11)
        self.assertLess(ms, 400)


if __name__ == "__main__":
    unittest.main()
