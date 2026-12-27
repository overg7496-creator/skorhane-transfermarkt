"""19 Aralık 2026 kalan işler: Madde 47 (basketbol profilleri), Madde 11 (arama), Madde 31 (API-Football kullanım azaltma).
Ağ sahte; tarayıcı testleri masaüstü Chromium'da 360/430 px (gerçek Android cihaz testi değildir)."""
import json
import os
import shutil
import subprocess
import textwrap
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
import sys  # noqa: E402
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_audit_regressions import extract_function  # noqa: E402
HTML = ROOT / "public" / "index.html"
WORKER = ROOT / "SkorHane-Worker.js"


def node_json(script, target, *, playwright=True, args=()):
    env = dict(os.environ)
    if playwright:
        env["NODE_PATH"] = subprocess.run(["npm", "root", "-g"], capture_output=True, text=True).stdout.strip()
    out = subprocess.run(["node", str(ROOT / "tests" / "js" / script), str(target), *args], capture_output=True, text=True,
                         timeout=600, check=True, env=env).stdout
    return json.loads(out.strip().splitlines()[-1])


@unittest.skipUnless(shutil.which("node"), "node gerekli")
class BasketballProfileWorkerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r = node_json("basketball_profiles.mjs", WORKER, playwright=False)

    def test_sponsor_named_team_matches_verified_record(self):
        g = self.r["gs"]
        self.assertTrue(g["ok"])
        self.assertEqual(g["qid"], "Q100")
        self.assertEqual((g["venue"], g["coach"], g["founded"], g["city"]), ("Sinan Erdem Dome", "Yakup Sekizkök", "1911", "İstanbul"))
        self.assertEqual(g["honours"], [["Turkish Super League", 5]])
        self.assertEqual(g["squad"], 2)

    def test_no_wrong_team(self):
        self.assertFalse(self.r["wrongCountry"])
        self.assertEqual(self.r["ambiguous"], {"ok": False, "msg": True})
        self.assertFalse(self.r["women"])
        self.assertFalse(self.r["noCountry"])
        # Galatasaray MCT Technic, Anadolu Efes, Bayern Munchen/Munich eşleşir; yalnız şehir adı (Madrid) Real Madrid'e bağlanmaz.
        self.assertEqual(self.r["score"], [101, 102, 102, 0, 101, 102])

    def test_player_identity(self):
        self.assertEqual(self.r["p1"]["qid"], "Q200")
        self.assertEqual(self.r["p1"]["by"], "club")
        self.assertEqual(self.r["p1"]["clubs"], [["Old Club", "2019", "2024"], ["Galatasaray Basketbol", "2024", ""]])
        self.assertEqual(self.r["p1"]["awards"], [["EuroLeague MVP", ["2023"]]])
        self.assertEqual(self.r["p2"], {"ok": True, "qid": "Q201", "by": "country+height"})
        self.assertFalse(self.r["p3"])
        self.assertFalse(self.r["p4"])
        self.assertEqual(self.r["pj"], {"ok": True, "qid": "Q210"})
        self.assertFalse(self.r["notBasketball"])
        self.assertEqual([x[0] for x in self.r["search"]], ["Q200", "Q201"])

    def test_match_detail_quarters(self):
        m = self.r["match"]
        self.assertTrue(m["ok"])
        self.assertEqual(m["periods"], ["Q1:22-23", "Q2:18-13", "Q3:14-23", "Q4:26-19"])
        self.assertEqual(m["score"], [80, 78])
        self.assertEqual(m["status"], "FT")
        self.assertFalse(self.r["otherMatch"])
        self.assertTrue(self.r["ssCalls"])
        self.assertTrue(self.r["noAF"])

    def test_live_findings_reserve_team_sitelinks_demonym_and_infobox_honours(self):
        # 19 Ara canlı doğrulamada bulunan durumlar: Real Madrid (B takımıyla eşitlik), Toronto ("Canadian"), NBA başarıları.
        self.assertEqual(self.r["realMadrid"], {"ok": True, "qid": "Q120"})
        self.assertIsNone(self.r["realMadridB"])
        self.assertEqual(self.r["maccabi"], "Q130")
        t = self.r["toronto"]
        self.assertEqual((t["ok"], t["qid"]), (True, "Q140"))
        self.assertEqual(t["honours"][0], ["Şampiyonluk", 1, "2019"])
        self.assertEqual(t["honours"][2][1], 7)


@unittest.skipUnless(shutil.which("node"), "node gerekli")
class BasketballAndSearchUiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r = node_json("basketball_ui.js", HTML)

    def test_both_widths(self):
        for w in ("w360", "w430"):
            r = self.r[w]
            self.assertEqual(r["errors"], [], w)
            self.assertEqual(r["teamKind"], "bbteam")
            self.assertIn("slug=galatasaray-sk", r["teamCall"])
            self.assertIn("Salon Sinan Erdem Dome", r["teamBio"])
            self.assertEqual(r["honours"][0].split(" 1968")[0], "Turkish Super League 5")
            self.assertEqual(r["playerKind"], "bbplayer")
            self.assertIn("teamQid=Q100", r["playerCall"])
            self.assertTrue(r["verified"])
            self.assertEqual(r["matchKind"], "bbmatch")
            self.assertEqual(r["quarters"], ["", "1. P", "2. P", "3. P", "4. P", "T"])
            self.assertEqual(r["qRow"][1:], ["22", "18", "14", "26", "80"])
            self.assertIn("bulunamadı", r["unmatchedMsg"])
            for k in ("teamOverflow", "squadOverflow", "matchOverflow", "pageOverflow"):
                self.assertFalse(r[k], (w, k))

    def test_search_all_basketball_and_recent(self):
        r = self.r["w360"]
        self.assertEqual(r["defaultType"], "all")
        self.assertTrue(r["chipsOneRow"])
        self.assertEqual(r["allSections"], ["FUTBOLCULAR", "TAKIMLAR"])
        # Madde 3 (21 Ara): yeni kart düzeni (baş harf, ad, tür etiketi, takım, ülke · doğum yılı).
        self.assertEqual(r["bbRows"], ["JS John Smith Basketbolcu Galatasaray Basketbol ABD · 1995 doğumlu"])
        self.assertEqual(r["searchCall"], "/bb-player?qid=Q200")
        self.assertEqual(r["recent"], ["John Smith Basketbolcu"])
        self.assertTrue(r["recentCleared"])


