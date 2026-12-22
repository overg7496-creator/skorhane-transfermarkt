"""Madde 11 (22 Aralık 2026): "Pitch maç deposunu güncelle" iş akışı yalnız gerçek hatada kırmızı olur."""
import contextlib
import importlib.util
import io
import json
import os
import re
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest.mock import patch
from urllib.parse import parse_qs, urlparse

from test_dec21_wiki_players import WORKER, node

ROOT = Path(__file__).resolve().parents[1]
SECRET = "abcd1234-real-token"


def status(age=3, missing=0, guard=False, stale=()):
    leagues = [{"code": "tur.1", "completed": 144, "stored": 144 - missing, "missing": missing}, {"code": "eng.1", "completed": 160, "stored": 160, "missing": 0}]
    return {"tickAgeMin": age, "leagueCount": 2, "completed": 304, "stored": 304 - missing, "missing": missing, "staleLeagues": list(stale), "storage": {"guardActive": guard}, "leagues": leagues}


class FakeWorker:
    """Gerçek uçların davranışı: anahtar yanlışsa 404, doğruysa geçersiz lige 400; istenirse ilk istekler hata verir."""

    def __init__(self, info, flaky=0, ingest=None):
        outer = self
        self.info, self.flaky, self.ingest, self.log = info, flaky, list(ingest or []), []

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_GET(self):
                url = urlparse(self.path)
                outer.log.append((url.path, parse_qs(url.query).get("code", [""])[0]))
                if outer.flaky:
                    outer.flaky -= 1
                    return self.reply(503, {"error": "geçici"})
                if url.path == "/pitch-store-status":
                    return self.reply(200, outer.info)
                if self.headers.get("x-skorhane-ingest") != SECRET:
                    return self.reply(404, {"error": "Bulunamadı."})
                if parse_qs(url.query)["code"][0] == "yok":
                    return self.reply(400, {"error": "Geçersiz lig veya sezon."})
                return self.reply(*(outer.ingest.pop(0) if outer.ingest else (200, {"ingested": 0, "remaining": 0})))

            def reply(self, code, body):
                data = json.dumps(body).encode()
                self.send_response(code)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

        self.server = HTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def run(self, token="", argv=()):
        spec = importlib.util.spec_from_file_location("pitch_store_check", ROOT / "scripts" / "pitch_store_check.py")
        module = importlib.util.module_from_spec(spec)
        with patch.dict(os.environ, {"BASE": "http://127.0.0.1:%d" % self.server.server_port, "INGEST_TOKEN": token, "STORE_RETRY_WAITS": "0,0,0"}):
            os.environ.pop("GITHUB_STEP_SUMMARY", None)
            spec.loader.exec_module(module)
            out = io.StringIO()
            with contextlib.redirect_stdout(out), patch.object(module.time, "sleep"):
                code = module.main(list(argv))
        self.server.shutdown()
        self.server.server_close()
        return code, out.getvalue()


