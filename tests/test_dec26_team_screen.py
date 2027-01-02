"""Madde 23 (26 Ara): takım ekranının verisi tek istekte (/team-screen).

Kök neden (7 kulüpte ölçüldü): ekran altı ayrı uç soruyor, her biri takımı adıyla yeniden arıyordu. ESPN'de olmayan liglerin kulüplerinde (İzlanda, TFF 1. Lig …) maç ve tablo boş geliyor,
Türkiye Kupası hiç görünmüyordu. Artık kimlik bir kez belirlenir, maçlar lig ve kupa ekranlarının listelerinden süzülür.
Beklenen değerler elle yazılmıştır: lig sonuçları kurulan listeden sayılır, oyuncu toplamları PitchAPI'nin gerçek olay yanıtından ayrıca hesaplanır."""
import json
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKER = ROOT / "SkorHane-Worker.js"


@unittest.skipUnless(shutil.which("node"), "node gerekli")
class TeamScreenTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        p = subprocess.run(["node", "--no-warnings", "--experimental-sqlite", str(ROOT / "tests/js/team_book.mjs"), str(WORKER)], capture_output=True, text=True, timeout=150)
        if p.returncode:
            raise AssertionError(p.stderr[-3000:])
        cls.r = json.loads(p.stdout.strip().splitlines()[-1])

    def test_all_competitions_in_one_list(self):
        g = self.r["gs"]
        self.assertEqual((g["status"], g["wait"], g["year"]), (200, False, [2026, 2026]))
        self.assertEqual(g["comps"], [["tur.1", "Süper Lig", "league", 3], ["uefa.champions", "UEFA Şampiyonlar Ligi", "league", 3], ["tur.cup", "Türkiye Kupası", "cup", 2],
                                      ["uefa.super_cup", "UEFA Süper Kupa", "cup", 1], ["club.friendly", "Kulüp Hazırlık Maçları", "friendly", 1]])
        self.assertEqual(g["matches"], [
            ["2026-07-20T17:00", "club.friendly", "Galatasaray", "Ajax", 2, 2, "FT"],
            ["2026-08-12T19:00", "uefa.super_cup", "Real Madrid", "Galatasaray", 1, 1, "PEN"],
            ["2026-09-16T19:00", "uefa.champions", "Arsenal", "Galatasaray", 2, 0, "FT"],
            ["2026-10-09T17:00", "tur.1", "Galatasaray", "Kasımpaşa", 3, 1, "FT"],
            ["2026-11-01T16:00", "tur.1", "Trabzonspor", "Galatasaray", 0, 2, "FT"],
            ["2026-12-09T20:00", "uefa.champions", "Galatasaray", "Real Madrid", 1, 1, "FT"],
            ["2026-12-23T17:30", "tur.cup", "Galatasaray", "Muşspor", 7, 0, "FT"],
            ["2027-01-13T17:30", "tur.cup", "Trabzonspor", "Galatasaray", None, None, "NS"],
            ["2027-01-17T17:00", "tur.1", "Galatasaray", "Trabzonspor", None, None, "NS"],
            ["2027-01-20T20:00", "uefa.champions", "Real Madrid", "Galatasaray", None, None, "NS"]])
        self.assertEqual(len(set(g["ids"])), len(g["ids"]))  # her maç bir kez
        self.assertTrue(g["mine"])  # her satırda kulübün hangi taraf olduğu bilinir
        self.assertEqual(g["pens"]["score"], {"penalty": {"home": 3, "away": 4}})
        self.assertEqual(sorted(g["sources"]), ["ESPN", "PitchAPI", "Wikipedia"])
        self.assertEqual(self.r["equal"], [3, True, 2, True])  # aynı maç lig ve kupa ekranında aynı kimlik, saat ve skorla durur

    def test_identity_info_and_squad(self):
        g = self.r["gs"]
        t = g["team"]
        self.assertEqual((t["id"], t["espn"], t["name"], t["code"], t["league"], t["country"]), ("t_15TWxO", "432", "Galatasaray", "tur.1", "Süper Lig", "Türkiye"))
        i = g["info"]
        self.assertEqual((i["founded"], i["fullName"], i["stadium"], i["capacity"], i["president"], i["date"]), ("1905", "Galatasaray Spor Kulübü", "Rams Park", 53387, "Dursun Özbek", "2026-12-24"))
        self.assertEqual(g["coach"], [{"name": "Okan Buruk", "wiki": "Okan Buruk"}])
        self.assertEqual(g["squad"], [["p_1", "Mauro Icardi", 9, 4, "Arjantin", 0, True], ["p_2", "Uğurcan Çakır", 1, 1, "Türkiye", 0, True], ["p_3", "Giden Oyuncu", 6, 2, "", "Trabzonspor", False]])
        # Piyasa değeri aynı yanıtta gelir; bilinmeyen değer 0'dır (ekranda yazılmaz), başka oyuncunun değeri bağlanmaz
        self.assertEqual(g["worth"], [["p_1", 3500000, 14], ["p_2", 0, 14], ["p_3", 0, 14]])

    def test_season_numbers(self):
        s, raw = self.r["gsStats"], self.r["raw"]
        # [değer, daha yüksek takım, daha düşük takım, takım sayısı, ortalama]; Galatasaray 3-1 ve 2-0, Kasımpaşa ile Trabzonspor bir beraberlik, birer yenilgi
        self.assertEqual(s["S"]["wins"], [2, 0, 2, 3, 0.67])
        self.assertEqual(s["S"]["losses"], [0, 2, 0, 3, 0.67])
        self.assertEqual(s["S"]["goals"], [5, 0, 2, 3, 2.67])
        self.assertEqual(s["S"]["conceded"], [1, 2, 0, 3, 2.67])
        self.assertEqual(s["S"]["clean_sheets"], [1, 0, 2, 3, 0.33])
        self.assertEqual(s["S"]["points_pm"], [3, 0, 2, 3, 1.33])
        t = s["table"]
        self.assertEqual((t["rank"], t["size"], t["me"], t["row"]), (1, 3, 0, [2, 2, 0, 0, 5, 1, 6, 0]))
        self.assertEqual([r[2] for r in t["rows"]][0], "Galatasaray")
        self.assertTrue(all(r[3].startswith("https://cdn.pitchapi.dev/") for r in t["rows"]))
        self.assertEqual((s["goals"], s["yellow"]), (raw["goals"], raw["yellow"]))
        self.assertEqual((raw["goals"], raw["yellow"], raw["own"]), (3, 2, 0))
        self.assertEqual((s["players"], s["minutes"]), (16, 11 * 90 - 25))  # 11 + 5 oyuncu; Torreira 65. dakikada kırmızı kart gördü
        self.assertEqual(s["len"], [19 + s["pk"]])

    def test_same_club_from_every_door(self):
        w = self.r["who"]
        full = ["t_15TWxO", "Galatasaray", ["tur.1", "uefa.champions", "tur.cup", "uefa.super_cup", "club.friendly"]]
        self.assertEqual(w["espn"], full)
        self.assertEqual(w["name"], full)
        self.assertEqual(w["accent"], ["t_0Re9DV", "Kasımpaşa", ["tur.1", "tur.cup"]])
        self.assertEqual(w["wide"], ["t_vik", "Vikingur Reykjavik", ["isl.1", "uefa.europa.conf_qual"]])
        self.assertEqual(w["twin"][:2], ["t_nac1", "Nacional"])  # kendi ligi adaşlardan birini seçtirir

    def test_never_someone_elses_matches(self):
        w = self.r["who"]
        self.assertEqual(w["faroe"], ["", "Vikingur", ["uefa.europa.conf_qual"]])  # Faroe takımı; İzlanda kulübünün lig maçları bağlanmaz
        self.assertEqual(w["women"], ["", "Arsenal", ["eng.w.fa"]])
        self.assertEqual(w["womenName"], [False])  # kadınlar kupasından yalnız adla gelen kulübe erkek takımının maçı verilmez
        self.assertEqual(w["twins"], [False])  # iki adaş kulüp: seçim yapılmaz
        self.assertEqual(w["other"], [False])  # başka ESPN kimlikli adaş
        self.assertEqual(w["nobody"], [False])

    def test_leagues_without_espn_nations_and_clubs_outside_the_store(self):
        v = self.r["vik"]
        self.assertEqual([m[0] for m in v["matches"]], ["2026-04-20T19:15", "2026-07-08T19:00", "2026-10-24T14:00"])
        self.assertNotIn(5, [m[4] for m in v["matches"]])  # adaşın 5-0'lık maçı karışmaz
        n = self.r["nat"]
        self.assertEqual((n["team"]["name"], n["team"]["nat"], n["coach"]), ("Türkiye", 1, ["Vincenzo Montella"]))
        self.assertEqual((n["info"]["captain"], n["info"]["mostCaps"], n["info"]["topScorer"]), ("Hakan Çalhanoğlu", ["Rüştü Reçber", 120], ["Hakan Şükür", 51]))
        self.assertEqual([c[0] for c in n["comps"]], ["fifa.world", "uefa.nations", "fifa.friendly"])  # U21 takımının maçı A takımına yazılmaz
        self.assertEqual([m[6] for m in n["matches"]], ["FT", "FT", "FT", "PST", "NS"])
        self.assertEqual(self.r["nat2"], ["t_tur", n["comps"]])

    def test_national_squad_is_linked_by_id(self):
        # ESPN'in harfsiz adı değil bizim kartımızdaki ad, fotoğraf ve kulüp; kartı olmayan oyuncu ESPN'in yazdığıyla kalır, uyruk satırı yazılmaz
        n = self.r["nat"]
        self.assertEqual([[r[0], r[1], r[2], r[3], r[6], r[7], r[8], r[14]] for r in n["squad"]], [
            ["p_2", "Uğurcan Çakır", 23, "Kaleci", "1996-04-05", "", 191, "Galatasaray"],
            ["p_3", "Giden Oyuncu", None, "DF", "", "", 0, "Trabzonspor"],
            ["", "Kart Yok", 7, "FW", "2005-01-02", "", 178, ""]])
        self.assertTrue(n["squad"][0][5].startswith("https://")); self.assertEqual({len(r) for r in n["squad"]}, {15})
        self.assertEqual([n["squadOf"], n["at"], self.r["natAsk"]], ["uefa.nations", "2026-12-26", [1, 1]])  # kadro 12 saat saklanır
        self.assertEqual(self.r["nat3"], [["p_2", "p_3", ""], 0])

    def test_world_cup_groups_come_from_the_official_ledger(self):
        w = self.r["world"]
        self.assertEqual([w["type"], w["official"], w["rounds"]], ["groups", "ESPN", 0])
        self.assertEqual([t[0] for t in w["tables"]], ["A Grubu", "D Grubu"])
        self.assertEqual(w["tables"][1][1], [[1, "t_tur", 2, 4], [2, "t_usa", 1, 1], [3, "t_aus", 1, 0]])
        t = self.r["nat"]["table"]
        self.assertEqual([t["name"], t["size"], t["rank"], t["row"][:4]], ["D Grubu", 3, 1, [2, 1, 1, 0]])
        y = self.r["york"]
        self.assertEqual([c[0] for c in y["comps"]], ["eng.5", "eng.fa"])  # kulübün kendi ligi başta
        self.assertEqual((y["table"]["rank"], y["table"]["row"], y["tbd"]), (1, [1, 1, 0, 0, 2, 0, 3, 0], "TBD"))

    def test_clubs_whose_league_is_outside_the_store(self):
        """26 Ara canlı denetim: Macaristan, Bulgaristan, Ukrayna … kulüplerinde kendi ligi hiç görünmüyor, Avrupa kupası maçları bağlanmıyordu."""
        s = self.r["small"]
        for door, name in (("home", "Ferencváros"), ("cup", "Ferencvaros")):  # kendi liginden de Avrupa kupasından da aynı kulüp
            f = s[door]
            self.assertEqual((f["id"], f["name"], f["code"], f["country"]), ("t_fer", name, "hun.1", "Macaristan"))
            self.assertEqual(f["comps"], [["hun.1", 0, 1], ["uefa.champions", 1, 0]])  # Wikipedia lig sayfasında sonuçların günü yazmaz: 1 tarihsiz sonuç
            self.assertEqual(f["matches"], [["2026-10-21T19:00", "uefa.champions", "Ferencvaros", "Arsenal", 1, 2, "FT"]])
            self.assertEqual(f["undated"], [["Ferencváros", "t_fer", "Paks", 2, 0]])
            self.assertEqual((f["table"]["rank"], f["table"]["size"], f["table"]["row"]), (1, 2, [1, 1, 0, 0, 2, 0, 3, 0]))
            self.assertEqual((f["info"]["founded"], f["info"]["stadium"], f["info"]["capacity"]), ("1899", "Ferencváros Stadion", 23700))  # lig sayfasının bağlantı verdiği madde
            self.assertEqual(f["coach"], [{"name": "Robbie Keane", "wiki": ""}])  # maddede bağlantısız yazılmış
        self.assertEqual((s["twin"]["id"], s["twin"]["comps"], s["twin"]["table"]["rank"]), ("", [["bul.1", 0, 1]], 2))  # CSKA 1948'e CSKA Sofia'nın Avrupa maçı yazılmaz
        self.assertEqual((s["sofia"]["id"], [c[0] for c in s["sofia"]["comps"]]), ("t_cska", ["bul.1", "uefa.champions"]))
        self.assertEqual((s["sabah"]["code"], s["sabah"]["country"]), ("aze.1", "Azerbaycan"))  # adaşı Malezya'da; UEFA kupası yalnız UEFA ülkesinde aranır
        self.assertEqual((s["malay"]["id"], s["malay"]["code"], s["malay"]["matches"]), ("", "mys.1", []))
        self.assertEqual((s["nacional"]["code"], s["nacional"]["comps"]), ("uru.1", [["uru.1", 1, 0], ["conmebol.libertadores", 1, 0]]))  # ESPN numarası kendi liginde de geçiyor
        self.assertNotIn("stadium", self.r["nat"]["info"])  # "Various" stat adı değildir

    def test_calendar_year_club_in_spring(self):
        s = self.r["spring"]
        self.assertEqual(s["before"], [2026, 2026, [["isl.1", 2], ["uefa.champions", 1]], ["2026-04-20T19:15", "2026-10-24T14:00", "2027-02-24T20:00"]])
        self.assertEqual(s["after"], [2027, 2027, [["isl.1", 1], ["uefa.champions", 1]], ["2027-02-24T20:00", "2027-04-10T19:15"]])  # yeni sezon + süren Avrupa kupası
        self.assertEqual(s["old"], [2026, 2027, [["isl.1", 2], ["uefa.champions", 1]]])

    def test_freshness_past_season_and_bad_requests(self):
        self.assertEqual(self.r["live"], {"cc": "public, max-age=60", "live": [["2026-12-26T09:30", "tur.1", "Kasımpaşa", "Trabzonspor", 1, 0, "1H"]]})
        p = self.r["past"]
        self.assertEqual((p["year"], p["comps"], [m[4:6] for m in p["matches"]]), (2025, [["tur.1", "Süper Lig", "league", 2]], [[4, 0], [1, 1]]))
        s = self.r["stats"]
        self.assertEqual((s["matches"], s["squad"], s["wins"]), (0, 0, [1, 0, 1, 2, 0.5]))
        self.assertEqual(self.r["bad"], [400, 400, 400])

    def test_cost_and_slow_sources(self):
        c = self.r["cost"]
        self.assertEqual(c["wiki"], ["Galatasaray S.K. (football)"])
        self.assertLessEqual(len(c["calls"]), 13)  # biri günde bir kez okunan yaş ve uyruk listesidir (Keşif Merkezi)
        self.assertEqual((self.r["again"]["wiki"], self.r["again"]["same"]), (0, True))  # kulüp maddesi 14 gün yeniden okunmaz
        self.assertEqual(self.r["hit"], {"calls": 0, "same": True})
        s = self.r["slow"]
        self.assertLess(s["ms"], 2300)  # Wikipedia 2,6 sn sürse de ekran beklemez
        self.assertEqual((s["info"], s["matches"], s["coach"], s["cc"]), (False, 10, ["Okan Buruk"], "public, max-age=60"))
        self.assertEqual(self.r["ready"], {"info": "1905", "wiki": 0})
        self.assertEqual(self.r["kept"], "1905")  # okunamayan madde eldeki bilgiyi silmez
        d = self.r["down"]
        self.assertEqual((d["found"], d["wait"], d["cc"], d["squad"]), (True, True, "public, max-age=15", 3))

    def test_club_box_of_real_articles(self):
        lime = ["32cd32"] * 4
        self.assertEqual(self.r["facts"], {
            "Esenler Erokspor": ["1959", "Esenler Erokspor Kulübü", "Esenler Stadium", 5296, "Zafer Topaloğlu", "Hikmet Karaman", lime],
            "Fenerbahçe S.K. (football)": ["1907", "Fenerbahçe Spor Kulübü", "Şükrü Saracoğlu Stadium", 47911, "Aziz Yıldırım", "Emre Belözoğlu", 0],
            "Galatasaray S.K. (football)": ["1905", "Galatasaray Spor Kulübü", "Rams Park", 53387, "", "Okan Buruk", ["270e8b", "270e8b", "000000", "000000"]],  # madde başkanı "owner" alanına yazmış: başkan diye gösterilmez
            "Göztepe S.K.": ["1925", "Göztepe Spor Kulübü", "Gürsel Aksel Stadium", 23376, "Rasmus Ankersen", "Stanimir Stoilov", 0],
            "Kasımpaşa S.K.": ["1921", "Kasımpaşa Sportif Faaliyetler A.Ş.", "Recep Tayyip Erdoğan Stadium", 14234, "Davut Dişli", "Alfred Schreuder", ["ffffff", "ffffff", "0000ff", "000066"]],
            "Suwon FC": ["2003", "Suwon Football Club", "Suwon Stadium", 11808, "Lee Jae-joon", "Park Kun-ha", ["94151c", "162752", "ffffff", "ffffff"]],
            "Trabzonspor": ["1967", "Trabzonspor Kulübü", "Papara Park", 41131, "Ertuğrul Doğan", "Thomas Reis", ["5a1129", "5a1129", "74b7e6", "74b7e6"]],
            "Al-Zulfi FC": ["1969", "Al-Zulfi FC", "", 3080, "Abdullah Al-Nasser", "Khalid Al-Koroni", 0],  # stat alanında yalnız şehir ve ülke yazıyor: stat adı diye gösterilmez
            "Club Nacional": ["1904", "Club Nacional", "Estadio Arsenio Erico", 7500, "Juan Carlos Galeano", "Víctor Bernay", 0],
        })


if __name__ == "__main__":
    unittest.main()
