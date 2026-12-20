"""Madde 8 (20 Ara): ikili rekabet için Wikipedia/Wikidata yedeği.

- Takımlar Wikidata'da futbol kulübü olarak doğrulanır; rekabet maddesi Wikidata'da iki kulübü "katılan takım" (P1923) olarak
  içeren rekabet/derbi kaydından bulunur (P1923 yoksa: türü rekabet + sporu futbol + başlıkta iki kulüp).
- Bölümler parça parça okunur (yalnız gereken bölüm), sonuç kalıcı önbellekte tutulur; ters sırada istek ağa çıkmaz.
- Tablo sütunları ancak iki takım adı/kısaltması başlıkta bulunursa taraflara bağlanır; tutarsız satır atılır; 0 uydurulmaz.
- Birincil kaynakla birleştirilmez; ekranda ayrı blok; birincil maç sayısı daha büyükse Wikipedia gösterilmez.
- Wikipedia/Wikidata kesintisi "kulüp yok" diye önbelleğe yazılmaz; önceki doğru kayıt ezilmez.
"""
import json
import os
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKER = ROOT / "SkorHane-Worker.js"
HTML = ROOT / "public" / "index.html"


def _env():
    env = dict(os.environ)
    env["NODE_PATH"] = subprocess.run(["npm", "root", "-g"], capture_output=True, text=True).stdout.strip()
    return env


@unittest.skipUnless(shutil.which("node"), "node gerekli")
class H2HWikiWorkerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        out = subprocess.run(["node", str(ROOT / "tests" / "js" / "h2h_wiki_m8.mjs"), str(WORKER)], capture_output=True, text=True,
                             timeout=120, check=True, env=_env()).stdout
        cls.r = json.loads(out.strip().splitlines()[-1])

    def test_fenerbahce_galatasaray(self):
        r = self.r["fbgs"]
        self.assertTrue(r["available"])
        self.assertEqual(r["validation"], "wikidata-p1923")
        self.assertEqual((r["title"], r["section"], r["asOf"], r["lastEdited"]), ("The Intercontinental Derby (football)", "Head to head", "2026-10-26", "2026-12-10T19:22:11Z"))
        self.assertEqual(r["total"], {"label": "Total", "played": 407, "playedDerived": False, "homeWins": 150, "draws": 125, "awayWins": 132, "homeGoals": 547, "awayGoals": 510})
        self.assertEqual(r["official"]["played"], 285)
        labels = [c[0] for c in r["comps"]]
        self.assertNotIn("Total Süper Lig & Cup matches", labels)   # alt toplam ayrı satır olarak sayılmaz
        self.assertIn(["Süper Lig", 139, 53, 46, 40, 166, 139], r["comps"])
        self.assertEqual(self.r["rawRead"], ["6"])                     # yalnız "Head to head" bölümü okundu

    def test_reverse_order_flips_sides_without_network(self):
        r = self.r["gsfb"]
        self.assertEqual((r["total"]["homeWins"], r["total"]["awayWins"], r["total"]["homeGoals"]), (132, 150, 510))
        self.assertEqual(self.r["gsfbNetwork"], 0)

    def test_besiktas_galatasaray_without_p1923(self):
        r = self.r["bjkgs"]
        self.assertTrue(r["available"])
        self.assertEqual(r["validation"], "wikidata-type+title")
        self.assertEqual(r["total"]["played"], 361)
        self.assertEqual((r["total"]["homeWins"], r["total"]["draws"], r["total"]["awayWins"]), (116, 116, 129))
        self.assertEqual(self.r["bjkRaw"], ["4"])                      # "Statistics" üst bölümü okunmadı

    def test_real_madrid_barcelona_codes(self):
        r = self.r["rmbar"]
        self.assertTrue(r["available"])
        self.assertEqual(r["total"]["label"], "All matches")
        self.assertEqual((r["total"]["played"], r["total"]["homeWins"], r["total"]["awayWins"], r["total"]["draws"]), (308, 113, 131, 64))
        self.assertEqual(r["comps"][0], ["La Liga", 193, 81, 35, 77, 311, 313])   # RMA/BAR kısaltmaları doğru tarafa

    def test_manchester_united_liverpool(self):
        r = self.r["mulfc"]
        self.assertTrue(r["available"])
        self.assertEqual((r["total"]["homeWins"], r["total"]["draws"], r["total"]["awayWins"]), (85, 61, 73))
        self.assertTrue(r["total"]["playedDerived"])
        self.assertIsNone(r["total"]["homeGoals"])                    # kaynakta gol yok → 0 yazılmaz

    def test_women_team_filter(self):
        # Canlı 20 Ara: "Manchester United" erkek kulübü (138 dil) ile kadın takımı Q54818167 (29 dil) birlikte kalıyordu;
        # 138 < 5 × 29 olduğundan dil sayısı ayıramıyordu. Kadın takımı kaydı erkek takımı adına bağlanmaz, kadın adıyla bulunur.
        self.assertTrue(self.r["mulfc"]["available"])
        self.assertEqual(self.r["arsW"]["home"], "Q99000001")
        self.assertEqual(self.r["arsW"]["reason"], "no-rivalry-article")
        self.assertEqual(self.r["muW"]["home"], "Q54818167")
        src = WORKER.read_text(encoding="utf-8")
        self.assertIn('"Q28140340"', src)
        self.assertIn('"wd-club:v5:"', src)

    def test_small_pair_and_unknown_team_are_honest(self):
        self.assertEqual(self.r["small"]["reason"], "no-rivalry-article")
        self.assertFalse(self.r["small"]["available"])
        self.assertEqual(self.r["unknown"]["reason"], "team-unverified")
        self.assertEqual(self.r["bad"], 400)

    def test_outage_not_cached_as_absence(self):
        self.assertTrue(self.r["downKnown"]["available"])               # önceki doğru kayıt ezilmez
        self.assertEqual(self.r["downNew"]["reason"], "transient")
        self.assertEqual(self.r["downNew"]["cc"], "public, max-age=60")
        self.assertFalse(any("trabzonspor" in k or "rizespor" in k for k in self.r["persistKeys"]))


