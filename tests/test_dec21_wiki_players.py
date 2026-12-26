"""Madde 2 (21 Aralık 2026): eksik fotoğraf, kariyer ve transferler Wikipedia/Wikidata'dan; kimlik doğum tarihiyle doğrulanır."""
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HTML, WORKER = ROOT / "public" / "index.html", ROOT / "SkorHane-Worker.js"


def node(script, *args):
    env = dict(os.environ)
    env.setdefault("NODE_PATH", subprocess.run(["npm", "root", "-g"], capture_output=True, text=True).stdout.strip())
    p = subprocess.run(["node", str(ROOT / "tests" / "js" / script), *map(str, args)], capture_output=True, text=True, timeout=240, env=env)
    if p.returncode:
        raise AssertionError(p.stderr[-1500:])
    return json.loads(p.stdout.strip().splitlines()[-1])


class WikiPlayersWorkerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r = node("wiki_players_worker.mjs", WORKER)

    def line(self, name, part):
        return [(("→" if c.get("loan") else "") + c["team"], c["years"], c["apps"], c["goals"]) for c in self.r["career"][name][part]]

    def test_real_infoboxes_en_and_tr(self):
        self.assertGreaterEqual(len(self.r["career"]), 13)
        for name, c in self.r["career"].items():
            self.assertTrue(c["clubs"], name)
            for part in ("clubs", "national"):
                keys = [(x["team"], x["from"], x["to"], x.get("loan")) for x in c[part]]
                self.assertEqual(len(keys), len(set(keys)), name)
                self.assertFalse([x for x in c[part] if x["team"].lower() in ("total", "toplam")], name)
        self.assertEqual(self.line("Orkun Kökçü", "clubs"), [("Feyenoord", "2018–2023", 119, 23), ("Benfica", "2023–2026", 60, 14), ("→Beşiktaş", "2025–2026", 30, 8), ("Beşiktaş", "2026–", 12, 2)])
        self.assertEqual(self.line("Emirhan Topçu", "clubs"), [("Çaykur Rizespor", "2018–2024", 77, 2), ("→Čelik Zenica", "2020", 1, 0), ("→Menemenspor", "2021", 15, 0), ("Beşiktaş", "2024–", 58, 3)])
        self.assertEqual(self.line("Emirhan Topçu", "national"), [("Türkiye", "2024–", 3, 0)])
        self.assertEqual(self.line("Zlatan Ibrahimović", "national")[-1], ("Sweden", "2001–2023", 122, 62))
        self.assertEqual([x["youth"] for x in self.r["career"]["Mauro Icardi"]["national"]], [True, False])
        self.assertEqual(self.r["career"]["Efkan Bekiroğlu"]["national"], [])

    def test_unknown_values_stay_empty_and_rows_are_not_repeated(self):
        self.assertEqual(self.r["none"], {"clubs": [], "national": []})
        self.assertEqual(self.r["synthetic"]["clubs"], [{"years": "2019–2020", "from": "2019", "to": "2020", "team": "Kulüp", "apps": None, "goals": None, "loan": True}])

    def test_photo_identity(self):
        self.assertEqual(self.r["queries"], 1)
        self.assertGreaterEqual(len([p for p in self.r["photos"].values() if p]), 12)
        for name, p in self.r["photos"].items():
            self.assertTrue(p["photo"].startswith("https://commons.wikimedia.org/wiki/Special:FilePath/"), name)
            self.assertTrue(p["page"].startswith("https://commons.wikimedia.org/wiki/File:"), name)
        rules = self.r["rules"]
        self.assertEqual(rules.pop("idWins"), "Q1")
        self.assertEqual(set(map(str, rules.values())), {"None"})

    def test_batch_uses_one_query_and_needs_birth_date(self):
        self.assertEqual(self.r["batch"], {"keys": ["adam boayar|elche"], "checked": 1, "asked": 2, "sparql": 1})
        self.assertEqual(self.r["unknown"], {"photos": {}, "sparql": 0})
        self.assertTrue(self.r["failThrows"])  # geçici hata "fotoğraf yok" diye önbelleğe yazılmaz
        self.assertEqual(self.r["noBorn"]["reason"], "no-born")
        self.assertEqual(self.r["noBornCalls"], 0)


