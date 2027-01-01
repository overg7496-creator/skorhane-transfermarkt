"""27 Ara 2026 denetimi (155 lig, 45 maç): maç ekranının eksikleri, ikili rekabeti, fotoğrafları ve oranları kendi depolarımızdan gelir."""
import json
import pathlib
import re
import shutil
import subprocess
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
WORKER = ROOT / "SkorHane-Worker.js"
HTML = ROOT / "public" / "index.html"


@unittest.skipUnless(shutil.which("node"), "node gerekli")
class OwnMatchDataTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        out = subprocess.run(["node", str(ROOT / "tests/js/own_match_data.mjs"), str(WORKER)], capture_output=True, text=True, timeout=90)
        if out.returncode:
            raise AssertionError(out.stderr[-1500:])
        cls.r = json.loads(out.stdout.strip().splitlines()[-1])

    def test_absences_come_from_the_day_list_and_the_club_records(self):
        """Günün listesi + kulübün açık kayıtları; dönen oyuncu ve eskimiş kayıt yazılmaz, aynı kişi iki kez görünmez."""
        r = self.r["abs"]
        self.assertEqual(r["h"], [["Yeni Oyuncu", "suspended", "", False], ["Davinson Sánchez", "injured", "p_sa", False], ["Victor Osimhen", "injured", "p_os", True]])
        self.assertEqual((r["ok"], r["hm"], r["at"]), (True, True, "2027-01-01"))

    def test_unproven_club_is_reported_as_not_matched(self):
        self.assertEqual((self.r["abs"]["a"], self.r["abs"]["am"]), ([], False))  # adı iki ikinci takımla da eşleşen kulüp: hiçbiri alınmaz
        self.assertEqual((self.r["absDown"]["ok"], self.r["absDown"]["am"]), (True, False))  # oyuncu deposu yanıtsızken günün listesi yine çalışır

    def test_head_to_head_joins_archive_and_current_season(self):
        h = self.r["h2h"]
        self.assertEqual((h["ok"], h["wdl"], h["from"]), (True, [2, 1, 1, 4], 1985))  # iki kaynakta da duran 11 Mayıs maçı bir kez sayılır
        self.assertEqual(h["first"], ["Galatasaray", 0, 1, "2026-10-04T16:00Z"])
        self.assertEqual((self.r["h2hNone"], self.r["h2hLand"]), (False, False))

    def test_match_answer_leaves_with_its_photos(self):
        f = self.r["faces"]
        self.assertEqual(f["xi"], ["a" * 14, "b" * 14, "", "Kisi.jpg?width"])  # bilinmeyen oyuncuya başkasının fotoğrafı konmaz
        self.assertEqual((f["ev"], f["asks"]), (["a" * 14, "b" * 14, ""], 1))

    def test_odds_ledger_asks_once_per_league_day_inside_the_budget(self):
        o = self.r["odds"]
        self.assertEqual(o["ran"], ["tur.1 1", "eng.1 1", "ita.1 HATA"])  # en çok üç lig; 20 saat sonraki maç beklemede
        self.assertEqual(o["puts"], [["tur.1", True], ["eng.1", True], ["ita.1", False]])
        self.assertEqual((o["markets"], o["live"], o["calls"]), (["moneyline_3way"], None, 3))  # kayıt okunurken kredi harcanmaz
        self.assertEqual(self.r["oddsFull"], {"ran": [], "net": 0})  # ayın payı dolunca istek çıkmaz

    def test_club_channels_come_from_wikidata_and_only_highlights_are_taken(self):
        self.assertEqual(self.r["channels"], [{"id": "UC" + "a" * 22, "n": "Gimnástica"}])
        self.assertEqual(self.r["sparql"], [2, False])  # Türkçe maddeli kulüp sorulmaz; arama köprüsü kullanılmaz
        self.assertEqual(self.r["official"], {"ids": ["a" * 11], "club": ["Gimnástica"]})


class AuditSourceTests(unittest.TestCase):
    def test_wikipedia_leagues_have_crests(self):
        text = re.search(r'const AR_CREST_TEXT = (.*?);\n', WORKER.read_text(encoding="utf-8"), re.S).group(1)
        rows = [x for x in re.findall(r"([^|\"`]+)=(\d+)", text)]
        self.assertGreater(len(rows), 130)
        self.assertEqual(len({(a, b) for a, b in rows}), len(rows))

    def test_uncovered_match_shows_only_what_exists(self):
        html = HTML.read_text(encoding="utf-8")
        self.assertIn("if(!m||NS.includes(st)||my.pitchNone)return only;", html)
        self.assertIn("return V.length<2?''", html)


if __name__ == "__main__":
    unittest.main()