class ApiFootballUsageTests(unittest.TestCase):
    """Madde 31: sakatlık dışı API-Football kullanımları azaltıldı (kaynak düzeyi denetim)."""

    @classmethod
    def setUpClass(cls):
        cls.src = WORKER.read_text(encoding="utf-8")

    def test_floor_and_season_memo(self):
        self.assertIn("AF_OTHER_FLOOR = 60", self.src)
        self.assertIn('if (AF_NOSEASON.years.has(season)) throw', self.src)
        self.assertIn('monRecord("af:" + category', self.src)

    def test_non_injury_calls_never_reach_network(self):
        start = self.src.index("async function apiFootballJSON(")
        body = self.src[start:start + 4000]
        guard = body.index('if (category !== "injury") throw')
        self.assertLess(guard, body.index("await fetch(url"))
        self.assertIn("policy: true", body)

    def test_search_does_not_call_api_football(self):
        start = self.src.index("async function searchAll(env, term, type, fast = false, opts = {}) {")
        body = self.src[start:start + 7500]
        self.assertNotIn("apiFootballPlayerSearch(env, term)", body)
        self.assertNotIn("apiFootballTeamSearch(env, term)", body)
        self.assertNotIn("apiFootballLeagueSearch(env, term)", body)
        # 20 Ara: teknik direktör araması da API-Football'u hiç çağırmaz (yalnız sakatlık verisi).
        self.assertNotIn("apiFootballCoachSearch(env, term)", body)

    def test_league_mode_falls_back_on_turkish_season_error(self):
        self.assertIn("e.seasonBlocked || /date|league|season|sezon|parameter/i", self.src)



class ScreenAuditDay1FixTests(unittest.TestCase):
    """Ekran denetimi (19 Ara): ana sayfa dedupe hızı, gün önbelleği, bugünün fikstür TTL'i, hakem istatistiği, arama önbelleği."""

    @classmethod
    def setUpClass(cls):
        cls.html = HTML.read_text(encoding="utf-8")
        cls.src = WORKER.read_text(encoding="utf-8")

    def test_dedupe_identical_and_fast_on_real_day(self):
        r = node_json("dedupe_perf.js", HTML)
        self.assertEqual(r["errors"], [])
        self.assertEqual((r["input"], r["out"]), (652, 560))
        self.assertTrue(r["identical"])
        self.assertTrue(r["stable"])
        self.assertEqual(r["pairDiff"], 0)
        # Önce ~800 ms (aynı makinede referans); bellekli sürüm referansın en az 4 katı hızlı olmalı.
        self.assertLess(r["fastMs"] * 4, r["refMs"])

    def test_day_cache_kept_in_memory_even_if_storage_full(self):
        start = self.html.index("const writeFixtureDayCache=(day,rows,whole)=>{")
        body = self.html[start:start + 700]
        self.assertIn("fixtureDayCache()[day]={savedAt:Date.now(),rows,", body)
        self.assertNotIn("localStorage.setItem", body)
        self.assertIn("(b[0]===today)-(a[0]===today)", self.html)

    def test_today_ttl_follows_content(self):
        js = textwrap.dedent("""
        const fixturesListTtl = %s;
        const now = Date.now(), m = (s, dt) => ({ fixture: { status: { short: s }, date: new Date(now + dt).toISOString() } });
        console.log(JSON.stringify({
          live: fixturesListTtl([m("2H", -3600e3), m("NS", 7200e3)], "T", "T", false),
          done: fixturesListTtl([m("FT", -9000e3)], "T", "T", false),
          soon: fixturesListTtl([m("NS", 120e3)], "T", "T", false),
          later: fixturesListTtl([m("NS", 5 * 3600e3)], "T", "T", false),
          late: fixturesListTtl([m("NS", -60e3)], "T", "T", false),
          incomplete: fixturesListTtl([m("FT", -9000e3)], "T", "T", true)
        }));
        """) % extract_function(self.src, "fixturesListTtl")
        r = json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True).stdout)
        self.assertEqual(r["live"], 7)
        self.assertEqual(r["done"], 600)
        self.assertTrue(100 <= r["soon"] <= 120)
        self.assertEqual(r["later"], 300)
        self.assertEqual(r["late"], 15)
        self.assertEqual(r["incomplete"], 20)

    def test_referee_stats_never_asks_api_football(self):
        # 23 Ara (madde 22): istatistik kendi maç kayıtlarımızdan gelir (test_dec23_referees.py); API-Football'a giden eski yol silindi
        self.assertNotIn("apiFootballRefereeStats", self.src)
        self.assertNotIn("ücretsiz ve izinli bir kaynak yok; bu veri", self.src)
        start = self.src.index('p === "/referee-stats"')
        self.assertIn("refereeStats(env,", self.src[start:start + 1400])

    def test_shared_cache_policy(self):
        js = textwrap.dedent("""
        %s
        %s
        %s
        const q = s => new URLSearchParams(s);
        const out = {
          miss: sharedCacheControl({ state: "MISS", left: 7000 }, q("date=x")),
          hit: sharedCacheControl({ state: "HIT", left: 3400 }, q("")),
          capped: sharedCacheControl({ state: "MISS", left: 99999e3 }, q("")),
          stale: sharedCacheControl({ state: "STALE", left: 5000 }, q("")),
          swr: sharedCacheControl({ state: "DB-STALE-SWR", left: 5000 }, q("")),
          noLeft: sharedCacheControl({ state: "HIT" }, q("")),
          tiny: sharedCacheControl({ state: "HIT", left: 400 }, q("")),
          debug: sharedCacheControl({ state: "MISS", left: 9000 }, q("debug=1")),
          refresh: sharedCacheControl({ state: "MISS", left: 9000 }, q("refresh=1")),
        };
        const a = withCachePolicy(new Response("x", { status: 404 }));
        const b = withCachePolicy(new Response("x", { headers: { "Cache-Control": "public, max-age=60" } }));
        const priv = withCachePolicy(new Response("x", { headers: { "Cache-Control": "public, max-age=600", "Cloudflare-CDN-Cache-Control": "public, max-age=600" } }), new Request("https://x/ig-embed-check", { headers: { "x-skorhane-ingest": "t" } }));
        out.plain = a.headers.get("Cache-Control"); out.kept = b.headers.get("Cache-Control");
        out.priv = priv.headers.get("Cache-Control"); out.privCdn = priv.headers.get("Cloudflare-CDN-Cache-Control");
        console.log(JSON.stringify(out));
        """) % ("const SHARED_CACHE_MAX = 21600; const PRIVATE_REQUEST_HEADERS = [\"x-skorhane-ingest\", \"x-admin-token\", \"authorization\", \"cookie\"];", extract_function(self.src, "sharedCacheControl"), extract_function(self.src, "withCachePolicy"))
        r = json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True).stdout)
        self.assertEqual(r["miss"], "public, max-age=7")
        self.assertEqual(r["hit"], "public, max-age=3")
        self.assertEqual(r["capped"], "public, max-age=21600")
        self.assertIsNone(r["privCdn"])
        for k in ("stale", "swr", "noLeft", "tiny", "debug", "refresh", "plain", "priv"):
            self.assertEqual(r[k], "no-store", k)
        self.assertEqual(r["kept"], "public, max-age=60")

    def test_every_worker_response_gets_explicit_cache_control(self):
        # Workers Caching açıkken başlıksız 200 yanıtları 2 saat saklanırdı: her yol açık Cache-Control almalı.
        self.assertIn('"cache": { "enabled": true }', (ROOT / "wrangler.jsonc").read_text(encoding="utf-8"))
        self.assertIn("let response = withCachePolicy(await WORKER_DEF.routeFetch(request, env, executionCtx), request);", self.src)
        self.assertNotIn('return json(res.body, 200, { "X-Cache": res.state });', self.src)
        # 7.: web sitesinin iç çağrı yakalaması (SITE_INTERNAL) aynı paylaşılan önbellek süresini sayfaya taşır.
        self.assertEqual(self.src.count('"Cache-Control": sharedCacheControl(res, q)'), 7)  # 22 Ara: Wikipedia/OpenLigaDB maçı eklendi; 21 Ara: SportScore futbol maç yolu (s:) kaldırıldı
        self.assertIn('if (SITE_INTERNAL.has(request)) { SITE_INTERNAL.set(request, res); return new Response(null', self.src)
        self.assertNotIn("no-cache, no-transform", self.src)  # canlı akış (SSE) önbelleğe girmemeli
        self.assertNotIn("cachedEdge", self.src)  # Cache API workers.dev'de etkisiz
        js = textwrap.dedent("""
        const m = await import(%s);
        const w = m.default, env = {};
        const ctx = { waitUntil() {}, passThroughOnException() {} };
        const res = {};
        for (const [k, u, method] of [["version", "https://x/version", "GET"], ["unknown", "https://x/__nope", "GET"], ["options", "https://x/fixtures", "OPTIONS"], ["badDate", "https://x/fixtures?date=bad", "GET"]]) {
          const r = await w.fetch(new Request(u, { method }), env, ctx);
          res[k] = [r.status, r.headers.get("Cache-Control")];
        }
        console.log(JSON.stringify(res));
        """) % json.dumps((Path(self.tmp) / "w.mjs").as_uri())
        r = json.loads(subprocess.run(["node", "--input-type=module", "-e", js], capture_output=True, text=True, check=True, timeout=60).stdout)
        self.assertEqual(r["version"], [200, "no-store"])
        self.assertEqual(r["unknown"], [404, "no-store"])
        self.assertEqual(r["options"][1], "no-store")
        self.assertEqual(r["badDate"], [400, "no-store"])

    def setUp(self):
        import tempfile
        self.tmp = tempfile.mkdtemp()
        shutil.copy(WORKER, Path(self.tmp) / "w.mjs")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)


