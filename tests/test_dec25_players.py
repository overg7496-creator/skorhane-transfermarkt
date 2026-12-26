"""Madde 17 (25 Ara): 77 ligdeki her oyuncunun profili kendi doldurulan oyuncu merkezinden.

Kök neden: oyuncu ekranı yalnız Supabase'e aktarılmış 6.677 oyuncuyu tanıyordu; maç deposundaki 33.138 oyuncunun %80'inde yaş, uyruk, kariyer, transfer ve başarı boştu.
Artık kulüplerin kadroları ESPN (doğum tarihi), Wikipedia (kadro ve bilgi kutusu), Wikidata ve PitchAPI (fotoğraf, uyruk, mevki) ile eşlenir. Kimlik kuralları burada sınanır:
yanlış kişiye tek satır yazılması, boş ekrandan kötüdür. Worker'ın gerçek kodu çalışır; dünya elle kurulur ve beklenen sonuç Worker'dan okunmaz."""
import json
import re
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKER = ROOT / "SkorHane-Worker.js"
HTML = ROOT / "public" / "index.html"


def run(script):
    p = subprocess.run(["node", "--no-warnings", "--experimental-sqlite", str(ROOT / "tests/js" / script), str(WORKER)], capture_output=True, text=True, timeout=120)
    if p.returncode:
        raise AssertionError(p.stderr[-3000:])
    return json.loads(p.stdout.strip().splitlines()[-1])


