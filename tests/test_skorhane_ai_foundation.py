from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]


class SkorHaneAIFoundationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.worker = (ROOT / "SkorHane-Worker.js").read_text(encoding="utf-8")
        cls.worker_copy = (ROOT / "SkorHane-Worker-kopyalanabilir.txt").read_text(encoding="utf-8")
        cls.worker_legacy_copy = (ROOT / "SkorHane-Worker-kodu-kopyalanabilir.txt").read_text(encoding="utf-8")
        cls.html = (ROOT / "SkorHane-HTML-kodu-kopyalanabilir.txt").read_text(encoding="utf-8")
        cls.html_legacy_copy = (ROOT / "SkorHane-HTML-kopyalanabilir.txt").read_text(encoding="utf-8")
        cls.public_html = (ROOT / "public" / "index.html").read_text(encoding="utf-8")
        cls.migration = (ROOT / "database" / "034_skorhane_ai_foundation.sql").read_text(encoding="utf-8")
        cls.readme = (ROOT / "README-KURULUM-TR.md").read_text(encoding="utf-8")

    def test_distribution_copies_are_identical(self):
        self.assertEqual(self.worker, self.worker_copy)
        self.assertEqual(self.worker, self.worker_legacy_copy)
        self.assertEqual(self.html, self.html_legacy_copy)
        self.assertEqual(self.html, self.public_html)

    def test_ai_routes_exist(self):
        for route in (
            '/ai/chat',
            '/ai/history',
            '/ai/preferences',
            '/ai/conversation',
            '/ai/feedback',
        ):
            self.assertIn(route, self.worker)

    def test_model_runs_only_server_side_and_uses_responses_api(self):
        self.assertIn("https://api.openai.com/v1/responses", self.worker)
        self.assertIn('env.OPENAI_API_KEY', self.worker)
        self.assertIn('store: false', self.worker)
        self.assertIn('skAiValidateImageDataUrl', self.worker)
        self.assertIn('type: "input_image"', self.worker)
        self.assertIn('imageStored: false', self.worker)
        self.assertIn('(?:png|jpeg|webp)', self.worker)
        for secret in ("OPENAI_API_KEY", "SUPABASE_SERVICE_ROLE_KEY"):
            self.assertNotIn(secret, self.html)
            self.assertNotIn(secret, self.public_html)

    def test_data_tools_read_existing_skorhane_player_and_squad_data(self):
        for tool in (
            "skorhane_search_players",
            "skorhane_get_player_profile",
            "skorhane_compare_players",
            "skorhane_get_league_overview",
            "skorhane_search_teams",
            "skorhane_get_team_roster",
        ):
            self.assertIn(tool, self.worker)
        for table in ("tm_players", "tm_player_season_stats", "tm_transfers", "tm_market_values", "tm_injuries", "tm_team_season_squads"):
            self.assertIn(table, self.worker)

    def test_match_chat_is_bound_to_match_context(self):
        self.assertIn('body.scope === "match"', self.worker)
        self.assertIn("match_id", self.worker)
        self.assertIn("skAiSafeMatchContext", self.worker)
        self.assertIn('id="aiMatchBtn"', self.html)
        self.assertIn('matchContext()', self.html)

    def test_memory_and_answer_quality_controls_exist(self):
        self.assertIn('memory_enabled: false', self.worker)
        self.assertIn('confidenceReason', self.worker)
        self.assertIn('followups', self.worker)
        self.assertIn('id="skAiMemoryClearBtn"', self.html)
        self.assertIn('id="skAiSettingsBtn"', self.html)
        self.assertIn('/ai/feedback', self.html)

    def test_abuse_protection_and_origin_check_exist(self):
        self.assertIn("sk_ai_consume_rate_limit", self.worker)
        self.assertIn('p_limit: 36', self.worker)
        self.assertIn('p_limit: 12', self.worker)
        self.assertIn('if (!origin ||', self.worker)

    def test_migration_is_server_only_and_rls_enabled(self):
        for table in (
            "sk_ai_conversations",
            "sk_ai_messages",
            "sk_ai_preferences",
            "sk_ai_feedback",
            "sk_ai_rate_limits",
        ):
            self.assertIn(f"alter table public.{table} enable row level security", self.migration)
            self.assertIn(f"revoke all on public.{table} from anon, authenticated", self.migration)
            self.assertIn(f"to service_role", self.migration)
        self.assertIn("revoke all on function public.sk_ai_consume_rate_limit", self.migration)
        self.assertIn("grant execute on function public.sk_ai_consume_rate_limit", self.migration)

    def test_required_followups_and_confidence_in_schema(self):
        self.assertIn('followups: { type: "array"', self.worker)
        self.assertIn('confidence: { type: "string"', self.worker)
        self.assertIn('confidenceReason: { type: "string"', self.worker)
        self.assertIn('entities: {', self.worker)
        self.assertIn('verifiedPlayers.get(id)', self.worker)
        self.assertIn('gpt-6.2-sol', self.worker)
        self.assertIn('gpt-6.2-astra', self.readme)
        self.assertIn('maxOutputTokens', self.worker)
        self.assertIn('reasoningEffort', self.worker)
        self.assertIn('usage: answer.usage || null', self.worker)

    def test_clickable_entity_cards_deep_link_to_skorhane_pages(self):
        self.assertIn('className=\'sk-ai-entities\'', self.html)
        self.assertIn("openPlayer({name:String(entity.name)", self.html)
        self.assertIn("openTeam(JSON.stringify", self.html)
        self.assertIn("openLeague(String(entity.name)", self.html)
        self.assertIn("openMatch(String(entity.id)", self.html)
        self.assertIn('id="skAiAttach"', self.html)
        self.assertIn('id="skAiImageInput"', self.html)
        self.assertIn('readImageFile(file)', self.html)
        self.assertIn('Futbol görseli eklendi', self.html)

    def test_comparison_lab_supports_two_to_five_records_and_radar(self):
        self.assertIn("secondaries:[]", self.html)
        self.assertIn("state.secondaries.length+state.pendingKeys.size>=4", self.html)
        self.assertIn("renderComparisonRadar(items)", self.html)
        self.assertIn("data-compare-remove", self.html)
        self.assertIn("En az 2, en fazla 5 kayıt karşılaştırılır", self.html)
        self.assertIn("skorhane_compare_players", self.worker)
        self.assertIn("skorhane_get_league_overview", self.worker)

    def test_live_tactical_board_uses_actual_match_lineups_and_ratings(self):
        self.assertIn("completeSides.length === 2", self.worker)
        self.assertIn("formationLine", self.worker)
        self.assertIn("formationSlot", self.worker)
        self.assertIn("ratingSource", self.worker)
        self.assertIn("tacticalRequested", self.worker)
        self.assertIn("meta.tacticalBoard", self.html)
        self.assertIn("pitchHTML(currentMatch,currentMatch.lineups", self.html)
        self.assertIn("String(cur.id||'')===String(boardMeta.matchId||'')", self.html)
        self.assertIn("Muhtemel diziliş tahtası", self.html)
        self.assertIn("includeStats?metricStats(p.stats):[]", self.html)

    def test_interactive_football_quiz_generation_and_scoring(self):
        self.assertIn("quizQuestions", self.worker)
        self.assertIn("correctIndex", self.worker)
        self.assertIn("quizRequested", self.worker)
        self.assertIn("question.explanation", self.worker)
        self.assertIn("function drawQuiz(message)", self.html)
        self.assertIn("completed===quiz.questions.length", self.html)
        self.assertIn("score+'/'+quiz.questions.length", self.html)
        self.assertIn("Doğru cevap.", self.html)

    def test_answer_sharing_branded_image_and_pdf_export(self):
        self.assertIn("async function shareAnswer(message)", self.html)
        self.assertIn("async function shareAnswerImage(message)", self.html)
        self.assertIn("function exportAnswerPdf(message)", self.html)
        self.assertIn("canvas.width=1080;canvas.height=1350", self.html)
        self.assertIn("toBlob(value=>value?resolve(value)", self.html)
        self.assertIn("window.print()", self.html)
        self.assertIn("textContent='Görsel oluştur'", self.html)
        self.assertIn("textContent='PDF'", self.html)
        self.assertNotIn("</script></body></html>", self.html)

    def test_personalized_ai_home_uses_existing_favorites_without_auto_requests(self):
        self.assertIn("readTeamFavoriteNames()", self.html)
        self.assertIn("readPlayerFavorites()", self.html)
        self.assertIn("function refreshPersonalizedFeed()", self.html)
        self.assertIn("Takip ettiklerin için futbol gündemi", self.html)
        self.assertIn("card.addEventListener('click',()=>send(item.prompt))", self.html)
        self.assertIn("refreshPersonalizedFeed();", self.html)

    def test_drag_drop_custom_tactics_builder(self):
        self.assertIn('id="skAiTacticsLab"', self.html)
        self.assertIn("const TACTIC_FORMATIONS", self.html)
        for formation in ("4-3-3", "4-2-3-1", "4-4-2", "3-5-2", "4-1-4-1"):
            self.assertIn(formation, self.html)
        self.assertIn("function tacticAssign(playerId,index)", self.html)
        self.assertIn("button.draggable=true", self.html)
        self.assertIn("addEventListener('drop'", self.html)
        self.assertIn("localStorage.setItem(TACTIC_STORAGE_KEY", self.html)
        self.assertIn("send(tacticPrompt())", self.html)


if __name__ == "__main__":
    unittest.main()
