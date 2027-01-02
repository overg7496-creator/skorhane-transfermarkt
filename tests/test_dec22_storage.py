"""Madde 12 (22 Aralık 2026): cihaz deposu (localStorage) dolunca uygulama hata vermez."""
import re
import unittest

from test_dec21_wiki_players import HTML, node


class StorageGuardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r = node("storage_guard.js", HTML)

    def test_ai_chat_survives_a_full_store(self):
        self.assertTrue(self.r["filled"])
        self.assertEqual(self.r["rawError"], "QuotaExceededError")  # senaryo gerçekten dolu depoyla başlıyor
        self.assertEqual(self.r["aiErrors"], [])
        self.assertTrue(self.r["aiReply"])
        self.assertEqual({k: self.r["thread"][k] for k in ("id", "scopeKey", "title")}, {"id": "c2", "scopeKey": "main", "title": "Uzun analiz yap"})
        self.assertEqual(self.r["session"], "tok")
        self.assertIn("chat", self.r["calls"])
        self.assertFalse(self.r["imageStored"])

    def test_only_caches_are_evicted_and_user_is_told_once(self):
        self.assertTrue(self.r["user"])
        self.assertEqual(self.r["toast"], ["Cihaz hafızası Eski kayıtlar temizlendi; uygulama çalışmaya devam ediyor."])

    def test_long_chat_is_paged(self):
        self.assertEqual(self.r["long"], [60, "Önceki 440 mesajı göster", 120, "Önceki 380 mesajı göster"])

    def test_store_full_of_user_data_never_throws_or_deletes(self):
        self.assertEqual(self.r["full"], [False, False, True])
        self.assertEqual(self.r["threw"], "")
        self.assertEqual(self.r["errors"], [])

    def test_total_cache_size_is_bounded(self):
        self.assertEqual(self.r["bounded"], [True, True, True])
        self.assertEqual(self.r["odds"], [True, True])

    def test_no_unguarded_write_in_source(self):
        text = HTML.read_text(encoding="utf-8")
        start = text.index("window.skStore=(()=>{")
        rest = text[:start] + text[text.index("return {set,get,del", start):]
        # 27 Ara: açılış betiği (sk-boot) skStore'dan önce çalışır; tek yazması kendi try/catch'i içindedir ve hata fırlatmaz.
        boot = re.search(r'<script id="sk-boot">.*?</script>', rest, re.S).group(0)
        self.assertEqual((boot.count("localStorage.setItem("), boot.count("try{localStorage.setItem(")), (1, 1))
        rest = rest.replace(boot, "")
        self.assertEqual(re.findall(r"localStorage\.setItem\(|localStorage\.\w+\s*=[^=]|localStorage\[[^\]]+\]\s*=[^=]|sessionStorage\.setItem\(", rest), [])


if __name__ == "__main__":
    unittest.main()
