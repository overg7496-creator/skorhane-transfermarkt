"""22 Aralık 2026 · Madde 21 ve 13: resmî ilk 11'in erken gelmesi, oyuncu fotoğrafları ve formalı silüet.

Kadro merkezi (`board-xi`) başlamaya 80 dakika kala her maçı ESPN'in maç özetinden ve PitchAPI'den yoklar, ilk geleni saklar.
Veriler gerçektir: 22 Aralık 2026 Sporting – Estoril; ESPN 19:54'te, PitchAPI 20:09'da yayımladı (başlama 20:45 UTC).
"""
import json
import os
import subprocess
import unittest
from concurrent.futures import ThreadPoolExecutor
from functools import wraps
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIX = ROOT / "tests/fixtures"
CMD = {
    "center": ["lineup_center.mjs", ROOT / "SkorHane-Worker.js", FIX / "board_day.json.gz", FIX / "lineup_day.json.gz"],
    "ui": ["lineup_ui.js", ROOT / "public/index.html", FIX / "lineup_day.json.gz"],
}
OUT = {}


def run(name):
    env = dict(os.environ)
    if name == "ui":  # Playwright CI'da küresel kurulu
        env["NODE_PATH"] = subprocess.run(["npm", "root", "-g"], capture_output=True, text=True).stdout.strip()
    script, *args = CMD[name]
    r = subprocess.run(["node", str(ROOT / "tests/js" / script), *map(str, args)], capture_output=True, text=True, timeout=180, env=env)
    return (json.loads(r.stdout.strip().splitlines()[-1]), "") if r.returncode == 0 else (None, r.stderr[-3000:])


def every_size(check):
    """Aynı denetim 360/390/412/430 px ekranların her birinde; hata hangi ekranda çıktıysa onun adıyla yazılır."""
    @wraps(check)
    def run_all(self):
        self.assertEqual([r["w"] for r in self.runs], [360, 390, 412, 430])
        for r in self.runs:
            with self.subTest(width=r["w"], theme=r["theme"]):
                check(self, r)
    return run_all


def setUpModule():
    with ThreadPoolExecutor(2) as pool:  # iki betik birbirinden bağımsız
        for name, res in zip(CMD, pool.map(run, CMD)):
            OUT[name] = res


class LineupCenterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.o, err = OUT["center"]
        assert cls.o is not None, err

    def test_official_lineup_reaches_the_app_in_the_minute_it_is_published(self):
        f = self.o["flow"]
        self.assertEqual((f["app"], f["list"], f["src"], f["before"]), ("19:55", "19:55", "ESPN", 50))  # kaynak 19:54:22
        self.assertEqual(f["xi"], [["Sporting CP", "4-2-3-1", 11, 12, True], ["Estoril", "5-4-1", 11, 12, True]])
        self.assertEqual(set(f["waiting"]), {"public, max-age=15"})  # "henüz yok" yanıtı uzun saklanmaz

    def test_polling_stays_small_and_stops_when_found(self):
        f = self.o["flow"]
        self.assertLessEqual(f["calls"]["espn"], 26)
        self.assertEqual((f["calls"]["closed"], f["afterFound"]), (0, 0))  # Worker'a kapalı ESPN sunucularına istek gitmez
        self.assertLessEqual(f["calls"]["pitch"], 14)

    def test_first_source_wins_and_the_other_takes_over(self):
        self.assertEqual(self.o["pitchOnly"], ["20:09", "PitchAPI"])  # ESPN yok
        self.assertEqual(self.o["espnOnly"], ["19:55", "ESPN"])       # PitchAPI yok
        self.assertEqual(self.o["none"], ["", ""])                    # ikisi de yok: kadro uydurulmaz

    def test_a_refusing_source_is_never_silent(self):
        r = self.o["refused"]                                         # 23 Ara: ESPN'in hafif ucu her isteğe 403 veriyordu, hiçbir yerde görünmüyordu
        self.assertEqual((r["found"], r["error"], r["mon"]), (0, "ESPN HTTP 403", True))
        self.assertGreater(r["fails"], 0)
        self.assertEqual(r["waiting"], ["Sporting CP – Estoril"])
        self.assertEqual(r["after"], [True, 0, False])                # kaynak açılınca aynı dakikada gelir

    def test_busiest_minute_fits_the_request_limit(self):
        p = self.o["peak"]
        self.assertEqual((p["n"], p["first"]["espn"], p["found"], p["flagged"]), (120, 120, 120, 120))
        self.assertLessEqual(p["maxSub"], 45)                         # istek başına 50 alt istek sınırı
        self.assertEqual(self.o["midnight"], [True, 1])               # gece yarısını aşan maç

    def test_photo_belongs_to_the_right_person(self):
        i = self.o["identity"]
        self.assertEqual((i["right"], i["wrong"], i["none"]), (i["n"], [], []))
        self.assertEqual(self.o["rules"], {"missing": 0, "few": 0, "wrongNumber": 0, "twin": "p_adas01", "women": False})
        self.assertEqual(self.o["flow"]["photo"], 22)

    def test_match_screens_read_the_official_lineup(self):
        m = self.o["match"]
        self.assertEqual(m["empty"], [[0, 0], False, True])           # boş ESPN kadrosu "kadro var" sayılmaz, 5 dakika saklanmaz
        self.assertEqual([s[:2] for s in m["full"]], [[11, True], [11, True]])
        self.assertEqual(m["bench"], ["RB", "DF", "SUB"])             # yedeğin mevkisi bu sezonki maçlarından; bilinmeyen uydurulmaz (ekranda yazılmaz)
        self.assertEqual(self.o["fast"], [[[11, False, 11], [11, False, 11]], [[11, True, 11], [11, True, 11]]])
        self.assertEqual((self.o["data"]["status"], self.o["data"]["search"]), (200, 0))  # kimliği bilinen maç adla aranmaz
        self.assertEqual(self.o["bad"], [400, 400, 400])

    def test_probable_lineup_has_photos_and_last_shirt_numbers(self):
        self.assertTrue(self.o["probable"][0])
        self.assertEqual([s[:3] for s in self.o["probable"][1:]], [[True, False, 11], [True, False, 11]])


class LineupScreenTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runs, err = OUT["ui"]
        assert cls.runs is not None, err

    @every_size
    def test_official_lineup_appears_by_itself(self, r):
        self.assertEqual(r["errors"], [])
        self.assertIn("Resmî ilk 11 bekleniyor", r["first"]["note"])
        self.assertEqual((r["first"]["n"], r["first"]["key"], r["first"]["pid"]), (22, "e:por.1:401885358|m_3DNHoi", "m_3DNHoi"))
        self.assertEqual(r["polled"], 2)                  # dakikada 2 yoklama
        self.assertLessEqual(r["waited"], 35000)          # yayımlandıktan sonra en geç 30 sn içinde ekranda
        self.assertEqual(r["after"], 0)                   # gelince yoklama durur
        self.assertFalse(r["xi"]["tahmin"])               # tahminî kadronun oyuncusu resmî kadroya karışmaz

    @every_size
    def test_source_of_the_lineup_is_named_truthfully(self, r):
        self.assertEqual(r["note"], "Resmî ilk 11 açıklandı\nKaynak: ESPN")
        self.assertEqual(r["source"], r["note"])          # ekran yeniden açılıp PitchAPI verisi birleşince de

    @every_size
    def test_every_player_has_a_photo_or_a_shirt_silhouette(self, r):
        x = r["xi"]
        self.assertEqual((x["n"], x["photo"], x["man"]), (22, 14, 8))   # 17 adresten 3'ü bozuk: yerine silüet
        self.assertTrue(x["hidden"] and x["shown"] and x["num"])
        self.assertEqual((x["white"], x["img"], x["badge"]), (0, 0, 0))
        self.assertEqual((x["home"], x["away"]), ({"--k1": "#2f6a4e", "--k2": "#ffffff"}, {"--k1": "#ffff00", "--k2": "#0000ff"}))
        self.assertEqual(x["gk"], ["Kaique", "Martin Turk"])
        self.assertEqual((x["bench"], x["coach"]), (24, True))  # iki takımın yedekleri birlikte
        self.assertEqual((r["asked"], r["broken"]), (17, [1, 1, 1]))  # bozuk adres bir kez denenir, sonra bir daha istenmez

    @every_size
    def test_rows_follow_the_formation_and_names_fit(self, r):
        self.assertEqual(r["xi"]["rows"], ["1-4-2-3-1", "1-5-4-1"])
        self.assertFalse(r["xi"]["over"] or r["xi"]["bad"])
        self.assertNotEqual(*r["font"], "ölçüm yazı tipi (Liberation Sans) bu makinede kurulu değil")
        self.assertLessEqual(len(r["xi"]["cut"]), 3 if r["w"] == 360 else 0)

    @every_size
    def test_photos_are_ready_before_the_tab_is_opened(self, r):
        self.assertEqual(r["ozet"], {"tab": "ozet", "seen": 14, "done": True})
        self.assertEqual(r["instant"], 14)

    @every_size
    def test_favourite_match_gets_one_notification(self, r):
        self.assertEqual(r["notice"], 0)                  # yıldızlamak tek başına bildirim üretmez
        self.assertEqual(r["toast"], ["İLK 11 AÇIKLANDI / Sporting Lizbon - Estoril · Başlama 23:45"])
        self.assertEqual(r["history"], 1)

    @every_size
    def test_polling_window_and_outage(self, r):
        self.assertEqual(r["far"], 0)                     # başlamaya 5 saat varken yoklama yok
        self.assertGreaterEqual(r["near"], 1)
        self.assertEqual(r["nearKey"], "e:por.1:900000001|m_9zzzzz")
        self.assertEqual(r["down"]["ask"], 2)             # merkez yanıt vermiyor: deneme sürer, hata çıkmaz
        self.assertIn("Resmî ilk 11 açıklandı", r["back"])


if __name__ == "__main__":
    unittest.main()
