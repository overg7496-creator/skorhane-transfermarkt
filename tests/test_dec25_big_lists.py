"""Madde 1 eki (25 Ara): yılda binden çok maçı olan üç yarışma (kulüp hazırlık maçları, NCAA erkekler ve kadınlar) boş görünüyordu.

Kök neden: ESPN bir listeyi 1.000 maçta kestiği için bu yarışmalar defterin dışında bırakılmıştı; ekran "kaynakta veri yayımlanmıyor" diyordu, oysa kaynakta binlerce maç vardı.
Liste ay ay okunur, biten ay bir daha indirilmez, ekranda bugüne en yakın en çok 700 maç durur. Worker'ın gerçek kodu ve nesnesi; ESPN sahtedir."""
import json
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKER = ROOT / "SkorHane-Worker.js"
HTML = ROOT / "public" / "index.html"


@unittest.skipUnless(shutil.which("node"), "node gerekli")
class BigListTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        p = subprocess.run(["node", "--no-warnings", "--experimental-sqlite", str(ROOT / "tests/js/cup_big.mjs"), str(WORKER)], capture_output=True, text=True, timeout=120)
        if p.returncode:
            raise AssertionError(p.stderr[-3000:])
        cls.r = json.loads(p.stdout.strip().splitlines()[-1])

    def test_three_competitions_have_a_ledger(self):
        self.assertEqual(self.r["kinds"], [["e", True]] * 3)

    def test_nearest_days_are_whole_and_bounded(self):
        for k in ("dec", "friendly", "past", "sep", "jan"):
            x = self.r[k]
            self.assertEqual((x["status"], x["whole"], x["gaps"], x["tech"]), (200, True, 0, False), k)   # hiçbir gün yarım değil, arada gün eksik değil
            self.assertTrue(0 < x["n"] <= self.r["most"], k)
            self.assertLess(x["size"], 400_000, k)
        self.assertEqual(self.r["dec"]["part"], {"from": "2026-10-20", "to": "2026-12-31"})
        self.assertIsNone(self.r["jan"]["part"])                                      # hepsi sığıyorsa "bir bölümü" denmez
        self.assertLessEqual(self.r["sep"]["from"], "2026-09-28")
        self.assertGreaterEqual(self.r["sep"]["to"], "2026-10-01")                    # hem biten hem gelecek maçlar

    def test_requests(self):
        self.assertEqual(self.r["dec"]["calls"], ["usa.ncaa.w.1 202612", "usa.ncaa.w.1 202611", "usa.ncaa.w.1 202610"])
        self.assertEqual(self.r["soon"], [])                                          # 3 saat dolmadan yeniden sorulmaz
        self.assertEqual(self.r["later"], ["usa.ncaa.w.1 202612"])                    # sonra yalnız süren ay
        self.assertEqual(self.r["sep"]["calls"][:3], ["usa.ncaa.w.1 202609", "usa.ncaa.w.1 20260924", "usa.ncaa.w.1 20260925"])   # 1.000'de kesilen ayın kalanı gün gün

    def test_empty_season_points_to_the_last_one(self):
        self.assertEqual((self.r["next"]["n"], self.r["next"]["latest"], self.r["next"]["calls"]), (0, 2026, []))
        self.assertEqual((self.r["none"]["n"], self.r["none"]["latest"]), (0, 2025))

    def test_table_message(self):
        self.assertEqual(self.r["table"], [[200, "Hazırlık maçlarında puan tablosu tutulmaz.", 0], [200, "Bu yarışmanın puan tablosu yayımlanmıyor.", 0]])

    def test_screen_says_it_is_a_part(self):
        html = HTML.read_text(encoding="utf-8")
        self.assertIn("Bu yarışmada yılda binden çok maç oynanıyor. Burada ", html)
        self.assertIn("part?'Sayılarla bu dönem':'Sayılarla sezon'", html)
        self.assertIn("lgAt(m)>now-12*36e5&&(liveS(stat(f))||HT.includes(stat(f)))", html)


if __name__ == "__main__":
    unittest.main()