@unittest.skipUnless(shutil.which("node"), "node gerekli")
class PlayerBookTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r = run("player_book.mjs")

    def test_right_person_is_matched(self):
        i = self.r["id"]
        self.assertEqual(i["gs"]["p_kadro"], ["d", "Mauro Icardi"])              # kulübün kadrosu + ESPN doğum tarihi
        self.assertEqual(i["gs"]["p_gun"], ["d", "İlkay Gündoğan"])              # aksansız yazılmış ad, doğum günüyle bulundu
        self.assertEqual(i["gs"]["p_saat"], ["d", "Leroy Sané"])                 # ESPN'in tarihi saat dilimi yüzünden bir gün kaymış
        self.assertEqual(i["gs"]["p_ters"], ["k", "Zak Jules"])                  # gün ile ay yer değiştirmiş: ancak kulüp kadrosuyla birlikte kabul
        self.assertEqual(i["gs"]["p_cift"], ["d", "Çift Kayıt"])                 # Wikidata'da aynı kişinin iki kaydı: maddesi olan
        self.assertEqual(i["gs"]["p_aktar"], ["d", "Aktarılan Oyuncu"])          # doğum tarihi aktarılmış kayıttan
        self.assertEqual(i["ka"]["p_adas"], ["b", "Emre Can (footballer, born 1999)"])   # iki adaştan bu kulüpte oynayan
        self.assertEqual(i["ka"]["p_wd"], ["b", "Q117"])                         # Wikipedia maddesi yok, Wikidata'da kulübü tutuyor
        self.assertEqual(i["ka"]["p_giden"], ["b", "Žan Žužek"])                 # sezon içinde ayrılmış oyuncu
        self.assertEqual(i["ye"], {"p_y1": ["k", "Birinci Oyuncu"], "p_y2": ["k", "İkinci Oyuncu"], "p_y3": ["", "yok"]})   # adaş iki kulüp maddesinden kadrosu tutan
        self.assertEqual(i["tur"], {"p_milli": ["k", "Millî Oyuncu"]})           # kulübü 77 ligde olmayan oyuncu; kulübü olan (Icardi) millî takım satırına yazılmaz

    def test_wrong_person_is_never_matched(self):
        i = self.r["id"]
        self.assertEqual(i["gs"]["p_farkli"], ["", "doğum", "Ali Kol"])          # kadro bağlantısı aynı adlı başka birine gidiyor
        self.assertEqual(i["gs"]["p_kiralik"], ["", "yok"])                      # "Out on loan" listesi güncel kadro değildir
        self.assertEqual(i["ka"]["p_iki"][:2], ["", "belirsiz"])                 # iki adaş da aynı kulüpte: seçim yapılmaz
        self.assertEqual(i["ka"]["p_baska"], ["", "kulüp", "Serdar Gürler"])     # aynı ad, başka kulüp
        self.assertEqual(i["ka"]["p_uyruk"], ["", "uyruk", "Carlos Silva (footballer)"])   # kulüp tutsa da uyruk çelişiyorsa geri alınır
        c = self.r["count"]
        self.assertEqual(c["miss"], [["p_baska", "kulüp"], ["p_farkli", "doğum"], ["p_iki", "belirsiz"], ["p_kiralik", "yok"], ["p_uyruk", "uyruk"], ["p_y3", "yok"], ["p_yok", "yok"]])   # eşleşmeyenler nedeniyle listelenir
        self.assertEqual(self.r["clubs"], [True, False, False, False, False, False, True, False])   # "FC Barcelona" ≠ "Barcelona S.C.", Stuttgart ≠ Stuttgart II, erkek ≠ kadın

    def test_a_player_in_two_clubs_is_counted_once(self):
        i = self.r["id"]
        self.assertNotIn("p_tasinan", i["ar"])                                   # son maçı yeni olan kulübe yazılır
        self.assertEqual(i["fo"], {"p_tasinan": ["d", "Transfer Oyuncu"]})
        self.assertEqual((self.r["count"]["tur"], self.r["count"]["eng"], self.r["count"]["world"], self.r["count"]["cup"]), ([18, 4, 12, 14, 11, 10, 7, 3, 3], [4, 1, 4, 4, 4, 4, 0, 2, 2], [1, 0, 1, 1, 1, 1, 0, 1, 1], None))
        self.assertEqual(self.r["move"]["owners"], ["t_gs"])                     # transferden sonra eski kulübün dizininden düşer
        self.assertEqual((self.r["move"]["club"]["id"], self.r["move"]["club"]["lastMatch"]), ("t_gs", "2027-02-01"))

    def test_fill_table_counts_what_the_screen_shows(self):
        f = self.r["fill"]
        self.assertEqual(f["columns"], ["oyuncu", "fotoğraf", "doğum", "uyruk", "boy", "ayak", "mevki", "kariyer", "transfer", "aktarılmış", "madde"])
        # Elle: transferi olan altı oyuncu Icardi, Gündoğan, aktarılmış kayıt, Emre Can (1999), Maddesiz Oyuncu ve Žužek; tek kulüplü kariyer (Sané, Jules …) transfer sayılmaz
        self.assertEqual(f["leagues"], {"tur.1": [18, 4, 12, 14, 12, 3, 18, 11, 6, 1, 10], "eng.1": [4, 1, 4, 4, 4, 0, 4, 4, 1, 0, 4], "fifa.world": [1, 0, 1, 1, 1, 0, 1, 1, 0, 0, 1]})

    def test_budget_and_failures(self):
        c = self.r["cost"]
        self.assertEqual((c["espn"], c["pa"], c["twice"], c["supabaseWrites"]), (3, 23, 0, 0))   # kulüp başına bir ESPN, oyuncu başına bir PitchAPI isteği; Supabase'e yazma yok
        self.assertLessEqual(c["wp"] + c["wd"], 14)                              # sayfalar toplu istenir
        self.assertEqual(self.r["idle"], {"requests": 0, "written": 1, "sleeps": True})
        self.assertEqual(self.r["soft"], {"same": True, "errors": 0, "left": 0})  # Wikidata yanıt vermeyince eldeki kayıt silinmez
        self.assertEqual(self.r["limit"], {"error": True, "requests": 1, "waits": True, "kept": True})   # 429: tek istek, sonra ara; kayıt durur
        self.assertEqual(self.r["back"], 0)
        self.assertEqual(self.r["pause"], {"paused": "do-row-write", "requests": 0})   # günlük yazma bütçesi dolarken dolum durur

    def test_card(self):
        c = self.r["card"]
        self.assertEqual((c["verified"], c["bio"]["born"], c["bio"]["birthPlace"], c["bio"]["foot"], c["bio"]["nation"], c["bio"]["height"], c["bio"]["heightSource"]), ("d", "1993-02-19", "Rosario, Arjantin", "R", "Arjantin", 180, "ESPN"))
        self.assertEqual([(x["club"], x["from"], x["to"], x["apps"], x["goals"], x.get("loan", 0)) for x in c["career"]], [("Sampdoria", 2011, 2013, 33, 11, 0), ("Inter Milan", 2013, 2020, 188, 111, 0), ("Paris Saint-Germain", 2019, 2020, 20, 12, 1), ("Paris Saint-Germain", 2020, 2023, 44, 11, 0), ("Galatasaray", 2022, 2023, 24, 22, 1), ("Galatasaray", 2023, None, 80, 0, 0)])
        self.assertTrue(c["career"][-1]["open"])                                 # bitiş yazılmamış = sürüyor
        self.assertEqual(c["national"], [{"from": 2013, "to": 2018, "team": "Arjantin", "level": "", "apps": 8, "goals": 1}])
        self.assertEqual([(t["year"], t.get("from"), t["to"], t["kind"], t.get("until")) for t in c["transfers"]], [(2011, "Barcelona", "Sampdoria", "", None), (2013, "Sampdoria", "Inter Milan", "", None), (2019, "Inter Milan", "Paris Saint-Germain", "k", 2020), (2020, "Inter Milan", "Paris Saint-Germain", "", None), (2022, "Paris Saint-Germain", "Galatasaray", "k", 2023), (2023, "Paris Saint-Germain", "Galatasaray", "", None)])   # kiralık bitince oyuncu ana kulübünden ayrılmış sayılır
        self.assertEqual((c["article"]["title"], c["article"]["date"], c["article"]["clubDate"], c["photo"]["source"]), ("Mauro Icardi", "2026-12-20", "2026-12-20", "PitchAPI"))   # kaynak ve tarih yazılır
        w = self.r["wd"]
        self.assertEqual((w["verified"], w["bio"]["born"], w["bio"]["bornSource"], w["photo"]["source"]), ("b", "1996-06-06", "Wikidata", "Wikimedia Commons"))   # yeniden okununca doğrulama düzeyi yükselmez, doğum tarihi düşmez
        self.assertEqual([(x["club"], x.get("open"), x.get("toUnknown"), x["apps"]) for x in w["career"]], [("Bursaspor", None, None, 30), ("Eyüpspor", None, True, None), ("Kasımpaşa S.K.", True, None, 55)])   # bilinmeyen bitiş ve maç sayısı 0 ya da "sürüyor" yazılmaz
        self.assertEqual(w["national"][0]["level"], "U19")
        self.assertEqual((self.r["moved"]["name"], self.r["byTm"]), ("Celje", "p_aktar"))
        self.assertEqual(self.r["miss"], [True, "yok", {"nation": "Türkiye", "position": "CB", "group": 2, "number": 21}, 0, 0, None, {"url": "https://cdn.pitchapi.dev/images/players/" + "c" * 64 + ".webp", "source": "PitchAPI"}])   # eşleşmeyen oyuncu: yalnız bilinenler

    def test_transfer_details_only_from_the_same_club_and_person(self):
        a = self.r["arc"]
        self.assertEqual(a["moves"], [[2011, "Sampdoria", "", "", 0, "", 0], [2013, "Inter Milan", "", "", 0, "", 0], [2019, "Paris Saint-Germain", "k", "", 0, "", 0], [2020, "Paris Saint-Germain", "b", "2020-05-31", 50000000, "€", 2020], [2022, "Galatasaray", "k", "2022-09-08", 0, "", 2022], [2023, "Galatasaray", "b", "2023-07-29", 10000000, "€", 2023]])
        self.assertEqual([bool(x) for x in a["logos"]], [True, False, True, True, True, True])   # armada emin olunmayan kulüp boş kalır

    def test_players_outside_the_squads_open_by_name(self):
        o = self.r["open"]
        self.assertEqual((o["v"], o["title"], o["club"], o["asked"], o["again"], o["same"]), ("d", "Eski Yıldız", None, True, 0, True))   # emekli oyuncu: ilk açılışta aranır, sonra saklanandan gelir
        self.assertEqual(self.r["year"], ["Emre Can (footballer, born 1999)", None, "kulüp"])   # doğum tarihi yoksa o yılki kulübü tutmalıdır
        self.assertEqual(self.r["nothing"], {"available": False})                # yalnız adla kimse açılmaz

    def test_seasons_article_photos_honours(self):
        a = self.r["article"]
        self.assertEqual([(x["label"], x["club"], x["division"], x["league"], x["cup"], x["total"]) for x in a["rows"]], [("2012–13", "Sampdoria", "Serie A", [31, 10], [0, 0], [31, 10]), ("2013–14", "Inter Milan", "Serie A", [22, 9], [1, None], [23, 9]), ("2014–15", "Inter Milan", "Serie A", [36, 22], [1, 1], [37, 23])])   # "—" bilinmiyor: 0 yazılmaz
        self.assertEqual((self.r["articleCost"], self.r["noArticle"]["available"]), ([1, 0], False))
        s = self.r["seasons"]
        self.assertEqual([(x["season"], x["code"], x["kind"], x["apps"], x["goals"], x["assists"], x["minutes"]) for x in s["rows"]], [(2026, "tur.1", "lig", 14, 9, None, 1100), (2026, "fifa.world", "milli", 1, 0, None, None), (2023, "uefa.champions", "kita", 6, None, None, None)])
        self.assertEqual([x["pos"] for x in s["rows"]], [{"CF": 12, "LW": 2}, {}, {}])   # oynadığı mevkiler (maç sayısıyla)
        self.assertEqual([(x["full"], x["tm"], x["known"]) for x in s["rows"]], [(1, "TR1", 1), (0, "", 0), (0, "CL", 1)])   # sezon depoda tam mı; aktarılmış kayıttaki organizasyon kimliği
        self.assertEqual(self.r["bad"], [400, 400, 400])
        p = self.r["photos"]
        self.assertEqual((sorted(p["photos"]), p["checked"], p["asked"]), (["hic bulunmayan|kasimpasa", "maddesiz oyuncu|kasimpasa", "mauro icardi|galatasaray"], 3, 3))
        h = self.r["honours"]
        self.assertEqual([(t["title"], t["team"], t["season"], t["count"], t["type"]) for t in h["trophies"]], [("Ligue 1", "Paris Saint-Germain", "2019–20, 2021–22", 2, ""), ("Süper Lig", "Galatasaray", "2022–23", 1, ""), ("Capocannoniere", "", "2014–15", 1, "Bireysel ödül")])
        self.assertEqual((h["verifiedBy"], self.r["noHonours"][:2]), ("doğum tarihi", [False, 0]))

    def test_screen_answers_everything_in_one_request(self):
        s = self.r["screen"]
        self.assertEqual((s["same"], s["keys"]), ([True, True, True], ["pid", "card", "seasons", "peer"]))   # ayrı uçlarla aynı veri
        self.assertEqual(s["byName"], ["p_kadro", True, 3, True])                # kimlik yalnız addan biliniyorsa karttan bulunur, sezonlar yine gelir
        self.assertEqual((s["byTm"], s["gone"], s["none"]), (["p_aktar", "777"], ["", "Eski Yıldız", None, None], ["p_hicyok", None, None, None]))
        self.assertEqual(s["down"], [True, True, None, True, "public, max-age=30"])   # bir parça düşerse ötekiler gösterilir, eksik yanıt uzun saklanmaz

    def test_same_match_from_two_sources_is_one_row(self):
        # Canlıdaki hata (Franculino, 25 Ara): "Rizespor" ile "Caykur Rizespor" ayrı maç sayılıyor, 8 maçın golleri iki kez yazılıyordu
        self.assertEqual(self.r["merge"], {"n": 6, "days": ["2026-10-26", "2026-10-19", "2026-09-06", "2026-08-17", "2026-08-16", "2026-05-01"], "goals": 5, "both": 4, "filled": 0})
        src = WORKER.read_text(encoding="utf-8")
        self.assertIn("playerMatchMerge(pitchRows,crossRows)", src)

    def test_roles_and_record_flags(self):
        self.assertEqual(self.r["roles"], [["DF", "MF", ""], 1])                 # PitchAPI position_id: 1 KL, 2 DF, 3 OS, 4 FV
        self.assertEqual(self.r["raw"], "| 1 || Portugal || {{flagicon|POR}} [[Cristiano Ronaldo]] || Brazil || Iran")

    def test_every_country_has_a_turkish_name_and_a_flag(self):
        lands = self.r["lands"]                                                  # 217 ülke ve bölge: FIFA kodu + bütün İngilizce yazımları (tests/fixtures/fifa_countries.json)
        self.assertEqual(len(lands), 217)
        self.assertEqual([k for k, names in lands if len(names) != 1 or not names[0]], [])   # her yazım aynı tek Türkçe ada çıkar ("Curacao"/"Curaçao", "Bosnia-Herzegovina"/"Bosnia and Herzegovina")
        self.assertEqual(self.r["unknown"], "")
        html = HTML.read_text(encoding="utf-8")
        i = html.index("const COUNTRY_ISO2=")
        code = html[i:html.index("\n}", html.index("function countryFlagUrl(country)")) + 2]
        p = subprocess.run(["node", "-e", code + ";console.log(JSON.stringify(JSON.parse(process.argv[1]).filter(n=>!countryFlagUrl(n))))", json.dumps([n[0] for _, n in lands] + self.r["old"], ensure_ascii=False)], capture_output=True, text=True, timeout=30)
        self.assertEqual(json.loads(p.stdout), self.r["old"])                    # bugün var olmayan devletlere başka ülkenin bayrağı takılmaz

    def test_internal_field_names_do_not_collide(self):
        # boardAsk kendi alanlarını (iso, quota, live, t) sorguya ekler; oyuncu merkezinin "live" alanı bu yüzden hep eziliyor, oyuncu hiç aranmıyordu
        src = WORKER.read_text(encoding="utf-8")
        block = src[src.index("// PLAYER-BEGIN"):src.index("// PLAYER-END")]
        self.assertIsNone(re.search(r"\bq\.live\b|\blive: ?1", block))
        self.assertIn("q.seek", block)


