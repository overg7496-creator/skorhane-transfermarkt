"""Madde 7 (22 Ara): Oyuncu Keşif Merkezi tek sorguyla çalışır; eksik veri yokken uyarı göstermez."""
import datetime
import json
import os
import re
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HTML = ROOT / "public" / "index.html"
WORKER = ROOT / "SkorHane-Worker.js"


@unittest.skipUnless(shutil.which("node"), "node gerekli")
class ScoutScreenTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        env = dict(os.environ)
        env.setdefault("NODE_PATH", subprocess.run(["npm", "root", "-g"], capture_output=True, text=True).stdout.strip())
        p = subprocess.run(["node", str(ROOT / "tests/js/scout_screen.js"), str(HTML)], capture_output=True, text=True, timeout=180, env=env)
        if p.returncode:
            raise AssertionError(p.stderr[-3000:])
        cls.r = json.loads(p.stdout.strip().splitlines()[-1])

    def test_no_script_errors_and_no_technical_text(self):
        self.assertEqual(self.r["errs"], [])
        self.assertFalse(self.r["text"])

    def test_open_uses_one_request(self):
        now = datetime.datetime.now(datetime.timezone.utc)
        season = now.year if now.month >= 7 else now.year - 1  # sezon temmuzda başlar
        self.assertEqual(self.r["open"], [1, f"?season={season}&metric=rating&codes=tur.1&limit=50"])
        self.assertEqual(self.r["rows"], 50)

    def test_next_page_is_appended(self):
        self.assertIn("offset=50", self.r["more"][0])
        self.assertEqual(self.r["more"][1:], [100, "20 oyuncu daha göster"])

    def test_every_filter_sends_exactly_one_request(self):
        for key, part in (("metric", "metric=goals"), ("per", "per=p90"), ("pos", "pos=CB%2CLB"), ("big5", "codes=eng.1%2Cesp.1%2Cfra.1%2Cger.1%2Cita.1"),
                          ("leagues", "ned.1%2Ctur.1"), ("query", "q=osi"), ("season", "season=2023")):
            self.assertEqual(self.r[key][0], 1, key)
            self.assertIn(part, self.r[key][1], key)
        self.assertEqual(self.r["metric"][2], "9010 maç")               # değerin altında oynadığı maç sayısı
        self.assertEqual(self.r["pos"][2], "120 oyuncuyu göster")
        self.assertTrue(self.r["season"][2])                            # sezon seçilince panel kapanır

    def test_age_slider_and_back_button(self):
        # Beş hareket tek istek; alt sınır üst sınırı geçemez (38 istendi, 21'de kaldı).
        self.assertEqual(self.r["age"][0], 1)
        self.assertIn("ageMin=21&ageMax=21", self.r["age"][1])
        self.assertEqual(self.r["age"][2], [21, 21, "21", "21 yaş"])
        self.assertEqual(self.r["back"], [True, False, "scout", True])  # geri tuşu önce paneli kapatır

    def test_ready_list_sets_every_filter_at_once(self):
        self.assertEqual(self.r["list"][0], 1)
        q = self.r["list"][1]
        for part in ("metric=tacklesInterceptions", "per=p90", "pos=CB", "tur.1"):
            self.assertIn(part, q)
        self.assertNotIn("ageMax", q)                                   # önceki yaş süzgeci kalmaz
        self.assertEqual(self.r["list"][2], ["Kapma + pas arası", False, "5 büyük lig + Süper Lig", "Stoper", "Savunma"])

    def test_fill_message_disappears_when_ready(self):
        self.assertIn("verileri tamamlanıyor", self.r["fillText"])
        self.assertTrue(self.r["timerSet"])
        self.assertTrue(self.r["fillGone"])

    def test_warning_only_for_really_missing_data(self):
        self.assertEqual(len(self.r["warn"]), 2)
        self.assertIn("kaynakta yok", self.r["warn"][0])
        self.assertIn("yayımlanmadı", self.r["warn"][1])

    def test_failed_request_is_retried_automatically(self):
        self.assertEqual(self.r["retry"], [3, ["", 50]])

    def test_lost_answer_does_not_freeze_the_screen(self):
        # Hiç yanıtlanmayan istek kendi süresinde bırakılır: önce "yükleniyor" ve bekleyen 1 istek, sonra ikinci istekle sonuç; ortak listede ölü istek kalmaz.
        self.assertEqual(self.r["guard"], [1, 2, [True, 1], False, False, "", 50, 0])

    def test_saved_result_opens_without_connection(self):
        self.assertEqual(self.r["offline"], [50, 50, ""])


class ScoutContractTests(unittest.TestCase):
    """Ekranın ölçü ve lig listesi sunucununkiyle aynıdır."""

    def test_metrics_exist_on_the_server(self):
        html, worker = HTML.read_text(encoding="utf-8"), WORKER.read_text(encoding="utf-8")
        block = html[html.index("const SCOUT_GROUPS=["):html.index("const SCOUT_METRIC=")]
        keys = re.findall(r"\['([A-Za-z0-9]+)','[^']+','[^']+',[012]", block)
        self.assertEqual(len(keys), len(set(keys)))
        self.assertGreaterEqual(len(keys), 45)
        server = worker[worker.index("const ST_METRICS = {"):worker.index("const ST_SIGNED")]
        kinds = dict(re.findall(r"(\w+): \[p => .*?, ([012])(?:, 1)?\]", server))
        self.assertEqual(set(keys) - set(kinds), set())
        for key, kind in re.findall(r"\['([A-Za-z0-9]+)','[^']+','[^']+',([012])", block):
            self.assertEqual(kinds[key], kind, key)      # toplam/ortalama türü iki tarafta aynı

    def test_league_catalogue_matches(self):
        html, worker = HTML.read_text(encoding="utf-8"), WORKER.read_text(encoding="utf-8")
        page = {x["code"] for x in json.loads(re.search(r"const SCOUT_CATALOG_FALLBACK=(\[.*?\]);", html).group(1))}
        start = worker.index("const PITCH_EXTRA_LEAGUE_ALIASES")
        codes = set(re.findall(r'"([a-z0-9]+(?:\.[a-z0-9_]+)+)"\s*:', worker[start:worker.index("};", start)]))
        self.assertEqual(len(page), 77)
        self.assertEqual(page, codes)


if __name__ == "__main__":
    unittest.main()
