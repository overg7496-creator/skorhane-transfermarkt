"""Madde 1 (21 Ara): teknik direktör Kupalar/Başarılar ile oyuncu Başarılar sekmelerinde İngilizce kelime kalmaz.

Veri: 38 teknik direktörün (Türk ve yabancı; büyük ve küçük ligler) canlı Wikipedia "Honours" verisi ve 5 oyuncunun başarı
listesi, yayındaki Worker'dan alınıp sabit dosyaya kaydedildi. Sekmeler gerçek uygulama kodu ile çizilir, ekrandaki metin
uygulamadan bağımsız bir İngilizce kelime listesiyle taranır.
"""
import json
import os
import re
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HTML = ROOT / "public" / "index.html"
COACHES = ROOT / "tests" / "fixtures" / "coach_honours_38.json"
PLAYERS = ROOT / "tests" / "fixtures" / "player_honours_5.json"

# Ekranda görünmemesi gereken İngilizce kelimeler (uygulamanın kendi listesinden bağımsız).
ENGLISH = """cup league award awards trophy of the and in for by with best year month season decade century manager managers
coach player players footballer team winner winners runner runners third place fourth second champion champions championship
division super shield hall fame order orders knight officer commander member freedom city honorary most only longest greatest
time games matches shared total titles individual others records decorations world european national medal gold silver
sports personality young foreign goal goals scorer goalscorer promotion playoffs poll lifetime achievement special merit
nominee history consecutive unbeaten home away wins tournament golden ball dream squad breakthrough midfielder playmaker
legends inductee presidential state service distinguished cross royal republic prince empire british legion honour 
format except since reach finals final trophies appearance maker conceded fewest expensive named men mens under semi tribute
outstanding contribution club week half media career master winning streak scoring after received red cards different
revelation valuable degree class borough citizen honored association professional premiership soccer football london
scotland olympic olympics summer""".split()
EN_RE = re.compile(r"(?<![^\W\d_])(" + "|".join(ENGLISH) + r")(?![^\W\d_])", re.I)
# Türkiye'de de bu yazımla kullanılan özel adlar (dergi, ödül markası, yarışma, kulüp).
PROPER = [
    "France Football", "World Soccer", "Sports Illustrated", "FourFourTwo", "Globe Soccer", "Golden Foot", "Football Extravaganza",
    "The Best FIFA", "Ballon d'Or", "Onze d'Or", "Onze d'Argent", "Onze de Bronze", "Onze Mondial", "Panchina d'Oro", "Panchina d'Argento",
    "Pirata d'Oro", "Division d'Honneur", "La Gazzetta dello Sport", "Queen's Park", "Manchester City", "Manchester United",
    "Newcastle United", "D.C. United", "West Bromwich Albion", "Tottenham Hotspur", "Aston Villa", "St Johnstone", "St Mirren",
    "Red Bull Salzburg", "South Melbourne", "Brisbane Roar", "Dunfermline Athletic", "Yokohama F. Marinos", "Nagoya Grampus",
    "Golden Boy", "MLS Supporters' Shield", "Leagues Cup", "Media Servis", "Novi list", "Sportske novosti", "Vatrena Krila", "Le Buteur",
]


def scrub(text):
    for p in PROPER:
        text = text.replace(p, " ")
    return text


@unittest.skipUnless(shutil.which("node"), "node gerekli")
class HonoursTurkishTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        node_path = subprocess.run(["npm", "root", "-g"], capture_output=True, text=True).stdout.strip()
        out = subprocess.run(["node", str(ROOT / "tests/js/honours_tr_n1.js"), str(HTML), str(COACHES), str(PLAYERS)],
                             capture_output=True, text=True, timeout=300, env={**os.environ, "NODE_PATH": node_path})
        assert out.returncode == 0, out.stderr[-2000:]
        cls.r = json.loads(out.stdout.strip().splitlines()[-1])

    def offending(self, text):
        hits = []
        for line in scrub(text).splitlines():
            m = EN_RE.search(line)
            if m:
                hits.append((m.group(1), line.strip()[:120]))
        return hits

    def test_at_least_30_coaches_rendered_without_error(self):
        self.assertEqual(self.r["errors"], [])
        coaches = self.r["coaches"]
        self.assertGreaterEqual(len(coaches), 30)
        self.assertGreaterEqual(sum(1 for t in coaches.values() if t["kupalar"].strip()), 30)

    def test_coach_tabs_have_no_english_word(self):
        bad = {}
        for name, tabs in self.r["coaches"].items():
            for tab in ("kupalar", "basarilar"):
                hits = self.offending(tabs[tab])
                if hits:
                    bad[name + "/" + tab] = hits[:5]
        self.assertEqual(bad, {})

    def test_player_honours_have_no_english_word(self):
        bad = {n: self.offending(t)[:5] for n, t in self.r["players"].items() if self.offending(t)}
        self.assertEqual(bad, {})
        self.assertIn("La Liga U23 Ayın Oyuncusu", self.r["players"]["Arda Güler"])
        self.assertIn("İngiltere FA Kupası", self.r["players"]["Edin Dzeko"])

    def test_known_translations(self):
        text = "\n".join(t["kupalar"] + "\n" + t["basarilar"] for t in self.r["coaches"].values())
        for expected in ["Türkiye Kupası", "UEFA Kupası", "Premier Lig Ayın Teknik Direktörü", "İspanya Kral Kupası", "Bayern Münih",
                         "UEFA Şampiyonlar Ligi", "Yılın Teknik Direktörü", "Bireysel", "Futbolculuk dönemi"]:
            self.assertIn(expected, text)
        # İkincilik kupa sayılmaz: "İkincilik" yazan satırda kupa sayısı (×) yazılmaz.
        guardiola = self.r["coaches"]["Pep Guardiola"]["kupalar"]
        self.assertRegex(guardiola, r"İspanya Kral Kupası\n2010/11 · İkincilik\n(?!\d+×)")
        # Oyuncuda da: kaynakta "İkinci" yazan derece (büyük İ) kupa sayılmaz.
        self.assertIn("İngiltere FA Kupası\nManchester City · 2012/13 · İkinci", self.r["players"]["Edin Dzeko"])
        # Kaynağın futbolculuk/teknik direktörlük diye ayırmadığı kupalar ayrı etiketle durur.
        self.assertIn("Dönemi kaynakta yazmıyor", self.r["coaches"]["Jürgen Klopp"]["kupalar"])
        # Kaynaktaki "(8)" sayısı yıl sayısıyla aynıysa adın sonunda tekrar edilmez (sağdaki "8×" yeterli).
        terim = self.r["coaches"]["Fatih Terim"]["kupalar"]
        self.assertRegex(terim, r"Süper Lig\n[0-9/, ]+\n8×")
        self.assertNotIn("Süper Lig (8)", terim)


if __name__ == "__main__":
    unittest.main()
