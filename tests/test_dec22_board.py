"""Madde 1 (22 Ara): günün maç listesi merkezi. Worker'ın gerçek kodu, kaydedilmiş gerçek ESPN, PitchAPI, Wikipedia ve OpenLigaDB verisiyle çalıştırılır."""
import json
import os
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKER = ROOT / "SkorHane-Worker.js"
INDEX = ROOT / "public/index.html"


def node(script, *args, timeout=180):
    env = {**os.environ, "NODE_NO_WARNINGS": "1"}
    run = subprocess.run(["node", str(ROOT / "tests/js" / script), *map(str, args)], capture_output=True, text=True, env=env, timeout=timeout)
    if run.returncode:
        raise AssertionError(run.stderr[-3000:])
    return json.loads(run.stdout.strip().splitlines()[-1])


class DayBoardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r = node("day_board.mjs", WORKER, ROOT / "tests/fixtures/board_day.json.gz")

    def test_every_match_once_and_sources_merged(self):
        live = self.r["live"]
        self.assertEqual((live["n"], live["leagues"], live["dup"], live["noName"]), (119, 41, 0, 0))
        self.assertGreaterEqual(live["merged"], 50)          # ESPN ve PitchAPI'nin aynı maçı tek satır
        self.assertTrue(live["sorted"])
        self.assertFalse(live["incomplete"])
        self.assertEqual(live["cc"], "public, max-age=7")    # canlı maç varken 7 sn
        for state in ("1H", "HT", "2H", "NS", "FT", "PEN"):
            self.assertGreater(live["status"].get(state, 0), 0, state)

    def test_match_without_a_clock_does_not_close_the_day(self):
        """1 Oca: kaynak ileri tarihli maçın saatini boş gönderince 17–31 Ocak günleri hiç açılmıyordu."""
        n = self.r["noClock"]
        self.assertEqual(n["status"], 200)
        self.assertEqual(n["rows"], [["p:m_bos", "TBD", "2027-01-24T12:00"], ["p:m_gun", "TBD", "2027-01-24T12:00"], ["p:m_tam", "NS", "2027-01-24T15:30"]])  # saat uydurulmaz
        self.assertEqual(self.r["guard"], [503, 200, False])  # bir günün hatası öbür günleri kapatmaz

    def test_distant_days_open_at_once_and_are_prepared(self):
        b = self.r["behind"]
        self.assertEqual((b["quick"], b["old"], b["fresh"], b["cc"]), (True, "TBD", "NS", "public, max-age=5"))  # eldeki liste hemen, yenisi sonraki istekte
        self.assertEqual(self.r["far"], [32, "2026-12-19", "2027-02-01"])

    def test_calendar_year_league_moves_to_the_new_season_with_its_first_match(self):
        """1 Oca 2027: Brezilya, MLS, Norveç… başlamamış 2027 sezonuyla açılıyor, istatistik ve haftanın takımı sekmeleri boş kalıyordu."""
        self.assertEqual(self.r["cal"][:3], ["2027:col.1"] * 3)  # 2026'dan kalan maç, başlamamış maç ve sonbahar ligi saymaz; öbür günlerde ve uyanınca da bilinir
        html = INDEX.read_text(encoding="utf-8")
        self.assertIn("return d.getMonth()>=6||CAL_ON.y===y&&CAL_ON.c.includes(String(code))?y:y-1};", html)
        self.assertIn("calendarSeasonOn(j.calendar);return j;", html)

    def test_overdue_match_is_marked_as_waiting(self):
        self.assertEqual(self.r["late"], [[["NS", True]], [["NS", False]]])

    def test_source_outage_and_takeover(self):
        r = self.r
        self.assertEqual(r["espnDown"]["short"], [119, 0])   # 12 saniyelik kesinti görünmez
        self.assertEqual(r["espnDown"]["long"], [119, True, True])  # 2 dakikada: bayat işareti + PitchAPI devralır, maç kaybolmaz
        self.assertEqual((r["espnBack"]["n"], r["espnBack"]["stale"], r["espnBack"]["moved"]), (119, 0, 0))
        self.assertEqual(r["espnBack"]["frozen"], "p")       # yalnız hiç değişmeyen canlı veri uyarı alır
        self.assertEqual(r["pitchDown"], 119)
        self.assertEqual(r["asleep"], [200, 119])            # nesne uyandı, bütün kaynaklar kapalı: kayıtlı liste
        self.assertEqual(r["down"], {"all": [503, True], "part": [200, True]})
        self.assertEqual(r["back"], 119)

    def test_minute_job_budget(self):
        p = self.r["pump"]
        self.assertLessEqual(p["wiki"], 1)
        self.assertLessEqual(p["arc"], 3)                    # sezon arşivi (madde 10) kendi nesnesinde, dakikada en çok üç istek
        self.assertLessEqual(p["oldb"], 2)
        self.assertLessEqual(p["sub"], 45)                   # nesne başına alt istek (sınır 50)
        self.assertEqual(p["quota"], [True] * 4)             # dört kaynak da merkezî kotada sayılır
        self.assertEqual(p["statusJobs"], 26)
        self.assertEqual((p["cup"]["rows"], p["cup"]["fails"]), (24, 0))
        self.assertEqual(p["cup"]["next"], "2026-12-22T13:22:00.000Z")  # sayfa, ilk maçın bitebileceği anda yeniden okunur
        self.assertEqual(p["day"], [26, 11, {"PitchAPI": 9, "ESPN": 12, "Wikipedia": 5}])

    def test_turkish_cup_day(self):
        d = self.r["dec22"]
        self.assertEqual((d["status"], d["n"], d["dup"], d["ids"], d["board"]), (200, 26, 0, True, 1))
        self.assertEqual(d["outside"], 0)                    # dakikalık görev hazırladı: açılışta dış istek yok
        self.assertEqual([(m[0], m[1], m[2]) for m in d["cup"]], [
            ("Konyaspor", "Ümraniyespor", "2026-12-22T11:30:00Z"), ("Kasımpaşa", "Malatya Yeşilyurtspor", "2026-12-22T13:30:00Z"), ("Adana 01", "Amedspor", "2026-12-22T15:00:00Z"),
            ("Başakşehir", "Bursaspor", "2026-12-22T15:30:00Z"), ("Fenerbahçe", "Erzincanspor", "2026-12-22T17:30:00Z")])
        for m in d["cup"]:
            self.assertEqual(m[3:], ["NS", None, "5. Tur", "Wikipedia", "2026–27 Turkish Cup", "2026-12-22"])  # kaynak ve tarih satırda
        self.assertFalse(d["lv"])                            # iç alan dışarı sızmaz
        self.assertEqual(d["trophy"], ["Son 32 Turu"] * 4)
        self.assertEqual(d["pst"], [None])                   # ertelenen maç 0-0 görünmez

    def test_old_clients_never_get_unsourced_rows(self):
        p = self.r["parts"]
        self.assertEqual((p["n"], p["uniq"], p["credit"]), (21, 21, 0))
        self.assertEqual((p["cupWithCredit"], p["out"], p["big"], p["sParts"]), (5, 0, 21, 4))

    def test_result_is_never_invented(self):
        self.assertEqual(self.r["pending"], ["NS", None, True])
        self.assertEqual(self.r["early"], "NS")              # maç bitmiş olamayacakken sayfadaki skor kabul edilmez
        x = self.r["result"]
        self.assertEqual(x["list"], ["FT", 2, 1, False])
        self.assertEqual(x["events"], [[12, None, "home", "Umut Nayir", "Normal Goal"], [45, 2, "away", "Test Oyuncu", "Normal Goal"], [88, None, "home", "Umut Nayir", "Penalty"]])
        self.assertEqual((x["venue"], x["lv"]), ("Medaş Konya Büyükşehir", False))
        self.assertTrue(x["url"].startswith("https://en.wikipedia.org/wiki/2026"))
        self.assertEqual(self.r["detail"], {"old": ["FT", 3, 1, 4, "4. Tur"], "none": 404, "bad": 400})

    def test_merge_rules(self):
        f = self.r["fuse"]
        self.assertEqual(f["aheadOne"], [1, "e:eng.1:1", "2H", 2, 0])     # golü önce yazan kaynak
        self.assertEqual(f["aheadTwo"], [1, "e:eng.1:1", "2H", 0, 0])     # iki gol fark güvenilmez
        self.assertEqual(f["lower"], [1, "e:eng.1:1", "2H", 1, 1])
        self.assertEqual(f["notStarted"][2:], ["LIVE", 0, 0])
        self.assertEqual(f["finalEarly"], [1, "e:eng.1:1", "2H", 1, 0])
        self.assertEqual(f["finalScore"], [1, "e:eng.1:1", "FT", 1, 0])
        self.assertEqual(self.r["ghosts"], ["p:m_4", "e:eng.1:1"])        # eski "ertelendi" kaydı ve 36 saat içindeki ikinci maç elenir
        self.assertEqual(self.r["idMove"], ["w:x:1", "e:tur.cup:9", ["w:x:1"], False, 1])
        self.assertEqual(self.r["idKeep"], ["e:eng.1:1", "p:m_1", ["e:eng.1:1"], "p:m_1"])

    def test_logo_is_never_from_another_club(self):
        self.assertEqual(self.r["logos"], [[True, True], [False, True], [True, False]])  # "Adana 01" ne Adana Demirspor ne Adanaspor
        self.assertFalse(self.r["logosLv"])

    def test_slow_source_never_erases_good_data(self):
        s = self.r["slow"]
        self.assertEqual((s["n"], s["kept"], s["again"], s["fails"], s["fails2"]), (24, 24, 24, 1, 0))
        self.assertIn("beklenenden kısa", s["err"])
        self.assertEqual((s["wait"], s["notFoundDays"]), (10, 7))
        o = self.r["oldb"]
        self.assertEqual((o["n"], o["done"], o["goals"], o["some"], o["open"], o["round"]), (7, 4, True, True, True, "1. Hafta"))

    def test_parsers_and_tables(self):
        e = self.r["espnRow"]
        self.assertEqual((e["pst"], e["tbd"], e["pen"], e["unknown"]), (["PST", None], "TBD", ["Son 32 Turu", 7], ["", "Yeni Kupa", "Final"]))
        t = self.r["tables"]
        self.assertEqual((t["espn"], t["cups"], t["boardOnly"], t["metaDup"], t["noName"], t["quota"]), (220, 22, 118, 0, 0, True))
        self.assertEqual(self.r["rounds"], ["Son 32 Turu", "Çeyrek Final", "Yarı Final", "Final", "3. Tur", "1. Eleme Turu"])
        self.assertEqual(self.r["ttl"], [7, 10, 600, 21600, 60])

    def test_site_shows_source_and_date(self):
        self.assertEqual(self.r["site"], {"status": 200, "cup": True, "team": True, "credit": True, "bad": False})


