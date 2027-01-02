"""2 Oca 2027: Transferler ekranı (masaüstü Chromium, telefon boyutu taklidi; ağ taklit, adlar uydurma)."""
import re
import unittest

from test_dec26_player_screen import PAGE, has_playwright, run

HTML = PAGE.read_text(encoding="utf-8")
STAGES = ["İzleniyor", "İlgileniliyor", "İlk temas kuruldu", "Görüşmeler başladı", "Teklif yapıldı", "Oyuncuyla anlaşıldı", "Kulüpler anlaştı", "Sağlık kontrolü / imza", "Resmen açıklandı"]
LIST = "/transfers?tab=soylenti"


class TransfersSourceTests(unittest.TestCase):
    """Tek blok stil ve kod; kurallar ekranın dışına çıkmaz; cihaz kaydı ortak depodan."""

    def test_one_block_each_and_scoped_rules(self):
        self.assertEqual((HTML.count('<style id="sk-transfer">'), HTML.count("/* TRANSFERS-BEGIN"), HTML.count("/* TRANSFERS-END */")), (1, 1, 1))
        css = re.sub(r"/\*.*?\*/", "", HTML.split('<style id="sk-transfer">')[1].split("</style>")[0], flags=re.S)
        css = re.sub(r"@keyframes [\w-]+\{(?:[^{}]*\{[^{}]*\})*\}", "", css)
        css = re.sub(r"@media[^{]*\{((?:[^{}]*\{[^{}]*\})*)\s*\}", r"\1", css)
        for head in re.findall(r"([^{}]+)\{[^{}]*\}", css):
            for one in re.sub(r"\([^()]*\)", "", re.sub(r"\([^()]*\)", "", head)).split(","):
                self.assertRegex(one.strip(), r"^(?:body\.light )?#shBody\b", head)

    def test_storage_goes_through_the_shared_store(self):
        js = HTML.split("/* TRANSFERS-BEGIN")[1].split("/* TRANSFERS-END */")[0]
        self.assertNotIn("localStorage", js)
        self.assertIn("skStore", js)