class HomeRenderSpeedTests(unittest.TestCase):
    """Ana sayfa sekme değişimi (19 Ara): lig bilgisi çağrı başına bir kez; ilk ekran hemen, kalanı parça parça."""

    def test_chunked_home_list_equals_full_render(self):
        r = node_json("home_render_equiv.js", HTML)
        self.assertEqual(r["errors"], [])
        tabs = r["tabs"]
        self.assertEqual(tabs["all"]["rows"], 560)
        for name, t in tabs.items():
            self.assertTrue(t["orderSame"], name)      # eski sıralama koduyla aynı lig sırası
            self.assertTrue(t["syncSame"], name)       # parça parça eklenen son hâl == tek seferde yazılan
            self.assertTrue(t["cancelled"], name)      # araya giren yazım eski parçaları iptal eder
            self.assertEqual(t["domSections"], t["sections"], name)
            if t["rows"] > 60:
                self.assertTrue(t["busy"], name)
                self.assertLessEqual(t["firstRows"], 60, name)
        # 19 Ara eski HTML'e yalnız yıldızların role/tabindex/aria-pressed öznitelikleri eklenerek aynı veride üretilen liste
        # ile birebir aynı (hash). Sıralama ve satır içeriği değişmedi.
        # Madde 9 (20 Ara): yalnız başlamamış 123 satırın skor hücresi değişti ("- -" yerine Türkiye saatiyle başlama zamanı,
        # aria-label "Başlama: Bugün 20:00"); biten maç listesi ("done") birebir aynı kaldı.
        # Madde 6 (21 Ara): 144 lig bölümünün 143'ü birebir aynı; yalnız tur.2 bölümü "1. Lig" yerine "TFF 1. Lig · Türkiye" adıyla
        # Süper Lig'in hemen altına geçti (eski hash'ler: all 6da4b604ce63382a, done e02ef61163e39d9b).
        # Ayrıca ülkesi yazılmamış gre.1 maçları (PAOK, Volos…) Türkiye Süper Lig'den çıkıp Yunanistan Süper Lig grubuna geçti.
        # Madde 1 (22 Ara): bölüm bölüm karşılaştırıldı; maç satırları aynı. 19 lig başlığında marka adı yarım çevrilmiyor ("Ligi One" → "League
        # One"), ikiye bölünmüş J1 League tek bölüm oldu (144 → 143) ve 4 başlıktan ölü amblem adresi (404) kalktı.
        self.assertEqual((tabs["all"]["sections"], tabs["all"]["hash"]), (143, "5362894d67746953"))
        self.assertEqual(tabs["done"]["hash"], "81986a1275153189")

    def test_event_photos_no_per_player_storm_when_team_map_fails(self):
        r = node_json("event_photo_fallback.js", HTML)
        self.assertEqual(r["errors"], [])
        self.assertEqual(r["first"], {"perPlayer": 0, "teamMaps": 2, "mapsReset": True})
        self.assertEqual(r["second"]["perPlayer"], 0)
        self.assertEqual(r["second"]["teamMaps"], 2)
        self.assertEqual(r["second"]["photos"], ["https://img.example/enis.png", "https://img.example/halil.png"])

    def test_home_tabs_keyboard_and_roles(self):
        r = node_json("a11y_tabs.js", HTML)
        self.assertEqual(r["errors"], [])
        b = r["before"]
        self.assertEqual(b["tablist"], "tablist")
        self.assertEqual(b["tabs"][0], ["all", "tab", "true", "0"])
        self.assertTrue(all(t[1] == "tab" and t[3] == "-1" for t in b["tabs"][1:]))
        self.assertEqual(b["favLabel"], "Favoriler")
        self.assertEqual(b["dates"], "tablist|1")
        self.assertEqual(b["star"], ["button", "0", "false"])
        self.assertEqual(b["lgstar"], ["button", "0"])
        self.assertEqual(r["focused"], "live")                      # → ok tuşu sonraki sekmeye odaklar
        self.assertEqual(r["after"], {"tab": "live", "selected": ["live"]})  # Enter sekmeyi açar

    def test_status_time_uses_single_formatter(self):
        html = HTML.read_text(encoding="utf-8")
        self.assertIn("const TR_HM_FMT=new Intl.DateTimeFormat('tr-TR',{timeZone:TR_TZ,hour:'2-digit',minute:'2-digit'});", html)
        start = html.index("function statusCell(m){")
        self.assertNotIn("toLocaleTimeString", html[start:start + 2000])
        self.assertEqual(html.count("$('#list').innerHTML="), 0)  # her yazım homeListReset() üzerinden