@unittest.skipUnless(shutil.which("node"), "node gerekli")
class H2HWikiScreenTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        out = subprocess.run(["node", str(ROOT / "tests" / "js" / "h2h_wiki_ui_m8.js"), str(HTML)], capture_output=True, text=True,
                             timeout=300, check=True, env=_env()).stdout
        cls.r = json.loads(out.strip().splitlines()[-1])

    def test_states(self):
        self.assertNotIn("fatal", self.r)
        for key in ("dark360", "dark430"):
            v = self.r[key]
            self.assertEqual(v["errors"], [])
            both = v["both"]
            self.assertEqual(both["primaryNote"], "Toplam 5 karşılaşma · Kaynak: Transfermarkt")   # birincil sayı değişmedi
            self.assertEqual(both["wikiState"], "ok")
            self.assertEqual(both["wikiNums"], ["150", "125", "132"])
            self.assertIn("Bu sayılar yukarıdaki maç listesine eklenmez.", both["wikiText"])
            self.assertIn("tablo tarihi 26 Ekim 2026", both["wikiText"])
            self.assertIn("son düzenleme 10 Aralık 2026", both["wikiText"])
            self.assertTrue(both["src"].startswith("https://en.wikipedia.org/wiki/The_Intercontinental_Derby"))
            self.assertEqual(both["comps"], 5)
            self.assertEqual(v["wikiOnly"]["wikiState"], "ok")
            self.assertIn("doğrulanmış geçmiş karşılaşma kaydı bulunamadı", v["wikiOnly"]["empty"])
            self.assertEqual(v["none"]["wikiState"], "none")
            self.assertEqual(v["noneWithPrimary"]["wikiState"], "")
            self.assertEqual(v["conflict"]["wikiState"], "suppressed")
            for case in ("both", "wikiOnly", "none", "conflict"):
                self.assertFalse(v[case]["overflow"], case)


if __name__ == "__main__":
    unittest.main()
