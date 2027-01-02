"""Madde 23/1 (23 Ara): lig ve kupa ekranının yeni tasarımı ile saati açıklanmamış maçlar.

Tarayıcı bölümü canlıdan kaydedilmiş gerçek yanıtlarla (tests/fixtures/league_screen.json.gz) dört telefon genişliğinde çalışır."""
import json
import os
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def node_env():
    env = dict(os.environ, TZ="Europe/Istanbul")
    root = subprocess.run(["npm", "root", "-g"], capture_output=True, text=True).stdout.strip() if shutil.which("npm") else ""
    env["NODE_PATH"] = os.pathsep.join(x for x in (root, env.get("NODE_PATH", "")) if x)
    return env


def playwright_ready():
    return bool(shutil.which("node")) and subprocess.run(["node", "-e", "require('playwright')"], capture_output=True, env=node_env()).returncode == 0


@unittest.skipUnless(shutil.which("node"), "node gerekli")
class OpenKickoffTests(unittest.TestCase):
    """Kaynak yalnız günü bildirdiğinde uygulama ve web sitesi "03:00" gibi uydurma bir saat göstermez."""

    @classmethod
    def setUpClass(cls):
        p = subprocess.run(["node", str(ROOT / "tests/js/open_times.mjs"), str(ROOT / "SkorHane-Worker.js")], capture_output=True, text=True, timeout=120, env=node_env())
        if p.returncode:
            raise AssertionError(p.stderr[-3000:])
        cls.o = json.loads(p.stdout.strip().splitlines()[-1])

    def test_placeholder_hours_are_marked_as_unknown(self):
        self.assertEqual(self.o["tur"], {"played": "FT", "known": "NS", "midnight": "TBD", "dayonly": "TBD", "spaced": "TBD"})
        self.assertEqual(self.o["espn"], {"802": "TBD"})

    def test_midnight_utc_is_a_real_hour_in_the_americas(self):
        self.assertEqual(self.o["bra"], {"evening": "NS"})

    def test_the_website_says_so_too(self):
        self.assertEqual(self.o["site"], {"list": True, "clock": False, "says": True, "startDate": "2027-02-20"})


