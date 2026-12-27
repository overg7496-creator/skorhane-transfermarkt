"""22 Aralık 2026 · Madde 10 ve 16: takımların eski sezonları ve Transferler sekmesi (Wikipedia sezon sayfaları, iki dil + Wikidata dizini).

Kök nedenler: /team eski sezonda yalnız TheSportsDB'nin birkaç maçını veriyor, /roster 404 dönüyordu; transfer listesi hiç yoktu.
"""
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FILES = "https://upload.wikimedia.org/wikipedia/commons/thumb/"


def run(script, *args):
    env = dict(os.environ)
    if script.endswith("_ui.js"):  # Playwright CI'da küresel kurulu
        env["NODE_PATH"] = subprocess.run(["npm", "root", "-g"], capture_output=True, text=True).stdout.strip()
    r = subprocess.run(["node", str(ROOT / "tests/js" / script), *args], capture_output=True, text=True, timeout=120, env=env)
    assert r.returncode == 0, r.stderr[-3000:]
    return json.loads(r.stdout.strip().splitlines()[-1])


class TeamSeasonTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.o = run("team_season_archive.mjs", str(ROOT / "SkorHane-Worker.js"))

    def test_league_matches_match_the_results_grid_and_keep_page_details(self):
        t, names = self.o["tra"], {"GAL": "Galatasaray", "FEN": "Fenerbahçe", "ANK": "Ankaragücü"}
        expected = sorted([names[a if h == "TRA" else h], int(h == "TRA"), x if h == "TRA" else y, y if h == "TRA" else x] for h, a, x, y in t["expect"])
        league = [m for m in t["m"] if m[5] == "L"]
        self.assertEqual(sorted([m[2], m[1], m[3], m[4]] for m in league), expected)
        self.assertEqual(t["jn"], [6, 6])                                  # sayfadaki altı lig maçının altısı da arşivdeki maçla birleşti
        self.assertTrue(all(m[0] and m[6].endswith(". hafta") for m in league))
        self.assertEqual([t["label"], t["lt"], t["ct"], t["years"]], ["2010/11", "Süper Lig", "Türkiye", 17])

    def test_table_row_equals_hand_calculation(self):
        rank = [r[0] for r in self.o["tra"]["row"]].index("TRA") + 1
        self.assertEqual((self.o["tra"]["lg"][0][1], self.o["tra"]["lg"][0][9]), (rank, dict(self.o["tra"]["row"])["TRA"]))

    def test_cups_friendlies_and_second_language_are_not_duplicated(self):
        rest = [m for m in self.o["tra"]["m"] if m[5] != "L"]
        self.assertEqual([[m[2], m[3], m[4], m[5], m[6]] for m in rest], [["Red Bull Salzburg", 1, 0, "Hazırlık maçları", ""], ["Boluspor", 3, 1, "Hazırlık maçları", ""], ["Ankaragücü", 2, 2, "Türkiye Kupası", "Grup aşaması"]])
        self.assertEqual(self.o["tra"]["src"], ["2010–11 Süper Lig", "2010–11 Trabzonspor season", "Trabzonspor 2010-11 sezonu"])

    def test_scorers_are_counted_from_fully_written_matches(self):
        t = self.o["tra"]
        self.assertEqual(t["sk"], "maç")
        self.assertEqual(sum(r[3] for r in t["sc"]), t["gol"])             # hazırlık maçı golleri sayılmaz
        self.assertEqual(sum(r[2] for r in t["sc"]), t["gol"] + 2)         # + iki kupa golü
        self.assertEqual(self.o["score"]["ok"]["k"], "maç")
        self.assertEqual(self.o["score"]["clash"], {"k": "künye", "r": [["Ronaldo", "", 42, None]]})

    def test_transfers_follow_the_page_and_never_guess_a_fee(self):
        rows = {r[1]: r for r in self.o["tra"]["tr"]}
        self.assertEqual(rows["Onur Kıvrak"][:10], [1, "Onur Kıvrak", "", "KL", "Karşıyaka", "Karşıyaka S.K.", "2010-07-01", "b", 1250000, "€"])
        self.assertEqual(rows["Serkan Balcı"][7:9], ["", 0])               # bedel yazılmamış → "Bedel açıklanmadı"
        self.assertEqual([rows["Jajá"][7], rows["Arkadiusz Głowacki"][7], rows["Gökdeniz Karadeniz"][7]], ["k", "s", "d"])
        self.assertEqual(rows["Gökdeniz Karadeniz"][0], 0)                 # giden
        self.assertEqual(rows["Arkadiusz Głowacki"][6], "")                # sezonun dışındaki (yanlış yazılmış) yıl gösterilmez
        self.assertEqual(self.o["moved"], ["", "2016-08-30", "2016-01-10", "2015-12-20", ""])
        self.assertEqual(self.o["fee"], [["b", 1250000, "€"], ["b", 200000, "€"], ["b", 3500000, "£"], ["s", 0, ""], ["k", 0, ""], ["d", 0, ""], ["u", 0, ""], ["", 0, ""], ["b", 1500000, "€"], ["a", 0, ""], ["k", 2000000, "€"]])

    def test_wrong_page_other_sport_and_womens_team_are_refused(self):
        self.assertEqual((self.o["fen"]["found"], self.o["fen"]["tr"], self.o["fen"]["m"], self.o["fen"]["src"]), (True, None, 6, ["2010–11 Süper Lig"]))
        self.assertEqual(self.o["gal"], [])                                # yalnız kadın futbol ve voleybol sayfası var
        self.assertEqual(self.o["tra"]["pages"], [2010])                   # basketbol sezonu dizine girmedi
        self.assertFalse(self.o["none"]["found"] or self.o["bad"]["found"] or self.o["future"]["found"])

    def test_relegated_club_keeps_its_history_across_leagues(self):
        years = self.o["ank"]["years"]
        self.assertEqual([[y, c] for y, c, _ in years if y in (2011, 2012)], [[2012, "tur.2"], [2011, "tur.1"]])
        self.assertEqual((len(years), self.o["ank"]["cn"]), (17, {"tur.1": "Süper Lig", "tur.2": "TFF 1. Lig"}))
        self.assertEqual((self.o["down"]["code"], self.o["down"]["lt"], self.o["down"]["m"]), ("tur.2", "TFF 1. Lig", 6))

    def test_crests_are_not_mixed_between_clubs(self):
        self.assertEqual(self.o["tra"]["e"], "e997")
        self.assertRegex(self.o["tra"]["m"][-1][7], r"^e2d6f896[0-9a-f]{56}$")   # "e2…" ile başlayan dosya adı ESPN kimliği sanılmaz
        self.assertEqual(self.o["same"], [False, False, True, False])

    def test_squad_figures_are_used_only_when_consistent(self):
        s, none = self.o["squad"], [[None, None]] * 3
        self.assertEqual((s["ok"], s["abandoned"], s["career"], s["sure"][0]), ([[30, 15], [28, 8], [20, 5]], none, none, [30, 15]))
        self.assertEqual(self.o["nation"], ["Türkiye", "Hırvatistan", "Brezilya", "", "İspanya"])

    def test_old_league_names_and_rounds_are_turkish(self):
        self.assertEqual(self.o["lt"], ["Millî Lig", "Türkiye 1. Ligi", "First Division", "Second Division", "Premier Lig", "Premier Division"])
        self.assertEqual(self.o["round"], ["Çeyrek final · 1. maç", "Son 16", "H Grubu", "7. hafta", "2. eleme turu", "", "5. hafta", "Yarı final · 2. maç"])

    def test_pages_are_read_once_and_index_is_asked_once(self):
        self.assertEqual((self.o["reread"], self.o["index"]), (0, 1))
        self.assertEqual(self.o["faces"]["Burak Yılmaz"], ["Burak Y.jpg", "1985-07-15"])

    def test_opening_a_team_never_reads_a_whole_table(self):
        # Günlük 5 milyon satır okuma hakkı: 22 Ara'da bir takım ekranı ≈13.000 satır okuyordu (bütün lig tabloları ve madde adları).
        self.assertEqual(self.o["userScans"], [])
        for q in self.o["fillScans"]:  # doldurmada yalnız tek seferlik kurulum, 12 saatte bir yer denetimi ve bekleyenleri tutan küçük dizinler
            self.assertRegex(q, r"USING INDEX (arsw|atnw)\b|SELECT DISTINCT code FROM ars WHERE st<9 ORDER BY code|SELECT code,tm FROM ars WHERE st<9$|SUM\(n\)")

    def test_idle_time_survives_sleep_and_filling_stops_at_60_percent(self):
        s = self.o["sleep"]
        self.assertTrue(s["idle"])
        self.assertGreater(s["wait"], 0)
        self.assertEqual(s["scans"], [])
        self.assertEqual((self.o["paused"], self.o["resumed"], self.o["sleepWiki"]), ("do-row-read", True, 0))


class TeamSeasonScreenTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "s.json"
            f.write_text(json.dumps(run("team_season_archive.mjs", str(ROOT / "SkorHane-Worker.js"))["sample"]), encoding="utf-8")
            cls.o = run("team_season_ui.js", str(ROOT / "public/index.html"), str(f))
        cls.runs = cls.o["runs"]

    def test_no_errors_overflow_or_small_buttons(self):
        self.assertEqual([(r["w"], r["errors"], r["bad"]) for r in self.runs], [(w, [], []) for w in (360, 390, 412, 430)])

    def test_transfers_tab_shows_counts_and_rows(self):
        for r in self.runs:
            self.assertIn("Transferler", r["tabsNow"])
            self.assertEqual([s[:2] for s in r["now"]["sums"]], [["Gelen", "4"], ["Giden", "1"]])
            green, red = ([int(v) for v in s[2][4:-1].split(",")] for s in r["now"]["sums"])
            self.assertTrue(green[1] > green[0] and red[0] > red[1])      # gelen yeşil, giden kırmızı
            self.assertEqual(len(r["now"]["rows"]), 4)
            self.assertIn("SB Serkan Balcı Fenerbahçe Orta Saha Bedel açıklanmadı 5 Oca 2011", r["now"]["rows"])
            self.assertEqual(r["nowOut"]["rows"], ["GK Gökdeniz Karadeniz Rubin Kazan Orta Saha Kiralıktan dönüş 10 Tem 2010"])

    def test_past_season_opens_with_one_request(self):
        for r in self.runs:
            self.assertEqual(len(r["seasonReqs"]), 1)
            self.assertEqual(r["seasons"], [18, "2026/27", "2009/10"])
            self.assertEqual(r["tabs"], ["Özet", "Maçlar", "Puan Durumu", "İstatistikler", "En İyi Oyuncular", "Kadro", "Transferler", "Başarılar"])
            self.assertIn("4. sırada tamamladı", r["overview"])
            self.assertEqual(r["histNow"], 17)

    def test_matches_table_and_leaders(self):
        for r in self.runs:
            self.assertEqual((len(r["matches"]), r["chips"], r["cup"]), (7, ["Resmî maçlar", "Süper Lig 6", "Türkiye Kupası 1", "Hazırlık maçları 2"], 1))
            self.assertEqual([x.split("|")[1] for x in r["table"]], ["Galatasaray", "MKE Ankaragücü", "Fenerbahçe", "Trabzonspor"])
            self.assertEqual([x.endswith("*") for x in r["table"]], [False, False, False, True])
            self.assertEqual(r["leaders"][0], "1 Burak Yılmaz Ligde 4 gol 4")
            self.assertIn("17 Burak Yılmaz Türkiye · 24 yaş 4 gol", r["squad"])

    def test_photos_use_the_direct_address_and_are_credited(self):
        self.assertTrue(self.o["thumb"].startswith(FILES))
        for r in self.runs:
            self.assertIn(self.o["thumb"], r["faces"])                     # Special:FilePath (üç istek) yerine tek istek
            self.assertFalse([u for u in r["imgs"] if "Special:FilePath" in u])
            self.assertEqual(r["credit"], "Fotoğraf: Wikimedia Commons (Burak Yılmaz, Umut Bulut)")

    def test_failure_and_missing_season_are_told_apart(self):
        for r in self.runs:
            self.assertEqual(r["fail"], ["err", "Sezona ulaşılamadı\nBağlantı gelince yeniden dene.\nTekrar dene"])
            self.assertIn("Bu takımın 2015/16 sezonu kaynaklarda bulunamadı.", r["none"])


