"""Madde 17 (25 Ara): bütün oyuncuların sakatlık geçmişi API-Football'dan, yalnız Workers KV'de ve günlük hakkın %80'i içinde doldurulur.

Kök neden: geçmiş yalnız günün maçlarında eksik bildirilen oyuncular için soruluyordu; diğer oyuncularda sekme boştu ve boşluğun nedeni yazmıyordu.
Worker'ın gerçek görevi, gerçek oyuncu merkezi nesnesiyle çalışır; API-Football ve KV sahtedir. Beklenen değerler elle kurulan dünyadan yazılmıştır."""
import json
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKER = ROOT / "SkorHane-Worker.js"
HTML = ROOT / "public" / "index.html"


@unittest.skipUnless(shutil.which("node"), "node gerekli")
class InjuryPastTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        p = subprocess.run(["node", "--no-warnings", "--experimental-sqlite", str(ROOT / "tests/js/injury_past.mjs"), str(WORKER)], capture_output=True, text=True, timeout=120)
        if p.returncode:
            raise AssertionError(p.stderr[-3000:])
        cls.r = json.loads(p.stdout.strip().splitlines()[-1])

    def test_order_and_request_size(self):
        calls = [c for _, _, l in self.r["log"] for c in l]
        self.assertTrue(all(len(l) <= 1 for _, _, l in self.r["log"]))                 # her çalışmada en çok bir istek
        squads = [c.split("=")[1] for c in calls if c.startswith("/players/squads")]
        self.assertEqual(squads, ["611", "645", "3573", "3589", "1007", "42"])          # önce Süper Lig, sonra büyük lig
        asked = [c.split("=")[1].split("-") for c in calls if c.startswith("/sidelined")]
        self.assertEqual([len(a) for a in asked], [20, 20, 20, 13])                      # 20 dolmadan gönderilmez (son istek hariç)
        flat = [i for a in asked for i in a]
        self.assertEqual(len(flat), len(set(flat)))                                      # hiçbir oyuncu iki kez sorulmaz
        self.assertEqual((calls[0], calls[1], self.r["stat"]["season"]), ("/teams?league=203&season=2025", "/teams?league=203&season=2024", 2024))   # ücretsiz kapsamdaki sezon kaynaktan öğrenilir
        self.assertEqual(self.r["idle"], [])                                             # bitince istek yok
        self.assertEqual((self.r["used"], self.r["stat"]["today"]), (18, 18))

    def test_only_the_right_person(self):
        m = self.r["map"]
        self.assertEqual((m["p_icardi"], m["p_gundogan"], m["p_sane"]), (1000, 1001, 1002))   # "M. Icardi" + doğum tarihinden yaş
        self.assertEqual((m["p_can99"], m["p_can07"]), (1004, 1005))                     # "Emre Can" / "E. Can": yaş ayırır
        self.assertEqual(m["p_sara"], 1006)                                              # doğum tarihi bilinmiyor: forma no + mevki
        self.assertEqual((m["p_baris"], m["p_cakir"]), (0, 0))                           # yaş çelişiyor / forma no tutmuyor
        self.assertIn(["tur.1", "Gaziantep FK", "kadro uyuşmuyor (0/12)"], self.r["stat"]["fails"])   # kadrosu tutmayan takım bağlanmaz
        self.assertEqual(self.r["stat"]["fails"][1], ["ned.1", "Hayali", "takım bulunamadı"])
        self.assertEqual(self.r["age"], [33, 32, 0])

    def test_records_live_only_in_kv(self):
        self.assertEqual(self.r["kvKeys"], ["inj:k:t_fb", "inj:k:t_gs", "inj:k:t_ko"])   # kulüp başına tek değer; kaydı olmayan kulüp yazılmaz
        self.assertEqual(self.r["gs"]["p"], {"p_icardi": [1000, "2026-12-27", [["Suspended", "2025-11-02", "2025-11-09"], ["Knee Injury", "2024-10-28", "2025-06-30"]]], "p_gundogan": [1001, "2026-12-27", [["Back Injury", "2023-07-01", "2023-08-20"]]]})
        self.assertLessEqual(self.r["kvPuts"], 25)
        self.assertEqual(self.r["kept"], ["p_gundogan", "p_icardi"])                     # boş yanıt eldeki kaydı silmez
        self.assertFalse(self.r["secret"])

    def test_route_joins_history_and_todays_list(self):
        self.assertEqual(self.r["icardi"], [True, "done", "2026-12-27", [["2025-11-02", "2025-11-09", "completed", "Suspended"], ["2024-10-28", "2025-06-30", "completed", "Knee Injury"]]])   # aynı sakatlık iki kez yazılmaz
        self.assertEqual(self.r["sane"], [True, "done", 0, "2026-12-27"])                # soruldu, kayıt yok
        self.assertEqual((self.r["antep"], self.r["cakir"]), ([False, "miss"], [False, "miss"]))
        self.assertEqual((self.r["byTm"], self.r["badReq"]), ([True, 2], 400))
        self.assertEqual(self.r["want"], ["wait", True, True, True, True])               # profili açılan kulüp büyük liglerden sonra, diğerlerinden önce

    def test_quota_is_never_exceeded(self):
        self.assertEqual(self.r["floor"], [20, 0])                                       # sağlayıcıda 20 hak kalınca durur
        self.assertEqual(self.r["stop"], ["günlük pay doldu", 0])                        # kendi sayacımız 80'e gelince durur
        self.assertEqual(self.r["notYet"], 0)                                            # günün eksik listesi bitmeden başlamaz
        self.assertEqual(self.r["rate"], ["squad hata", "bekliyor", "kadro", 2])         # dakikalık sınır kulübü düşürmez

    def test_provider_errors_back_off(self):
        tick, state = zip(*self.r["broken"])
        self.assertEqual([b - a for a, b in zip(tick, tick[1:])], [1, 2])                # 5 dk → 10 dk; sonraki 20 dk
        self.assertEqual(state, (0, 0, 8))                                               # iki ağ hatası kulübü düşürmez, üçüncüsü sona alır
        self.assertEqual(self.r["healed"], 0)

    def test_estimate_counts_clubs_that_are_not_read_yet(self):
        few, more, expected = self.r["days"]
        self.assertTrue(few)
        self.assertAlmostEqual(more, expected, delta=1)                                  # kulüp başına 1 kadro + 25 oyuncu / 20 geçmiş isteği

    def test_empty_tab_says_why(self):
        html = HTML.read_text(encoding="utf-8")
        i = html.index("function injuryStateText(view,count){")
        code = html[i:html.index("\n}", i) + 2]
        js = code + "const playerHistoryDate=v=>v;console.log(JSON.stringify([['wait',12,''],['wait',0,''],['miss',0,''],['done',0,'2026-12-27'],['',0,'']].map(([history,days,at])=>injuryStateText({injuryState:{history,days,at}},0)).concat(injuryStateText({injuryState:{history:'done'}},3))))"
        out = json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True, timeout=30).stdout)
        self.assertEqual(out[0], "Bu oyuncunun eski sakatlıkları sırada. Kaynak günde en çok 100 istek veriyor; tahminen 12 gün içinde eklenecek.")
        self.assertEqual(out[3], "Kaynakta sakatlık kaydı yok (son kontrol 2026-12-27).")
        self.assertIn("kesin olarak eşleşmedi", out[2])
        self.assertEqual((out[4], out[5]), ("", ""))


if __name__ == "__main__":
    unittest.main()
