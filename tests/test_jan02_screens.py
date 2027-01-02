"""2 Oca 2027: SkorHane AI, Keşfet ve Oyunlar ekranları (masaüstü Chromium, telefon boyutu taklidi; ağ taklit)."""
import json
import subprocess
import unittest

from test_dec26_player_screen import PAGE, ROOT, has_playwright, run


@unittest.skipUnless(has_playwright(), "playwright gerekli")
class AiScreenTests(unittest.TestCase):
    """Soru, veri kartları, sayfa bağlamı, İngilizce, karşılaştırma, taktik tahtası, geçmiş, geri tuşu, yerleşim."""

    @classmethod
    def setUpClass(cls):
        cls.r = run("ai_screen.js", str(PAGE), playwright=True, timeout=170)

    def test_no_script_errors(self):
        self.assertEqual({k: v for k, v in self.r.items() if k.startswith(("hata_", "fatal"))}, {})

    def test_question_cards_and_followups(self):
        r = self.r["question"]
        self.assertEqual((r["sport"], r["before"], len(r["home"])), (["Futbol"], 0, 5))  # açılışta sohbet ya da eski mesaj istenmez
        self.assertEqual(r["sent"], {"message": "Süper Lig’de zirve yarışı nasıl gidiyor?", "sport": "football", "page": None, "token": "tok"})
        self.assertEqual(r["tables"], ["Süper Lig puan durumu", "Galatasaray sıradaki maçlar"])
        self.assertEqual(r["first"], ["1 G Galatasaray 16 12 +28 39", "2 F Fenerbahçe 16 11 +20 35", "3 T Trabzonspor 16 10 +12 34"])
        self.assertIn("Galatasaray 3 K Kasımpaşa 1", r["games"][1])
        self.assertEqual(r["links"], [["1Wikipedia: Süper Lig", "_blank", True]])
        self.assertEqual(r["feedback"], [["c1", True]])

    def test_error_is_retried_without_a_second_question_bubble(self):
        r = self.r["question"]
        self.assertEqual((r["error"], r["usersOnError"], r["usersAfter"]), (["Asistan şu an yoğun. Birazdan yeniden dene. Yeniden dene"], 2, 2))
        self.assertEqual(r["conv"], ["", "c1", "c1"])  # aynı sohbet sürer

    def test_list_card_is_turkish_and_opens_the_player(self):
        r = self.r["question"]
        self.assertEqual(r["list"], ["Türkiye Kupası 11", "Diz sakatlığı 3 Eki 2026 Sürüyor", "KM Kylian Mbappé Real Madrid 25"])
        self.assertEqual((r["card"], r["back"]), ([True, "player"], 6))  # sayfadan dönünce sohbet olduğu gibi durur

    def test_open_page_goes_with_the_question(self):
        r = self.r["context"]
        self.assertEqual((r["bbSent"], r["bb"][1:], len(r["bb"][0])), (["basketball", None], [[], ["Basketbol asistanı"]], 5))
        self.assertEqual((r["waiting"], r["stopped"]), ([["Maçlar okunuyor"], "Yanıtı durdur"], [["Yanıt durduruldu."], [False, "Mesajı gönder"]]))
        self.assertEqual(r["button"], [38, 38, 20, True, True])  # üst çubuktaki asistan düğmesi görünür ve dokunulabilir (ince bir çizgiye dönüşmüştü)
        self.assertEqual(r["page"], [["Arda Güler"], "Arda Güler bu sezon nasıl oynuyor?", ["Arda Güler"]])
        self.assertEqual(r["pageSent"], {"kind": "player", "name": "Arda Güler", "pid": "p_arda", "extra": [], "match": None})

    def test_comparison_adds_up_club_competitions(self):
        r = self.r["compare"]
        # 18 lig + 4 Şampiyonlar Ligi maçı; Dünya Kupası (millî) sayılmaz. Ortalama puan maç sayısıyla ağırlıklıdır.
        self.assertEqual(r["two"][:7], ["22 Maç 15", "22 İlk 11 15", "1.473 Dakika 1.300", "8,17 Ortalama puan 8,40", "6 Gol 9", "12 Asist 11", "18 Gol + asist 20"])
        self.assertEqual(r["best"], [["", "w"], ["", "w"], ["w", ""], ["", "w"]])
        self.assertTrue(r["radar"].startswith("Arda Güler: Gol 30, Şut 55"))
        self.assertEqual((r["years"], r["old"][0], r["asked"]), (["2026/27", "2025/26"], "30 Maç –", 2))  # olmayan sezon 0 değil "–"
        self.assertEqual((r["three"][1], r["three"][5]), (["Maç", "22", "15", "17"], ["Gol", "6", "9*", "7"]))
        self.assertTrue(r["leagues"])
        self.assertEqual((r["missing"], r["left"]), (["Yok Veri: Bu oyuncunun sezon istatistiği kaynakta yok."], ["Arda Güler", "Lamine Yamal"]))
        self.assertEqual(r["ask"], "Arda Güler (Real Madrid) ile Lamine Yamal (Barcelona) karşılaştırmasını yorumla: bu sezon kim hangi alanda önde?")
        self.assertEqual(r["team"][:3], ["2,44 Maç başı puan 2,10", "2,30 Maç başı gol 2,00", "0,80 Maç başı yenen gol 0,90"])
        self.assertEqual(r["defects"] + r["teamDefects"], [])

    def test_tactics_history_and_back_key(self):
        r = self.r["tools"]
        self.assertEqual((r["places"], r["tactic"], r["tacticDefects"]), (11, ["4-4-2", ["Mauro Icardi"]], []))
        self.assertEqual(r["sheet"], [True, True, False, True])  # geri tuşu önce açık seçim penceresini kapatır
        self.assertEqual(r["backs"], [[True, False, False], [True, True]])
        self.assertEqual(r["loaded"], [2, ["Süper Lig puan durumu", "Galatasaray sıradaki maçlar"]])
        self.assertRegex(r["history"][0], r"^Bugün Süper Lig lideri kim\? az önce$")

    def test_english(self):
        r = self.r["english"]
        for k in ("home", "basket", "tactics", "compare"):
            self.assertEqual(r[k], [], k)
        self.assertEqual(r["sent"], "How is Arda Güler playing this season?")  # dokunulan soru ekrandaki diliyle gider
        self.assertEqual(r["cards"], ["Süper Lig standings", "Galatasaray: next matches"])
        self.assertEqual(r["follow"], ["Who is the top scorer in the Süper Lig?", "Who are the recent champions of the Süper Lig?"])

    def test_layouts_are_clean(self):
        self.assertEqual({k: v for k, v in self.r["layout"].items() if v}, {})


