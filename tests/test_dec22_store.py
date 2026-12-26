"""Madde 7 (22 Ara): 77 ligin maç deposu ve Keşif Merkezi sorgusu. Gerçek 6 maçın PitchAPI yanıtlarıyla, Worker'ın gerçek kodu çalıştırılır."""
import json
import os
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKER = ROOT / "SkorHane-Worker.js"


class PitchStoreTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        env = {**os.environ, "NODE_NO_WARNINGS": "1"}
        run = subprocess.run(["node", str(ROOT / "tests/js/pitch_store.mjs"), str(WORKER)], capture_output=True, text=True, env=env, timeout=180)
        if run.returncode:
            raise AssertionError(run.stderr[-3000:])
        cls.r = json.loads(run.stdout.strip().splitlines()[-1])

    def test_player_rows_equal_official_team_totals(self):
        rows = self.r["rows"]["res"]
        self.assertEqual(len(rows), 6)
        for key, m in rows.items():
            self.assertEqual(m["diff"], {}, key)              # şut, xG, top kapma, pas, faul, kurtarış, kırmızı kart, ceza sahası
            self.assertEqual(m["goals"], m["score"], key)
            self.assertEqual(m["starters"], 22, key)
            self.assertEqual(m["gk"], [1, 1], key)
            self.assertEqual(m["noRole"], 0, key)             # ilk 11'deki herkesin mevkisi dizilişten çıkar
            self.assertTrue(m["ref"] and m["ven"], key)
            for total in m["minutes"]:
                self.assertTrue(955 <= total <= 990, (key, total))

    def test_unknown_is_not_zero_and_second_yellow(self):
        self.assertEqual(self.r["rows"]["secondYellow"], [1, 1, 55])  # bir sarı + bir kırmızı; dakika kırmızı karta kadar
        self.assertEqual(self.r["rows"]["lvaSot"], [None])            # Letonya'da isabetli şut yayımlanmıyor: 0 yazılmaz
        self.assertEqual(self.r["rows"]["lvaShots"], 0)
        self.assertEqual(self.r["leaders"]["sotRows"], 0)

    def test_own_goal_and_penalty(self):
        self.assertEqual(self.r["own"]["og"], [[True, True, 1]])      # golü yiyen takımın oyuncusu
        self.assertEqual(self.r["own"]["pen"], [[True, True]])
        self.assertEqual(self.r["own"]["kinds"], "oggp")

    def test_fill_once_within_subrequest_limit(self):
        f = self.r["fill"]
        self.assertEqual(f["sum"], {"leagues": 5, "ready": 5, "filling": 0, "waiting": 0, "empty": 0, "unavailable": 0, "completed": 46, "stored": 46, "missing": 0, "noStats": 0})
        self.assertEqual(f["dup"], {"n": 46, "d": 46, "s": 46})
        self.assertLessEqual(f["maxSubrequests"], 45)
        self.assertEqual(f["order"][0], "tur.1")                      # Süper Lig ilk
        self.assertEqual(f["errors"], [])

    def test_idle_costs_nothing(self):
        i = self.r["idle"]
        self.assertEqual((i["calls"], i["idle"], i["net"], i["written"]), (1, True, 0, 0))
        self.assertLessEqual(i["read"], 5)

    def test_league_stats_answer_equals_single_lists(self):
        """Madde 9 (23 Ara): 59 ölçünün bütün sıralamaları tek yanıtta; değerler tek tek sorulan listelerle ve elle hesapla aynı."""
        o = self.r["oneAnswer"]
        for code, r in o["res"].items():
            self.assertEqual((r["state"], r["bad"], r["wrong"], r["adv"], r["crest"]), ("ready", [], [], True, True), code)
            self.assertEqual(r["lists"], 106, code)                   # 59 ölçü, 47'sinde 90 dakika görünümü
            self.assertGreater(r["rows"], 500, code)
            self.assertEqual(r["teams"], r["hand"], code)
            self.assertEqual(r["S"][1], r["S"][2], code)              # maç başı gol, maçların gerçek golleri
            self.assertLess(r["bytes"], 60_000, code)
        self.assertEqual({c: r["sot"] for c, r in o["res"].items()}, {"eng.1": True, "bra.1": True, "tur.1": True, "tur.2": False, "lva.1": False})  # kaynakta olmayan ölçü yazılmaz
        self.assertEqual(o["none"], [["noseason", 0, 0, None], ["new", 0, 0, None]])  # sezonu olmayan ve ilk kez sorulan lig: boş yanıt, hata değil
        self.assertEqual(o["http"], [200, "PitchAPI", "ready", True, False])
        self.assertTrue(o["again"])
        self.assertEqual((o["old"], o["bad"], o["badYear"]), ([200, "noseason"], 400, 400))
        self.assertEqual(self.r["fresh"]["half"], ["filling", 1, 1, True, True])  # eksik maç varken "tamamlanıyor" bilgisi gider, eldeki sıralamalar yine görünür

    def test_leaders_shape_and_values(self):
        l = self.r["leaders"]
        self.assertEqual(l["keys"], ["appearances", "estimatedMatches", "officialMatches", "player", "playerId", "rank", "team", "value"])
        self.assertEqual(l["saka"], [9, 9, "Arsenal"])
        self.assertEqual((l["ready"], l["matches"], l["ext"]), (1, 10, 10))
        self.assertTrue(l["sorted"])
        self.assertTrue(5 <= l["rateRange"][0] <= l["rateRange"][1] <= 9)
        self.assertEqual(l["savesPlayers"], 2)                        # Letonya'da "0 kurtarış" yazan saha oyuncuları kaleci sayılmaz
        self.assertEqual(l["official"], [[1, 8]])                     # eldeki resmî puan korunur, kalanı SkorHane puanı

    def test_team_reads(self):
        t = self.r["team"]
        self.assertEqual(t["ars"], [9, 3, 0, 3, 100, 20, 1.8, 0.28, 91.5, 64, True])
        self.assertEqual(t["season"], [9, 9, 0, 0, 27, 0, 27, 9, 0, "WWWWW"])
        self.assertEqual(t["players"], [9, 10, 16, 5])
        self.assertEqual(t["sumGoals"], 27)
        for key in ("matches", "wins", "home", "away", "perMatch", "extended", "form", "updatedAt"):
            self.assertIn(key, t["keys"])

    def test_player_and_week_reads(self):
        r = self.r["read"]
        self.assertEqual(r["any"], ["2026-08-21", "2026-07-15", "2026-07-13", "2026-07-11"])
        self.assertTrue(r["est"])                                     # resmî puan yoksa SkorHane puanı 7. sütunda
        self.assertEqual(r["byName"], 9)
        self.assertEqual(r["career"], [["eng.1", 9, 9, 612]])
        self.assertEqual(r["week"], [1, True, "Arsenal", {"h": 3, "a": 0}])
        self.assertEqual(r["last"], ["2026-07-07", "2026-07-05", "2026-07-03"])
        self.assertEqual(r["roster"], ["Arsenal", 9, True, True])
        self.assertEqual(r["refs"], [["John Brooks", 1], ["Thomas Bramall", 9]])
        self.assertEqual(r["fixtures"], [11, 1, "2026/2027"])

    def test_two_clubs_in_one_league_are_separate_career_rows(self):
        m = self.r["split"]                                           # [kulüp, maç, ilk 11, dakika, gol, puanlı maç, sezon tam mı]
        self.assertEqual(m["before"], [["Arsenal", 9, 9, 612, 9, 9, 1]])
        self.assertEqual(m["bench"], [["Arsenal", 8, 8, 544, 8, 8, 1]])          # yalnız kadrosuna girilen kulüp ne satır açar ne satırın adını değiştirir
        self.assertEqual(m["moved"], [["Arsenal", 8, 8, 544, 8, 8, 1], ["Coventry City", 1, 1, 68, 1, 1, 1]])

    def test_scout_query_filters(self):
        s = self.r["scout"]
        self.assertEqual(s["cover"]["ready"], 5)
        self.assertEqual(s["leaguesInRows"], 5)
        self.assertTrue(s["sorted"] and s["same"])
        self.assertTrue(s["young"] and all(20 <= a <= 22 for a in s["young"]))
        self.assertTrue(s["mv"] and all(5e6 <= v <= 7e6 for v in s["mv"]))
        self.assertEqual(s["gk"], ["GK"])
        self.assertEqual(s["name"], ["Bukayo Saka", "Jesurun Rak-Sakyi"])
        self.assertEqual(s["one"], ["lva.1"])
        self.assertEqual(s["page"], [6, 7, 8, 9, 10])

    def test_http_routes(self):
        h = self.r["http"]
        self.assertEqual(h["scout"][:4], [200, 10, 5, 5])
        self.assertEqual(h["scout"][4]["country"], "Türkiye")
        self.assertEqual((h["bad"], h["badCode"]), (400, 400))
        self.assertEqual(h["status"], [200, 5, 6])

    def test_old_answer_with_open_leagues_is_never_shown(self):
        self.assertEqual(self.r["stale"]["partial"], [0, 0, 5])   # yeni yanıt: "taranıyor" uyarısı yok
        self.assertEqual(self.r["stale"]["full"], [1, 0, 0])      # tam kapsamlı eski yanıt hemen gösterilir, arkada yenilenir

    def test_new_match_waits_for_statistics_then_refreshes_once(self):
        f = self.r["fresh"]
        self.assertEqual(f["st1"], ["filling", 1])                    # istatistiği yayımlanmamış maç "tam" gösterilmez
        self.assertEqual(f["st2"], ["ready", 0])
        self.assertEqual(f["oldAsked"], 0)                            # eski maçlar yeniden indirilmez
        self.assertEqual(f["again"], 7)                               # 30 saat sonra bir kez düzeltme okuması
        self.assertEqual(f["third"], 0)
        self.assertEqual(f["count"], 10)

    def test_short_or_empty_list_never_overwrites(self):
        g = self.r["guard"]
        self.assertEqual(g["n0"], g["n1"])
        self.assertEqual(g["s1"], [10, 10, "ready"])
        self.assertEqual(g["s2"], [10, 10])
        self.assertEqual(g["s3"], [10, 10, "ready"])

    def test_quota_guards_stop_fill_not_reads(self):
        q = self.r["quota"]
        self.assertEqual((q["pitch"], q["rows"], q["read"]), ("pitchapi", "do-row-read", 3))
        # 23 Ara: günün biten maçları geçmiş sezon dolumunun sınırına takılmaz
        self.assertEqual((q["now70"], q["past70"], q["write"]), ("", "do-row-read", ["", "do-row-write"]))
        self.assertGreater(q["plan"][0], q["plan"][1])

    def test_old_readers_fall_back_only_when_store_is_incomplete(self):
        r = self.r["route"]
        self.assertEqual(r["usedOld"], 0)
        self.assertEqual((r["a"], r["b"], r["noHub"]), ("Kai Havertz", "Eski", "Eski"))
        self.assertTrue(r["c"])                                       # 49 lig dışındaki lig (Letonya) yeni depodan
        self.assertEqual(r["recent"], [5, True, 1, "Arsenal"])

    def test_archive_seasons_follow(self):
        a = self.r["archive"]
        self.assertEqual(a["years"], [2026, 2025, 2024, 2023, 2022, 2021])
        self.assertEqual((a["s25"]["ready"], a["s25"]["stored"], a["s24"], a["s25"]["unavailable"]), (1, 1, 1, 4))
        self.assertEqual(self.r["codes"], 77)


    def test_provider_rate_limit_pauses_fill(self):
        r = self.r["rate"]
        self.assertEqual(r["limited"], 1)
        self.assertTrue(r["stopped"])
        self.assertLessEqual(r["used"], 42)       # bir çağrılık istek; 429 sonrası yeni çağrı yok
        self.assertEqual((r["fails"], r["during"]), (0, 0))  # maç "başarısız" sayılmaz, beklerken istek gitmez
        self.assertEqual(r["end"], ["ready", 0])  # süre dolunca kaldığı yerden biter
        self.assertTrue(r["paced"])


if __name__ == "__main__":
    unittest.main()
