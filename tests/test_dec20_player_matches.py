"""Madde 6 (20 Ara): oyuncu profili Maçlar sekmesi müsabaka süzgeci.

Kök neden: düğmelerin işleyicisi yalnız "change" dinleyicisindeydi; <button> change olayı üretmediği için seçim hiç değişmiyordu.
Test gerçek fare tıklaması ve klavye (Enter) ile her düğmeyi dener; eski sürümde bütün adımlar "Tümü"de kalıyordu.
"""
import json
import os
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HTML = ROOT / "public" / "index.html"


@unittest.skipUnless(shutil.which("node"), "node gerekli")
class PlayerMatchFilterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        env = dict(os.environ)
        env["NODE_PATH"] = subprocess.run(["npm", "root", "-g"], capture_output=True, text=True).stdout.strip()
        out = subprocess.run(["node", str(ROOT / "tests" / "js" / "player_match_filter.js"), str(HTML)], capture_output=True,
                             text=True, timeout=300, check=True, env=env).stdout
        cls.r = json.loads(out.strip().splitlines()[-1])

    def test_every_chip_selects_its_competition(self):
        self.assertNotIn("fatal", self.r)
        for key in ("w360", "w430"):
            r = self.r[key]
            self.assertEqual(r["errors"], [])
            self.assertEqual(r["chips"], ["Tümü 11", "Türkiye Süper Lig 6", "UEFA Şampiyonlar Ligi 3", "Türkiye Kupası 1", "UEFA Uluslar Ligi A 1"])
            self.assertEqual(r["initial"]["cards"], 11)
            expected = [("Türkiye Süper Lig", 6), ("UEFA Şampiyonlar Ligi", 3), ("Türkiye Kupası", 1), ("UEFA Uluslar Ligi A", 1)]
            for step, (name, count) in zip(r["steps"], expected):
                self.assertEqual(step["on"], [f"{name} {count}"])
                self.assertEqual(step["aria"], 1)
                self.assertEqual(step["titles"], [name])
                self.assertEqual(step["cards"], count)
                self.assertFalse(step["overflow"])
            self.assertEqual(r["back"]["on"], ["Tümü 11"])
            self.assertEqual(r["back"]["cards"], 11)
            self.assertEqual(r["keyboard"]["on"], ["UEFA Şampiyonlar Ligi 3"])

    def test_handler_is_on_click_not_change(self):
        html = HTML.read_text(encoding="utf-8")
        change_start = html.index("document.addEventListener('change',e=>{\n  const scoutFilter")
        change_end = html.index("\n});", change_start)
        self.assertNotIn("data-player-match-competition", html[change_start:change_end])
        self.assertIn("const playerCompetition=e.target.closest('[data-player-match-competition]');", html)


if __name__ == "__main__":
    unittest.main()
