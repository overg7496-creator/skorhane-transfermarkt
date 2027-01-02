"""2 Ocak 2027: SportScore'dan gelen yüzlerce yeni lig. Sunucu tarafı kayıtlı gerçek yanıtlarla (31 Ara – 3 Oca) uçtan uca, ön yüz tarafı Chromium'da denetlenir."""
import json
import re
import unittest

from test_dec26_player_screen import PAGE, ROOT, has_playwright, run

WORKER = ROOT / "SkorHane-Worker.js"
DATA = ROOT / "tests/fixtures/extra_leagues.json.gz"


class ServerTests(unittest.TestCase):
    """Gerçek Worker kodu, ağ yok: kayıtlı yanıtlar + elle ilerleyen saat."""

    @classmethod
    def setUpClass(cls):
        cls.r = run("extra_leagues.mjs", str(WORKER), str(DATA))

    def test_crests_are_served_small(self):
        """Kaynaktaki armalardan biri 12.756 × 12.756 piksel: çözülünce telefonu kilitliyordu. Her yanıtta küçültülmüş sürüm yazılır."""
        self.assertGreater(self.r["pics"]["n"], 1000)
        self.assertEqual(self.r["pics"]["big"], [])

    def test_every_competition_has_a_turkish_name_and_its_own_code(self):
        d = self.r["dict"]
        self.assertGreaterEqual(d["slugs"], 800)
        self.assertGreaterEqual(d["fresh"], 600)
        self.assertEqual([d["noName"], d["clash"], d["known"], d["twice"]], [0, 0, 0, []])  # adı olmayan, 77 ligle çakışan, tanımsız ya da aynı ülkede aynı adı taşıyan yok
        self.assertEqual(d["search"], 0)  # arama dizini bu liglerin takımlarını ESPN'den istemez
        kept = {"First Division", "2. Division", "3. Division", "Division di Honor", "Division One", "Première Division"}  # ligin kendi özel adı
        self.assertEqual([n for n in d["half"] if n not in kept and not n.endswith(" FA Cup")], [])

    def test_calendar_seasons_are_the_same_in_the_app_and_on_the_server(self):
        page = PAGE.read_text(encoding="utf-8")
        mine = re.search(r"const CALENDAR_SEASON_RE=/(.+?)/;", page).group(1)
        for part in self.r["dict"]["cal"]:
            for code in re.match(r"\^\(([a-z|]+)\)", part).group(1).split("|"):
                self.assertRegex(code + ".1", mine)

    def test_match_states(self):
        self.assertEqual([x[0] for x in self.r["states"]], ["FT", "NS", "PST", "PST", "CANC", "1H", "HT", "2H", "ABD"])
        self.assertEqual([x[2] for x in self.r["states"]][1:5], [None] * 4)  # başlamamış/ertelenmiş maçta 0-0 yazılmaz
        self.assertEqual([x[1] for x in self.r["states"]][5:8], [45, None, 58])

    def test_names(self):
        self.assertEqual(self.r["person"], ["Albert Garcia", "Anai Morales", "João Pedro", "Ahmet Baha Bilgin", "Jan van der Berg"])
        self.assertEqual(self.r["teams"], ["Gençlerbirliği", "Fatsa Belediyespor", "Empoli U20"])

    def test_stale_youth_squads_are_not_shown(self):
        none, left, senior = self.r["fit"]
        self.assertEqual([none, left, senior], [0, ["A", "B", "D"], 1])  # yarısı yaş sınırını aşan kadro eskidir; tek tük taşan oyuncu elenir; A takımına dokunulmaz
        self.assertEqual(self.r["youth"], {"found": True, "squad": 0})

    def test_football_requests_only_through_the_list_hub(self):
        self.assertIn("istek gönderilmedi", self.r["gate"][0])

    def test_day_list_fills_step_by_step(self):
        d = self.r["day"]
        self.assertLessEqual(d["steps"], 20)  # dakikada en çok 20 istek
        self.assertLessEqual(d["sub"], 45)  # bir çağrıda en çok 50 alt istek (ücretsiz plan)
        self.assertGreaterEqual(d["rows"], 100)
        self.assertGreaterEqual(d["leagues"], 30)
        self.assertGreaterEqual(d["live"], 10)
        self.assertEqual([d["ids"], d["order"], d["named"]], [True, True, True])

    def test_short_answer_keeps_the_list_exact(self):
        n = self.r["now"]
        self.assertEqual([n["bad"], n["unknown"]], [0, 0])
        self.assertLess(n["size"] * 8, n["fullSize"])

    def test_same_match_under_two_competition_codes_is_listed_once(self):
        self.assertEqual(self.r["twin"]["n"], 1)
        self.assertEqual(self.r["twin"]["id"], "e:nor.1.promotion.relegation:1")
        self.assertEqual(self.r["twin"]["alt"], ["s:abcdef123456"])

    def test_shootout_kicks_are_not_goals(self):
        p = self.r["pens"]
        self.assertEqual([p["kicks"], p["in"], p["goals"], p["events"], p["late"]], [10, [4, 3], [0, 0], 0, 0])
        self.assertEqual([p["short"], p["pen"], p["xi"]], ["PEN", {"home": 4, "away": 3}, [11, 11]])

    def test_match_detail_has_lineups_statistics_and_credit(self):
        f = self.r["full"]
        self.assertEqual([x[0] for x in f["xi"]], [11, 11])
        self.assertGreaterEqual(min(f["stats"]), 8)
        self.assertEqual([t for t in f["types"] if re.search(r"Ball|Shots|Corner|Cards|Attacks", t)], [])
        self.assertEqual([f["lower"], f["credit"]], [0, {"n": "SportScore", "url": "https://sportscore.com/"}])
        self.assertGreater(f["events"], 5)

    def test_odds_are_the_median_without_bookmaker_names(self):
        o = self.r["odds"]
        self.assertEqual([o["live"], o["names"], o["x"], o["paid"]], [True, None, [1.21, 4.95, 12.5], 0])  # aylık kotalı kaynaklara gidilmez
        self.assertIn("max-age=60", o["cc"])
        self.assertEqual(o["pre"], [True, True])

    def test_league_screens(self):
        self.assertEqual(self.r["table"]["n"], [["A Grubu", 18], ["B Grubu", 18], ["C Grubu", 18]])
        self.assertEqual(self.r["table"]["credit"], "https://sportscore.com/")
        self.assertEqual(self.r["scorers"], {"n": 5, "top": ["İ. Koca", 14, "s:nigde-belediyesispor"], "ss": True})

    def test_a_document_that_could_not_be_read_is_not_empty(self):
        self.assertEqual(self.r["wait"], {"table": [True, 4, 0], "fx": [True, 4]})
        self.assertEqual(self.r["back"], [False, 10])

    def test_team_screen(self):
        t = self.r["team"]
        self.assertEqual([t["found"], t["id"], t["code"], t["country"]], [True, "s:fatsa-belediyespor", "tur.4", "Türkiye"])
        self.assertEqual([t["row"], t["rank"], t["dup"], t["ss"], t["sources"]], [[17, 9, 5, 3], 1, 0, True, ["SportScore"]])
        self.assertGreater(t["squad"], 20)

    def test_list_of_competitions_and_meetings(self):
        m = self.r["more"]
        self.assertEqual([m["ok"], m["shape"], m["credit"]], [True, True, "https://sportscore.com/"])
        self.assertEqual(m["n"], self.r["dict"]["fresh"])  # sezon arasındaki lig de aranabilir, maçı olanlar önce gelir
        self.assertTrue(m["rest"])
        self.assertGreater(m["crest"], 615)
        self.assertEqual(self.r["h2h"], {"ok": True, "src": "SportScore", "sum": [1, 0, 2], "n": 3})

    def test_daily_budget(self):
        self.assertEqual(self.r["status"]["cap"], [20, 6000, 30, 50])  # futbol 6.000 + basketbol 8.300 tavanının toplamı ssGet'te 8.500 ile sınırlı
        self.assertEqual(self.r["capped"], 0)  # günlük pay dolunca istek çıkmaz


