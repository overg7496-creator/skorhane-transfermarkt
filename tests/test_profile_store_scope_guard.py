import unittest

from sync.profile_store_guard import (
    block_roster_import_into_profile_store,
    block_canonical_player_data_writes,
    is_profile_store_url,
    require_verified_legacy_scope,
    supabase_project_ref,
)

OLD = "https://cbsspqhjkpvzceokjdhp.supabase.co"
NEW = "https://olhrzxtwpxdwsnifpnlu.supabase.co"


class ProfileStoreScopeGuardTests(unittest.TestCase):
    def test_recognizes_the_two_projects(self):
        self.assertEqual(supabase_project_ref(OLD), "cbsspqhjkpvzceokjdhp")
        self.assertEqual(supabase_project_ref(NEW), "olhrzxtwpxdwsnifpnlu")
        self.assertTrue(is_profile_store_url(NEW))
        self.assertFalse(is_profile_store_url(OLD))

    def test_new_profile_store_never_accepts_full_roster_imports(self):
        with self.assertRaisesRegex(RuntimeError, "Full roster imports are disabled"):
            block_roster_import_into_profile_store(NEW)
        block_roster_import_into_profile_store(OLD)

    def test_canonical_player_tables_and_detail_jobs_never_target_profile_store(self):
        with self.assertRaisesRegex(RuntimeError, "supplementary profile store"):
            block_canonical_player_data_writes(NEW, "season statistics import")
        with self.assertRaisesRegex(RuntimeError, "supplementary profile store"):
            block_canonical_player_data_writes(NEW, "Transfermarkt detail import")
        block_canonical_player_data_writes(OLD, "season statistics import")

    def test_profile_writes_wait_until_legacy_player_ids_are_verified(self):
        with self.assertRaisesRegex(RuntimeError, "scope has not been verified"):
            require_verified_legacy_scope(NEW, "", "")
        with self.assertRaisesRegex(RuntimeError, "scope has not been verified"):
            require_verified_legacy_scope(NEW, OLD, "false")
        require_verified_legacy_scope(NEW, OLD, "true")
        # Existing single-database deployments are unaffected by this guard.
        require_verified_legacy_scope(OLD, "", "")


if __name__ == "__main__":
    unittest.main()
