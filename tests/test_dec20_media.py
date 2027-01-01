"""Madde 5 (20 Ara): Medya ekranı ve "Özetler" (yalnız ligin Türkiye'deki resmî yayıncısı).

Worker: tek yapılandırma tablosu (lig → yayıncı → kanal kimliği → kaynak → doğrulama tarihi), başlık kuralları (lig + "özet";
açıklama/tartışmalı pozisyon/canlı/Shorts değil), takım eşleşmesi (Manchester City ≠ Manchester United, Milan ≠ Inter),
süre/gömülebilirlik/Türkiye bölge kısıtı, kalıcı birikim ve akış çökünce eski doğru verinin korunması. Ağ sahte.
Ekran: masaüstü Chromium 360/390/412/430 px, açık/koyu tema (gerçek Android testi değildir).
"""
import json
import os
import re
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "tests" / "js"
WORKER = ROOT / "SkorHane-Worker.js"
HTML = ROOT / "public" / "index.html"


def run_node(script, *args, playwright=False):
    env = dict(os.environ)
    if playwright:
        env["NODE_PATH"] = subprocess.run(["npm", "root", "-g"], capture_output=True, text=True).stdout.strip()
    out = subprocess.run(["node", str(JS / script), *map(str, args)], capture_output=True, text=True,
                         timeout=600, check=True, env=env).stdout
    return json.loads(out.strip().splitlines()[-1])


@unittest.skipUnless(shutil.which("node"), "node gerekli")
class HighlightsWorkerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r = run_node("highlights_m5.mjs", WORKER)

    def test_only_league_highlights_from_tr_broadcaster(self):
        r = self.r
        self.assertTrue(r["eng"]["available"])
        self.assertEqual(r["eng"]["broadcaster"], "beIN SPORTS")
        self.assertEqual(r["eng"]["channels"], ["UCPe9vNjHF1kEExT5kHwc7aw"])
        self.assertEqual(len(r["eng"]["titles"]), 2)
        self.assertTrue(all("Premier League" in t for t in r["eng"]["titles"]))
        # Açıklama, tartışmalı pozisyon ve basketbol özeti Süper Lig özeti sayılmaz.
        self.assertEqual(r["tur1"], ["Galatasaray - Alanyaspor - Highlights/Özet | Trendyol Süper Lig - 2026/27"])
        self.assertEqual(len(r["tur2"]), 1)
        self.assertEqual(r["fra1"], ["Lens - Marseille | 16. Hafta MAÇ ÖZETİ | Ligue 1 - 2026/27"])  # Fransa Kupası değil
        self.assertEqual(len(r["ita1"]), 2)
        self.assertEqual(len(r["ger1"]), 2)
        self.assertEqual(r["esp1"]["titles"], ["TÜRKÇE ÖZET | Sevilla - Racing Santander | LaLiga 2026/27 17. Hafta"])
        self.assertEqual(r["conf"], ["Konferans Ligi 6. Hafta | Kızılyıldız - Trabzonspor (Özet)"])

    def test_unverified_or_empty_says_not_found(self):
        self.assertEqual(self.r["ucl"]["message"], "Bu yarışmanın yayımlanmış maç özeti yok.")
        self.assertEqual(self.r["ucl"]["reason"], "no-matching-video")
        self.assertEqual(self.r["ucl"]["broadcaster"], "TRT")
        self.assertEqual(self.r["ned"]["reason"], "no-official-video")
        self.assertFalse(self.r["ned"]["available"])

    def test_team_matching_rules(self):
        r = self.r
        self.assertEqual(len(r["teamGS"]), 1)
        self.assertEqual(r["teamFB"]["reason"], "no-matching-video")
        self.assertIn("B. Dortmund", r["teamBVB"][0])
        self.assertIn("Bayern Münih", r["teamBayern"][0])
        self.assertIn("Lecce - Inter", r["teamInter"][0])
        self.assertEqual(r["teamMilan"], [])          # Inter maçı Milan'a bağlanmaz
        self.assertFalse(r["teamManU"])               # Manchester City maçı United'a bağlanmaz
        self.assertEqual(len(r["teamTS"]), 1)

    def test_duration_embed_region(self):
        e = self.r["eng"]
        self.assertEqual(e["durations"], [3723, 581])
        self.assertEqual(e["blocked"], ["bein0000006"])
        self.assertEqual(self.r["esp1"]["embeddable"], [False])

    def test_accumulates_without_duplicates_and_keeps_good_data(self):
        r = self.r
        self.assertEqual(r["accIds"], ["bein0000010", "bein0000001", "bein0000006"])
        self.assertEqual(len(set(r["accIds"])), len(r["accIds"]))
        self.assertEqual(r["accDurKept"][2], 581)
        self.assertEqual(r["metaCallsTotal"] - r["metaCallsAfterFirstRound"], 1)  # yalnız yeni video sorulur
        self.assertEqual(r["down"], {"available": True, "n": 3, "stale": True})
        self.assertEqual(r["accAfter"], 3)
        self.assertFalse(r["downNoStore"]["available"])
        self.assertTrue(r["downNoStore"]["retry"])

    def test_broadcaster_table(self):
        rows = {row[0]: row for row in self.r["table"]}
        for code in ("tur.1", "eng.1", "esp.1", "ger.1", "ita.1", "fra.1", "uefa.champions"):
            self.assertIn(code, rows)
            self.assertTrue(rows[code][3])
            self.assertEqual(rows[code][4], "2026-12-20")
        self.assertEqual(rows["esp.1"][1], "S Sport Plus")
        self.assertEqual(rows["uefa.champions"][1], "TRT")


