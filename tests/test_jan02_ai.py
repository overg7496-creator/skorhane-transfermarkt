"""2 Ocak 2027: SkorHane AI – yanıtlar kendi verimizden kurulur; dil modeli yalnız yorum için çağrılır."""
import re
import unittest
from test_dec26_player_screen import PAGE, ROOT, has_playwright, run

WORKER = str(ROOT / "SkorHane-Worker.js")


class GoldenQuestionTests(unittest.TestCase):
    """66 gerçek soru, 2 Ocak 2027'de kaydedilen gerçek verilerle uçtan uca. Yanıt bilerek değişirse: node tests/js/ask_golden.mjs <worker> --yaz <ham kayıt>."""

    @classmethod
    def setUpClass(cls):
        cls.r = run("ask_golden.mjs", WORKER)

    def has(self, question, *texts):
        for t in texts:
            self.assertIn(t, self.r["replies"][question], question)

    def test_recorded_answers_do_not_change(self):
        self.assertEqual((self.r["n"], self.r["missing"]), (66, []))
        for x in self.r["bad"]:
            self.assertEqual(x["got"], x["want"], x["q"])

    def test_football_facts(self):
        self.has("2018 Dünya Kupası'nı kim kazandı", "**Fransa**", "Hırvatistan (4–2)")
        self.has("2022 dünya kupasını kim kazandı", "**Arjantin**", "penaltılarda 4–2")
        self.has("2024 Ballon d'Or kimin", "**Rodri**")
        self.has("Hakan Şükür kaç gol attı", "Sakaryaspor", "112 maçta 51 gol")
        self.has("Icardi Galatasaray'da kaç gol attı", "**96 maçta 65 gol**")
        self.has("Inter Milan maçı ne zaman", "**Inter – Milan**")  # iki takım; tek "Inter Milan" sanılmaz
        self.has("Beşiktaş kaç kez şampiyon oldu", "**14 kez**", "**16**")  # lig şampiyonluğu ile lig öncesi şampiyonalar ayrı söylenir
        self.has("Halil Umut Meler kaç kart gösterdi", "Kayıtlarımızdaki bütün hakemlerin ortalaması")

    def test_page_and_follow_up(self):
        self.has("[team] Son maçları nasıl bitti?", "**Galatasaray 7–0 Muşspor**")
        self.has("[team] Peki sıradaki maçı?", "**Galatasaray** sıradaki maçını")
        self.has("[player] Kaç yaşında?", "**Arda Güler**", "**21 yaşında**")
        self.has("[league] Gol krallığında kim önde?", "Süper Lig")

    def test_basketball_current_team(self):
        # Kaynakların takım alanı transferden sonra eski kalıyordu: LeBron James "Lakers", Shane Larkin "Anadolu Efes" çıkıyordu
        self.has("LeBron James kaç yaşında", "Takımı **Philadelphia 76ers**", "**25 maçta**")
        self.has("Shane Larkin hangi takımda", "Takımı **Fenerbahçe**")
        self.has("Giannis Antetokounmpo kimdir", "Takımı **Milwaukee Bucks**")
        self.has("Ergin Ataman kimdir", "basketbol antrenörü")
        # Futbol bölümündeyken basketbol takımı sorulursa yanıt basketboldan gelir
        self.has("Golden State Warriors kaçıncı sırada", "Batı Konferansı")
        self.has("Bahçeşehir Koleji maçı ne zaman", "Basketbol Süper Ligi")

    def test_unknown_names_are_not_invented(self):
        self.assertIn("bulamadım", self.r["replies"]["Zıplayan Kaplan kimdir"])
        self.has("hava durumu nasıl", "yalnız futbol ve basketbol")


class AskRouteTests(unittest.TestCase):
    """/ask ve basketbol ekleri gerçek merkez koduyla; dış kaynaklar küçük örnekler."""

    @classmethod
    def setUpClass(cls):
        cls.r = run("find_book.mjs", WORKER)

    def test_ask_route(self):
        self.assertEqual(self.r["ask"], ["player", "**Arda Güler**: **21 yaşında**, 25 Şubat 2005 doğumlu.", True, "football"])
        self.assertEqual(self.r["askPage"], self.r["ask"])  # adı yazmadan, açık sayfadan
        self.assertEqual((self.r["askBad"], self.r["askCache"]), ([400, "player"], ["public, max-age=45"]))

    def test_basketball_table_is_shared_and_survives_an_outage(self):
        t = self.r["bbTable"]
        self.assertEqual((len(t["tables"]), [x["name"] for x in t["tables"][0]["rows"]]), (1, ["Bahçeşehir Koleji", "Anadolu Efes"]))  # kaynağın iki kez verdiği aynı tablo teke iner
        self.assertEqual((self.r["ssCalls"], self.r["bbNone"], self.r["bbStale"]), (1, False, 1))
        self.assertIn("lider **Bahçeşehir Koleji** (11 galibiyet, 2 yenilgi)", self.r["askBb"][1])

    def test_basketball_player_identity(self):
        self.assertEqual((self.r["bbSeason"]["stats"]["ppg"], self.r["bbSeason"]["born"]), (23, "2002-07-24"))  # kaynaklar arasında bir gün fark kabul edilir
        self.assertEqual((self.r["bbOther"], self.r["bbBad"]), ([False, "kimlik doğrulanamadı"], [False, "Lig ya da takım adresi gerekli."]))

    def test_player_outside_our_leagues(self):
        # Arama Mauro Icardi'yi öneriyor ama profili boş açılıyordu: 77 ligin dışındaki ve futbolu bırakan oyuncular maddelerinden okunur
        self.assertEqual(self.r["man"], {"name": "Mauro Icardi", "born": "1993-02-19", "height": 181, "career": [["Sampdoria", 2011, 2013, 33, 11], ["Inter Milan", 2013, 2020, 188, 111], ["Galatasaray", 2022, 2023, 24, 22]], "national": [["Arjantin", 8, 1]], "article": "Mauro Icardi"})
        self.assertEqual((self.r["manReads"], self.r["manBad"]), (1, [None, None, None]))  # bir kez okunur; doğum tarihi tutmayan, futbolcu olmayan ve maddesi olmayan kişi gösterilmez


