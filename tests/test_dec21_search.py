"""Madde 3 (21 Aralık 2026): arama ekranı yeniden tasarımı ve arama kalitesi.
Tarayıcı testi masaüstü Chromium'da 360/390/412/430 px (gerçek Android cihaz testi değildir); ağ yoktur, görseller bilerek
yüklenemez ki baş harfli yer tutucunun kırık görsel yerine çıktığı doğrulansın."""
import re
import shutil
import subprocess
import unittest
from pathlib import Path

from tests.test_8_issues import node_json

ROOT = Path(__file__).resolve().parents[1]
HTML = ROOT / "public" / "index.html"
WORKER = ROOT / "SkorHane-Worker.js"


@unittest.skipUnless(shutil.which("node"), "node gerekli")
class SearchScreenBrowserTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = node_json("search_m3.js", HTML)

    def test_layout_all_widths_and_themes(self):
        self.assertEqual(len(self.rows), 8)
        for r in self.rows:
            with self.subTest(w=r["w"], theme=r["theme"]):
                self.assertEqual(r["errors"], [])
                self.assertTrue(r["tabsOneRow"])
                self.assertTrue(r["tabsScroll"])
                self.assertGreaterEqual(r["tabMinH"], 40)
                self.assertFalse(r["overflow"])
                self.assertEqual(r["brokenVisible"], 0)
                self.assertTrue(r["keyboard"]["barVisible"])
                self.assertTrue(r["keyboard"]["barAfterScroll"], "klavye açıkken kaydırınca arama çubuğu üstte kalmalı")
                self.assertFalse(r["keyboard"]["overflow"])
                for t, cards in r["cards"].items():
                    for c in cards:
                        self.assertTrue(c["inView"], (t, c))
                        self.assertGreaterEqual(c["picW"], 52)

    def test_cards_content(self):
        c = self.rows[0]["cards"]
        self.assertEqual([x["badge"] for x in c["player"]], ["Futbolcu", "Futbolcu"])
        self.assertEqual(c["player"][0]["l1"], "Real Madrid · Orta Saha")
        self.assertEqual(c["player"][0]["ini"], "AG")
        self.assertEqual(c["player"][1]["l1"], "Kulüpsüz · Forvet")     # "_Free Agent Soccer" ham metni görünmez
        self.assertEqual((c["team"][0]["name"], c["team"][0]["l1"], c["team"][0]["l2"]), ("Fenerbahçe", "Süper Lig", "Türkiye"))
        self.assertEqual(c["team"][0]["round"], "14px")                  # logo kare, kişi yuvarlak
        self.assertEqual(c["player"][0]["round"], "50%")
        self.assertEqual((c["league"][0]["badge"], c["league"][0]["l1"]), ("Lig", "İngiltere"))
        self.assertEqual((c["coach"][0]["badge"], c["coach"][0]["l1"]), ("Teknik Direktör", "İtalya · 1959 doğumlu"))
        self.assertEqual((c["referee"][0]["badge"], c["referee"][0]["l1"]), ("Hakem", "Türkiye"))
        self.assertEqual((c["basketball"][0]["badge"], c["basketball"][0]["l1"]), ("Basketbolcu", "Houston Rockets"))

    def test_showcase_states(self):
        r = self.rows[0]
        self.assertEqual(r["allShelves"], 5)
        self.assertGreaterEqual(r["showcaseCards"], 40)
        self.assertEqual(r["popular"], 10)
        self.assertEqual(r["allSections"], ["FUTBOLCULAR", "TAKIMLAR", "LİGLER", "TEKNİK DİREKTÖRLER", "HAKEMLER"])
        self.assertEqual(r["skeleton"], 5)
        self.assertIn("için futbolcu bulunamadı", r["empty"])
        self.assertEqual(r["err"], "Arama şu anda tamamlanamadı.")
        self.assertTrue(r["retry"])


class SearchQualityWorkerTests(unittest.TestCase):
    """Gerçek aramalarda bulunan sıralama hataları (21 Ara canlı): "premier league" yalnız G. Afrika ligini, "jokic"
    Nikola Jokić'i hiç, "ancelotti" önce Davide'yi getiriyordu."""

    @classmethod
    def setUpClass(cls):
        cls.src = WORKER.read_text(encoding="utf-8")

    def test_league_synonyms_find_premier_lig(self):
        script = r"""
import fs from 'fs';
const src=fs.readFileSync(process.argv[2],'utf8');
const grab=(re)=>{const m=re.exec(src);if(!m)throw new Error('yok '+re);return m[0]};
const fn=name=>{const i=src.indexOf('function '+name+'(');let d=0,k=src.indexOf('{',src.indexOf(')',i));for(;k<src.length;k++){if(src[k]=='{')d++;else if(src[k]=='}'){d--;if(!d)break}}return src.slice(i,k+1)};
const code=[grab(/const LEAGUE_WORD_CANON = [^\n]+/),grab(/const leagueWordCanon = [^\n]+/),
 'const nkw=s=>String(s||"").normalize("NFD").replace(/[\\u0300-\\u036f]/g,"").toLowerCase().replace(/ı/g,"i").replace(/[^a-z0-9]+/g," ").trim();',
 'const LEAGUES=[["eng.1",39,"Premier Lig","İngiltere"],["rsa.1",null,"Premier Soccer League","G. Afrika"],["tur.1",203,"Süper Lig","Türkiye"],["uefa.champions",2,"UEFA Şampiyonlar Ligi",""]];',
 fn('catalogLeagueSearch'),'return catalogLeagueSearch;'].join('\n');
const f=new Function(code)();
console.log(JSON.stringify({pl:f('premier league').map(x=>x.code),cl:f('champions league').map(x=>x.code),sl:f('super lig').map(x=>x.code)}));
"""
        path = ROOT / "tests" / "js" / "league_synonyms.mjs"
        path.write_text(script, encoding="utf-8")
        import json
        out = json.loads(subprocess.run(["node", str(path), str(WORKER)], capture_output=True, text=True, check=True).stdout)
        self.assertIn("eng.1", out["pl"])
        self.assertEqual(out["cl"], ["uefa.champions"])
        self.assertEqual(out["sl"], ["tur.1"])

    def test_ranking_rules_present(self):
        s = self.src
        self.assertIn('return base * 10 + (LEAGUE_SEARCH_PRIORITY.includes(it.code) ? 0 : 5);', s)
        self.assertIn('wdSearchIds([q], "P106=" + WD_BB_PLAYER, 12, "incoming_links_desc")', s)
        self.assertIn('...(sort ? { srsort: sort } : {})', s)
        self.assertIn('if (pv) kept.sort((a, b) => views(b) - views(a) || (a.index || 0) - (b.index || 0));', s)
        self.assertIn('res = await cached("q25:" + (fast', s)   # eski sıralamalı sonuçlar ortak önbellekte kalmasın


if __name__ == "__main__":
    unittest.main()