@unittest.skipUnless(has_playwright(), "playwright gerekli")
class DiscoverAndGamesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r = run("discover_games.js", str(PAGE), playwright=True, timeout=170)

    def test_no_script_errors(self):
        self.assertEqual({k: v for k, v in self.r.items() if k.startswith(("hata_", "fatal"))}, {})

    def test_discover_feed(self):
        r = self.r["discover"]
        self.assertEqual((r["bones"], r["cards"], r["more"], r["album"]), (True, 8, 16, 3))  # iskelet, sonra parça parça
        self.assertFalse(r["dead"])  # süresi dolmuş Instagram görseli istenmez, kırık resim görünmez
        self.assertEqual((r["rail"][0], r["filter"], r["reels"], r["likes"]), ("Tümü", True, 1, 1))
        self.assertEqual(r["defects"], [])

    def test_discover_opens_from_the_device_and_keeps_the_reading_position(self):
        r = self.r["discover"]
        self.assertEqual(r["fast"], 8)  # yeni yanıt 4 sn sürerken kartlar açılışta hazır
        self.assertEqual((r["pill"], r["stay"], r["top"]), (["2 yeni paylaşım"], True, ["p900", 0, False]))

    def test_discover_failure_can_be_retried(self):
        r = self.r["discover"]
        self.assertIn("Sunucuya ulaşılamadı", r["fail"])
        self.assertEqual(r["retry"], 5)

    def test_game_hall_and_room_keep_what_was_typed(self):
        r = self.r["games"]
        self.assertEqual((r["hub"], r["lobby"], r["hostable"], r["real"]), ([10, 1, []], [], True, True))
        # Eski hata: oda her 1,5 saniyede baştan çiziliyor, yazılan gizli teklif siliniyordu.
        self.assertEqual((r["polled"], r["typed"], r["sent"]), (True, ["17", True, "sgBid"], [1, 2]))

    def test_games_start_without_network(self):
        self.assertEqual((self.r["games"]["offline"], self.r["games"]["start"]), (True, {}))

    def test_english_and_layouts(self):
        for k, v in self.r["english"].items():
            self.assertEqual(v, [], k)
        self.assertEqual({k: v for k, v in self.r["layout"].items() if v}, {})


