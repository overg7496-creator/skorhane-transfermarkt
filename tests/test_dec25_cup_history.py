"""25 Aralık 2026 · Madde 1/23 eki: kupaların ve arşivi olmayan liglerin şampiyon listesi (kupa defteri).

Kök neden: "Tarihçe" sekmesi donmuş Transfermarkt aktarımından geliyordu; Türkiye Kupası 2021/22'de, UEFA Süper Kupa 2022/23'te, Asya Kupası 2019'da
kalmıştı, 165 organizasyonun hiç şampiyonu yoktu. Artık Wikipedia'daki final tablosu okunur; aynı sayfanın kulüp sayımıyla denetlenir.
"""
import json
import os
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def run(script, *args, npm=False):
    env = dict(os.environ)
    if npm:
        env["NODE_PATH"] = subprocess.run(["npm", "root", "-g"], capture_output=True, text=True).stdout.strip()
    r = subprocess.run(["node", *([] if npm else ["--experimental-sqlite", "--no-warnings"]), str(ROOT / "tests/js" / script), *args], capture_output=True, text=True, timeout=180, env=env)
    assert r.returncode == 0, r.stderr[-3000:]
    return json.loads(r.stdout.strip().splitlines()[-1])


class CupLedgerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.o = run("cup_history.mjs", str(ROOT / "SkorHane-Worker.js"))

    def row(self, key, season):
        return next(r for r in self.o[key]["rows"] if r[0] == season)

    def test_turkish_cup_is_complete_and_current(self):
        tr = self.o["tr"]
        self.assertEqual((tr["status"], tr["listed"], tr["full"], tr["n"], tr["ids"]), (200, True, True, 64, 64))
        self.assertEqual(tr["first"][:4], ["2025/26", "Trabzonspor", "2–1", "Konyaspor"])
        self.assertEqual(tr["last"][:4], ["1962/63", "Galatasaray", "2–1 / 2–1", "Fenerbahçe"])
        self.assertEqual([t[:2] for t in tr["tops"][:4]], [["Galatasaray", 19], ["Beşiktaş", 11], ["Trabzonspor", 10], ["Fenerbahçe", 7]])

    def test_half_seasons_and_long_row_spans(self):
        self.assertEqual(self.o["halves"], ["Apertura", "Clausura", "Clausura", "Apertura", "", "", ""])
        # Honduras "2021–22 A / 2021–22 C": iki ayrı şampiyon, paylaşılan kupa değil
        self.assertEqual(self.o["hon"], [[2020, 2021, "Apertura", "Olimpia", "Marathón", False], [2020, 2021, "Clausura", "Olimpia", "Motagua", False], [2021, 2022, "Apertura", "Olimpia", "Real España", False], [2021, 2022, "Clausura", "Motagua", "Real España", False]])
        self.assertEqual(self.o["long"], 68)  # 71 satır süren ayraç sütunu okunmayınca liste 58. sezonda kesiliyordu

    def test_text_rows_are_not_champions_and_no_season_is_lost(self):
        self.assertEqual(self.o["slv"], [["1937", "C.D. 33"], ["1946", "Libertad"], ["1948/1949", "Once Municipal"], ["1996/1997", "Alianza F.C."], ["1997/1998", "L.A. Firpo"], ["Apertura 1998", "Alianza F.C."], ["Clausura 1999", "L.A. Firpo"], ["Apertura 1999", "C.D. Águila"], ["Clausura 2000", "L.A. Firpo"], ["Apertura 2000", "C.D. Águila"], ["Clausura 2001", "C.D. Águila"], ["Apertura 2001", "Alianza F.C."], ["Apertura 2002", "C.D. FAS"]])

    def test_years_without_a_tournament_and_changed_rules(self):
        # Asya Şampiyonlar Ligi 1972–1984 arasında düzenlenmedi; tabloda satırı olmadığı için liste "eksik" sayılıyor, kupa sayıları gizleniyordu
        self.assertEqual(self.o["gap"], [[5, 13, False, []], [5, 0, True, [["A FC", 3]]]])
        self.assertEqual(self.o["rule"], ['{"v":0,', True, 1])  # kural değişince yalnız eski kayıt, tek istekle yeniden okunur

    def test_two_champions_a_year_stay_apart(self):
        # Meksika Kadınlar Ligi: Clausura (mayıs) ve Apertura (aralık) ayrı şampiyonalardır; aynı yılda diye tek satırda birleşmemeli
        m = self.o["mx"]
        self.assertEqual((m["n"], m["ids"], m["full"]), (18, 18, True))
        self.assertEqual(m["rows"][:4], [["Apertura 2026", "América", "4–2 / 3–3", "Monterrey", ""], ["Clausura 2026", "América", "0–1 / 3–0", "Monterrey", ""], ["Apertura 2025", "Tigres UANL", "3–3 / 1–0", "América", ""], ["Clausura 2025", "Pachuca", "3–0 / 0–2", "América", ""]])
        self.assertEqual([t[:2] for t in m["tops"]], [["Tigres UANL", 7], ["América", 4], ["Monterrey", 4], ["Guadalajara", 2], ["Pachuca", 1]])

    def test_two_legged_finals_show_both_matches_from_the_champions_side(self):
        self.assertEqual(self.row("tr", "1969/70")[1:4], ["Göztepe", "1–2 / 3–1", "Eskişehirspor"])
        self.assertEqual(self.row("tr", "1975/76")[1:4], ["Galatasaray", "0–1 / 1–0 (pen. 5–4)", "Trabzonspor"])
        self.assertEqual(self.row("sc", "1997")[1:4], ["Real Madrid", "1–2 / 4–1", "Barcelona"])
        self.assertEqual(self.row("bo", "2025")[1:4], ["Nacional Potosí", "0–2 / 4–1", "Bolívar"])
        self.assertEqual(self.o["legs"], ["1–2 / 3–1", "0–1 / 1–0 (pen. 5–4)", "1–1 / 1–1 / 2–1 (uzt.)", "1–0 / 3–1", "1–0 / 3–1", "2–0 / 3–1", "?1–2", "?1–1", "1–1", "2–2 (pen. 5–3)", "2–0 / 1–2", ""])

    def test_no_score_ever_contradicts_the_champion(self):
        import re
        for key in ("tr", "wc", "sc", "bo", "wf", "us", "it", "fr"):
            for season, champion, score, second, shared in self.o[key]["rows"]:
                self.assertNotIn("?", score)
                m = re.fullmatch(r"(\d+)–(\d+)(?: \(uzt\.\))?", score)
                if m and not shared:
                    self.assertGreater(int(m[1]), int(m[2]), (key, season, champion, score, second))

    def test_reversed_page_rows_are_corrected_by_the_club_table(self):
        self.assertEqual(self.row("wf", "1994/95")[1:4], ["Arsenal", "3–2", "Liverpool"])
        self.assertEqual(self.row("wf", "1999/00")[1:4], ["Croydon", "2–1", "Doncaster Belles"])
        self.assertEqual(self.o["wf"]["tops"][0][:2], ["Arsenal", 14])

    def test_shared_titles_and_penalties(self):
        self.assertEqual(self.row("fr", "1971")[4], "Rennes + Marseille")
        self.assertEqual(self.row("us", "1939/40")[4], "Baltimore S.C. + Chicago Sparta")
        self.assertEqual(self.row("us", "2026")[1:4], ["St. Louis City SC", "0–0 (pen. 5–3)", "Columbus Crew"])

    def test_world_cup_and_other_lists(self):
        wc = self.o["wc"]
        self.assertEqual((wc["n"], wc["full"], wc["tops"][0][:2]), (23, True, ["Brazil", 5]))
        self.assertEqual(self.row("wc", "1974")[1:4], ["West Germany", "2–1", "Netherlands"])
        self.assertEqual(self.row("wc", "2022")[1:4], ["Argentina", "3–3 (pen. 4–2)", "France"])
        self.assertEqual([(k, self.o[k]["n"], self.o[k]["full"]) for k in ("sc", "bo", "wf", "us", "ca", "it", "fr")], [("sc", 42, True), ("bo", 2, True), ("wf", 56, True), ("us", 111, True), ("ca", 62, True), ("it", 39, True), ("fr", 51, True)])
        self.assertEqual(self.o["ca"]["tops"][0][:2], ["Al Ahly", 12])  # ülke tablosu (Mısır 19) kulüp sayımı sanılmaz

    def test_source_is_named_with_date(self):
        c = self.o["tr"]["credit"]
        self.assertEqual((c["name"], c["license"], c["title"], c["date"]), ("Wikipedia", "CC BY-SA 4.0", "Turkish Cup", "2026-12-20"))

    def test_crest_is_bound_only_to_the_same_article(self):
        self.assertIn("/432.png", self.o["trLogo"])
        self.assertEqual(self.o["wfLogo"], "")  # erkek takımının arması kadın takımına bağlanmaz
        self.assertIn("/ger.png", self.o["wcLogo"])

    def test_request_budget_and_resilience(self):
        o = self.o
        self.assertEqual((o["perStep"], o["titles"], o["wikiFill"], o["steps"]), (1, 8, 3, 2))  # dakikada 1 istek, istekte en çok 8 sayfa
        self.assertEqual(o["wikiWhilePaused"], 1)  # 429 sonrası bekleme süresinde istek yok
        self.assertEqual(o["idle"], 0)
        self.assertEqual(o["retry"], [1, 1])  # iki gün sonra yalnız okunamayan sayfa
        self.assertEqual(o["saving"], 0)  # payın %80'inde durur
        self.assertEqual(o["broken"], 64)  # kısalan sayfa eldeki listeyi ezmez
        self.assertEqual(o["renewed"], [65, "2026/27"])

    def test_until_the_page_is_read_the_old_list_stays_and_is_cached_briefly(self):
        self.assertFalse(self.o["before"]["listed"])
        self.assertEqual(self.o["miss"]["listed"], False)
        self.assertIn("max-age=900", self.o["miss"]["cc"])
        self.assertEqual(self.o["status"], {"total": 11, "ready": 10, "empty": ["aze.cup"]})


class CupHistoryScreenTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.o = run("cup_history_ui.js", str(ROOT / "public/index.html"), npm=True)

    def test_no_errors_overflow_or_small_text(self):
        self.assertEqual(self.o["errors"], [])
        for k in ("tr", "wc", "fr"):
            self.assertEqual((self.o[k]["over"], self.o[k]["bad"], self.o[k]["small"]), (False, False, 0), k)

    def test_ready_counts_and_rows(self):
        tr = self.o["tr"]
        self.assertEqual(tr["tops"], [["Galatasaray", "19"], ["Beşiktaş", "11"], ["Trabzonspor", "10"]])
        self.assertIn("30 kupa", tr["head"])
        self.assertEqual(tr["rows"][0], ["2025/26", "Trabzonspor", "Finalist: Konyaspor · 2–1"])
        self.assertEqual(tr["rows"][1], ["2024/25", "Galatasaray", "Finalist: Trabzonspor · 1–2 / 3–1"])
        self.assertEqual((len(tr["rows"]), self.o["trAll"]), (20, 30))
        self.assertEqual(tr["more"], "Bütün kupaları göster (30)")
        self.assertEqual(tr["notes"], [])
        self.assertIn("Galatasaray 19", tr["strip"]["tops"])
        self.assertEqual(tr["strip"]["strip"][0], "Trabzonspor 2025/26")

    def test_source_line_links_the_page(self):
        self.assertEqual(self.o["tr"]["src"], "Kaynak: Wikipedia, “Turkish Cup” · 20 Aralık 2026 (CC BY-SA 4.0)")
        self.assertEqual(self.o["tr"]["href"], "https://en.wikipedia.org/wiki/Turkish_Cup")

    def test_nations_are_turkish(self):
        self.assertEqual(self.o["wc"]["rows"], [["2026", "İspanya", "Finalist: Arjantin · 1–0 (uzt.)"], ["1974", "Batı Almanya", "Finalist: Hollanda · 2–1"], ["1962", "Brezilya", "Finalist: Çekoslovakya · 3–1"]])
        self.assertEqual(self.o["wc"]["tops"], [["Brezilya", "5"], ["Almanya", "4"]])

    def test_shared_title_and_incomplete_note(self):
        self.assertEqual(self.o["fr"]["rows"][1], ["1971", "Rennes + Marseille", "Kupa paylaşıldı · Final: 2–2"])
        self.assertEqual(self.o["fr"]["tops"], [])
        self.assertEqual(self.o["fr"]["notes"], ["Kaynaktaki listede eksik sezon olabilir."])


if __name__ == "__main__":
    unittest.main()
