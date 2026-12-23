"""Web sitesi (Aşama 3): sunucu tarafında üretilen sayfalar, PWA, uygulamaya derin bağlantı, tarayıcı/erişilebilirlik denetimi."""
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKER = ROOT / "SkorHane-Worker.js"
HTML = ROOT / "public" / "index.html"
JS = ROOT / "tests" / "js"


def run_node(script, *args, playwright=False):
    env = dict(os.environ)
    if playwright:
        env["NODE_PATH"] = subprocess.run(["npm", "root", "-g"], capture_output=True, text=True).stdout.strip()
    out = subprocess.run(["node", str(JS / script), *map(str, args)], capture_output=True, text=True,
                         timeout=900, check=True, env=env).stdout
    return json.loads(out.strip().splitlines()[-1])


def has_module(name):
    if not shutil.which("node"):
        return False
    root = subprocess.run(["npm", "root", "-g"], capture_output=True, text=True).stdout.strip()
    return (Path(root) / name).exists() or (ROOT / "node_modules" / name).exists()


class _Rendered:
    dir = None
    data = None

    @classmethod
    def get(cls):
        if cls.data is None:
            cls.dir = tempfile.mkdtemp(prefix="site-")
            cls.data = run_node("site_render.mjs", WORKER, cls.dir)
        return cls.data, cls.dir


@unittest.skipUnless(shutil.which("node"), "node gerekli")
class SiteRenderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r, _ = _Rendered.get()

    def test_no_network_and_api_untouched(self):
        self.assertEqual(self.r["netCalls"], 0)
        self.assertTrue(self.r["apiUntouched"])

    def test_pages_render_with_seo(self):
        for key in ("matches", "match", "league", "leagues", "team", "player", "referee", "hub", "fifa", "uefa"):
            p = self.r[key]
            with self.subTest(key):
                self.assertEqual(p["status"], 200)
                self.assertEqual(p["type"], "text/html")
                self.assertTrue(p["title"].endswith("· SkorHane"))
                self.assertTrue(p["h1"])
                self.assertTrue(p["canonical"].startswith("https://site.test/"))
                self.assertGreater(p["desc"], 20)
                self.assertFalse(p["bad"], "undefined/NaN/[object Object] görünmemeli")
                self.assertFalse(p["noindex"])
                self.assertLess(p["bytes"], 80000)

    def test_structured_data(self):
        self.assertEqual(self.r["match"]["ld"], ["SportsEvent"])
        self.assertIn("SportsOrganization", self.r["league"]["ld"])
        self.assertEqual(self.r["team"]["ld"], ["SportsTeam"])
        self.assertEqual(self.r["player"]["ld"], ["Person"])
        self.assertEqual(self.r["referee"]["ld"], ["Person"])
        self.assertNotIn("BOZUK", sum((p.get("ld", []) for p in self.r.values() if isinstance(p, dict)), []))

    def test_referee_page_shows_our_own_statistics(self):
        # 23 Ara (madde 22): kart, penaltı ve sonuç istatistikleri kendi maç kayıtlarımızdan; örnek sayısı ve lig ayrımı yazılır, bilinmeyen ölçü sıfır değil tiredir
        s = self.r["referee"]["stats"]
        for text in ("Son 34 maçtan hesaplandı.", "Maç başı sarı kart 4,18", "Maç başı kırmızı kart 0,21", "Maç başı penaltı 0,37 (30 maçtan)", "Maç başı faul 23,88", "Ev sahibi galibiyeti %47", "Beraberlik %24", "Deplasman galibiyeti %29",
                     "Süper Lig 2026/27 10 4,10 0,20 0,40", "UEFA Şampiyonlar Ligi 2026/27 4 3,25 0,00 —", "Süper Lig 2025/26 20 4,40 0,25 0,35"):
            self.assertIn(text, s)

    def test_match_page_content_matches_source(self):
        m = self.r["match"]
        self.assertEqual(m["h1"], "Konyaspor - Eyüpspor")
        self.assertTrue(all(m["has"].values()), m["has"])

    def test_team_names_shown_in_turkish_urls_unchanged(self):
        self.assertEqual(self.r["matches"]["names"], {"tr": True, "raw": False, "url": True})

    def test_player_and_team_content(self):
        self.assertTrue(all(self.r["player"]["has"].values()), self.r["player"]["has"])
        self.assertTrue(all(self.r["team"]["has"].values()), self.r["team"]["has"])

    def test_noncanonical_slug_redirects(self):
        r = self.r["playerRedirect"]
        self.assertEqual(r["status"], 301)
        self.assertEqual(r["location"], "https://site.test/oyuncu/victor-osimhen-401923")

    def test_missing_pages_are_honest_404(self):
        for key in ("missingMatch", "missingLeague", "badDate"):
            with self.subTest(key):
                self.assertEqual(self.r[key]["status"], 404)
                self.assertTrue(self.r[key]["noindex"])

    def test_cache_policy(self):
        self.assertEqual(self.r["matches"]["cc"], "public, max-age=15")
        self.assertTrue(self.r["matches"]["live"])
        self.assertEqual(self.r["league"]["cc"], "public, max-age=300")
        self.assertEqual(self.r["staleLeague"], {"cc": "no-store", "marked": True})

    def test_day_page_stays_within_budget(self):
        self.assertEqual([c for c in self.r["matches"]["api"] if c.startswith("/fixtures")],
                         ["/fixtures?date=2026-12-19&part=0&size=20&credit=1"])
        self.assertEqual(self.r["sitemap"]["api"], [], "Sitemap dış API isteği yapmamalı")

    def test_search_and_offline_not_indexed(self):
        self.assertTrue(self.r["search"]["noindex"])
        self.assertTrue(self.r["offline"]["noindex"])
        self.assertIn("Disallow: /ara", self.r["robots"]["text"])
        self.assertIn("Sitemap: https://site.test/sitemap.xml", self.r["robots"]["text"])

    def test_sitemap(self):
        s = self.r["sitemap"]
        self.assertEqual(s["type"], "application/xml")
        self.assertGreater(s["urls"], 50)
        self.assertFalse(s["hasTeam"], "Sitemap dış API'den takım verisi çekmemeli")
        self.assertTrue(s["xml"], "Geçerli XML bildirimi ve urlset bulunmalı")