class HomeBoardUiTests(unittest.TestCase):
    """Ana sayfa: tek istek, yedek yol, kaynak satırı, favori taşıma, maç ekranı. Tasarım öğeleri değişmez."""

    @classmethod
    def setUpClass(cls):
        root = subprocess.run(["npm", "root", "-g"], capture_output=True, text=True).stdout.strip()
        env = {**os.environ, "NODE_PATH": root}
        run = subprocess.run(["node", str(ROOT / "tests/js/home_board.js"), str(INDEX)], capture_output=True, text=True, env=env, timeout=120)
        if run.returncode:
            raise AssertionError(run.stderr[-3000:])
        cls.r = json.loads(run.stdout.strip().splitlines()[-1])

    def test_one_request_draws_the_whole_day(self):
        o = self.r["one"]
        self.assertEqual((o["calls"], o["near"], o["n"], o["cnt"]), (["all"], ["+all"], 4, "4 maç · 3 lig"))
        self.assertEqual((o["over"], o["bad"], o["errors"]), (False, False, []))
        self.assertEqual(o["favs"], ["e:eng.1:1"])           # yıldız, maçın yeni kimliğine taşınır
        self.assertEqual(self.r["shorter"], 4)               # eksik yanıt dolu listeyi ezmez

    def test_source_and_date_are_written(self):
        o, m = self.r["one"], self.r["match"]
        self.assertEqual(o["src"], ["Kaynak: Wikipedia · 22 Aralık 2026 · ! sonuç bekleniyor"])  # yalnız kupa kartında
        self.assertEqual(len(o["marks"]), 1)
        self.assertTrue(m["pending"])
        self.assertEqual(m["credit"], "Kaynak: Wikipedia: 2026–27 Turkish Cup (CC BY-SA 4.0) · okunma tarihi 22 Aralık 2026")
        self.assertEqual((m["href"], m["rel"]), ("https://en.wikipedia.org/wiki/2026%E2%80%9327_Turkish_Cup", "noopener noreferrer"))
        self.assertEqual(m["head"], "Ziraat Türkiye Kupası · 5. Tur")  # ayrıntıda tur yoksa listedeki korunur
        self.assertEqual((m["bad"], self.r["info"], self.r["oneErrors"]), (False, {"credit": True, "crowd": True}, []))

    def test_league_names_are_not_half_translated(self):
        self.assertEqual(self.r["names"], ["League One", "League Two", "National League", "K League 1", "K League 2", "J3 League", "A-League Kadınlar", "V.League 1", "Segunda División", "La Liga 2",
                                           "UEFA Konferans Ligi Elemeleri", "UEFA Konferans Ligi", "Şampiyonlar Ligi Grup", "Premier Lig"])

    def test_falls_back_to_parts(self):
        d = self.r["down"]
        self.assertEqual((d["all"], d["parts"], d["n"], d["errors"]), (1, ["0", "1", "2", "3", "4", "5", "6", "7", "s"], 3, []))


class ShowcasePrefetchTests(unittest.TestCase):
    """Ekran gezgini (22 Ara) buldu: arama vitrini ön yüklemesinde iki kol son işi birlikte alınca yakalanmamış JS hatası çıkıyordu."""

    def test_every_job_runs_once_even_when_workers_wait(self):
        root = subprocess.run(["npm", "root", "-g"], capture_output=True, text=True).stdout.strip()
        run = subprocess.run(["node", str(ROOT / "tests/js/showcase_prefetch.js"), str(INDEX)], capture_output=True, text=True, env={**os.environ, "NODE_PATH": root}, timeout=90)
        self.assertEqual(run.returncode, 0, run.stderr[-2000:])
        r = json.loads(run.stdout.strip().splitlines()[-1])
        self.assertEqual(r["runs"], [{"calls": r["total"], "error": ""}, {"calls": r["total"] - 1, "error": ""}])


if __name__ == "__main__":
    unittest.main()