class HighlightsStaticTests(unittest.TestCase):
    def test_config_channels_are_canonical_ids(self):
        src = WORKER.read_text(encoding="utf-8")
        block = src[src.index("const TR_HL_CHANNELS"):src.index("const TR_HL_VERIFIED")]
        ids = re.findall(r'id: "(UC[\w-]{22})"', block)
        self.assertEqual(sorted(ids), sorted(["UCPe9vNjHF1kEExT5kHwc7aw", "UCCUP-lWggERaEFd0qFPI7JA",
                                              "UCfYNqluOf8EbQkL44otydMw", "UCb5OsXSwzcyqZFoKKs3Su3g"]))
        self.assertIn("youtube-nocookie.com/embed/", HTML.read_text(encoding="utf-8"))
        # Video indirme/yeniden barındırma yok: Worker yalnız RSS ve videos.list'e gider.
        self.assertNotIn("googlevideo.com", src)


@unittest.skipUnless(shutil.which("node"), "node gerekli")
class MediaScreenTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r = run_node("media_m5.js", HTML, playwright=True)

    def test_all_widths_and_themes(self):
        self.assertNotIn("fatal", self.r)
        self.assertEqual(len(self.r), 8)
        for key, r in self.r.items():
            with self.subTest(key=key):
                self.assertEqual(r["errors"], [])
                self.assertEqual(r["hubTitle"], "Medya")
                self.assertEqual(r["leagueCards"], 19)
                self.assertEqual(r["leagueCardPics"], 19)
                self.assertTrue(r["leagueStripScrolls"])
                self.assertEqual(r["modes"], ["Medya*", "Özetler"])
                self.assertEqual(r["firstCall"], "/media?code=tur.1")
                self.assertEqual(r["durBadge"], "4:05")
                self.assertEqual(r["ozetCall"], "/highlights?code=tur.1")
                self.assertEqual(r["ozetCards"], 4)
                self.assertEqual(r["ozetDur"], ["9:41", "1:02:03", "10:12"])  # süre bilinmeyen kartta rozet yok
                self.assertIn("Türkiye yayıncısı: beIN SPORTS", r["bc"])
                self.assertIn("doğrulama: 20 Aralık 2026", r["bc"])
                self.assertIn("Fenerbahçe", r["teamChips"])
                self.assertEqual(r["afterTeam"], ["Kasımpaşa - Fenerbahçe | 17. Hafta MAÇ ÖZETİ | Trendyol Süper Lig - 2026/27"])
                self.assertAlmostEqual(r["thumbRatio"], 1.78, delta=0.02)
                self.assertGreaterEqual(r["thumbW"], 330)
                self.assertEqual(r["smallTargets"], 0)
                self.assertFalse(r["overflow"])
                self.assertTrue(r["modal"]["src"].startswith("https://www.youtube-nocookie.com/embed/v0000000001"))
                self.assertTrue(r["modal"]["fs"] and r["modal"]["full"] and r["modal"]["open"])
                self.assertIn("Türkiye yayıncısının özetleri bulunamadı.", r["ucl"])
                self.assertIn("Türkiye yayıncısı: TRT", r["uclBc"])
                self.assertIn("başka kanaldan video gösterilmez", r["ned"])
                self.assertEqual(r["hubTeamCall"], "/highlights?code=tur.1&team=Galatasaray")
                self.assertEqual(r["skeleton"], 4)
                self.assertFalse(r["skelText"])
                self.assertEqual(r["leagueTabs"][-2:], ["Medya", "Özetler"])
                self.assertEqual(r["leagueMedia"], 1)
                self.assertEqual(r["leagueOzetCall"], "/highlights?code=tur.1")
                self.assertEqual(r["leagueOzet"], 4)
                self.assertFalse(r["leagueOverflow"])
                self.assertEqual(r["teamTabs"][-2:], ["Medya", "Özetler"])
                self.assertEqual(r["teamOzetCall"], "/highlights?code=tur.1&team=Galatasaray")
                self.assertEqual(len(r["teamOzet"]), 1)
                self.assertTrue(r["teamChipsHidden"])
                self.assertFalse(r["teamOverflow"])


if __name__ == "__main__":
    unittest.main()