@unittest.skipUnless(has_playwright(), "playwright gerekli")
class TransfersScreenTests(unittest.TestCase):
    """Liste, süzgeçler, sayfalama, sessiz yenileme, ayrıntı, geri dönüş, boş/hata halleri, İngilizce, yerleşim."""

    @classmethod
    def setUpClass(cls):
        cls.r = run("transfers_screen.js", str(PAGE), playwright=True, timeout=170)

    def test_no_script_errors(self):
        self.assertEqual({k: v for k, v in self.r.items() if k.startswith(("hata_", "fatal"))}, {})
        self.assertEqual([self.r[k]["errs"] for k in ("list", "live", "detail", "states", "looks", "touch")], [[]] * 6)

    def test_menu_row_opens_the_list(self):
        r = self.r["list"]
        self.assertEqual((r["menu"], r["title"], r["bones"]), ("TransferlerSöylenti, ihtimal ve resmî transferler", "Transferler", 5))  # yanıt gelene dek iskelet satırlar
        self.assertEqual((r["first"], r["ok"], r["info"]), (LIST + "&sort=p&off=0&n=40", True, "95 söylenti"))

    def test_card_says_who_where_how_likely_and_by_whom(self):
        r = self.r["list"]
        for part in ("Oyuncu Deneme 0", "İzleniyor", "%90", "Northbridge Town", "Kuzey Yıldızı", "Bonservis", "12,5 mn € teklif", "1 kaynak · 1 sa önce"):
            self.assertIn(part, r["cards"][0])
        self.assertEqual(r["aria"], "Oyuncu Deneme 0. Northbridge Town → Kuzey Yıldızı. Gerçekleşme ihtimali yüzde 90. İzleniyor. Bonservis. 12,5 mn € teklif. 1 kaynak. 1 sa önce")
        self.assertIn("Geri çevrildi", r["back"])

    def test_league_club_stage_and_type_filters(self):
        r = self.r["list"]
        self.assertEqual(r["league"], [LIST + "&lg=fra.1&sort=p&off=0&n=40", "30 söylenti", "LLigue 130", "Ligue 1"])
        self.assertEqual(r["club"][0], LIST + "&lg=fra.1&club=t_e&sort=p&off=0&n=40")
        self.assertEqual((r["layer"], r["find"], r["none"]), ([["dialog", True], ["Ligler", "Takımlar"]], ["LGLiman GücüSüper Lig47"], "Sonuç yok"))
        self.assertEqual(r["picked"], [LIST + "&club=t_d&sort=p&off=0&n=40", True])
        self.assertEqual(r["stages"], ["Bütün aşamalar", *STAGES[:8]])
        self.assertEqual(r["types"], ["Bütün türler", "Bonservis", "Kiralık", "Satın alma opsiyonlu kiralık", "Zorunlu opsiyonlu kiralık", "Bedelsiz", "Takas", "Kiralık dönüşü"])
        self.assertEqual(r["both"], [LIST + "&club=t_d&st=5&ty=kiralik&sort=p&off=0&n=40", ["DSDağ Spor", "Teklif yapıldı", "Kiralık"], True])
        self.assertEqual((r["reset"], r["sort"]), ([0, 40], [LIST + "&sort=new&off=0&n=40", "En yeni"]))

    def test_search_keeps_the_field_and_back_closes_it(self):
        r = self.r["list"]
        self.assertEqual((r["focus"], r["search"]), ("search", [["deneme 77"], LIST + "&q=deneme%2077&sort=p&off=0&n=40", "deneme 77"]))  # her harfte istek atılmaz
        self.assertEqual((len(r["noHit"]), "Seçimi temizle" in r["noHit"][0], r["closed"]), (1, True, ["", True]))

    def test_official_list_is_grouped_by_day(self):
        url, day, cards, info, filters = self.r["list"]["done"]
        self.assertEqual((url, day, info, filters), ("/transfers?tab=resmi&sort=new&off=0&n=40", "Bugün", "5 transfer", 3))
        self.assertIn("Transfer tamamlandı", cards[0])
        self.assertIn("Zorunlu opsiyonlu kiralık · 40 mn €", cards[2])
        self.assertFalse([c for c in cards if "%" in c])  # resmî transferde ihtimal yazmaz

    def test_paging_refresh_and_hidden_page(self):
        r = self.r["live"]
        self.assertEqual((r["hidden"], r["pages"], r["unique"]), (1, ["off=0&n=40", "off=40&n=40", "off=80&n=40", "off=120&n=40"], 130))
        self.assertEqual(r["refresh"], [LIST + "&sort=p&off=0&n=100", True, True, "60", 131])  # okunan satır yerinde kalır, satır ögeleri yeniden kurulmaz, alttaki satırlar düşmez
        self.assertEqual((r["again"], r["silent"], r["closed"]), (True, 0, 0))  # gizliyken ve kapalıyken istek yok
        self.assertIn("Yüzdeler tahmindir", r["note"])

    def test_last_list_shows_at_once_without_a_connection(self):
        r = self.r["live"]
        self.assertEqual((r["instant"], r["more"]), (40, True))
        self.assertIn("Bağlantı kurulamadı, son liste gösteriliyor", r["offline"])

    def test_detail_explains_the_percentage(self):
        r = self.r["detail"]
        self.assertEqual((r["instant"], r["call"]), (["Transfer", "Oyuncu Deneme 12", 0], "/transfer?id=r12~t_b"))  # başlık yanıt beklemeden görünür
        self.assertEqual((r["duo"], r["facts"]), (["NTNorthbridge TownBugünkü kulübü", "KYKuzey Yıldızıİsteyen kulüp"], ["Forvet32 yaşFransa", ["Bonservis", "12,5 mn € teklif"]]))
        self.assertEqual(r["chance"], ["%78Gerçekleşme ihtimali1 bağımsız kaynakSon haber 13 sa önce"])
        self.assertEqual((r["line"], r["why"], r["total"]), ([9, 5, "Aşama 5 / 9: Teklif yapıldı"], ["Görüşmeler başladı71", "3 bağımsız kaynak+12", "Çelişen haber var−5"], "Gerçekleşme ihtimali%78"))
        self.assertTrue(r["note"].startswith("Yüzde bir tahmindir"))

    def test_detail_lists_every_source(self):
        r = self.r["detail"]
        self.assertEqual((len(r["news"]), r["all"]), (6, 8))
        self.assertRegex(r["news"][0], r"Deneme Spor.*Teklif yapıldı.*1 sa önce.*Deneme haberi 0\..*Bilgiyi veren: Muhabir Kişi")
        self.assertIn("Aynı bilgiyi yazdı.", r["news"][3])
        self.assertEqual(r["links"], [["https:", "_blank", "noopener noreferrer"]] * 5)  # güvenli olmayan adres bağlantı olmaz
        self.assertNotIn("Habere git", r["news"][1])

    def test_detail_stages_history_and_other_transfers(self):
        r = self.r["detail"]
        self.assertEqual(([re.match("|".join(map(re.escape, STAGES)), s).group() for s in r["steps"]], r["expanded"]), (STAGES, "true"))
        self.assertIn("Yazıldı, henüz doğrulanmadı", r["steps"][5])
        self.assertRegex(r["hist"], r"%12, .*%78$")
        self.assertEqual((r["tip"], r["tipGone"]), ("%55", 0))
        self.assertEqual(len(r["other"][0]), 3)

    def test_profiles_and_back_to_the_same_place(self):
        r = self.r["detail"]
        self.assertEqual(r["player"], ["player", "Oyuncu Deneme 12", "p_12", "eng.1", "Northbridge Town"])
        self.assertEqual((r["team"], r["returned"], r["chain"]), (["team", "Kuzey Yıldızı", "tur.1"], True, "Oyuncu Deneme 12"))
        self.assertEqual(r["back"], [True, "Süper Lig", "SSüper Lig94"])  # süzgeç ve kaydırma yeri korunur

    def test_denied_rumour_has_no_percentage(self):
        r = self.r["detail"]
        self.assertEqual(r["ended"][1:], [0, 0, 0])
        self.assertTrue(r["ended"][0].startswith("Yalanlandı"))
        self.assertNotIn("%", r["ended"][0])
        self.assertIn("Bu söylenti artık listede değil", r["gone"])

    def test_error_preparing_and_empty_states(self):
        r = self.r["states"]
        self.assertEqual(r["down"], "Transferler alınamadıİnternet bağlantını kontrol edip yeniden dene.Tekrar dene")
        self.assertIn("Transferler hazırlanıyor", r["wait"])
        self.assertEqual((r["came"], r["empty"]), (True, ["Şu an güncel söylenti yokYeni haber geldiğinde burada görünecek.", True]))

    def test_keyboard_and_back_button(self):
        r = self.r["states"]
        self.assertEqual((r["trap"], r["esc"], r["back"], r["home"]), (True, [True, "scope", True], [True, "transfers"], False))

    def test_touch_swipe_and_live_detail(self):
        r = self.r["touch"]
        self.assertEqual((r["rail"], r["swipe"], r["swipeBack"], r["tap"]), ("soylenti", True, True, True))  # logo şeridi kayarken sekme değişmez
        self.assertEqual((r["updated"], r["still"]), (True, True))  # yüzde yerinde değişir, sayfa kaymaz
        self.assertIn("%97", r["list"])

    def test_english(self):
        r = self.r["looks"]
        self.assertEqual(r["en"], [[], [], [], []])
        for part in ("Being watched", "90%", "Permanent", "€12.5M offered", "1 source · 1 h ago"):
            self.assertIn(part, r["enCard"])
        self.assertEqual(r["enTypes"], ["All types", "Permanent", "Loan", "Loan with option to buy", "Loan with obligation to buy", "Free transfer", "Swap deal", "Loan return"])
        self.assertEqual(r["enStages"], ["All stages", "Being watched", "Interested", "First contact made", "Talks under way", "Offer made", "Agreed with player", "Clubs agreed", "Medical / signing"])

    def test_layout(self):
        self.assertEqual([self.r["list"]["defects"], self.r["list"]["layerDefects"], self.r["detail"]["defects"]], [[], [], []])
        self.assertEqual(self.r["looks"]["defects"], {"320dark": [], "390light": [], "430dark": [], "1024light": []})
        self.assertTrue(self.r["looks"]["wide"])  # geniş ekranda ayrıntı iki sütun


if __name__ == "__main__":
    unittest.main()