class FixturePartRecoveryTests(unittest.TestCase):
    """ESPN 403 (19 Ara): hata veren ligler parçanın son TAM kalıcı kopyasından tamamlanır; diğer liglere dokunulmaz."""

    @classmethod
    def setUpClass(cls):
        cls.src = WORKER.read_text(encoding="utf-8")

    def run_js(self, body):
        js = textwrap.dedent("""
        const istDay = (iso) => new Date(Date.parse(iso) + 3 * 3600e3).toISOString().slice(0, 10);
        const SB_LIVE = ["1H","2H","HT","ET","BT","P","LIVE","INT","SUSP"];
        %s
        %s
        %s
        """) % (extract_function(self.src, "markListStale"), extract_function(self.src, "recoverFailedLeagues"), body)
        return json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True).stdout)

    def test_recovery_rules(self):
        r = self.run_js("""
        const row = (code, st, id) => ({ fixture: { id, date: "2026-12-18T17:00:00Z", status: { short: st } }, league: { code } });
        const fresh = [row("tur.1", "FT", "a")]; fresh.failedLeagues = 2; fresh.failedCodes = ["ger.2", "fra.2"];
        const prevOk = { body: { incomplete: false, response: [row("tur.1", "FT", "a-old"), row("ger.2", "FT", "g"), row("fra.2", "NS", "f"), row("ita.2", "FT", "i")] }, updatedAt: Date.parse("2026-12-18T21:00:00Z") };
        const a = recoverFailedLeagues(fresh, prevOk, "2026-12-18", "2026-12-19");
        const prevBad = { body: { incomplete: true, response: prevOk.body.response } };
        const b = recoverFailedLeagues(fresh, prevBad, "2026-12-18", "2026-12-19");
        const none = [row("tur.1", "FT", "a")]; none.failedLeagues = 0; none.failedCodes = [];
        const c = recoverFailedLeagues(none, prevOk, "2026-12-18", "2026-12-19");
        console.log(JSON.stringify({
          a: { ids: a.list.map(m => m.fixture.id), failed: a.failed, recovered: a.recovered, stale: a.list.map(m => !!m.fixture.dataStale), since: a.list[2].fixture.staleSince },
          b: { ids: b.list.map(m => m.fixture.id), failed: b.failed, recovered: b.recovered },
          c: { ids: c.list.map(m => m.fixture.id), recovered: c.recovered }
        }));
        """)
        # yalnız hata veren ligler (ger.2, fra.2) eski kopyadan gelir; tur.1 yeni veriden, ita.2 hiç eklenmez
        self.assertEqual(r["a"]["ids"], ["a", "g", "f"])
        self.assertEqual((r["a"]["failed"], r["a"]["recovered"]), (0, 2))
        self.assertEqual(r["a"]["stale"], [False, False, True])          # başlamamış satır "güncelleniyor"
        self.assertEqual(r["a"]["since"], "2026-12-18T21:00:00.000Z")    # gerçek kopya zamanı
        self.assertEqual(r["b"], {"ids": ["a"], "failed": 2, "recovered": 0})  # eksik kopya yedek sayılmaz
        self.assertEqual(r["c"], {"ids": ["a"], "recovered": 0})

    def test_wiring(self):
        self.assertIn("keepGood(stored, await producer(stored))", self.src)
        self.assertIn("failedLeagues++; failedCodes.push(code);", self.src)
        self.assertIn("const rec = recoverFailedLeagues(raw, prevStored, date, todayTR);", self.src)
        self.assertIn('return { body: stored.body, state: "DB-HIT", left: stored.remainingMs };', self.src)


class SportScoreGuardTests(unittest.TestCase):
    """19 Ara: SportScore günlük sayacı sınıra yaklaşınca 30 sn'de bir yeniden okunur (paralel isolate aşımı)."""

    def test_refresh_cadence_near_cap(self):
        src = WORKER.read_text(encoding="utf-8")
        js = textwrap.dedent("""
        const SS_CAP = { football: 8300, basketball: 7300 };
        const SS_Q = { day: "", base: 0, local: 0, at: 0 };
const quotaViaHub = () => false, QUOTA = { base: {}, local: {} };
        let dbTotal = 1000, reads = 0, now = Date.parse("2026-12-19T12:00:00Z");
        Date.now = () => now;
        const profileDbRows = async () => { reads++; return [{ ok: dbTotal, fail: 0 }]; };
        %s
        (async () => {
          const out = [];
          await ssDailyUsed({}); now += 60e3; await ssDailyUsed({}); out.push(reads);     // uzakta: 5 dk dolmadan okunmaz
          now += 250e3; await ssDailyUsed({}); out.push(reads);                          // 5 dk doldu → okur
          dbTotal = 7000; now += 301e3; await ssDailyUsed({}); now += 31e3;
          const used = await ssDailyUsed({}); out.push(reads, used);                      // yakında: 30 sn'de bir okur
          console.log(JSON.stringify(out));
        })();
        """) % ("async " + extract_function(src, "ssDailyUsed"))
        r = json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True).stdout)
        self.assertEqual(r, [1, 2, 4, 7000])


if __name__ == "__main__":
    unittest.main()


class AltOddsAndMediaWorkerTests(unittest.TestCase):
    """Madde 36-37, 40-45: yedek oran sağlayıcıları ve doğrulanmış medya kanalları (ağ sahte)."""

    @classmethod
    def setUpClass(cls):
        cls.r = node_json("alt_odds_media.mjs", WORKER, playwright=False)

    def test_dino_markets_maps_turkish_markets_and_hides_paused_and_half_lines(self):
        g = self.r["gs"]
        self.assertTrue(g["ok"])
        self.assertEqual((g["provider"], g["source"]), ("dino.markets", "international"))
        self.assertEqual(g["names"], ["Maç Sonucu (1-X-2)", "Toplam Gol Alt/Üst 2.5", "Karşılıklı Gol (KG Var/Yok)", "Handikap (Asya)"])
        self.assertEqual(g["outs"][0], "1/X/2")
        self.assertTrue(g["note"])

    def test_reversed_request_swaps_sides(self):
        self.assertEqual(self.r["reversed"], ["1=4.5", "X=3.6", "2=1.8"])

    def test_one_shared_call_per_league_day_and_key_not_in_url(self):
        self.assertEqual(self.r["dinoCalls"], 1)
        self.assertIn("league=turkey_super_league", self.r["dinoUrl"])
        self.assertFalse(self.r["keyInUrl"])
        self.assertEqual(self.r["kvMonth"], "40")  # sağlayıcının x-requests-used başlığıyla eşitlendi

    def test_unmatched_or_unknown_league_returns_no_fake_odds(self):
        self.assertFalse(self.r["noMatch"]["available"])
        self.assertIsNone(self.r["unknownLeague"])
        self.assertIsNone(self.r["noKeys"])

    def test_monthly_safety_limit_blocks_before_fetch_with_retry_time(self):
        q = self.r["quota"]
        self.assertTrue(q["quota"])
        self.assertEqual(q["fetched"], 0)
        self.assertTrue(q["retryAt"].endswith("-01T00:00:00.000Z"))

    def test_the_odds_api_is_used_when_dino_quota_is_full(self):
        fb = self.r["fallback"]
        self.assertTrue(fb["ok"])
        self.assertEqual(fb["provider"], "The Odds API")
        self.assertEqual(fb["tried"], [["dino.markets", True, True]])
        self.assertIn("regions=eu", fb["toaUrl"])
        self.assertIn("markets=h2h%2Ctotals%2Cspreads", fb["toaUrl"])
        self.assertEqual(self.r["toaKv"], "3")

    def test_media_uses_verified_tff_channels_and_optional_embed_check(self):
        self.assertEqual(self.r["media"]["channels"], ["UC8W51NTJvusqK0_BBVxqe8g"])
        self.assertEqual(self.r["media"]["emb"], [None, None])
        self.assertEqual(self.r["mediaKey"]["channels"], ["UCdenZo5WJsoVvP1YwRTcOKQ"])
        self.assertEqual(self.r["mediaKey"]["emb"], [True, False])
        self.assertEqual(self.r["mediaKey"]["ytCalls"], 1)
        self.assertEqual(self.r["mediaKey"]["ytKv"], "1")
        self.assertEqual(self.r["media2"], {"via": "organizer", "channels": ["UCVoNfzLtczc_TV8-xKjcmKg"]})


class AltOddsAndMediaUiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r = node_json("odds_media_ui.js", HTML)

    def test_odds_picker_and_team_media_at_360_and_430(self):
        for key in ("w360", "w430"):
            r = self.r[key]
            self.assertEqual(r["errors"], [])
            self.assertIn("&code=tur.1", r["oddsCall"])
            self.assertEqual(r["tabs"], ["Tümü", "Maç Sonucu", "Gol", "Handikap"])
            self.assertIn("Kaynak: dino.markets", r["source"])
            self.assertIn("İddaa'dan değil", r["source"])
            self.assertEqual(r["handicapMarkets"], ["Handikap (Asya)"])
            self.assertFalse(r["oddsShown"])
            self.assertFalse(r["pickerOverflow"])
            self.assertEqual(r["quota"], {"title": True, "retry": True, "tried": True})
            self.assertEqual(r["teamTabs"][-2:], ["Medya", "Özetler"])
            self.assertEqual(r["mediaCall"], "/media?team=Galatasaray&code=tur.1")
            self.assertEqual(r["videoButtons"], 1)
            self.assertEqual(r["ytLink"], "https://www.youtube.com/watch?v=BBBBBBBBBBB")
            self.assertFalse(r["teamOverflow"])
            self.assertEqual(r["modal"], {"iframe": True, "full": True, "open": True})


class FifaFullRankingTests(unittest.TestCase):
    """Madde 27: tam FIFA sıralaması (Wikipedia veri modülü) ve millî takım profiliyle aynı tarih."""

    @classmethod
    def setUpClass(cls):
        cls.r = node_json("fifa_module.mjs", WORKER, playwright=False)
        cls.ui = node_json("odds_media_ui.js", HTML)

    def test_module_parse_full_list_dates_and_codes(self):
        f = self.r["full"]
        self.assertTrue(f["ok"])
        self.assertEqual(f["count"], 180)
        self.assertEqual((f["asOf"], f["previous"], f["next"]), ("25 November 2026", "7 October 2026", "31 March 2027"))
        self.assertTrue(f["trend"])
        self.assertEqual(f["top"][2], [3, "Türkiye", -2, 1997, "TUR"])
        self.assertEqual(self.r["calls"], 1)

    def test_rank_lookup_by_alias_and_unknown(self):
        self.assertEqual((self.r["tr"]["rank"], self.r["tr"]["asOf"]), (3, "25 November 2026"))
        self.assertEqual(self.r["us"]["rank"], 4)
        self.assertEqual(self.r["civ"]["rank"], 5)
        self.assertIsNone(self.r["none"])

    def test_inconsistent_movement_hides_trend_and_short_module_fails(self):
        self.assertEqual(self.r["badTrend"], {"trend": False, "changes": [None]})
        self.assertTrue(self.r["short"].startswith("FIFA modülü beklenen"))

    def test_ranking_screen_and_profile_share_date(self):
        for key in ("w360", "w430"):
            r = self.ui[key]
            self.assertEqual(r["fifaRows"], 211)
            self.assertEqual(r["fifaMeta"], "FIFA sıralaması · 25 Kasım 2026 itibarıyla · 211 takım")
            self.assertIn("▼2", r["trRow"])
            self.assertEqual(r["usRow"], "16 ABD ▲1 1.984,00")
            self.assertIn("Fildişi Sahili", r["civRow"])
            self.assertIn("7 Ekim 2026 sıralamasına göre", r["fifaNote"])
            self.assertFalse(r["fifaOverflow"])
            self.assertEqual(r["ntCall"], "/national-team?name=Turkey")
            self.assertEqual(r["ntCurrent"], "Güncel FIFA sırası 33. (25 Kasım 2026 itibarıyla, 1.556,22 puan)")


@unittest.skipUnless(shutil.which("node"), "node gerekli")
class InfoboxCareerAndProfileTimingTests(unittest.TestCase):
    """Madde 32 (Wikipedia bilgi kutusu kulüp kariyeri) ve Madde 13 (millî takım arşivi tek okuma, Server-Timing)."""

    @classmethod
    def setUpClass(cls):
        cls.r = node_json("infobox_career.mjs", WORKER, playwright=False)

    def test_real_infobox_rows_with_loans_and_open_spell(self):
        c = self.r["career"]
        self.assertEqual([(x["team"], x["years"], x["loan"], x["apps"], x["goals"]) for x in c], [
            ("Trabzonspor", "2015–2019", False, 87, 20), ("Lille", "2019–2024", False, 96, 15),
            ("CSKA Moscow", "2022", True, 10, 8), ("Trabzonspor", "2022–2023", True, 13, 3),
            ("Olympiacos", "2024–", False, 21, 2)])
        self.assertEqual((c[4]["from"], c[4]["to"]), ("2024", ""))
        self.assertEqual(self.r["none"], [])

    def test_national_archive_read_once_and_edge_hit_skips_r2(self):
        self.assertEqual(self.r["first"], {"checked": True, "national": None, "r2": 1})
        self.assertEqual(self.r["second"], {"same": True, "r2": 1})
        self.assertEqual(self.r["edge"]["r2"], 0)
        self.assertEqual(self.r["edge"]["cache"], "HIT")
        self.assertIn("edge;dur=", self.r["edge"]["timing"])
        self.assertIn("national;dur=", self.r["edge"]["timing"])


@unittest.skipUnless(shutil.which("node"), "node gerekli")
class TransferCareerUiTests(unittest.TestCase):
    def test_missing_fee_wiki_year_and_club_career_at_360(self):
        r = node_json("transfer_career_ui.js", HTML)
        self.assertEqual(r["errors"], [])
        # Tarihsiz satırın yılı, maddede o kulübe aynı türde tek geçiş varsa oradan gelir (Trabzonspor'a tek kiralık: 2022).
        self.assertEqual(r["transfers"], ["2024 Olympiakos Lille kulübünden Bedel bilinmiyor", "2022 Trabzonspor Lille kulübünden Kiralık",
                                          "2019 1 Tem Lille Trabzonspor kulübünden Bonservis 16,5 mn €"])
        self.assertEqual(r["titles"], ["Transferler"])
        self.assertEqual(r["more"], ["Kulüp kariyerini göster"])
        self.assertEqual(r["tab"], "kariyer")
        self.assertEqual(r["career"], ["Olympiakos 2024’ten beri 21 2", "Trabzonspor 2022–2023 · Kiralık 13 3", "CSKA Moskova 2022 · Kiralık 10 8",
                                       "Lille 2019–2024 96 15", "Trabzonspor 2015–2019 87 20"])
        self.assertTrue(r["source"])
        self.assertEqual(r["calls"], 1)
        self.assertFalse(r["overflow"] or r["overflow2"])