@unittest.skipUnless(shutil.which("node"), "node gerekli")
class PlayerPeerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r = run("player_peer.mjs")

    def test_squads(self):
        s = self.r["squads"]
        self.assertEqual((s["clubs"], s["only"], s["empty"], s["missing"], s["photo"]), (4, ["t_1gkhxH"], {"teams": {}, "meta": {}}, [0, 0, 0, 0], True))
        self.assertEqual((s["saka"][:6], s["meta"]), (["p_402hSM", "Bukayo Saka", 7, "RW", 1, "2026-08-21"], ["433177", "2001-09-05"]))

    def test_percentile_equals_an_independent_ranking(self):
        p = self.r["peer"]
        self.assertEqual((p["group"], p["code"], p["season"], p["least"]), ("DEF", "eng.1", 2026, 90))
        for k in ("peers", "per90", "percentile", "rank"):
            self.assertEqual(p[k][0], p[k][1], k)                                # [Worker, ham maç yanıtından hesap]
        self.assertEqual((p["noSaves"], p["foulsLower"]), (True, True))
        self.assertEqual(self.r["keeper"], {"group": "GK", "saves": True, "few": True})   # 8 kişiden az eş: yüzdelik uydurulmaz
        self.assertEqual((self.r["none"], self.r["bad"]), ({"available": False, "reason": "no_matches"}, 400))


if __name__ == "__main__":
    unittest.main()
