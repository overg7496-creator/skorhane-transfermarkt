"""Madde 6 (21 Ara): TFF 1. Lig ana sayfada Süper Lig'in hemen altında, doğru ad/ülkeyle; maçlar tff.org ile birebir."""
import json
import os
import re
import subprocess
import unicodedata
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def node(script, *args):
    env = {**os.environ}
    env.setdefault("NODE_PATH", subprocess.run(["npm", "root", "-g"], capture_output=True, text=True).stdout.strip())
    r = subprocess.run(["node", str(ROOT / "tests" / "js" / script), *map(str, args)], capture_output=True, text=True, timeout=180, env=env)
    if r.returncode:
        raise AssertionError(r.stderr[-1500:])
    return json.loads(r.stdout.strip().splitlines()[-1])


def words(name):
    t = name.replace("İ", "I").replace("ı", "i").lower().replace("i̇", "i")
    t = "".join(c for c in unicodedata.normalize("NFD", t) if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]", "", t)


# TFF resmî tescil adı (sponsorlu) → ayırt edici parça
KEYS = ["sariyer", "istanbulspor", "umraniye", "manisa", "bandirma", "batman", "sivas", "bodrum", "van", "bursa", "mugla", "mardin", "pendik",
        "igdir", "antalya", "karagumruk", "bolu", "erok", "keciorengucu", "kayseri"]


def key(name):
    hits = [k for k in KEYS if k in words(name)]
    return hits[0] if hits else words(name)


class Tff1Tests(unittest.TestCase):
    def test_home_order_and_identity(self):
        r = node("tff1_home.js", ROOT / "public" / "index.html")
        for width in ("360", "390", "412", "430"):
            d = r[width]
            self.assertEqual(d["errors"], [])
            self.assertLessEqual(d["overflow"], 0)
            self.assertEqual(d["normal"][:3], ["Süper Lig Türkiye", "TFF 1. Lig Türkiye", "Premier Lig İngiltere"])
            self.assertEqual(d["noSuper"][0], "TFF 1. Lig Türkiye")
            self.assertEqual(d["fav"][:3], ["La Liga İspanya", "Süper Lig Türkiye", "TFF 1. Lig Türkiye"])
            self.assertEqual(d["oldFav"][:2], ["TFF 1. Lig Türkiye", "Süper Lig Türkiye"])  # eski "|1. Lig" favorisi korunur
            self.assertEqual(d["live"][0], "TFF 1. Lig Türkiye")
            self.assertIn("1. Lig Suudi Arabistan", d["normal"])
            self.assertEqual(d["tff"]["n"], 2)
            self.assertEqual(d["greek"], [["Süper Lig Türkiye", 1], ["Süper Lig Yunanistan", 1]])  # ülkesi yazılmamış gre.1 Türkiye'ye karışmaz
            self.assertIn("88", d["tff"]["text"])

    def test_worker_labels_pitch_fixture(self):
        r = node("tff1_worker.mjs", ROOT / "SkorHane-Worker.js")
        lg = r["live"]["league"]
        self.assertEqual((lg["id"], lg["name"], lg["country"], lg["code"]), (204, "TFF 1. Lig", "Türkiye", "tur.2"))
        self.assertEqual(r["live"]["fixture"]["status"]["elapsed"], 67)
        self.assertEqual(r["ksa"]["name"], "1. Lig")
        self.assertEqual(r["none"]["country"], "")
        # Canlı TFF 1. Lig maçı, diğer ligler gibi 7 saniyelik listede yenilenir.
        self.assertEqual(r["ttlLive"], 7)

    def test_matches_equal_tff_org(self):
        d = json.loads((ROOT / "tests" / "fixtures" / "tff1_weeks_16_19.json").read_text(encoding="utf-8"))
        days = sorted({m["date"] for m in d["tff"]})
        self.assertGreaterEqual(len(days), 3)
        for day in days:
            official = {(key(m["home"]), key(m["away"]), m["hg"], m["ag"]) for m in d["tff"] if m["date"] == day}
            app = {(key(m["home"]), key(m["away"]), m["hg"], m["ag"]) for m in d["app"][day]}
            self.assertEqual(official, app, day)
            self.assertEqual(len(official), len(d["app"][day]), day)


if __name__ == "__main__":
    unittest.main()
