import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class LegacySupabaseAuditTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from sync import audit_legacy_supabase
        cls.audit = audit_legacy_supabase

    def test_exact_content_range_count_parser(self):
        self.assertEqual(self.audit.parse_count("0-0/12345"), 12345)
        self.assertEqual(self.audit.parse_count("0-0/*"), None)
        self.assertEqual(self.audit.parse_count(None), None)

    def test_audit_is_read_only_and_uses_old_project_key_secret(self):
        source = (ROOT / "sync/audit_legacy_supabase.py").read_text(encoding="utf-8")
        self.assertIn("OLD_SUPABASE_SERVICE_ROLE_KEY", source)
        self.assertIn("READ-ONLY", source)
        self.assertNotIn("tm_upsert_player", source)
        self.assertNotIn("method=\"POST\"", source)
        self.assertIn("select=tm_id", source)

    def test_manual_workflow_uses_secret_not_a_committed_server_key(self):
        workflow = (ROOT / ".github/workflows/audit-legacy-supabase.yml").read_text(encoding="utf-8")
        self.assertIn("workflow_dispatch:", workflow)
        self.assertIn("sync/legacy-audit-trigger.txt", workflow)
        self.assertIn("secrets.OLD_SUPABASE_SERVICE_ROLE_KEY", workflow)
        self.assertNotIn("sb_secret_", workflow)


if __name__ == "__main__":
    unittest.main()