class StoreCheckTests(unittest.TestCase):
    def test_healthy_store_needs_no_token(self):
        # 15–21 Aralık'taki 28 kırmızı çalışmanın durumu: anahtar çok satırlı ve hatalı, depo ise eksiksiz.
        worker = FakeWorker(status())
        code, out = worker.run(token="satir-bir-yanlis\nsatir-iki-yanlis")
        self.assertEqual(code, 0)
        self.assertNotIn("::error::", out)
        self.assertEqual([p for p, _ in worker.log], ["/pitch-store-status"])

    def test_transient_errors_are_retried(self):
        code, out = FakeWorker(status(), flaky=3).run()
        self.assertEqual((code, "::error::" in out), (0, False))

    def test_unreachable_worker_is_a_real_error(self):
        code, out = FakeWorker(status(), flaky=99).run()
        self.assertEqual(code, 1)
        self.assertIn("Worker'a ulaşılamadı (HTTP 503); 4 deneme", out)

    def test_stopped_cron_is_a_real_error(self):
        for age in (None, 300):
            code, out = FakeWorker(status(age=age)).run()
            self.assertEqual(code, 1)
            self.assertIn("dakikalık görevi", out)

    def test_right_line_of_a_multiline_secret_is_used_and_never_printed(self):
        for raw in ("not-the-key\n" + SECRET + "\n", "INGEST_TOKEN=" + SECRET + "\r\n", SECRET[:10] + "\n" + SECRET[10:]):
            code, out = FakeWorker(status(missing=9), ingest=[(200, {"ingested": 8, "remaining": 1}), (200, {"ingested": 1, "remaining": 0})]).run(token=raw)
            self.assertEqual(code, 0)
            self.assertIn("9 maç işlendi", out)
            self.assertNotIn(SECRET[10:], out)

    def test_partial_success_is_a_warning(self):
        worker = FakeWorker(status(missing=4), ingest=[(200, {"ingested": 3, "remaining": 1}), (200, {"error": "Futbol verisi şu anda alınamadı."}), (200, {"ingested": 2, "remaining": 0})])
        code, out = worker.run(token=SECRET, argv=["--leagues", "tur.1,eng.1"])
        self.assertEqual(code, 0)
        self.assertIn("5 maç işlendi (2 lig)", out)
        self.assertIn("::warning::Sonraki çalışmada yeniden denenecek: tur.1", out)

    def test_bad_token_only_fails_a_manual_catch_up(self):
        code, out = FakeWorker(status(missing=4)).run(token="yanlis-anahtar")
        self.assertEqual((code, "::error::" in out), (0, False))
        code, out = FakeWorker(status(missing=4)).run(token="yanlis-anahtar", argv=["--leagues", "tur.1"])
        self.assertEqual(code, 1)
        self.assertIn("uyuşmuyor", out)

    def test_storage_guard_is_reported_not_bypassed(self):
        worker = FakeWorker(status(missing=4, guard=True))
        code, out = worker.run(token=SECRET)
        self.assertEqual(code, 0)
        self.assertIn("460 MB depolama koruması devrede", out)
        self.assertEqual([p for p, _ in worker.log], ["/pitch-store-status"])


class WorkflowTests(unittest.TestCase):
    def test_single_job_no_overlap_and_low_frequency(self):
        text = (ROOT / ".github" / "workflows" / "pitch-match-ingest.yml").read_text(encoding="utf-8")
        self.assertNotIn("matrix:", text)
        self.assertIn("group: pitch-match-ingest\n", text)
        self.assertIn("cancel-in-progress: false", text)
        self.assertEqual(re.findall(r'cron: "(.*?)"', text), ["23 1,7,13,19 * * *"])
        self.assertIn("scripts/pitch_store_check.py", text)

    def test_scheduled_workflows_do_not_scrape(self):
        for path in (ROOT / ".github" / "workflows").glob("*.yml"):
            text = path.read_text(encoding="utf-8")
            if re.search(r"^\s+schedule:", text, re.M):
                self.assertNotIn("transfermarkt-api", text, path.name)


class StoreStatusRouteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r = node("store_status.mjs", WORKER)

    def test_summary_counts_only_stored_leagues(self):
        self.assertEqual(self.r["count"], 49)
        self.assertFalse(self.r["hasBra2"])
        self.assertEqual((self.r["ok"]["missing"], self.r["ok"]["tickAgeMin"], self.r["ok"]["staleLeagues"]), (2, 1, ["esp.1"]))
        self.assertEqual(self.r["eng"]["missing"], 2)
        self.assertIsNone(self.r["esp"]["missing"])  # bilinmeyen 0 yazılmaz
        self.assertLessEqual(len(self.r["esp"]["error"]), 121)

    def test_guard_and_empty_state(self):
        self.assertTrue(self.r["guard"]["guardActive"])
        self.assertFalse(self.r["ok"]["storage"]["guardActive"])
        self.assertIsNone(self.r["empty"]["tickAgeMin"])

    def test_route_is_public_and_short_cached(self):
        self.assertEqual((self.r["route"]["status"], self.r["route"]["n"], self.r["route"]["age"]), (200, 49, 0))
        self.assertEqual(self.r["route"]["cc"], "public, max-age=60")
        self.assertFalse(self.r["route"]["text"])


if __name__ == "__main__":
    unittest.main()
