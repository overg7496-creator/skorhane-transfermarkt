"""Kariyer sezonları (26 Ara): takvim yılı liglerinde sezon etiketi, kaybolan lig satırları, U21 ve B takımı ayrımı. Satırlar gerçek oyuncu kayıtlarından."""
import unittest

from test_dec19_remaining import WORKER, node_json


class CareerSeasonTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r = node_json("career_seasons.mjs", WORKER, playwright=False)

    def rows(self, name):
        return [tuple(x) for x in self.r[name]["rows"]]

    def test_no_match_or_goal_is_lost(self):
        for name, d in self.r.items():
            if isinstance(d, dict) and "rows" in d:
                with self.subTest(oyuncu=name):
                    self.assertEqual((d["outApps"], d["outGoals"], d["even"]), (d["inApps"], d["inGoals"], True))   # satır toplamı = organizasyonların toplamı = kaynak

    def test_mls_league_and_cups_share_one_row(self):
        # Canlıda "2024/25 Real Salt Lake 6 maç" görünüyor, 25 maçlık lig satırı siliniyordu
        self.assertEqual(self.rows("gozo"), [
            ("2026/27", "Crystal Palace", 4, 0, "CGB 1,EL 0,GB1 3"), ("2026/27", "Crystal Palace U21", 3, 1, "GB21 2,GBFL 1"),
            ("2026", "Real Salt Lake City", 16, 6, "MLS1 16,USMX 0"), ("2025", "Real Salt Lake City", 31, 4, "CCL 2,MLS1 25,POUS 1,USMX 3"),
            ("2025", "Real Monarchs SLC", 1, 0, "MNP3 1"), ("2024", "Real Salt Lake City", 2, 0, "MLS1 1,MLSP 1"), ("2024", "Real Monarchs SLC", 16, 5, "MNP3 16")])

    def test_argentina_and_chile_changed_calendar(self):
        got = {(s, t): n for s, t, n, *_ in self.rows("batalla")}
        self.assertEqual(got[("2016", "CA River Plate")], 12)
        self.assertEqual(got[("2016/17", "CA River Plate")], 36)
        self.assertEqual((got[("2017/18", "Club Atlético Tucumán")], got[("2018/19", "Club Atlético Tigre")], got[("2019", "Unión La Calera")]), (18, 10, 31))
        self.assertEqual((got[("2020", "CD O'Higgins")], got[("2021", "CD O'Higgins")], got[("2023", "CA San Lorenzo de Almagro")], got[("2025/26", "Rayo Vallecano")]), (33, 13, 51, 47))
        self.assertEqual([x[0] for x in self.rows("chile")], ["2018", "2017", "2016/17", "2012"])

    def test_uruguay_transition_year(self):
        self.assertEqual([(x[0], x[1], x[2]) for x in self.rows("protesoni")], [
            ("2022", "CA Independiente", 16), ("2021", "CA Independiente", 6), ("2020", "CA Independiente", 8), ("2019/20", "CA Independiente", 3), ("2018/19", "CA Independiente", 5),
            ("2018", "Defensor Sporting Club", 21), ("2017", "Defensor Sporting Club", 13), ("2016", "Defensor Sporting Club", 10), ("2015/16", "Defensor Sporting Club", 5)])

    def test_uefa_cups_keep_their_own_season_at_calendar_clubs(self):
        self.assertEqual(self.rows("malmo"), [("2026", "Malmö FF", 33, 7, "SE1 28,SEC 5"), ("2025/26", "Malmö FF", 12, 2, "CLQ 4,EL 8"), ("2025", "Malmö FF", 20, 3, "SE1 20")])
        self.assertEqual([(x[0], x[2]) for x in self.rows("japan")], [("2026/27", 18), ("2026", 19), ("2025", 32), ("2024/25", 7), ("2021", 38)])

    def test_club_world_cup_and_leagues_cup(self):
        self.assertIn(("2019", "CR Flamengo", 55, 26, "BRA1 33,BRCG 8,CLI 12,KLUB 2"), self.rows("flamengo"))      # aralık 2019'daki kupa kendi yılında
        self.assertIn(("2025", "CA River Plate", 22, 7, "A1P1 2,ARCA 1,ARG1 10,CLI 6,KLUB 3"), self.rows("mastantuono"))
        self.assertEqual(self.rows("tijuana")[0], ("2023/24", "Club Tijuana", 16, 2, "MEXA 14,USMX 2"))              # ağustos 2023 kupası Meksika kulübünde yeni sezonun başı

    def test_last_club_of_a_calendar_season_is_on_top(self):
        self.assertEqual([(x[0], x[1]) for x in self.rows("order")], [("2026", "Nashville SC"), ("2026", "Austin FC"), ("2025", "Austin FC")])

    def test_unnamed_clubs_are_named_from_our_own_records(self):
        u = self.r["unnamed"]                                                                                       # canlı örnek: Berkay Aslan'ın 29 maçlık U19 satırı A takımda "0 dakika" ile görünüyordu
        self.assertEqual(u["names"], ["Basaksehir FK U19", "SL Benfica U19", "Malmö FF U19", "Kulüp #41580", "Kulüp #555", "Basaksehir FK U19"])
        self.assertEqual([u["asked"], u["own"]], [1, True])                                                       # tek okuma, yalnız kendi veri tabanımız
        self.assertEqual(u["down"], ["Ajax", "Ajax U19"])
        self.assertNotIn("https://tmapi", WORKER.read_text(encoding="utf-8"))                                      # Transfermarkt'ın iç adresi kullanılmaz

    def test_rows_without_club_id(self):
        self.assertEqual(self.r["byName"], [["2020/21", "Ajax", 3, 0, 2], ["2020/21", "Ajax U19", 9, 7, None], ["2020", "Ajax", 1, 1, None]])
        self.assertEqual(self.r["table"]["bad"], [])
        self.assertGreater(self.r["table"]["size"], 200)


if __name__ == "__main__":
    unittest.main()