class GameBookTests(unittest.TestCase):
    """Oyun verisi: gerçek piyasa değeri ve yaş; elle yazılmış oyuncu ya da uydurma değer yok."""

    def test_players_and_clubs_come_from_real_values(self):
        w = (ROOT / "SkorHane-Worker.js").read_text(encoding="utf-8")
        src = w[w.index("const GM_V = 1"):w.index("// Şampiyonluk ve ödül soruları")]
        js = src + """
        const C=[{n:"Galatasaray",c:"tur.1",g:"aa",e:"432"},{n:"Real Madrid",c:"esp.1",g:"bb",e:"86"}],G=[],rich=new Map([[0,[]],[1,[]]]),POS=["GK","CB","CM","ST"];
        for(let i=0;i<300;i++){const c=i%2,v=i<2?200:60-i*.15;G.push(["Oyuncu "+i,POS[i%4]==="CB"?"DF":POS[i%4]==="CM"?"MF":POS[i%4]==="ST"?"FW":"GK",v,"Türkiye",c,"f"+i,"2000-01-0"+(i%9+1)]);if(i<60)rich.get(c).push(v*1e6)}
        G.push(["Oyuncu 0","GK",200,"Türkiye",0,"f0","2000-01-01"]);G.push(["Uyruksuz","FW",500,"",1,"","2000-01-01"]);
        const B=gmPick(G,rich,C);console.log(JSON.stringify({pos:["GK","RB","LCB","DM","AM","RW/LW","ST","",null].map(gmPos),power:[[200,25],[1,33],[10,35],[10,25]].map(a=>gmPower(...a)),n:B.p.length,top:B.p[0],dup:B.p.filter(x=>x[0]==="Oyuncu 0").length,none:B.p.some(x=>x[0]==="Uyruksuz"),sorted:B.p.every((x,i)=>!i||B.p[i-1][3]>=x[3]),club:B.p.every(x=>B.c[x[5]]),k:B.k.length,c:B.c}));"""
        r = json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True, timeout=30, check=True).stdout)
        self.assertEqual(r["pos"], ["GK", "DF", "DF", "MF", "MF", "FW", "FW", "", ""])
        self.assertEqual((r["power"][0], r["power"][1]), (93, 64))
        self.assertGreater(r["power"][2], r["power"][3])  # aynı değerdeki ileri yaştaki oyuncu daha güçlü sayılır
        self.assertEqual((r["dup"], r["none"], r["sorted"], r["club"], r["k"]), (1, False, True, True, 2))
        self.assertEqual(r["top"][:5], ["Oyuncu 0", "GK", 93, 200, "Türkiye"])
        self.assertEqual(r["c"], [["Galatasaray", "tur.1", "aa", "432"], ["Real Madrid", "esp.1", "bb", "86"]])


if __name__ == "__main__":
    unittest.main()
