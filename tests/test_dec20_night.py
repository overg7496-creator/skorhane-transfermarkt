"""20 Ara gece doğrulaması bulguları: bitişsiz eski sakatlık kaydı, sakatlık başlıkları, soğuk profil okumaları."""
import json, os, subprocess, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKER = ROOT / "SkorHane-Worker.js"
HTML = ROOT / "public" / "index.html"


def node(script, *args):
    env = dict(os.environ)
    try:
        env.setdefault("NODE_PATH", subprocess.run(["npm", "root", "-g"], capture_output=True, text=True).stdout.strip())
    except Exception:
        pass
    out = subprocess.run(["node", str(ROOT / "tests" / "js" / script), *map(str, args)], capture_output=True, text=True, check=True, env=env, timeout=120).stdout
    return json.loads(out.strip().splitlines()[-1])


class InjuryOpenStaleTests(unittest.TestCase):
    def test_worker_status(self):
        r = node("injury_open_stale.mjs", WORKER)
        self.assertEqual(r["merged"], {"jk": "unknown", "foot": "unknown", "footDone": "completed", "ham": "active", "ankle": "active"})
        self.assertEqual(r["pub"], [["unknown", "Bitiş tarihi kaynakta yok"], ["active", ""], ["active", ""]])
        self.assertTrue(r["legacyUntouched"])
        self.assertTrue(r["newCurrent"]["changed"])
        self.assertIn("cur:foot:2026-12-21:active", r["newCurrent"]["keys"])
        self.assertEqual(r["recentKept"], 1)

    def test_route_uses_public_records(self):
        src = WORKER.read_text(encoding="utf-8")
        self.assertIn('cached("player-injuries:v4:"', src)
        self.assertIn("records: injPublicRecords(r.records, injIstDay(0))", src)
        self.assertIn("records: injPublicRecords(pick.records, injIstDay(0))", src)

    def test_ui(self):
        r = node("injury_open_stale_ui.js", HTML.resolve())
        self.assertEqual(r["errors"], [])
        t = r["titles"]
        self.assertEqual(t["Nasal Fracture"], "Burun kırığı")
        self.assertEqual(t["Yellow Cards"], "Sarı kart cezası")
        self.assertEqual(t["Red Card"], "Kırmızı kart cezası")
        self.assertEqual(t["Achilles Tendon Injury"], "Aşil tendonu sakatlığı")
        self.assertEqual(t["Lower Back Injury"], "Bel sakatlığı")
        self.assertEqual(t["Hamstring"], "Arka adale sakatlığı")
        self.assertEqual(t["Torn Muscle Fibre"], "Kas yırtığı")
        self.assertEqual(t["Wadenbeinbruch"], "Kaval kemiği kırığı")
        self.assertEqual(t["Some New Label"], "Diğer sakatlık")
        self.assertEqual(t["Diz sakatlığı"], "Diz sakatlığı")
        for v in t.values():
            self.assertNotRegex(v, r"(?i)\b(injury|fracture|nasal|lower|tendon injury|cards?)\b")
            self.assertNotIn("sakatlığıu", v)
        self.assertEqual(r["mergedFirst"], "Nasal Fracture")
        rows = r["rows"]
        self.assertEqual([x["t"] for x in rows], ["Burun kırığı", "Diz sakatlığı", "Ayak sakatlığı"])
        self.assertEqual(rows[2]["pill"], "Bitiş tarihi kaynakta yok")
        self.assertEqual([x["pill"] for x in rows[:2]], ["Devam ediyor", ""])
        self.assertEqual(r["nums"], ["3 Sakatlık", "20 Gün", "– Kaçırdığı maç"])   # bilinmeyen sayı 0 yazılmaz
        self.assertTrue(rows[1]["small"].startswith("İlk eksik maç "))
        self.assertGreaterEqual(r["contrast"], 4.5)


class ProfileColdParallelTests(unittest.TestCase):
    def test_parallel_and_r2_probe(self):
        r = node("profile_cold_parallel.mjs", WORKER)
        self.assertTrue(r["miss"]["parallel"], r["miss"])
        self.assertTrue(r["miss"]["ready"])
        self.assertEqual(r["memHit"]["rowReads"], 0)
        self.assertTrue(r["persistHit"]["fromPersist"])
        self.assertEqual(r["notInArchive"], {"n": 0, "heads": 32, "indexReads": 0})
        self.assertEqual(r["single"], {"leagues": ["DK1"], "indexReads": 0})
        self.assertEqual(r["multi"]["leagues"], ["AUS1", "GR1"])
        self.assertTrue(r["multi"]["named"])
        self.assertEqual(r["fromMemory"], {"leagues": ["PL1"], "heads": 0, "extraIndexReads": 0})
        self.assertEqual(r["statsOnly"]["leagues"], ["PL1"])
        self.assertTrue(r["statsOnly"]["named"])
        self.assertEqual(r["statsOnly"]["indexReads"], 16)
        self.assertEqual(r["r2Error"], {"n": 0, "cached": False})
        k = r["kvIndex"]
        self.assertEqual((k["first"], k["firstHeads"], k["written"], k["stored"]), (0, 32, 1, True))
        self.assertEqual((k["missN"], k["missHeads"]), (0, 0))  # arşivde olmayan oyuncu: R2'ye hiç gidilmez
        self.assertEqual((k["single"], k["singleHeads"]), (["DK1"], 2))
        self.assertEqual(k["multi"], ["AUS1", "GR1"])
        self.assertEqual(k["writesAfterNewMap"], 1)  # liste varken yeniden yazılmaz

    def test_map_not_sent_to_supabase(self):
        src = WORKER.read_text(encoding="utf-8")
        start = src.index("async function r2ArchivePlayerMap(")
        body = src[start:src.index("function normalizeR2ArchiveClubName", start)]
        self.assertNotIn("cachedPersist", body)
        self.assertNotIn("r2-archive-player-map", body)


if __name__ == "__main__":
    unittest.main()