@unittest.skipUnless(shutil.which("node"), "node gerekli")
class LeagueArchiveScanFixTests(unittest.TestCase):
    """Madde 25: 77 lig taramasında bulunan sorunların düzeltmeleri (boş lig, takvim yılı kayması, ad farkı, çelişki)."""

    @classmethod
    def setUpClass(cls):
        cls.r = node_json("league_history_fix.mjs", WORKER, playwright=False)

    def test_calendar_league_shift_applied_only_with_evidence(self):
        b = self.r["bra"]
        self.assertEqual(b["shift"], 1)
        self.assertEqual(b["rows"][:5], [
            [2025, "2025", "CR Flamengo", "Transfermarkt", None], [2024, "2024", "Botafogo de Futebol e Regatas", "Transfermarkt", None],
            [2023, "2023", "Sociedade Esportiva Palmeiras", "Transfermarkt", None], [2022, "2022", "Sociedade Esportiva Palmeiras", "Transfermarkt", None],
            [2021, "2021", "Clube Atlético Mineiro", "Transfermarkt", None]])
        # Wikidata ile eklenen eski sezonlar Transfermarkt kimliğiyle aynı ada bağlanır (iki ayrı kulüp gibi sayılmaz)
        self.assertEqual(b["rows"][5:], [[2020, "2020", "CR Flamengo", "Wikidata", None], [2019, "2019", "CR Flamengo", "Wikidata", None]])
        self.assertEqual(b["conflicts"], 0)
        self.assertEqual(self.r["aut"]["shift"], 0)

    def test_conflict_marked_not_overwritten_and_label_year(self):
        a = self.r["aut"]
        self.assertEqual(a["conflicts"], 1)
        self.assertEqual(a["rows"][0], [2013, "2013/14", "Red Bull Salzburg", "Transfermarkt", "SK Rapid Wien"])
        self.assertEqual(a["rows"][1], [2012, "2012/13", "Austria Vienna", "Transfermarkt", None])
        self.assertEqual(a["rows"][2], [1989, "1989/90", "FC Tirol Innsbruck", "Wikidata", None])

    def test_wikidata_first_with_retry_fills_empty_league(self):
        k = self.r["kor"]
        self.assertEqual(k["err"], "")
        self.assertEqual([x[2] for x in k["rows"]], ["Ulsan HD FC"] * 3)
        self.assertEqual(self.r["wdqsCalls"], 4)

    def test_espn_loop_stays_within_free_plan_subrequest_budget(self):
        # Önceden ESPN'de sezonu olmayan ligde 34 yıl × 3 deneme = 102 alt istek yapılıyordu (canlı ölçüm kor.1: 106).
        self.assertLessEqual(self.r["espnBra"], 36)
        self.assertLessEqual(self.r["espnKor"], 36)
        self.assertGreater(self.r["espnKor"], 0)

    def test_table_leader_is_not_the_champion_where_a_final_decides(self):
        # 23 Ara: Uruguay'da yıllık tablonun lideri şampiyon diye yazılıyordu (2020'de Nacional yerine Liverpool)
        uru, jpn = self.r["table"]
        self.assertEqual(uru, [])
        self.assertEqual(jpn, [[y, "Birinci jpn", "ESPN"] for y in (2025, 2024, 2023)])

    def test_sparql_timeout_falls_back_to_wikidata_api(self):
        i = self.r["isl"]
        self.assertEqual(i["err"], "")
        self.assertEqual(i["rows"], [[2024, "2024", "Breiðablik", "Wikidata", None], [2023, "2023", "Víkingur Reykjavík", "Wikidata", None]])
        self.assertLessEqual(self.r["apiCalls"], 8)

    def test_name_variants_are_not_conflicts(self):
        self.assertEqual(self.r["names"], [True, True, True, True, False, False, True, True])

    def test_same_club_by_transfermarkt_id_is_not_conflict(self):
        g = self.r["ger"]
        self.assertTrue(self.r["sparqlSelectsTm"])
        self.assertEqual(g["conflicts"], 1)
        conflicts = [row for row in g["rows"] if row[4]]
        self.assertEqual(conflicts, [[2021, "2021/22", "FC Bayern Munich", "Transfermarkt", "Borussia Dortmund"]])

    def test_conflict_note_and_calendar_label_at_360(self):
        r = node_json("league_history_ui.js", HTML)
        self.assertEqual(r["errors"], [])
        self.assertEqual(r["notes"], ["Kaynaklar farklı: Transfermarkt “Red Bull Salzburg”, Wikidata “SK Rapid Wien” gösteriyor."])
        self.assertEqual(r["headers"], ["2013/14", "2012/13"])
        self.assertEqual(r["braHeaders"], ["2025", "2024"])
        self.assertFalse(r["overflow"])


@unittest.skipUnless(shutil.which("node"), "node gerekli")
class OddsMarketNamesLiveSampleTests(unittest.TestCase):
    """Madde 43: canlı OddsPapi yanıtında yarım çevrilen pazar adları ve oyuncu/takım 'ilk gol' karışıklığı."""

    def test_names(self):
        r = node_json("odds_market_names.mjs", WORKER, playwright=False)
        self.assertEqual(r["Anytime Goal Scorer"], "Oyuncu Gol Atar")
        self.assertEqual(r["First Goal Scorer"], "İlk Golü Atan Oyuncu")
        self.assertEqual(r["First Goal"], "İlk Golü Atan Takım")
        self.assertEqual(r["Bookings - 1X2"], "En Çok Kart (1-X-2)")
        self.assertEqual(r["Bookings - Over Under Full Time"], "Toplam Kart Alt / Üst")
        self.assertEqual(r["Corners - 1X2"], "En Çok Korner (1-X-2)")
        self.assertEqual(r["Corners - Over Under Team 1"], "Ev Sahibi Korner Alt / Üst")
        self.assertEqual(r["Corners - Over Under Full Time"], "Toplam Korner Alt / Üst")
        self.assertEqual(r["Shots - Over Under Team 1"], "Ev Sahibi Şut Alt / Üst")
        self.assertEqual(r["Team 2 To Win Both Halves"], "Deplasman İki Yarıyı da Kazanır")
        self.assertEqual(r["Full Time Result"], "Maç Sonucu (1-X-2)")
        self.assertEqual(r["Player Cards"], "Oyuncu Kart Görür")
        for v in r.values():
            self.assertNotRegex(v, r"Scorer|Bookings|Team [12]|Highest|Either|Both Halves")

    def test_national_team_cache_version_bumped_for_fifa_field(self):
        src = WORKER.read_text(encoding="utf-8")
        self.assertIn('"national-team:v5:"', src)
        self.assertNotIn('"national-team:v3:"', src)


@unittest.skipUnless(shutil.which("node"), "node gerekli")
class OddsPapiAccountNestedTests(unittest.TestCase):
    def test_counter_read_from_subscription_and_no_secret_names(self):
        r = node_json("oddspapi_account.mjs", WORKER, playwright=False)
        self.assertEqual((r["used"], r["providerCount"], r["kvMonth"]), (37, 37, ["37"]))
        self.assertIn("subscriptions.requests_used", r["fields"])
        self.assertNotIn("subscriptions.api_key", r["fields"])
        self.assertNotIn("subscriptions.subscription_id", r["fields"])
        self.assertFalse(r["keyInFields"])