class SpeedTests(unittest.TestCase):
    """Kaynak dakikada yaklaşık 60 istekten sonra 429 veriyor: bizden hiçbir dakikada o kadar istek çıkmaz ve maçların sekmeleri önceden hazırlanır."""
    @classmethod
    def setUpClass(cls):
        cls.r = run("extra_speed.mjs", str(WORKER), str(DATA))

    def test_tabs_are_prepared_before_anyone_opens_the_match(self):
        a = self.r["ahead"]
        self.assertGreater(a["rows"], 150)
        self.assertGreater(a["done"][0], a["rows"] * .9)  # 45 dakikada günün neredeyse bütün maçlarının ayrıntısı okunmuş
        self.assertEqual([a["refused"], a["spare"]], [0, True])

    def test_forty_matches_opened_at_once_never_hit_the_limit(self):
        b = self.r["burst"]
        self.assertEqual([b["left"], b["refused"]], [0, 0])
        self.assertLessEqual(max(b["peak"], self.r["ahead"]["peak"]), 50)
        self.assertGreater(b["first"], 30)

    def test_a_refusal_pauses_only_as_long_as_the_source_asks(self):
        self.assertEqual(self.r["slow"], {"pause": 20, "refused": 1})
        self.assertEqual([self.r["before"], self.r["after"]["pause"], self.r["after"]["text"]], ["", "", "null"])

    def test_live_scores_keep_their_share_of_the_day(self):
        self.assertEqual(self.r["reserve"], [True, True, True])