class SiteStaticFilesTests(unittest.TestCase):
    def test_pwa_files(self):
        m = json.loads((ROOT / "public" / "manifest.webmanifest").read_text(encoding="utf-8"))
        self.assertEqual(m["display"], "standalone")
        self.assertTrue(any(i.get("purpose") == "maskable" for i in m["icons"]))
        for icon in m["icons"]:
            self.assertTrue((ROOT / "public" / icon["src"].lstrip("/")).exists(), icon["src"])
        self.assertTrue((ROOT / "public" / "icons" / "og.jpg").stat().st_size < 100_000)
        sw = (ROOT / "public" / "sw.js").read_text(encoding="utf-8")
        self.assertIn("/cevrimdisi", sw)
        self.assertIn("e.waitUntil(caches.open(V).then(c => c.put(req, copy)", sw)
        headers = (ROOT / "public" / "_headers").read_text(encoding="utf-8")
        self.assertIn("/sw.js", headers)

    def test_site_hook_only_for_site_paths(self):
        src = WORKER.read_text(encoding="utf-8")
        self.assertIn("SITE_RE.test(p) && !SITE_INTERNAL.has(request)", src)
        self.assertNotIn("CLOUDFLARE_API_TOKEN", src)


@unittest.skipUnless(shutil.which("node"), "node gerekli")
class AppDeepLinkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r = run_node("app_deeplink.js", HTML)

    def test_targets_open_right_screens(self):
        self.assertEqual(self.r["lig"]["calls"], [["lig", "tur.1"]])
        self.assertEqual(self.r["oyuncu"]["calls"], [["oyuncu", "Victor Osimhen", "401923"]])
        self.assertEqual(self.r["takim"]["calls"], [["takim", "tur.1", "Galatasaray"]])
        self.assertEqual(self.r["hakem"]["calls"], [["hakem", "Halil Umut Meler", "Q56745574"]])
        self.assertEqual(self.r["merkez"]["calls"], [["merkez", "fifa"]])
        self.assertEqual(self.r["mac"]["calls"], [["mac", "p:m_0sT8gu"]])
        self.assertEqual(self.r["mac"]["day"], "2026-12-19")

    def test_query_removed_and_bad_input_ignored(self):
        self.assertEqual(self.r["lig"]["replaced"], "/")
        self.assertEqual(self.r["none"]["calls"], [])
        self.assertEqual(self.r["none"]["replaced"], "")
        self.assertEqual(self.r["bad"]["calls"], [])


@unittest.skipUnless(has_module("playwright") and has_module("axe-core"), "playwright ve axe-core gerekli")
class SiteBrowserTests(unittest.TestCase):
    def test_chromium_layout_a11y_keyboard(self):
        _, d = _Rendered.get()
        r = run_node("site_browser.cjs", d, "chromium", playwright=True)
        self.assertFalse(r.get("error"))
        self.assertEqual(r["problems"], [])
        self.assertGreater(r["checks"], 50)
        self.assertTrue(r["keyboard"] and all(r["keyboard"].values()), r.get("keyboard"))


@unittest.skipUnless(has_module("playwright"), "playwright gerekli")
class SiteServiceWorkerTests(unittest.TestCase):
    def test_offline_and_app_untouched(self):
        _, d = _Rendered.get()
        r = run_node("site_sw.cjs", d, playwright=True)
        self.assertFalse(r.get("error"))
        self.assertTrue(r["controlled"])
        self.assertTrue(r["appOk"])
        self.assertTrue(r["appHits"])
        self.assertEqual(r["apiHits"], 1, "API istekleri hizmet çalışanına takılmadan sunucuya gitmeli")
        self.assertEqual(r["cachedOffline"], {"marked": True, "banner": True, "title": True})
        self.assertTrue(r["neverOpened"])
        self.assertTrue(r["manifest"]["maskable"])


class DeploySmokeTests(unittest.TestCase):
    def test_stats_smoke_accepts_worker_no_data_message_without_faking(self):
        # #189 sonrası kural gereği istenmeyen API-Football hata metnini ezmez; Worker'ın "henüz yayımlamadı" mesajı
        # dağıtım duman testinde uyarı sayılmalı (veri varmış gibi kabul edilmeden), dağıtımı kırmamalı.
        import re
        wf = (ROOT / ".github" / "workflows" / "deploy-cloudflare-worker.yml").read_text(encoding="utf-8")
        m = re.search(r"const policyBlocked = /(.+?)/i\.test", wf)
        self.assertTrue(m)
        msg = re.search(r'errorText\|\|"([^"]+)"', WORKER.read_text(encoding="utf-8")).group(1)
        self.assertRegex(msg, re.compile(m.group(1), re.I))
        self.assertIn("body.available !== true || count < 1", wf)

    def test_site_smoke_and_lighthouse_steps(self):
        wf = (ROOT / ".github" / "workflows" / "deploy-cloudflare-worker.yml").read_text(encoding="utf-8")
        self.assertIn("Smoke test website pages", wf)
        self.assertIn("lighthouse@", wf)
        self.assertNotIn("wrangler tail", wf)


if __name__ == "__main__":
    unittest.main()
