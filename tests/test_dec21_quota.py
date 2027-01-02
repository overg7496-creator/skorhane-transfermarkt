"""21 Ara Madde 1: merkezî kota yöneticisi, /quota-status, %80 koruması, SportScore yalnız basketbol (ağ sahte)."""
import json, os, re, subprocess, unittest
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


class QuotaManagerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r = node("quota_manager.mjs", WORKER)
        cls.src = WORKER.read_text(encoding="utf-8")

    def test_no_request_at_limit_for_every_provider(self):
        for p, v in self.r["providers"].items():
            with self.subTest(p):
                self.assertEqual(v["provider"], p)
                self.assertEqual((v["below"], v["counted"]), (1, 1))
                if p == "api-football":
                    # Kendi kesin koruması var (sağlayıcının kalan hak başlığı + 45 dk yoklama); merkez yalnız sayar.
                    self.assertFalse(v["blocked"])
                else:
                    self.assertTrue(v["blocked"])
                    self.assertEqual(v["afterCalls"], 1)  # sınırda ağa ikinci istek çıkmadı
                    self.assertIn("İstek gönderilmedi", v["message"])

    def test_oddspapi_free_path_and_modes(self):
        self.assertEqual(self.r["oddsFree"], 1)
        self.assertEqual(self.r["modes"], {"79": "normal", "80": "saving", "100": "blocked"})
        self.assertIn("sportscore", self.r["saving"])
        self.assertEqual(self.r["ttl"], [180, 7])
        self.assertEqual(self.r["unknownHost"], "other")  # 22 Ara: listede olmayan adres de sayılır

    def test_kv_counter(self):
        kv = self.r["kv"]
        self.assertEqual(kv["log"], ["get:a", "put:b", "get:d"])  # bütçedeki yazma gitmedi, okuma engellenmedi
        self.assertTrue(kv["blocked"])
        self.assertEqual((kv["reads"], kv["writes"]), (2, 1))
        self.assertTrue(kv["same"] and kv["twice"])
        self.assertEqual((kv["assets"], kv["sha"]), ("assets", "abc"))

    def test_shared_counter_refresh(self):
        f = self.r["refresh"]
        self.assertEqual(f["reads"], 1)  # 5 dk dolmadan ikinci okuma yok
        self.assertEqual(f["espn"], 153)  # 152 tablodan + 1 yerel
        self.assertEqual(f["pending"], 3)
        self.assertEqual(f["ss"], 7000)
        self.assertIn("provider=like.q:*", f["query"])
        self.assertEqual(f["row"], {"provider": "q:espn", "ok": 1, "hourly": True})

    def test_status_and_stale_note(self):
        st = self.r["status"]
        for p in ["sportscore", "api-football", "oddspapi", "espn", "pitchapi", "wikipedia", "wikidata", "youtube", "supabase"]:
            self.assertIn(p, st["providers"])
        self.assertEqual(st["platform"], ["workers", "kv-read", "kv-write", "do-request", "do-second", "do-row-read", "do-row-write"])
        self.assertFalse(st["secretLike"])
        self.assertEqual((st["ssBudget"], st["ssLimit"]), (8500, 10000))
        self.assertEqual(self.r["mark"][0], {"items": [1], "quotaLimited": True, "quotaMessage": "kota"})
        self.assertEqual(self.r["mark"][1], {"items": [1]})
        self.assertEqual(self.r["mark"][2], [1])

    def test_sportscore_basketball_only(self):
        ss = self.r["ss"]
        self.assertTrue(ss["footballPolicy"])
        self.assertEqual(ss["basketballCalls"], 1)  # futbol isteği ağa çıkmadı, basketbol çıktı
        self.assertEqual(ss["afterCap"], 1)
        self.assertTrue(ss["capQuota"])
        self.assertEqual(ss["cap"], {"basketball": 8300})
        self.assertFalse(ss["footballKey"])

    def test_no_football_sportscore_calls_left(self):
        for m in re.finditer(r"ssGet\(env,\s*\"[^\"]+\",\s*\{\s*sport:\s*\"(\w+)\"", self.src):
            self.assertEqual(m.group(1), "basketball")
        for gone in ["async function ssDay(", "async function ssFindByTeams(", "const ssPlayerInfo", "async function ssDetail(", "const ssq ="]:
            self.assertNotIn(gone, self.src)
        route = self.src[self.src.index('if (p === "/fixtures") {'):self.src.index('} else if (p === "/match") {')]
        self.assertIn('cachedPersist(env, "fx-extra:v1:" + date', route)
        self.assertIn("extraDayList(env, date)", route)
        m = self.src[self.src.index('} else if (p === "/match") {'):self.src.index('} else if (p === "/search") {')]
        self.assertIn("const sm = (q.get(\"id\") || \"\").match(/^s:([a-z0-9-]+):([a-z0-9]+)$/i);", m)  # 2 Oca: eski "s:<adres>:<kimlik>" bağlantısı da yeni kısa kimlikle açılır
        self.assertNotIn("ssFindByTeams", m)

    def test_extra_leagues_fit_subrequest_budget(self):
        block = self.src[self.src.index("const ESPN_EXTRA_LEAGUES = ["):self.src.index("for (const league of ESPN_EXTRA_LEAGUES)")]
        codes = re.findall(r'\["([a-z0-9._]+)"', block)
        self.assertEqual(len(codes), 30)
        self.assertEqual(len(set(codes)), 30)
        main = self.src[self.src.index("const LEAGUES = ["):self.src.index("const PARTS =")]
        for c in codes:
            self.assertNotIn('["' + c + '"', main)  # ana listede olan lig iki kez sayılmaz
        pitch = re.search(r"const PITCH_EXTRA_DAY_LEAGUES = \[([^\]]*)\]", self.src).group(1)
        self.assertLessEqual(len(codes) + pitch.count('"') // 2 + 2, 48)

    def test_wiring(self):
        s = self.src
        self.assertIn("const r = quotaFetch(originalFetch, this, args)", s)
        self.assertIn('env = quotaWrapEnv(env); quotaCount("workers");', s)
        self.assertIn('if (p === "/quota-status") {', s)
        self.assertIn('response.headers.set("X-Quota-Saving"', s)
        self.assertIn("X-Quota-Saving", s[s.index("const CORS = {"):s.index("const json =")])
        self.assertIn('ttl: quotaTtl("espn", scoreboardTtl(list, date, todayTR))', s)
        self.assertIn('quotaSaving("sportscore")?270:90', s)
        self.assertIn("pick('request_limit')", s)
        self.assertIn("return { body: quotaMarkStale(stored.body, error), state: \"DB-STALE\" };", s)


class QuotaClientTests(unittest.TestCase):
    def test_client_reads_header_and_slows_down(self):
        h = HTML.read_text(encoding="utf-8")
        self.assertIn("skQuotaNote(response);", h)
        for fn in ["async function prefetchFixtureDay(day){", "function prefetchAdjacentFixtureDays(day){", "function skPrefetch(path){",
                   "function scheduleTeamMediaPrefetch(view){", "function prefetchPlayerProfile(it){"]:
            i = h.index(fn)
            self.assertIn("skQuotaSaving()", h[i:i + 200], fn)
        self.assertIn("typeof skQuotaSaving==='function'&&skQuotaSaving()?2.5:1", h)
        self.assertIn("bb-quota-note", h)

    def test_header_logic(self):
        h = HTML.read_text(encoding="utf-8")
        i = h.index("const SK_QUOTA={list:[],at:0};")
        code = h[i:h.index("async function api(path,timeoutOverride){", i)]
        js = code + """
        const hdr=v=>({headers:{get:k=>k==='X-Quota-Saving'?v:null}});
        const out=[];skQuotaNote(hdr('sportscore,espn'));out.push(skQuotaSaving(),SK_QUOTA.list.length);
        skQuotaNote(hdr(null));out.push(skQuotaSaving());
        skQuotaNote(hdr('workers'));SK_QUOTA.at=Date.now()-16*60e3;out.push(skQuotaSaving());
        console.log(JSON.stringify(out));"""
        r = json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True).stdout)
        self.assertEqual(r, [True, 2, False, False])


if __name__ == "__main__":
    unittest.main()