@unittest.skipUnless(has_playwright(), "Playwright gerekli")
class ScreenTests(unittest.TestCase):
    """Gerçek sayfa + gerçek Worker + kayıtlı kaynak yanıtları."""

    @classmethod
    def setUpClass(cls):
        cls.r = run("extra_leagues_ui.mjs", str(WORKER), str(DATA), str(PAGE), playwright=True, timeout=300)

    def test_no_script_errors(self):
        self.assertEqual(self.r["errors"], [])

    def test_home_list_updates_only_what_changed(self):
        a = self.r["ana"]
        self.assertGreater(a["rows"], 90)
        self.assertEqual(a["foot"], [["Powered by SportScore", "https://sportscore.com/", "noopener"]])  # kaynağın istediği takip edilebilir bağlantı
        self.assertEqual([a["short"], len(a["long"])], [4, 1])  # dört yenilemede kısa yanıt, beş dakikayı geçince bir tam liste
        self.assertGreater(a["moved"], 3)
        self.assertGreater(a["live"], 5)
        self.assertEqual(a["same"][:2], [True, True], a["same"][2])  # artımlı yazılan liste, baştan çizilenle birebir aynı

    def test_screens_have_no_broken_text_or_overflow(self):
        self.assertEqual([self.r["ekran"]["bad"], self.r["ekran"]["flow"]], [[], []])

    def test_match_screen(self):
        p = self.r["ekran"]["pens"]
        for text in ["Japonya · İmparator Kupası · Final", "Pen. 4-3", "Penaltılar 4–3", "Uzatma Devre Arası 0–0", "Topa Sahip Olma", "Kaynak: SportScore"]:
            self.assertIn(text, p["text"])
        self.assertEqual(p["tabs"], ["ozet", "kadro", "stat", "iddaa", "h2h", "bilgi", "puan"])
        self.assertGreaterEqual(p["links"], 1)

    def test_league_screen_hides_tabs_without_data(self):
        t = self.r["ekran"]["league"]
        self.assertEqual(sorted(set(t["tabs"])), ["istat", "liderler", "maclar", "ozet", "puan"])
        self.assertIn("Türkiye · 4. düzey lig", t["text"]["ozet"])
        self.assertIn("A Grubu", t["text"]["puan"])
        self.assertIn("İ. Koca", t["text"]["liderler"])

    def test_team_screen_totals_come_from_the_table(self):
        t = self.r["ekran"]["team"]
        self.assertEqual(sorted(set(t["tabs"])), ["istat", "kadro", "maclar", "ozet", "puan"])  # transfer, başarı, medya boşken sekme çizilmez
        self.assertIn("17 maç · 9G 5B 3M · 26-13", t["text"]["ozet"])
        self.assertIn("9 galibiyet5 beraberlik3 mağlubiyet", t["text"]["istat"])
        self.assertEqual(self.r["ekran"]["slug"], "a-ozcelep")  # oyuncuya dokununca kaynağın kimliği de gider

    def test_english_and_search_order(self):
        d = self.r["dil"]
        self.assertIn("Live odds: they change during the match.", d["odds"])
        self.assertIn("Matchweek 17", d["odds"])
        self.assertEqual([d["find"][0], d["find"][1][0], d["find"][2][0]], [["tur.4", "tur.3"], "zam.1", "esp.3"])  # adı eşleşen ve üst düzeydeki lig önce
        self.assertEqual(d["foot"], "Powered by SportScore")


if __name__ == "__main__":
    unittest.main()