@unittest.skipUnless(shutil.which("node"), "node gerekli")
class NationalTeamAmbiguityTests(unittest.TestCase):
    """Madde 28: 'history of …' maddeleri ve yıl kadroları A millî takım sanılmaz; kanonik başlık seçilir."""

    def test_brazil_resolves_to_senior_team(self):
        r = node_json("national_team_ambiguity.mjs", WORKER, playwright=False)
        self.assertEqual(r["brazil"], {"ok": True, "qid": "Q1", "msg": ""})
        self.assertEqual(r["twoReal"], {"ok": True, "qid": "Q1"})


@unittest.skipUnless(shutil.which("node"), "node gerekli")
class SearchSpeedTests(unittest.TestCase):
    """19 Ara: /search hızlı geçişi yavaş sağlayıcıyı beklemez; eksik sonuç kısa paylaşılır; R2 arşivi eşleşir."""

    @classmethod
    def setUpClass(cls):
        cls.r = node_json("search_speed.mjs", WORKER, playwright=False)

    def test_all_returns_before_slow_provider_and_marks_partial(self):
        self.assertLess(self.r["allMs"], 1300)
        self.assertTrue(self.r["allPartial"])
        self.assertEqual(self.r["allCC"], "public, max-age=60")
        self.assertEqual(self.r["allPlayers"], ["Arda Güler"])

    def test_timed_out_provider_finishes_in_background_and_is_reused(self):
        self.assertEqual(self.r["tsdbCallsAfterWarm"], 0)
        self.assertLess(self.r["fastMs"], 500)
        self.assertLess(self.r["fullMs"], 1000)
        self.assertEqual(self.r["fastSources"]["transfermarkt"], "ok 1")

    def test_fast_pass_skips_archive_and_full_pass_reads_r2_array_entries(self):
        self.assertFalse(self.r["fastTouchedArchive"])
        self.assertTrue(self.r["r2Found"])
        self.assertEqual(self.r["fastR2"], 0)
        # Boş ilike sonucu, profil yardımcısının gizli "eski Supabase'e düş" yoluyla Tokyo'ya gitmemeli.
        self.assertEqual(self.r["fastEmptyOldCalls"], 0)

    def test_norm_index_migration_present(self):
        sql = (ROOT / "supabase" / "migrations" / "20261219200000_tm_player_norm_trgm_index.sql").read_text(encoding="utf-8")
        self.assertIn("gin (public.sk_norm(name) gin_trgm_ops)", sql)


@unittest.skipUnless(shutil.which("node"), "node gerekli")
class TeamMediaPrefetchAndWarmTests(unittest.TestCase):
    """19 Ara: takım Medya sekmesi boşta bir kez önceden istenir; dağıtım sonrası bugünün listesi ısıtılır."""

    def test_media_prefetch_once_and_not_after_leaving(self):
        r = node_json("team_media_prefetch.js", HTML, playwright=False)
        self.assertEqual(r["scheduledOnce"], 1)
        self.assertEqual(r["afterFirst"], 1)
        self.assertTrue(r["hasMedia"])
        self.assertEqual(r["leftPage"], 0)
        self.assertEqual(r["url"], "/media?team=Galatasaray&code=tur.1")

    def test_deploy_warms_same_urls_as_app(self):
        wf = (ROOT / ".github" / "workflows" / "deploy-cloudflare-worker.yml").read_text(encoding="utf-8")
        step = wf.split("Warm shared cache for today's fixtures", 1)[1]
        self.assertIn("continue-on-error: true", step)
        self.assertIn("fixtures?date=$day&part=all", step)  # 22 Ara: liste tek istekle gelir; parçalar aynı listeden türetilir
        self.assertIn("TZ=Europe/Istanbul", step)
        self.assertIn("const FIXTURE_PART_SIZE=20;", HTML.read_text(encoding="utf-8"))


@unittest.skipUnless(shutil.which("node"), "node gerekli")
class PitchMatchPayloadTests(unittest.TestCase):
    """19 Ara: /pitch-match-data yanıtındaki ~400 KB'lık match.pitch kopyası çıkarıldı; ön yüz body.pitch okur."""

    def test_dedupe_helper(self):
        r = node_json("pitch_body_dedupe.mjs", WORKER, playwright=False)
        self.assertEqual(r, {"hasTop": True, "matchHasPitch": False, "keepsTeams": "Atalanta", "keepsLineups": 1,
                             "status": "FT", "smaller": True, "inputUntouched": True, "keepsWhenNoTop": True, "nullSafe": True})

    def test_routes_and_frontend_contract(self):
        src = WORKER.read_text(encoding="utf-8")
        self.assertEqual(src.count("pitchMatchBodyDedupe(await pitchMatch"), 2)
        self.assertEqual(src.count("pitchMatchBodyDedupe(out.body)"), 2)
        # Madde 1.a (21 Ara): /pitch-match-data yanıtı ayrıca inceltilir (istemcinin okumadığı alanlar).
        self.assertIn("body:pitchMatchSlim(pitchMatchBodyDedupe(out.body))", src)
        html = HTML.read_text(encoding="utf-8")
        self.assertIn("my.data.pitch=j.pitch;", html)
        self.assertIn("pitch=payload&&payload.pitch||pm&&pm.pitch", html)


@unittest.skipUnless(shutil.which("node"), "node gerekli")
class MatchAbsencesClubMatchTests(unittest.TestCase):
    """19 Ara: "Gençlerbirliği" ↔ "Genclerbirligi Ankara" eşleşmediği için ev sahibi eksik listesi boş görünüyor ve
    6.000 satırlık tam taramaya düşülüyordu (CI'da CPU sınırı / CORS hatası)."""

    @classmethod
    def setUpClass(cls):
        cls.r = node_json("match_absences_clubs.mjs", WORKER, playwright=False)

    def test_accent_and_city_suffix_match_without_full_scan(self):
        self.assertEqual(self.r["a"], {"home": ["1"], "away": ["2"], "homeMatched": True, "awayMatched": True, "fullScans": 0})

    def test_ambiguous_club_is_not_attached(self):
        self.assertEqual(self.r["b"], {"home": [], "away": ["12"], "homeMatched": False, "awayMatched": True})

    def test_frontend_does_not_show_unmatched_side_as_no_absences(self):
        html = HTML.read_text(encoding="utf-8")
        self.assertIn("matched===false?'Bu takımın oyuncu listesi eşleştirilemedi; eksikler gösterilemiyor.':'Kayıtlı sakat ya da cezalı yok.'", html)
        self.assertIn("side(m.teams.home,data.home||[],data.homeMatched)+side(m.teams.away,data.away||[],data.awayMatched)", html)
        self.assertIn('match-absences-transfermarkt:v6:', WORKER.read_text(encoding="utf-8"))