@unittest.skipUnless(playwright_ready(), "playwright gerekli")
class LeagueScreenTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        p = subprocess.run(["node", str(ROOT / "tests/js/league_screen_ui.js"), str(ROOT / "public/index.html"), str(ROOT / "tests/fixtures/league_screen.json.gz"),
                            str(ROOT / "tests/fixtures/league_stats.json.gz")], capture_output=True, text=True, timeout=300, env=node_env())
        if p.returncode:
            raise AssertionError(p.stderr[-3000:])
        o = json.loads(p.stdout.strip().splitlines()[-1])
        cls.sizes, cls.r, cls.s = o["sizes"], o["sizes"][0], o["states"]

    def test_four_phone_widths_in_both_themes_are_clean(self):
        # Taşma, bozuk metin, 44 pikselden küçük düğme, 11 pikselden küçük yazı ve betik hatası yok
        self.assertEqual([(r["w"], r["theme"], r["errors"], r["bad"]) for r in self.sizes],
                         [(360, "dark", [], []), (390, "light", [], []), (412, "dark", [], []), (430, "light", [], [])])
        for r in self.sizes[1:]:
            for key in ("tabs", "week", "open", "cup", "uru", "cwc", "hist"):
                self.assertEqual(r[key], self.r[key], (r["w"], key))

    def test_opening_a_league_costs_five_requests(self):
        # beş istek ekranı çizer (/find-book lig ekranının değil, aramanın günde bir kez arka planda indirdiği dizindir); altıncısı eksik fotoğrafların tek toplu sorgusudur ve ekran çizildikten sonra gider
        self.assertEqual([x for x in self.r["first"] if x != "/find-book"], ["/league", "/league-history", "/league-stats", "/pitch-fixtures", "/pitch-team-standings", "/player-photos"])

    def test_overview_opens_with_the_current_week(self):
        self.assertEqual(self.r["head"], ["Süper Lig", "Türkiye · 1. düzey lig", "2026/27"])
        self.assertEqual(self.r["cards"], ["17. Hafta", "Puan durumu", "Öne çıkan oyuncular", "Sayılarla sezon", "Şampiyonlar"])
        table, progress, numbers, champions, most = self.r["over"]
        self.assertEqual(table, ["Galatasaray", "Beşiktaş", "Trabzonspor", "Amed Sportif", "Kocaelispor"])
        self.assertEqual(progress, "144 / 306 maç oynandı 162 maç kaldı")
        self.assertEqual(numbers, ["18 Takım 429 Gol 2,98 Maç başı gol"])
        self.assertEqual([x.split()[-1] for x in champions], ["2025/26", "2024/25", "2023/24", "2022/23", "2021/22", "2020/21"])
        self.assertEqual([x for x in most if x], ["Galatasaray 20", "Beşiktaş 9", "Fenerbahçe 8"])

    def test_weeks_step_and_unknown_hours_are_not_invented(self):
        week, dates, days, rows, first = self.r["week"]
        self.assertEqual((week, dates, rows, first), ("17. Hafta", "15 – 18 Oca", 9, "20:00 Gaziantep FK Galatasaray"))
        self.assertEqual(days, ["15 Ocak Cuma", "16 Ocak Cumartesi", "17 Ocak Pazar", "18 Ocak Pazartesi"])
        self.assertEqual(self.r["prev"], ["16. Hafta", "MS Amed Sportif Göztepe 3 0", 9])
        self.assertEqual(self.r["open"], ["34. Hafta", ["—"] * 9, ["23 Mayıs 2027 Pazar"]])

    def test_tab_bar_and_week_picker_stay_on_top_and_back_restores_the_place(self):
        for r in self.sizes:
            top, bar, step = r["stick"]
            self.assertEqual((top, bar, step), (252, 54, 101), r["w"])
            self.assertEqual(r["title"], ["0", "1"], r["w"])  # lig adı aynı anda iki kez görünmez; başlık kayınca üst çubuğa geçer
            self.assertEqual(r["back"], ["match", ["league", "maclar", 252], "33. Hafta"], r["w"])

    def test_team_and_grid_views_and_the_favourite_star(self):
        self.assertEqual(self.r["seg"], ["Haftalar", "Takım", "Çizelge"])
        self.assertTrue(self.r["takim"][0].startswith("Galatasaray 34 maç"))
        self.assertEqual((self.r["takim"][1], self.r["cizelge"]), (34, [[19, 144]]))
        self.assertEqual(self.r["fav"], ["true", 1, "false"])
        self.assertEqual(self.r["hist"], [["Galatasaray 20", "Beşiktaş 9", "Fenerbahçe 8", "Bursaspor 1", "İstanbul Başakşehir 1"], 20])

    def test_a_cup_shows_its_rounds_and_its_source(self):
        c = self.r["cup"]
        self.assertEqual((c["head"], c["tabs"]), ("Türkiye · Ulusal kupa", "ozet,maclar,istat,tarihce,medya,ozetler"))
        self.assertEqual(c["road"], ["1. Tur 15 – 17 Eyl 20 maç", "2. Tur 6 – 8 Eki 31 maç", "3. Tur 27 Eki – 4 Kas 36 maç", "4. Tur 1 – 3 Ara 27 maç", "5. Tur 22 – 24 Ara 5 / 16 maç"])
        self.assertEqual(c["credit"], "Kaynak: Wikipedia – 2026–27 Turkish Cup (23 Aralık 2026, CC BY-SA 4.0)")
        self.assertEqual((c["first"], c["seg"], c["stats"]), (["maclar", "1. Tur", 20], ["Turlar", "Takım"], "Kupa ortalamaları 119 maç"))

    def test_title_counts_need_a_complete_list(self):
        # Türkiye Kupası listesinde sezonlar eksik: kulüplerin toplam kupası yanlış çıkacağı için yazılmaz, nedeni söylenir
        ranking, note, seasons = self.r["cup"]["hist"]
        self.assertEqual((ranking, seasons), ([], 20))
        self.assertRegex(note[0], r"^\d+ sezonun kaydı kaynakta yok; eksik sayı vermemek için kulüplerin toplam şampiyonlukları yazılmadı\.$")

    def test_stages_undated_results_and_tournaments_without_an_edition(self):
        self.assertEqual(self.r["uru"], ["2026", ["Apertura", "Intermedio", "Intermedio Finali", "Clausura", "Şampiyonluk Yarı Finali", "Şampiyonluk Finali"], "Şampiyonluk Finali", "Şampiyonluk Finali"])
        self.assertEqual(self.r["est"][:4], ["ozet,maclar,puan,istat,tarihce,medya,ozetler", "2026", ["Takım", "Çizelge"], 10])
        self.assertEqual(self.r["ger"], ["Almanya · Kadınlar 1. düzey lig", "Kaynak: OpenLigaDB (ODbL)"])
        self.assertEqual(self.r["cwc"], [2025, "2025", "Dünya · Kulüpler turnuvası", "Final"])

    def test_a_stale_table_is_shown_at_once_and_refreshed_once(self):
        self.assertEqual(self.s["stale"], [1, "FCI Levadia", 2, "Paide Linnameeskond"])

    def test_slow_failing_and_live_answers(self):
        s = self.s
        self.assertEqual(s["switch"], ["Primera División", True, "Süper Lig", 0, "Galatasaray"])  # yavaş yanıt başka ligin ekranına yazılmaz, dönüşte iskelet kalmaz
        self.assertTrue(s["same"])  # yeniden çizimde armalar yeniden yüklenmez
        self.assertEqual(s["hist"], [0, True, True])  # yanıt vermeyen tarihçe için art arda istek gönderilmez, düğme yeniden dener
        self.assertEqual(s["down"], ["Lig bilgisi alınamadı", "FCI Levadia"])
        self.assertEqual(s["land"], ["Türkiye · Ulusal kupa", True])
        self.assertEqual(s["live"], ["63", "2 1"])
        self.assertEqual(s["errors"], [])

    def test_english_interface_after_the_screen_is_redrawn(self):
        tabs, heads, progress, _, week, day, after, again, turkish = self.s["en"]
        self.assertEqual(tabs, "Summary,Matches,Standings,Statistics,Top players,Team of the week,History,Media,Highlights")
        self.assertEqual(heads, ["Matchweek 17", "Standings", "Top performers", "Season in numbers", "Champions"])
        self.assertEqual((progress, week, day, after, again, turkish), ("144 / 306 matches played 162 matches left", "Matchweek 17", "15 January Friday", "Matchweek 18", "Matchweek 17", "17. Hafta"))
        self.assertEqual(self.s["enErrors"], [])


if __name__ == "__main__":
    unittest.main()