class HonoursColdStartTests(unittest.TestCase):
    """Ad doğrudan Wikipedia maddesiyse arama turu beklenmez; doğum tarihi tutmayan kişi hiçbir yolda kabul edilmez."""

    def test_paths(self):
        r = node("honours_speed.mjs", WORKER)
        self.assertEqual(r["direct"]["titles"], ["Doğru"])
        self.assertLess(r["direct"]["ms"], 200)  # 400 ms süren arama beklenmedi
        for k in ("namesake", "directDespiteSearchFail", "viaWikidata"):
            self.assertEqual(r[k]["titles"], ["Doğru"], k)
        self.assertEqual((r["wrongPerson"]["available"], r["wrongPerson"]["reason"]), (False, "born-mismatch"))
        self.assertEqual(r["searchFail"]["reason"], "ağ")  # geçici hata "kupa yok" diye saklanmaz

    def test_count_suffix_removed(self):
        self.assertIn('.replace(/\\s*\\(\\d{1,2}\\)$/, "")', WORKER.read_text(encoding="utf-8"))


class WikiPlayersUiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as f:
            json.dump(node("wiki_players_worker.mjs", WORKER), f)
        cls.r = node("wiki_players_ui.js", HTML, f.name)
        os.unlink(f.name)

    def test_no_errors_no_overflow(self):
        self.assertEqual(self.r["errors"], [])
        self.assertEqual(self.r["overflow"], [])

    def test_missing_photo_filler(self):
        p, good = self.r["photo"], "https://commons.wikimedia.org/wiki/Special:FilePath/Good.jpg?width=240"
        self.assertEqual(p["src"], [good, "BF", "https://ok.example/a.png", "FO", "KK"])
        self.assertEqual(p["skp"], [True, False])
        self.assertEqual(p["calls"], ["/player-photos?list=111~Adam Boayar~Elche|222~Bozuk Foto~Elche|444~Fotosuz Oyuncu~Elche"])
        self.assertEqual(p["credit"], "Fotoğraf: Wikimedia Commons (Adam Boayar)")
        self.assertEqual(p["creditHref"], ["https://commons.wikimedia.org/wiki/File:Good.jpg"])
        self.assertEqual(p["again"], {"calls": 1, "img": True, "credits": 1})
        self.assertEqual(p["keep"], "https://ok.example/kirik-degil.png")
        self.assertTrue(p["creditGone"])

    def test_career_and_transfers(self):
        c = self.r["career"]["Orkun Kökçü"]
        self.assertEqual(c["transfers"], ["2026 Beşiktaş Benfica kulübünden Bedel bilinmiyor", "2025 Beşiktaş Benfica kulübünden Kiralık",
                                          "2023 Benfica Feyenoord kulübünden Bedel bilinmiyor"])
        self.assertIn("Beşiktaş 2025–2026 · Kiralık 30 8", c["clubs"])
        self.assertEqual(c["national"][0], "Türkiye A millî takım · 2020’den beri 56 4")
        self.assertIn("Hollanda U19 millî takımı · 2018–2019 7 2", c["national"])
        self.assertEqual(c["titles"], ["Transferler"])
        self.assertEqual(c["source"], ["Kaynak: Wikipedia (CC BY-SA) · Fotoğraf Wikimedia Commons"])
        # Aynı yıl içindeki iki geçiş: sonra olan üstte (önce Kasımpaşa, sonra Fatih Karagümrük).
        self.assertEqual([x.split(" ")[1] for x in self.r["career"]["Cenk Tosun"]["transfers"][:2]], ["Fatih", "Kasımpaşa"])
        self.assertTrue(self.r["career"]["Okay Yokuşlu"]["transfers"][1].startswith("2022 West Bromwich Albion"))
        # A2 millî takımı A takımının hemen altında durur.
        self.assertTrue(self.r["career"]["Cenk Tosun"]["national"][1].startswith("Türkiye A2 millî takımı"))

    def test_profile_tabs(self):
        t = self.r["tab"]
        self.assertEqual(t["career"], ["Kulüp dönemleri"])
        self.assertEqual(t["emptyMsg"], [])
        self.assertIn("Special:FilePath/Good.jpg", t["hero"])
        self.assertEqual(t["heroCredit"], [["Wikimedia Commons", "https://commons.wikimedia.org/wiki/File:Good.jpg"]])
        self.assertEqual(t["noBornCalls"], 0)


if __name__ == "__main__":
    unittest.main()
