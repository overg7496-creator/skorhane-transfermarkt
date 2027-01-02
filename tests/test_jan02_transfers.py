"""2 Ocak 2027: Transferler bölümünün sunucusu. Kaydedilmiş gerçek haber akışlarından küçük parçalarla (21 yayın, 9 ülke) uçtan uca denetlenir; ağ yok."""
import re
import unittest

from test_dec26_player_screen import ROOT, run

WORKER = ROOT / "SkorHane-Worker.js"
DATA = ROOT / "tests/fixtures/transfers.json.gz"


class TransferServerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r = run("transfers_server.mjs", str(WORKER), str(DATA))

    def test_an_empty_centre_tells_the_screen_to_wait(self):
        self.assertEqual(self.r["wait"], {"available": False, "reason": "wait"})
        self.assertEqual(self.r["waitOne"], {"available": False, "reason": "wait"})

    def test_every_permitted_feed_is_read_within_a_few_minutes(self):
        f = self.r["fill"]
        self.assertEqual(f["on"], 42)
        self.assertLessEqual(f["steps"], 4)  # dakikada bir adım: ilk liste dört dakikada tamamlanır
        self.assertGreaterEqual(f["facts"], 80)
        self.assertEqual(f["ua"], ["FootballScoresApp/1.0 (RSS reader)"])  # kişi ya da proje bilgisi gönderilmez
        self.assertGreaterEqual(self.r["first"]["rumours"], 50)
        self.assertEqual(self.r["first"]["src"], 32)

    def test_percentage_is_the_sum_of_its_reasons(self):
        self.assertEqual(self.r["sum"], [])  # her söylentide kalemlerin toplamı = yüzde, 1–97 arası
        self.assertEqual(self.r["offP"], 0)  # resmî transferde yüzde yazılmaz
        self.assertEqual(self.r["shape"], [])
        self.assertEqual(self.r["says"], [])  # kendi cümlemiz: oyuncu ve kulüp adı geçer, boş alan sızmaz

    def test_news_text_is_never_stored_or_served(self):
        total, leaked = self.r["text"]
        self.assertGreater(total, 300)
        self.assertEqual(leaked, 0)

    def test_the_same_news_is_not_counted_twice(self):
        t = self.r["twice"]
        self.assertEqual(t["before"], t["after"])
        self.assertEqual(t["fresh"], 0)
        self.assertEqual([t["none"], t["tagged"]], [t["asked"], t["asked"]])  # her yineleme koşullu istek, yanıt 304
        self.assertEqual([self.r["group"]["n"], self.r["groupNews"]], [2, 1])  # aynı yayın grubunun iki sitesi tek kaynak, tek satır
        self.assertEqual(self.r["second"]["n"], 3)  # bağımsız yayın ayrı sayılır
        self.assertGreater(self.r["second"]["p"], self.r["group"]["p"])

    def test_sleep_does_not_restart_the_reading(self):
        self.assertLessEqual(self.r["wake"]["asked"], 12)
        self.assertTrue(self.r["wake"]["next"])

    def test_denied_official_and_relayed_news(self):
        self.assertFalse(self.r["relay"]["off"])  # yalnız haber toplayıcısının yazdığı "resmen" yeterli değildir
        self.assertEqual(self.r["deny"]["no"], "yalan")
        self.assertLessEqual(self.r["deny"]["p"], 5)
        self.assertIn("yalanlandı", self.r["deny"]["say"])
        o = self.r["official"]
        self.assertEqual([o["off"], o["p"], o["st"], o["rumour"], o["listed"]], [True, None, 9, 0, True])  # resmîleşince söylentilerden çıkar

    def test_reading_of_difficult_news(self):
        r = self.r["read"]
        self.assertEqual(r["badNews"], ["George Ilenikhena: Galatasaray 2 ret"])  # satan kulübün "resmen duyurdu"su resmî transfer değildir
        self.assertEqual(r["otherMan"], ["George Ilenikhena: Galatasaray 2"])  # başka oyuncunun kulübü hedef sayılmaz
        self.assertEqual(r["notYet"], ["Kevin De Bruyne: PSV Eindhoven 4"])  # henüz varılmamış anlaşma
        self.assertEqual(r["near"], ["Kevin De Bruyne: PSV Eindhoven 5 yakın"])
        self.assertEqual(r["owner"], ["Ernest Poku: Ajax 1"])  # kiralayan asıl kulüp isteyen sayılmaz
        self.assertEqual([r["volley"], r["match"]], [[], []])

    def test_official_lists(self):
        name, club = self.r["man"]
        self.assertEqual(sorted(x[0] for x in self.r["lists"]), sorted([name, "Deneme Kişisi"]))  # eski, giden, dönen, tarihsiz, gelecekteki ve karşı kayıt alınmaz
        by = {x[0]: x[1:] for x in self.r["lists"]}
        self.assertEqual(by[name], [1, "Galatasaray", club, "kiralik", None, "2027-01-02", True, None])
        self.assertEqual(by["Deneme Kişisi"], [0, "Galatasaray", "Yabancı Kulüp", "bonservis", {"v": 1500000, "c": "EUR", "k": "aciklanan"}, "2027-01-01", True, None])  # kimliği doğrulanamayan kişiye fotoğraf ve profil bağlanmaz
        self.assertIn("CC BY-SA", self.r["credit"]["lic"])

    def test_squad_change_settles_the_rumour(self):
        q = self.r["squad"]
        self.assertEqual(q["won"], [True, None, 9])  # oyuncu dizinde isteyen kulübe geçti
        self.assertEqual([q["still"], q["lost"]], [False, False])  # başka kulübe geçenin söylentisi düşer

    def test_unclear_sources_stay_closed(self):
        self.assertEqual(self.r["switch"], [True, False, False, True, 42])  # belirsizler yalnız TF_SOURCES ile açılır, izinli kaynak da onunla kapatılır

    def test_broken_feeds_keep_the_data(self):
        b = self.r["broken"]
        self.assertEqual(b["sporx"][1], "akış çözülemedi")
        self.assertEqual(b["bbc"][1], "HTTP 503")
        self.assertEqual([b["ok"], b["kept"], b["secret"]], [0, True, False])
        self.assertLessEqual(b["tries"], 5)  # 150 dakikada 15 yerine: aralık her hatada iki katına çıkar

    def test_malformed_and_hostile_feeds(self):
        self.assertEqual(self.r["feed"], [None, [], True, [["A kalın haber", "https://a.test/1"]]])

    def test_filters(self):
        f = self.r["filter"]
        for k in ("sorted", "st", "newest", "page", "q", "facetsFree", "ty", "big", "resmi"):
            self.assertTrue(f[k], k)
        self.assertEqual([f["lg"], f["club"], f["none"]], [[True, True], [True, True], [0, True]])
        self.assertEqual([f["gone"]["reason"], f["bad"]["reason"]], ["gone", "gone"])
        d = self.r["detail"]
        self.assertTrue(all(d[k] for k in ("ok", "news", "url", "tier", "hist", "more", "rivals")), d)

    def test_quota(self):
        self.assertEqual(self.r["hosts"], [])  # her akış kota yöneticisinde "Haber akışları" kaleminde sayılır
        d = self.r["day"]
        self.assertLess(d["asked"], 3600)
        self.assertLess(self.r["plan"], 5000)
        self.assertLess(d["steps"], 700)  # beş dakikalık dilimler: nesne dakikada bir uyanmaz
        self.assertLess(d["write"], 2500)
        self.assertEqual([self.r["blocked"]["asked"], self.r["blocked"]["mode"]], [0, "blocked"])

    def test_minute_pump_wakes_the_object_only_when_due(self):
        self.assertEqual(self.r["pump"], [True, True, True, 0])

    def test_thousands_of_rumours_fit_the_storage(self):
        rows, newest, parts, small, boxes = self.r["many"]
        self.assertTrue(600 <= rows <= 1200, rows)
        self.assertTrue(newest)  # en yeni söylenti listede kalır
        self.assertGreaterEqual(parts, 2)
        self.assertTrue(small)  # hiçbir satır 2 MB sınırına yaklaşmaz
        self.assertLessEqual(boxes, 64 + 30)

    def test_silent_rumours_are_dropped(self):
        self.assertEqual(self.r["old"]["rumours"], 0)

    def test_no_closed_source_is_read(self):
        src = WORKER.read_text(encoding="utf-8")
        block = src[src.index("// TRANSFER-BEGIN"):src.index("// TRANSFER-END")]
        table = block[block.index("const TF_LIST"):block.index("const TF_SRC")]  # bu yayınların adı yalnız "asıl kaynak" olarak geçebilir; akışları okunmaz
        for name in ("aa.com.tr", "trthaber", "haberturk", "hurriyet", "cnnturk", "guardian", "tuttomercatoweb.com", "marca.com", "mundodeportivo", "kap.org.tr", "instagram", "twitter.com", "//x.com"):
            self.assertNotIn(name, table)
        self.assertEqual(len(re.findall(r"fetch\(", block)), 1)
        self.assertIn("signal: skTimeout(9000)", block)


if __name__ == "__main__":
    unittest.main()
