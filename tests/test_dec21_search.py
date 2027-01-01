"""Madde 3 (21 Aralık 2026): arşiv aramasının sıralama kuralları. Ekranın testi: test_jan02_search."""
import re
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HTML = ROOT / "public" / "index.html"
WORKER = ROOT / "SkorHane-Worker.js"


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
        self.assertIn('res = await cached("q26:" + (fast', s)   # eski sıralamalı sonuçlar ortak önbellekte kalmasın


if __name__ == "__main__":
    unittest.main()
