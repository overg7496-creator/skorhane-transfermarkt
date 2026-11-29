import unittest
from sync.repair_missing_market_values import extract_chart_rows, newest_positive_valuation, parse_eur


class MissingMarketValueTests(unittest.TestCase):
    def test_extracts_transfermarkt_ceapi_rows(self):
        payload = [
            {"x": 1793404800000, "y": 750000, "mw": "€750k", "datum_mw": "Nov 30, 2026"},
            {"x": 1785456000000, "y": 500000, "mw": "€500k", "datum_mw": "Jul 31, 2026"},
        ]
        self.assertEqual(len(extract_chart_rows(payload)), 2)
        latest = newest_positive_valuation(payload)
        self.assertEqual(latest["eur"], 750000)
        self.assertEqual(latest["text"], "€750k")

    def test_ignores_zero_and_missing_dates(self):
        payload = [
            {"x": 1793404800000, "y": 0, "mw": "€0"},
            {"y": 250000, "mw": "€250k"},
        ]
        self.assertIsNone(newest_positive_valuation(payload))

    def test_parse_eur(self):
        self.assertEqual(parse_eur("750000"), 750000)
        self.assertIsNone(parse_eur("0"))
        self.assertIsNone(parse_eur("not-a-value"))


if __name__ == "__main__":
    unittest.main()
