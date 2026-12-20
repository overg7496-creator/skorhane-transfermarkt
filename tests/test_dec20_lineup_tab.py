"""Madde 7 (20 Ara): maç Kadro sekmesi "Bu sekme şu anda açılamadı. Veri biçimi beklenmedik geldi." hatası.

Kök neden: sağlayıcıdan ya da önbellekten gelen kayıtta dizi beklenen alan nesne/metin, nesne beklenen alan null geliyordu
(ör. pas ağında null düğüm, kadro nesne olarak, olaylar nesne olarak). Alt görünümlerden biri çökünce renderMatch'in genel
yakalayıcısı bütün sekmeyi (alt görünüm düğmeleri dahil) hata metniyle değiştiriyordu; kullanıcı başka görünüme de geçemiyordu.
Eski sürümde "pitchOddShapes" durumunda Pas Bağlantı Ağı tam bu metni gösteriyor, sonraki görünümlere geçilemiyordu.
"""
import json
import os
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HTML = ROOT / "public" / "index.html"
CASES = ["normal", "lineupsObject", "eventsStatsObject", "nullParts", "pitchOddShapes", "pitchStrings"]
VIEWS = ["kadro", "heat", "ppda", "network", "momentum", "shots"]


@unittest.skipUnless(shutil.which("node"), "node gerekli")
class LineupTabShapeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        env = dict(os.environ)
        env["NODE_PATH"] = subprocess.run(["npm", "root", "-g"], capture_output=True, text=True).stdout.strip()
        out = subprocess.run(["node", str(ROOT / "tests" / "js" / "lineup_tab_m7.js"), str(HTML)], capture_output=True,
                             text=True, timeout=300, check=True, env=env).stdout
        cls.r = json.loads(out.strip().splitlines()[-1])

    def test_every_subview_opens_with_odd_shapes(self):
        self.assertNotIn("fatal", self.r)
        for width in ("w360", "w430"):
            self.assertEqual(self.r[width + ":errors"], [])
            for case in CASES:
                r = self.r[f"{width}:{case}"]
                self.assertEqual(r.get("renderError"), "", case)
                for kv in VIEWS:
                    v = r["views"][kv]
                    msg = f"{width} {case} {kv}"
                    self.assertFalse(v["catchAll"], msg)
                    self.assertFalse(v["viewError"], msg)
                    self.assertEqual(v["on"], kv, msg)
                    self.assertEqual(v["navButtons"], 6, msg)
                    self.assertTrue(v["pitch"], msg)
                    self.assertFalse(v["overflow"], msg)

    def test_failing_subview_keeps_navigation(self):
        for width in ("w360", "w430"):
            f = self.r[width + ":forced"]
            self.assertFalse(f["shots"]["catchAll"])
            self.assertEqual(f["shots"]["viewError"], "shots")
            self.assertEqual(f["shots"]["text"], "Şut haritası görünümü çizilemedi.")
            self.assertEqual(f["shots"]["nav"], 6)
            self.assertEqual(f["back"], {"viewError": False, "on": "kadro"})
            self.assertTrue(any("kadro view shots" in x for x in self.r[width + ":logged"]))

    def test_shape_normalizer_in_source(self):
        src = HTML.read_text(encoding="utf-8")
        self.assertIn("function normalizeMatchShape(m)", src)
        self.assertIn("normalizeMatchShape(previous);normalizeMatchShape(incoming);", src)
        self.assertIn("function luHTMLInner(m)", src)


if __name__ == "__main__":
    unittest.main()