class TransferListTests(unittest.TestCase):
    """Madde 16: kulüp sayfası + Türkçe lig listesi + İngilizce ülke listesi + Wikidata tek listede birleşir; hiçbir hareket iki kez sayılmaz."""

    @classmethod
    def setUpClass(cls):
        cls.o = run("team_moves.mjs", str(ROOT / "SkorHane-Worker.js"))

    def names(self, team, side):
        return [r[1] for r in self.o[team]["tr"] if r[0] == side]

    def test_current_season_is_prepared_before_anyone_asks(self):
        self.assertEqual(sorted(self.o["idx"]), ["dizin eng", "dizin tur"])          # ülke dizinleri dakikada bir, kullanıcı gelmeden
        self.assertEqual([w for w in self.o["warm"] if w != "kulüp kimlikleri"][:3], ["tur listeleri hazır", "tur.1 güncel 2/6", "eng listeleri hazır"])
        self.assertFalse([q for q in self.o["quiet"] if "transferleri" in q or "List of" in q])   # kullanıcı istediğinde liste sayfası yeniden okunmaz
        self.assertEqual((self.o["first"]["found"], self.o["net"]), (True, {"index": 2, "titles": 1}))
        self.assertIn("max-age=600", self.o["keep"][0])                       # listesi henüz birleşmemiş yanıt saatlerce saklanmaz

    def test_five_seasons_are_read_in_the_background_for_player_profiles(self):
        # Madde 17: oyuncu ekranındaki tarih ve bedel kulüplerin liste sayfalarından gelir; sayfalar kimse kulübü açmadan, ülke ülke ve bir kez okunur
        mv = self.o["mv"]
        self.assertEqual(mv["paused"], ["do-row-write", ""])                   # günün yazma payı dolmuşsa hiç istek gitmez
        self.assertEqual(mv["log"], ["eng:2025 hazır", "eng:2024 hazır", "tur:2023 hazır", "eng:2023 hazır", "tur:2022 hazır", "eng:2022 hazır", ""])   # yeniden eskiye; çalışma başına tek ülke sezonu
        self.assertEqual((mv["again"], mv["quiet"], mv["left"]), ([""], 0, [0, 0, 0, 0, 0]))   # okunan sezon için yeniden istek yok
        self.assertEqual(mv["week"], ["tur:2026 hazır", "eng:2026 hazır"])       # süren sezonun listeleri haftalık yenilenir, eskiler yenilenmez
        self.assertEqual(mv["status"], [2, True, True, True])

    def test_leftovers_of_last_year_are_not_shown(self):
        # İngilizce 2026 yaz sayfası 2025'ten kopyalanmış: Onuachu, Sané, Muslera… geçen yılın transferi.
        shown = {r[1] for t in ("tra", "gal", "sam", "goz") for r in self.o[t]["tr"]}
        self.assertFalse(shown & {"Paul Onuachu", "Wagner Pina", "Leroy Sané", "Fernando Muslera", "Logi Tómasson", "Eski Oyuncu", "Öteki Eski"})
        self.assertEqual(self.o["left"], [7, 0])
        self.assertEqual([r[1] for r in self.o["prev"]], ["Paul Onuachu", "Wagner Pina"])            # kendi yılında duruyorlar

    def test_same_person_under_two_spellings_is_counted_once(self):
        self.assertEqual(self.names("tra", 1), ["Mohamed Salah", "Bedelsiz Gelen", "Tammy Kiralık", "Tammy Kiralık"])
        self.assertEqual(self.names("gal", 1), ["Aleksey Batrakov", "Rafael Leão", "Lesley Ugochukwu", "Jankat Yılmaz"])
        self.assertEqual(self.o["alike"], [True, True, False, False, False])

    def test_loan_and_purchase_in_one_season_stay_apart(self):
        tammy = [r for r in self.o["tra"]["tr"] if r[1] == "Tammy Kiralık"]
        self.assertEqual([(r[0], r[6], r[7]) for r in tammy], [(1, "k", 2000000), (1, "b", 15000000), (0, "d", 0)])
        self.assertEqual(self.o["fee"], [["k", 2000000, "€"], ["", 0, ""], ["b", 5000000, "€"], ["k", 0, ""], ["s", 0, ""], ["d", 0, ""], ["s", 0, ""]])

    def test_press_claims_and_free_words_are_not_fees_or_clubs(self):
        rows = {r[1]: r for r in self.o["tra"]["tr"]}
        self.assertEqual(rows["Mohamed Salah"][6:], ["s", 0])                # dipnottaki 9 milyon € gösterilmez
        self.assertEqual(rows["Bedelsiz Gelen"][4], "")                      # "Bedelsiz" kulüp adı değildir
        self.assertEqual(self.o["sam"]["tr"], [[1, "Elliot Watt", "tr:Elliot Watt", "", "Motherwell", "", "u", 0], [0, "Franck Atoen", 0, "OS", "Dunkerque", "", "k", 0]])

    def test_clubs_without_own_list_use_other_clubs_and_career_records(self):
        self.assertEqual((self.names("goz", 1), self.names("goz", 0), self.o["goz"]["ti"]), (["Harry Yedek", "Yedek Oyuncu"], ["Uğur Kaan Yıldız"], ["x", "x"]))
        # Başka ülkenin listesinden yansıyan harekette karşı kulübün arması o ülkenin kulüplerinde aranır (Breiðablik – Norrköping boş kalıyordu)
        self.assertEqual(self.o["art"], [["Harry Yedek", "Liverpool", "e364"], ["Yedek Oyuncu", "Trabzonspor", "e997"], ["Uğur Kaan Yıldız", "Kocaelispor", ""]])
        self.assertEqual((self.names("kay", 1), self.names("kay", 0), self.o["kay"]["ti"]), (["Kariyer Oyuncusu"], ["Uğurcan Kale"], ["q", "x"]))
        self.assertEqual((self.names("liv", 1), self.names("liv", 0), self.o["liv"]["ti"]), (["Uğurcan Kale"], ["Mohamed Salah", "Harry Yedek"], ["w", "w"]))

    def test_split_pages_windows_and_old_formats(self):
        self.assertEqual([r[1] for r in self.o["split"]["tr"]], ["Haziran Oyuncusu", "İkinci Haziran", "Temmuz Oyuncusu"])
        self.assertEqual((self.o["scope"]["rows"], self.o["scope"]["x"][0][2:]), (1, [1, "Zinedine Zidane", "Juventus", "2001-07-01", "b"]))
        self.assertEqual([(r[3], r[5]) for r in self.o["winter"]["x"]], [("Eylül Kiralığı", "2010-09-03"), ("Ocak Transferi", "2011-01-31")])
        self.assertEqual(self.o["winter"]["old"], 1)                          # 2009 tarihli satır 2010/11 listesine girmez
        self.assertEqual([r[3:6] for r in self.o["months"]["x"]], [["Hamilton", "", "Y"], ["Kış Oyuncusu", "Sivasspor", "K"], ["Kış Oyuncusu", "Kayserispor", "K"]])
        self.assertEqual(self.o["once"], [["OS", "X", "2026-07-01", "k"], ["", "Y", "", "k"], ["", "X", "", "b"]])

    def test_positions_come_from_wikidata_when_the_list_has_none(self):
        self.assertEqual((self.o["tra"]["fc"]["tr:Felipe Augusto"], self.o["wpos"]), (["", "2004-01-01", "OSFV"], ["OSFV", "KL", "", ""]))

    def test_turkish_titles_match_exact_club_names_only(self):
        self.assertEqual((self.o["pages"], self.o["galPages"]), ([2026, 2012], [2026]))   # Kayseri Erciyesspor (2010) ve kadın takımı (2024) karışmaz

    def test_different_clubs_with_one_short_name_stay_apart(self):
        self.assertEqual(self.o["lk"], ["malaga", "cd malaga", "cd malaga", "vitoria", "vitoria fc", "erzurumspor 1968", "erzurumspor", "toulouse", "toulouse 1937 67", "america futebol clube mg", "america futebol clube rn", "fenerbahce", "albion rovers", "bradford park avenue", "bradford city", "trabzonspor", "rangers", "ancona"])
        self.assertEqual(self.o["ledger"], [True, False, 0])                  # kulüp defteri bir kez yeniden kurulur, eski anahtar kalmaz

    def test_renamed_club_keeps_its_old_seasons(self):
        goztepe, eyup, chelsea, everton, kayseri = self.o["hist"]
        self.assertEqual((goztepe, kayseri), ([2025, 2024], [2025, 2024]))    # "Göztepe A.Ş." maddesi "Göztepe S.K."ye yönleniyor
        self.assertEqual(eyup, [])                                            # yalnız baraj grubunda oynayan kulüp o ligin takımı değildir
        self.assertEqual(chelsea, [2025])                                     # kuruluşundan önceki sezon, başka adla: birleşen eski kulüp
        self.assertEqual(everton, [2025, 2024])                               # bağlantı kulübün sezon sayfasına gidiyor

    def test_second_table_without_heading_is_named(self):
        self.assertEqual(self.o["groups"], [["", 6], ["Baraj Grubu", 3]])
        self.assertEqual(self.o["names"], [["", "Baraj Grubu"], ["Normal Sezon", "Şampiyonluk Grubu", "Orta Grup", "Küme Düşme Grubu", "Baraj Grubu"], ["1. Grup", "2. Grup", "Final Grubu"], [""], ["Doğu Konferansı", "Batı Konferansı"]])


class TransferListScreenTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "m.json"
            f.write_text(json.dumps(run("team_moves.mjs", str(ROOT / "SkorHane-Worker.js"))["sample"]), encoding="utf-8")
            cls.runs = run("team_moves_ui.js", str(ROOT / "public/index.html"), str(f))["runs"]

    def test_no_errors_overflow_or_small_buttons(self):
        self.assertEqual([(r["w"], r["errors"], r["bad"]) for r in self.runs], [(w, [], []) for w in (360, 390, 412, 430)])

    def test_rows_appear_at_once_and_grow_when_lists_arrive(self):
        for r in self.runs:
            self.assertEqual((len(r["first"]["rows"]), r["first"]["wait"], len(r["full"]["rows"]), r["full"]["wait"]), (2, True, 4, False))
            self.assertEqual([s[:2] for s in r["full"]["sums"]], [["Gelen", "4"], ["Giden", "1"]])
            self.assertEqual([s[0] for s in r["full"]["seg"]], ["Gelen", "Giden"])
            self.assertEqual(r["out"]["rows"], ["MI Mauro Icardi Kulüpsüz kaldı Forvet Serbest 30 Haz 2026"])
            self.assertIn("LU Lesley Ugochukwu Burnley Orta Saha Kiralık 13 Tem 2026", r["full"]["rows"])

    def test_partial_lists_say_so_and_every_source_is_named(self):
        for r in self.runs:
            self.assertEqual((r["full"]["note"], len(r["thin"]["rows"])), ("", 2))
            self.assertIn("liste eksik olabilir", r["thin"]["note"])
            self.assertEqual(r["full"]["src"], ["Wikipedia – 2026–27 Galatasaray S.K. season", "Türkçe Vikipedi – 2026-27 Süper Lig transferleri"])
            self.assertEqual(len(r["thin"]["src"]), 3)
            self.assertIn("CC BY-SA 4.0", r["thin"]["lic"])


if __name__ == "__main__":
    unittest.main()
