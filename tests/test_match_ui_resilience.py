import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HTML = (ROOT / "public" / "index.html").read_text(encoding="utf-8")
WORKER = (ROOT / "SkorHane-Worker.js").read_text(encoding="utf-8")


class MatchUiResilienceTests(unittest.TestCase):
    def test_live_match_status_cannot_regress_to_scheduled(self):
        self.assertIn("Never let a delayed NS response roll a match back", HTML)
        self.assertIn("statusRank*10", HTML)
        self.assertIn("statusRank*10", WORKER)
        self.assertIn("af-lower-division-fixtures-day:v2:", WORKER)
        self.assertIn("live-v2:", WORKER)

    def test_match_lineup_uses_one_player_size_mode(self):
        self.assertIn("put(point.p,point.x,point.y,point.gk,Math.max(40,", HTML)
        self.assertEqual(HTML.count("#shBody .pp .dot{"), 1)  # tek boyut kuralı (gerçek ölçüm: test_audit4_football.LineupFormationTests)

    def test_match_stats_have_requested_colours_and_live_fallback(self):
        # Ev sahibi yeşil, konuk mavi (renk körlüğü denetiminden geçen iki renk)
        self.assertIn("#shBody{--mx-h:#1aa861;--mx-a:#4b8df8}body.light #shBody{--mx-h:#0f9f55}", HTML)
        self.assertIn("const pitch=m.pitch||{},live=pitchUnwrapClient(pitch.live)||{}", HTML)
        self.assertIn("stat-no-data", HTML)

    def test_h2h_empty_or_failed_lookup_is_not_a_generic_section_error(self):
        self.assertIn("dsEmpty('Geçmiş karşılaşma kaydı yok','Kaynaklarımızda bu iki takımın önceki maçı bulunamadı.", HTML)
        self.assertIn("dsEmpty('Geçmiş maçlar şu anda alınamadı'", HTML)
        self.assertIn("noRecords:!hasMatchH2HData(view.h2h)", HTML)
        self.assertIn("match-h2h:own:v1:", WORKER)
        self.assertIn("return {body,ttl:body.transient?12:body.available?43200:21600};", WORKER)  # geçici arıza uzun süre saklanmaz
        match_view = HTML.split("function renderMatch(){", 1)[1].split("/* --- Maç bilgisi", 1)[0]
        self.assertNotIn("cur.err&&cur.data?", match_view)

    def test_standings_have_a_dedicated_pitchapi_fallback(self):
        self.assertIn("fetchStandingsWithFallback(code,season)", HTML)
        self.assertIn("pitch-team-standings?code=", HTML)
        self.assertIn('"standings:v11:"', WORKER)

    def test_click_lookup_and_team_translation_are_bounded(self):
        self.assertIn("const findIn=list=>Array.isArray(list)?list.find(matchesId)||null:null", HTML)
        self.assertIn("visited>=18000", HTML)
        self.assertIn("pitch-match-events", HTML)
        self.assertIn("scheduleHomeRefresh(delay=18000)", HTML)


if __name__ == "__main__":
    unittest.main()
