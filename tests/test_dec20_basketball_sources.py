"""Madde 10 (20 Ara): basketbol için ek ücretsiz canlı kaynaklar.

- ESPN basketbol skor tablosu (anahtarsız; NBA, G League, WNBA, NCAA erkekler) her zaman SportScore listesiyle birleştirilir.
- API-Basketball (api-sports.io ücretsiz plan, 100/gün; merkezî bütçe 90) yalnız SportScore kotası dolu / yanıt yokken çağrılır.
- Aynı maç tek satır kalır (saat ±3 sa + iki takım adı); belirsiz eşleşmede satır eklenmez; ESPN'in liginde yedek ESPN'i ezmez.
- Skor bilinmiyorsa null kalır (0 yazılmaz); eski kayıt (SportScore) korunur; kaynak etiketi ve dürüst not ekranda.
- Kota: API-Basketball merkezî bütçesi dolunca istek ağa çıkmaz; sağlayıcı "errors" alanı dönerse o gün yeniden denenmez.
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
JS = ROOT / "tests" / "js"


def _env():
    env = dict(os.environ)
    env["NODE_PATH"] = subprocess.run(["npm", "root", "-g"], capture_output=True, text=True).stdout.strip()
    return env


def _run(scenario):
    out = subprocess.run(["node", str(JS / "basketball_sources_m10.mjs"), str(WORKER), scenario], capture_output=True, text=True,
                         timeout=120, check=True, env=_env()).stdout
    return json.loads(out.strip().splitlines()[-1])


def _rows(r, key):
    return [(x["id"], x["src"], x["status"], x["statusText"], x["h"], x["a"], x["league"]) for x in r[key]]


@unittest.skipUnless(shutil.which("node"), "node gerekli")
class BasketballSourcesWorkerTests(unittest.TestCase):
    def test_a_sportscore_up_espn_scores_merged(self):
        r = _run("A")["r"]
        self.assertEqual((r["abkCalls"], r["ssCalls"], r["espnCalls"]), (0, 1, 8))      # 4 lig x 2 gün; yedek çağrılmaz
        self.assertEqual(r["sources"]["ESPN"], {"received": 5, "matched": 3, "added": 2, "ambiguous": 0, "errors": []})
        self.assertEqual(r["count"], 7)
        # SportScore kimliği ve ligi korunur, skor/durum ESPN'den (donmuş 60-58 ezilir)
        self.assertEqual(_rows(r, "lakers"), [("los-angeles-lakers-boston-celtics:1", "ESPN", "LIVE", "4. Çeyrek · 5:21", 98, 95, "NBA")])
        self.assertEqual(r["lakers"][0]["slug"], "los-angeles-lakers-boston-celtics")
        self.assertEqual(_rows(r, "heat"), [("miami-heat-orlando-magic:5", "ESPN", "AET", "", 112, 110, "NBA")])
        self.assertEqual(_rows(r, "duke"), [("duke-blue-devils-grambling-tigers:2", "ESPN", "FT", "", 91, 55, "NCAA Division I Men's Basketball")])
        # ESPN'e özgü maç SportScore'un lig adıyla gruplanır
        self.assertEqual(_rows(r, "jazz"), [("espn:nba:403", "ESPN", "HT", "Devre arası", 50, 61, "NBA")])
        self.assertEqual(_rows(r, "remix"), [("espn:nba-development:601", "ESPN", "NS", "", None, None, "NBA G League")])
        # ESPN'de olmayan maç dokunulmaz; TSİ gününe düşmeyen maçlar alınmaz
        self.assertEqual(_rows(r, "efes"), [("anadolu-efes-istanbul-olimpia-milano:3", "SportScore", "NS", "", None, None, "EuroLeague")])
        self.assertEqual((r["gs"], r["nyk"]), ([], []))
        self.assertEqual(r["notice"], "")

    def test_b_sportscore_blocked_no_record(self):
        d = _run("B")
        r = d["r"]
        self.assertEqual((r["ssCalls"], r["abkCalls"]), (0, 1))
        self.assertFalse(r["quotaLimited"])
        self.assertIn("SportScore günlük basketbol istek sınırı doldu", r["notice"])
        # Lakers iki ek kaynakta da var: tek satır, ESPN satırı API-Basketball'la ezilmez
        self.assertEqual(_rows(r, "lakers"), [("espn:nba:401", "ESPN", "LIVE", "4. Çeyrek · 5:21", 98, 95, "NBA")])
        self.assertEqual(r["sources"]["API-Basketball"]["matched"], 1)
        self.assertEqual(_rows(r, "efes"), [("abk:9001", "API-Basketball", "LIVE", "2. Çeyrek · 4'", 41, 38, "Euroleague")])
        self.assertEqual(_rows(r, "paris"), [("abk:9004", "API-Basketball", "NS", "", None, None, "LNB")])   # 0 yazılmaz
        self.assertEqual(len(r["ids"]), len(set(r["ids"])))
        self.assertEqual(r["count"], 8)
        self.assertEqual(d["r2"], {"abkCalls": 0, "count": 8})                       # ikinci istek kalıcı önbellekten
        self.assertEqual(d["persistKeys"], ["bb-abk:v1:2026-12-18"])
        self.assertEqual(d["quota"]["used"], 17)                                      # sağlayıcı başlığı: 100 - 83
        self.assertEqual(d["quota"]["budget"], 90)

    def test_c_stale_record_kept_and_updated(self):
        r = _run("C")["r"]
        self.assertEqual(r["ssState"], "DB-STALE")
        self.assertEqual(r["ssCalls"], 0)
        self.assertEqual(_rows(r, "efes"), [("anadolu-efes-istanbul-olimpia-milano:3", "API-Basketball", "LIVE", "2. Çeyrek · 4'", 41, 38, "EuroLeague")])
        self.assertEqual(_rows(r, "ts"), [("medical-park-trabzonspor-galatasaray-mct-technic:4", "API-Basketball", "FT", "", 81, 88, "Basketbol Super Ligi")])
        self.assertEqual(_rows(r, "lakers"), [("los-angeles-lakers-boston-celtics:1", "ESPN", "LIVE", "4. Çeyrek · 5:21", 98, 95, "NBA")])
        self.assertEqual(len(r["ids"]), len(set(r["ids"])))

    def test_d_central_budget_blocks_before_network(self):
        d = _run("D")
        self.assertEqual(d["before"]["mode"], "blocked")
        self.assertEqual(d["r"]["abkCalls"], 0)
        self.assertIn("kota koruması: 90/90", d["r"]["abk"]["error"])
        self.assertEqual(d["r"]["count"], 5)                                          # ESPN satırları yine gelir

    def test_e_provider_errors_disable_for_the_day(self):
        r = _run("E")["r"]
        self.assertEqual((r["firstCalls"], r["totalCalls"]), (1, 1))
        self.assertIn("Free plans", r["err"])
        self.assertIn("Free plans", r["skipped"])

    def test_f_ambiguous_match_not_written(self):
        r = _run("F")["r"]
        self.assertEqual([(x["id"], x["src"], x["h"]) for x in r["jazz"]], [("utah-jazz-denver-nuggets:11", "SportScore", None), ("utah-jazz-denver-nuggets:12", "SportScore", None)])
        self.assertEqual(r["espn"]["ambiguous"], 1)

    def test_h_short_school_names_and_women_teams(self):
        # Canlı 20 Ara: "USC"/"Ole Miss"/"Brigham Young"/"UTRGV" ↔ ESPN "okul + takma ad" iki satır oluyordu.
        r = _run("H")["r"]
        self.assertEqual(r["abk"]["matched"], 7)
        self.assertEqual(r["count"], 9)
        rows = {x[0]: x[1:] for x in r["rows"]}
        self.assertEqual(sorted(k for k in rows if k.startswith("abk:")), ["abk:6"])          # yalnız kadın maçı ayrı satır
        self.assertEqual(rows["abk:6"], ["API-Basketball", "Duke W", "Texas Longhorns W", 80, 84])
        self.assertEqual(rows["espn:mens-college-basketball:706"], ["ESPN", "Duke Blue Devils", "Texas Longhorns", 40, 38])
        self.assertEqual(rows["espn:mens-college-basketball:708"], ["ESPN", "Washington State Cougars", "Seattle U Redhawks", 48, 78])
        self.assertEqual(rows["espn:mens-college-basketball:707"], ["ESPN", "Washington Huskies", "Baylor Bears", 70, 79])

    def test_g_all_sources_down_is_honest_and_short_cached(self):
        r = _run("G")["r"]
        self.assertEqual((r["count"], r["items"], r["abkCalls"]), (0, 0, 0))
        self.assertTrue(r["quotaLimited"])
        self.assertIn("SportScore", r["message"])
        self.assertEqual(r["cc"], "public, max-age=120")


@unittest.skipUnless(shutil.which("node"), "node gerekli")
class BasketballSourcesScreenTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        out = subprocess.run(["node", str(JS / "basketball_sources_ui_m10.js"), str(HTML)], capture_output=True, text=True,
                             timeout=180, check=True, env=_env()).stdout
        cls.r = json.loads(out.strip().splitlines()[-1])

    def test_rows_tags_note_credits(self):
        self.assertNotIn("fatal", self.r)
        for k, v in self.r.items():
            self.assertEqual(v["errors"], [], k)
            self.assertFalse(v["overflow"], k)
            # 1 Oca 2027: satırdaki "API"/"ESPN" kısaltmaları kalktı (kullanıcıya bir şey söylemiyordu); kaynaklar listenin altında ve maç ekranında yazar.
            self.assertEqual([x["tag"] for x in v["rows"]], [""] * 5, k)
            self.assertEqual([x["truncated"] for x in v["rows"]], [[]] * 5, k)
            self.assertGreater(min(x["nameW"] for x in v["rows"]), 100, k)
            self.assertEqual(v["rows"][4]["st"], "21:00", k)                      # TSİ (UTC 18:00)
            self.assertIn("SportScore günlük basketbol istek sınırı doldu", v["note"], k)
            self.assertEqual(v["credits"], "Basketbol verileri: ESPN · API-Basketball (api-sports.io) · Powered by SportScore", k)
            e = v["espnOnly"]
            self.assertEqual(e["title"], "Utah Jazz – Denver Nuggets", k)
            self.assertIn("50 – 61", e["text"])
            self.assertIn("Bu maç ESPN listesinden geliyor", e["text"])
            self.assertIn("Skor kaynağı: ESPN", e["text"])
            self.assertEqual(e["calls"], 0, k)                                        # SportScore sayfası olmayan maç için istek yok

    def test_football_failure_does_not_overwrite_basketball(self):
        html = HTML.read_text(encoding="utf-8")
        self.assertIn("if(state.sport==='basketball'){dismissSplash();return;}", html)


@unittest.skipUnless(shutil.which("node"), "node gerekli")
class BasketballQuotaPlanTests(unittest.TestCase):
    def test_plan_and_host(self):
        src = WORKER.read_text(encoding="utf-8")
        self.assertIn('"api-basketball": { label: "API-Basketball", period: "day", limit: 100, budget: 90,', src)
        self.assertIn('[/^v1\\.basketball\\.api-sports\\.io$/, "api-basketball"]', src)
        self.assertIn('if (p === "api-basketball" && ABK_Q.day === QUOTA.day && ABK_Q.remaining != null)', src)


if __name__ == "__main__":
    unittest.main()
