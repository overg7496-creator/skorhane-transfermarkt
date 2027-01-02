"""HTML içindeki betiklerde tanımsız ad (ör. istemcide olmayan pitchNorm) çağrısı olmamalı.
TypeScript derleyicisiyle (yalnız denetim, çıktı üretmez) TS2304 "Cannot find name" hataları aranır.
Görev 10'da maç İstatistik sekmesini çökerten pitchNorm hatası bu yolla bulundu."""
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HTML = ROOT / "public" / "index.html"
ALLOWED = {"SKAUTH", "__skScheduleCloud", "SKDISCOVER", "enAsk"}  # window.* ile korunan global adlar


def _tsc():
    try:
        root = subprocess.run(["npm", "root", "-g"], capture_output=True, text=True, timeout=60).stdout.strip()
    except Exception:
        return None
    p = Path(root) / "typescript" / "bin" / "tsc"
    return p if p.exists() else None


@unittest.skipUnless(shutil.which("node") and _tsc(), "node ve global typescript gerekli")
class UndefinedNameTests(unittest.TestCase):
    def test_no_undefined_identifiers(self):
        src = HTML.read_text(encoding="utf-8")
        scripts = re.findall(r"<script\b[^>]*>([\s\S]*?)</script>", src, flags=re.I)
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "all.js"
            f.write_text("\n;\n".join(scripts), encoding="utf-8")
            out = subprocess.run(["node", str(_tsc()), "--noEmit", "--allowJs", "--checkJs", "--target", "es2022",
                                  "--lib", "es2022,dom", "--skipLibCheck", str(f)], capture_output=True, text=True, timeout=600).stdout
        names = set(re.findall(r"TS2304: Cannot find name '([^']+)'", out))
        self.assertEqual(sorted(names - ALLOWED), [])


@unittest.skipUnless(shutil.which("node") and _tsc(), "node ve global typescript gerekli")
class WorkerUndefinedNameTests(unittest.TestCase):
    """Worker'da tanımsız ad olmamalı (15 Ara: totalsR ve tmPlayerSummary bu denetimle bulundu)."""

    def test_worker_no_undefined_identifiers(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "worker.js"
            f.write_text((ROOT / "SkorHane-Worker.js").read_text(encoding="utf-8"), encoding="utf-8")
            out = subprocess.run(["node", str(_tsc()), "--noEmit", "--allowJs", "--checkJs", "--target", "es2022", "--module", "es2022",
                                  "--lib", "es2022,dom", "--skipLibCheck", str(f)], capture_output=True, text=True, timeout=600).stdout
        self.assertEqual(sorted(set(re.findall(r"TS2304: Cannot find name '([^']+)'", out))), [])