class ServiceTests(unittest.TestCase):
    """Supabase işlevi: veri yanıtı modele gitmez, yorumda veri modele verilir, modeller düşse de yanıt gelir."""

    @classmethod
    def setUpClass(cls):
        cls.r = run("ai_service.mjs")

    def test_data_answers_need_no_model(self):
        v = self.r["veri"]
        self.assertEqual((v["model"], v["saglayici"], v["kart"], v["ayni"], v["sira"], v["rol"]), ([], "skorhane", 1, True, True, ["user", "assistant"]))
        self.assertEqual(v["sayfa"], {"kind": "league", "id": "tur.1", "name": "Süper Lig", "code": "tur.1"})  # resim ve görünen metin gönderilmez
        self.assertEqual(self.r["kisa"], "**Galatasaray** 39 puanla lider.")
        self.assertEqual(self.r["devam"], {"prev": {"ent": [{"k": "team", "name": "Galatasaray"}], "league": "tur.1", "I": ["table"]}, "yeni": False, "guncel": True})

    def test_commentary_uses_our_data_and_survives_quota(self):
        y = self.r["yorum"]
        self.assertEqual((y["reply"], y["model"], y["veri"], y["kural"], y["kapsam"]), ("Yorum.", ["openai/gpt-oss-120b", "openai/gpt-oss-20b"], True, True, ["match", "p:m_1"]))
        self.assertEqual(self.r["dinlenen"], ["openai/gpt-oss-20b"])  # kotası dolan modele yeniden sorulmaz
        self.assertTrue(self.r["cokus"]["reply"].startswith("**Galatasaray**") and self.r["cokus"]["yedek"] and self.r["cokus"]["kart"] == 1)
        self.assertTrue(self.r["genel"]["ok"] and self.r["genel"]["dur"])

    def test_english_and_fallbacks(self):
        self.assertEqual((self.r["ing"], self.r["ingHazir"]), (["**Galatasaray** lead with 39 points.", "high"], ["**Galatasaray** lead with 39 points.", 0]))
        for k in ("kural", "yokken", "kopuk", "resim", "sahte"):  # kural soruları, görsel ve veri katmanı yokken eski servis
            self.assertTrue(self.r[k], k)
        self.assertEqual((self.r["yabanci"], self.r["bozuk"], self.r["bos"], self.r["hizli"]), ([404, "CONVERSATION_NOT_FOUND"], [404, "CONVERSATION_NOT_FOUND", 0], [400, "EMPTY_MESSAGE"], [429, "RATE_LIMITED"]))

    def test_storage_guard(self):
        # 460 MB korumasına yaklaşınca önce kartlar, sonra konuşmalar saklanmaz; yanıt yine gelir
        self.assertEqual(self.r["azYer"], {"kart": 1, "saklanan": False})
        self.assertEqual(self.r["dolu"], {"ok": True, "kart": 1, "kayit": 0, "sohbet": ""})


class SourceTests(unittest.TestCase):
    def test_club_names_are_the_same_as_on_screen(self):
        # Yapay zekâ "Inter Milan", ekran "Inter" demesin: iki tablo aynı olmalı
        worker = (ROOT / "SkorHane-Worker.js").read_text(encoding="utf-8")
        text = re.search(r"const AK_CLUB_TEXT = '([^']*)'", worker).group(1)
        mine = dict(x.split("=") for x in text.split("|"))
        page = PAGE.read_text(encoding="utf-8")
        start = page.index("CLUB_NAMES=[[") + len("CLUB_NAMES=")
        depth = 0
        for end in range(start, start + 20000):
            depth += {"[": 1, "]": -1}.get(page[end], 0)
            if not depth:
                break
        table = page[start:end + 1]
        want = {}
        for tr, en, other in re.findall(r"\['([^']*)','([^']*)',\[([^\]]*)\]\]", table):
            for k in [en, *re.findall(r"'([^']*)'", other)]:
                want[k] = tr
        self.assertGreater(len(want), 40)
        self.assertEqual(mine, want)

    def test_service_never_contains_a_key(self):
        text = (ROOT / "supabase/functions/skorhane-ai-plus/index.ts").read_text(encoding="utf-8")
        self.assertIsNone(re.search(r"(?:gsk_|AIza|sk-or-|eyJhbGci)[A-Za-z0-9_-]{8,}", text))


if __name__ == "__main__":
    unittest.main()