@unittest.skipUnless(shutil.which("node"), "node gerekli")
class SearchUiAndTimingTests(unittest.TestCase):
    """19 Ara: arama çubuğunda tek temizle düğmesi (44 px), "Tümü" başlığı tekrarlanmaz; Worker sağlayıcı süresi döner."""

    def test_search_bar_in_chromium(self):
        r = node_json("search_ui.js", HTML)
        self.assertEqual(r["chromium"], {"title": "Arama", "head": "Tümünde Ara", "clearVisible": True,
                                         "clearW": 44, "clearH": 44, "errors": 0})

    def test_native_cancel_hidden_and_timings_returned(self):
        html = HTML.read_text(encoding="utf-8")
        self.assertIn("#shBody .ps2-bar #psq::-webkit-search-cancel-button,#shBody .ps2-bar #psq::-webkit-search-decoration{-webkit-appearance:none;appearance:none;display:none}", html)
        src = WORKER.read_text(encoding="utf-8")
        self.assertIn("return { items, sources: st, timings, raw, type, partial, allFailed: ", src)
        self.assertIn("timings:{player:pl.timings||{},team:tm.timings||{},league:lg.timings||{},coach:co.timings||{}}", src)


@unittest.skipUnless(shutil.which("node"), "node gerekli")
class SearchProviderLatencyTests(unittest.TestCase):
    """19 Ara: canlı timings — TheSportsDB ~1.506 ms (429 + 1,5 sn yeniden deneme), Transfermarkt iki ardışık tur."""

    def test_tsdb_rate_limit_and_parallel_tm(self):
        r = node_json("search_providers.mjs", WORKER, playwright=False)
        self.assertTrue(r["found"])
        self.assertLess(r["firstMs"], 700)
        self.assertLess(r["tmMs"], 500)
        self.assertLess(r["tsdbMs"], 300)
        self.assertEqual(r["tsdbCallsFirst"], 1)
        self.assertEqual(r["tsdbCallsSecond"], 0)


@unittest.skipUnless(shutil.which("node"), "node gerekli")
class MatchPreviewSpeedTests(unittest.TestCase):
    """19 Ara: başlamamış maçta İstatistik sekmesi /tm-team-data'yı (MISS 2,2–3,3 sn) iki takım için bekliyordu."""

    def test_tm_team_data_is_persisted_and_empty_does_not_override(self):
        r = node_json("tm_team_data_persist.mjs", WORKER, playwright=False)
        self.assertEqual(r["fresh"], {"found": True, "matches": 16, "x": "DB-HIT", "dataCalls": 0})
        self.assertEqual(r["expiredEmpty"], {"found": True, "matches": 16, "x": "DB-STALE", "shared": False, "recomputed": True, "puts": 0})

    def test_prefetch_and_tab_share_one_request(self):
        r = node_json("match_preview_prefetch.js", HTML, playwright=False)
        self.assertEqual(r["ok"], {"calls": 2, "waits": [], "done": True, "home": True, "stored": 2, "first": [True, 2]})
        # Kaynak yanıt vermezse aralıklı beş deneme; aradaki çizimler yeni istek başlatmaz (eskiden saniyede yüzlerce istek)
        self.assertEqual((r["down"]["calls"], r["down"]["waits"], r["down"]["done"]), (2 * (len(r["ask"]) + 1), r["ask"], True))
        self.assertEqual((r["wait"]["calls"], r["wait"]["waits"], r["wait"]["home"]), (4, r["ask"][:1], True))
        self.assertEqual((r["none"]["calls"], r["none"]["done"]), (2, True))
        self.assertTrue(r["cached"]["home"] and r["cached"]["first"][0], "cihazdaki kopya beklemeden gösterilir")

    def test_prefetch_scheduled_only_for_not_started(self):
        html = HTML.read_text(encoding="utf-8")
        self.assertIn("if(cur.data&&!cur.mxPreAsked&&NS.includes(stat(cur.data))){cur.mxPreAsked=true;", html)


@unittest.skipUnless(shutil.which("node"), "node gerekli")
class IddaaSharedCacheTests(unittest.TestCase):
    """19 Ara: maç önü İddaa yanıtı kalıcı kopyanın kalan süresi kadar kenarda paylaşılır (OddsPapi kotası harcanmaz)."""

    def test_prematch_shared_live_not(self):
        r = node_json("iddaa_shared_cache.mjs", WORKER, playwright=False)
        self.assertEqual(r, {"nsShared": True, "maxAgeOk": True, "leak": False, "markets": 1, "oddsCalls": 0, "liveShared": False})


class TeamDataLightScanTests(unittest.TestCase):
    """19 Ara: /tm-team-data soğuk yolda (ad tam eşleşmeyince) ligin tüm kadro satırları payload ile çekiliyordu → canlıda 503 (CPU)."""

    def test_name_scan_is_light_and_result_unchanged(self):
        r = node_json("tm_team_data_light_scan.mjs", WORKER, playwright=False)
        self.assertEqual(r["near"], {"status": 200, "found": True, "roster": 20, "otherClub": False, "payloadScans": 0, "lightScans": 1, "inList": 1})
        self.assertEqual(r["missing"], {"status": 200, "found": False, "roster": 0, "otherClub": False, "payloadScans": 0, "lightScans": 1, "inList": 0})


class TheSportsDbBudgetTests(unittest.TestCase):
    """19 Ara canlı gezgin: kodu bilinmeyen maçta İstatistik sekmesi 9,1 sn bekliyordu (TheSportsDB 429 → 12 alt istek)."""

    def test_rate_limit_cools_down_and_policy_message_hidden(self):
        r = node_json("tsdb_cooldown.mjs", WORKER, playwright=False)
        self.assertEqual(r["rate"], {"tsdbCalls": 1, "fast": True, "available": False, "policyMsg": False, "afCalls": 0})
        self.assertEqual(r["cooling"], {"tsdbCalls": 0, "fast": True})

    def test_slow_event_search_has_time_budget(self):
        r = node_json("tsdb_cooldown.mjs", WORKER, playwright=False, args=("slow",))
        self.assertEqual(r["slow"], {"tsdbCalls": 3, "withinBudget": True, "available": False})

    def test_api_football_guard_runs_before_quota_sync(self):
        src = WORKER.read_text(encoding="utf-8")
        start = src.index("async function apiFootballJSON(env, path, params = {}, opts = null) {")
        body = src[start:start + 2000]
        self.assertLess(body.index('if (category !== "injury") throw'), body.index("await afQuotaSync(env);"))


class ProbableXiNoLeagueTests(unittest.TestCase):
    """19 Ara canlı gezgin: ligi bilinmeyen maçta /probable-xi?code= 400 alıp 3 kez yeniden deneniyordu."""

    def test_no_request_without_league_code(self):
        r = node_json("probable_xi_no_code.js", HTML, playwright=False)
        self.assertEqual(r, {"noCode": {"calls": 0, "loaded": True, "available": False}, "withCode": {"calls": 1, "codeInUrl": True}})


class SportScoreQuotaReplyCacheTests(unittest.TestCase):
    """19 Ara: basketbol listesi kota korumasındayken no-store dönüyordu; her açılış ~0,8 sn bekliyordu."""

    def test_quota_reply_is_shared_briefly(self):
        r = node_json("ss_quota_cache.mjs", WORKER, playwright=False)
        self.assertEqual(r, {"quotaLimited": True, "cc": "public, max-age=120", "items": 0, "ssCalls": 0})
