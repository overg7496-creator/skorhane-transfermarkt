"""1 Oca 2027: ana sayfa. Düzen aynı; ayrıntılar, boş durumlar, dar ekran ve İngilizce görünüm denetlenir (masaüstü Chromium, gerçek Android değildir)."""
import json
import re
import subprocess
import unittest

from test_dec26_player_screen import PAGE, ROOT, has_playwright, run


@unittest.skipUnless(has_playwright(), "playwright gerekli")
class HomePolishTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r = run("home_polish.js", PAGE, playwright=True)

    def setUp(self):
        for name, r in self.r.items():
            self.assertNotIn("fatal", r, f"{name}: {r.get('fatal')}")

    def test_every_width_and_theme_is_clean(self):
        """320–430 px, açık/koyu, geniş yazı tipi: kesik logo, taşma, 10 px'ten küçük yazı, 44 px'ten alçak düğme yok; seçili gün tam ortada."""
        self.assertEqual(len(self.r["ekran"]), 7)
        for name, v in self.r["ekran"].items():
            self.assertEqual((v["head"], v["logo"], len(v["cells"]), v["today"]), (56, ["SkorHane", True], 1, 1), name)
            self.assertLessEqual(v["mid"], 1, name)  # yarım piksel yuvarlaması
            self.assertEqual((v["tap"], v["small"], v["wide"], v["cut"], v["flow"], v["errors"]), (0, [], [], [], False, []), name)
            self.assertRegex(v["upd"], r"^Son güncelleme: \d\d:\d\d$", name)

    def test_rows_tell_the_winner_and_penalties(self):
        r = self.r["satirlar"]
        self.assertEqual(r["rows"][-1], "PEN Derby County Leeds United (5) 1 (4) 1 ☆")
        self.assertEqual(r["look"][1], {"bold": ["Fulham"], "lo": ["0"]})
        self.assertEqual(r["look"][-1]["bold"], ["Derby County"])
        self.assertEqual([x["bold"] for x in r["look"][2:4]], [[], []])  # süren ve başlamamış maçta kazanan yok

    def test_empty_states_offer_a_way_out(self):
        r = self.r["satirlar"]
        self.assertEqual((r["live"], r["fav"][0], r["fav"][-1], r["favBack"]), (1, "Bu tarihte favori maçın yok.", "Tüm maçlar", "all"))
        self.assertEqual((r["search"][0], r["search"][-1], r["cleared"]), ("“zzq” ile eşleşen maç yok.", "Aramayı temizle", ["", 5]))
        self.assertEqual((r["other"][0], r["other"][-1], r["otherDay"], r["back"]), ("Bu tarihte listelenen maç yok.", "Bugüne dön", False, True))
        self.assertEqual(r["errors"], [])

    def test_failure_is_explained_and_can_be_retried(self):
        r = self.r["ariza"]
        self.assertEqual((r["down"][-1], r["after"], r["errors"]), ("Yeniden dene", 5, []))
        self.assertNotRegex(" ".join(r["down"]), r"HTTP|error|503")

    def test_basketball_list_has_the_same_rules(self):
        r = self.r["basket"]
        self.assertEqual(r["status"], ["3. Per.", "MS", "19:30", "14:00!", "—"])  # saati belli olmayan maça 00:00 yazılmaz
        self.assertEqual((r["soon"], r["search"][0], r["errors"]), (2, "“zzq” ile eşleşen basketbol maçı yok.", []))

    def test_english_home_has_no_turkish_words(self):
        r = self.r["ingilizce"]
        for key in ("all", "fav", "search"):
            text = re.sub(r"Süper Lig|Türkiye|Fenerbahçe|Mönchengladbach|SkorHane AIFutbolun akıllı analiz asistanı", "", r[key])
            self.assertEqual(re.findall(r"\w*[çğışöüÇĞİŞÖÜ]\w*|\b(?:maç|lig|yok|ve|ara|biten|takip)\b", text), [], key)
            self.assertIn("SkorHane", r[key])  # marka adı çevrilmez
        self.assertIn("FA Cup", r["all"])
        self.assertEqual(r["days"], [])
        self.assertIn("No matches for “zzq”.", r["search"])


@unittest.skipUnless(has_playwright(), "playwright gerekli")
class EnglishCompetitionNameTests(unittest.TestCase):
    def test_competition_names_are_translated_by_rule(self):
        names = ["İsviçre Kupası", "UEFA Kadınlar Şampiyonlar Ligi Elemeleri", "Dünya Kupası Elemeleri (G. Amerika)", "İsrail Kadınlar Premier Ligi", "Kulüp Hazırlık Maçları", "Afrika Uluslar Kupası", "Suudi 1. Ligi", "Arjantin Süper Kupa", "Süper Lig", "Premier Lig maçları bu hafta Ligi"]
        out = subprocess.run(["node", "-e", """const {chromium}=require('playwright'),fs=require('fs');(async()=>{const b=await chromium.launch(),p=await b.newPage();await p.route('**/*',r=>r.request().url()==='https://app.test/'?r.fulfill({contentType:'text/html; charset=utf-8',body:fs.readFileSync(process.argv[1],'utf8')}):r.abort());await p.goto('https://app.test/');console.log(JSON.stringify(await p.evaluate(l=>l.map(x=>enText(x)),JSON.parse(process.argv[2]))));await b.close()})()""", str(PAGE), json.dumps(names)], capture_output=True, text=True, env=_env(), cwd=ROOT, timeout=60)
        self.assertEqual(out.returncode, 0, out.stderr[-600:])
        self.assertEqual(json.loads(out.stdout.strip().splitlines()[-1]), ["Swiss Cup", "UEFA Women’s Champions League qualifying", "World Cup qualifying (South America)", "Israeli Women’s Premier League", "Club friendlies", "Africa Cup of Nations", "Saudi First Division", "Argentine Super Cup", "Süper Lig", "Premier Lig maçları bu hafta Ligi"])


def _env():
    import os
    root = subprocess.run(["npm", "root", "-g"], capture_output=True, text=True).stdout.strip()
    return {**os.environ, "NODE_PATH": os.environ.get("NODE_PATH") or root}


if __name__ == "__main__":
    unittest.main()
