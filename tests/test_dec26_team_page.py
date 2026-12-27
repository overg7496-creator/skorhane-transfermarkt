"""Madde 23, 17 ve 16 (26 Ara): yeni takım ekranı.

Kök nedenler (canlıda görüldü): ekran sekiz ayrı uçtan parça parça doluyor, aynı bilgi sekmeden sekmeye değişiyordu; "Gol yememe 1.25" aslında maç başı yenen goldü; süren sezonun lideri şampiyon
sayılıyordu; millî takımda Dünya Kupası grupları yoktu; "Tümü" düğmesine dokununca yerine gelen satır açılıp oyuncu sayfasına gidiliyordu. Yanıtlar gerçektir (26 Aralık 2026,
tests/fixtures/team_screen/page.json.gz); beklenen sayılar ekrandan değil ham maç ve oyuncu satırlarından hesaplanır."""
import gzip
import json
import re
import unittest

from test_dec26_player_screen import PAGE, ROOT, TR_UI, has_playwright, run

F = json.loads(gzip.decompress((ROOT / "tests/fixtures/team_screen/page.json.gz").read_bytes()))
CLUB = ["Özet", "Maçlar", "Puan Durumu", "İstatistikler", "En İyi Oyuncular", "Kadro", "Transferler", "Başarılar", "Medya", "Özetler"]


def tally(d, code=None):
    """Bitmiş maçlardan galibiyet, beraberlik, mağlubiyet, atılan, yenen."""
    n = w = b = m = gf = ga = 0
    for x in d["matches"]:
        if x["fixture"]["status"]["short"] not in ("FT", "AET", "PEN", "AWD", "WO") or code and x["league"]["code"] != code:
            continue
        t = x["teams"]
        home = bool(t["home"].get("me")) or not t["away"].get("me") and (t["home"]["id"] == d["team"]["id"] or t["home"].get("raw") == d["team"]["raw"])
        a, c = (x["goals"]["home"], x["goals"]["away"]) if home else (x["goals"]["away"], x["goals"]["home"])
        n, gf, ga = n + 1, gf + a, ga + c
        won = t["home" if home else "away"].get("winner") if a == c else a > c
        if a == c and won is None:
            b += 1
        elif won:
            w += 1
        else:
            m += 1
    return n, w, b, m, gf, ga


@unittest.skipUnless(has_playwright(), "playwright gerekli")
class TeamPageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r = run("team_screen.js", PAGE, playwright=True, timeout=280)

    def screens(self):
        return [(n, r) for n, r in self.r.items() if n != "states"]

    def test_every_tab_is_clean_in_all_sizes_themes_and_languages(self):
        self.assertEqual(set(self.r), {"gs360", "gs430", "gsen", "tur390", "turen", "states"})
        for name, r in self.screens():
            with self.subTest(name):
                self.assertNotIn("fatal", r, r.get("fatal"))
                self.assertEqual((r["errors"], r["sticky"], r["end"]), ([], [True, 54], "team"))
                for t, x in [*r["tabs"].items(), ("oyuncular", r["playersSeen"]), ("gruplar", r.get("groupsSeen"))]:
                    if x:
                        self.assertEqual((t, x["bad"], x["small"], x["wide"], x["low"], x["flow"]), (t, [], [], [], [], False))

    def test_opening_asks_little_and_never_twice(self):
        for name, r in self.screens():
            with self.subTest(name):
                late = ("/player-photos", "/media", "/highlights")                                                                                # açılıştan sonra arka planda istenenler; yavaş makinede araya girebilir
                self.assertEqual({k: v for k, v in r["first"].items() if k not in late}, {"/team-screen": 1, "/team-honours": 1, **({"/team-season": 1} if name.startswith("gs") else {})})   # millî takım için kulüp geçmişi sorulmaz
                self.assertEqual({k: v for k, v in r["asked"].items() if v > 1 and k not in ("/player-photos", "/team-season")}, {})
                self.assertNotIn("/team", r["asked"])                                                                                             # eski ağır uçlar yalnız yedek

    def test_records_equal_the_raw_match_list(self):
        r, d = self.r["gs360"], F["gs"]
        for i, code in enumerate(("tur.1", "uefa.champions", "tur.cup")):
            n, w, b, m, gf, ga = tally(d, code)
            self.assertIn(f"{n} maç · {w}G {b}B {m}M · {gf}-{ga}", r["comps"][i])
        n, w, b, m, gf, ga = tally(d)
        self.assertEqual(r["fx"]["recent"], [n, f"{n} maç {w} G {b} B {m} M {gf}-{ga} gol"])
        self.assertEqual((r["fx"]["upcoming"][0] + r["fx"]["recent"][0], r["fx"]["all"][0]), (len(d["matches"]), len(d["matches"])))      # hiçbir maç iki listenin dışında kalmaz
        self.assertEqual(r["fx"]["league"][0], sum(x["league"]["code"] == "tur.1" for x in d["matches"]))
        n, w, b, m, gf, ga = tally(F["tur"])
        self.assertEqual(self.r["tur390"]["fx"]["recent"], [n, f"{n} maç {w} G {b} B {m} M {gf}-{ga} gol"])

    def test_next_match_form_and_own_row(self):
        r, d = self.r["gs360"], F["gs"]
        nxt = min((x for x in d["matches"] if x["fixture"]["status"]["short"] in ("NS", "TBD")), key=lambda x: x["fixture"]["date"])
        for side in ("home", "away"):
            self.assertIn(nxt["teams"][side]["name"], r["next"])
        self.assertIn("9 gün sonra", r["next"])
        self.assertEqual(len(r["form"]), 5)
        t = d["comps"][0]["table"]
        self.assertEqual(r["mine"], [f"{t['rank']} Galatasaray {t['row'][0]} +{t['row'][4] - t['row'][5]} {t['row'][6]}"])
        self.assertEqual(len(r["table"]), 1 + len(t["rows"]))
        self.assertEqual(r["puan"], [1, ["1 Galatasaray 16 12 3 1 +18 39"]])
        self.assertIn("Sınama notu: kaynakta 2 maç eksik.", r["tabs"]["puan"]["text"])                                                    # sunucunun eksik maç notu görünür

    def test_running_season_is_not_a_title(self):
        now = F["gs"]["now"]
        self.assertEqual(self.r["gs360"]["hist"]["c"], sum(1 for y in F["list"]["years"] if y[12] and y[0] < now and y[2] == "tur.1"))
        self.assertTrue(any(y[12] and y[0] == now for y in F["list"]["years"]))                                                          # listede süren sezonun lideri de işaretli

    def test_metric_names_and_colours(self):
        S, rows = F["gs"]["comps"][0]["S"], dict((re.sub(r"( Lig ortalaması)? \S+( \S+)? \d+\.$", "", t), (t, c)) for t, c in self.r["gs360"]["stat"])
        t, c = rows["Maç başı yenen gol"]
        self.assertTrue(t.endswith("1,25 7.") and c == "", (t, c))                                                                         # 18 takımda 7.: iyi de kötü de değil
        self.assertEqual(S["run_wins"][:3], [0, 5, 0])
        self.assertEqual(rows["Süren galibiyet serisi"][1], "")                                                                            # 0 maçlık seri yeşil gösterilmez
        self.assertEqual((rows["Maç başı puan"][1], rows["Kırmızı kart"][1]), ("hi", "lo"))
        self.assertNotIn("Gol yememe", self.r["gs360"]["tabs"]["istat"]["text"])

    def test_player_table_equals_the_source_rows(self):
        P = [p for p in F["gs"]["comps"][0]["P"] if p[5]]
        got = self.r["gs360"]["players"]
        self.assertEqual(len(got), len(P))
        top = sorted(P, key=lambda p: -(p[7] or 0))[0]
        self.assertTrue(got[0].startswith("U. Çakır Kaleci") and f" {top[5]} {top[7]:,} ".replace(",", ".") in got[0], (got[0], top[:12]))
        best = max(P, key=lambda p: p[8])
        self.assertIn(best[1], self.r["gs360"]["best"][0])

    def test_unknown_cards_are_not_zero(self):
        rows = self.r["gs430"]["cards"]
        self.assertTrue(rows[0].endswith("Sarı Kırmızı"), rows[0])
        name = F["gs"]["comps"][0]["P"][0][1].split()[-1]
        row = next(x for x in rows if name in x)
        self.assertTrue(row.endswith("– –"), row)                                                                                          # bilinmeyen kart sayısı "–"; 0 yazılmaz
        self.assertTrue(rows[-1] == row)                                                                                                    # sıralamada sona düşer

    def test_all_button_opens_the_list_not_a_player(self):
        for name, r in self.screens():
            with self.subTest(name):
                self.assertEqual(r["more"][0], "team/liderler")
                self.assertGreater(r["more"][2], r["more"][1])

    def test_squad_shows_values_and_nations_show_clubs(self):
        q = F["gs"]["squad"]
        self.assertEqual(len(self.r["gs360"]["squad"]), len(q))
        row = next(x for x in self.r["gs360"]["squad"] if "Victor Osimhen" in x)
        self.assertIn("mn €", row)
        self.assertEqual([t for _, t in self.r["gs360"]["names"]], CLUB)
        tur = self.r["tur390"]
        self.assertEqual([t for _, t in tur["names"]], [t for t in CLUB if t != "Transferler"])
        self.assertEqual(len(tur["squad"]), 8)
        self.assertTrue(any("Arda Güler" in x and "Real Madrid" in x for x in tur["squad"]))
        self.assertIn("UEFA Uluslar Ligi kadrosu, 26 Ara 2026 itibarıyla", tur["tabs"]["kadro"]["text"])

    def test_world_cup_shows_own_group_first(self):
        r = self.r["tur390"]
        self.assertEqual(r["puan"], [1, ["4 Türkiye 3 1 0 2 -2 3"]])
        self.assertEqual(r["puanAll"], 12)
        self.assertIsNone(r["hist"])
        self.assertNotIn("İç sahada", " ".join(t for t, _ in r["stat"]))                                                                   # tarafsız sahada oynanan turnuva

    def test_english_screens_have_no_turkish_interface_text(self):
        for n in ("gsen", "turen"):
            for t, x in self.r[n]["tabs"].items():
                if t in ("medya", "ozetler"):
                    continue
                s = x["text"].replace("Sınama notu: kaynakta 2 maç eksik.", "").replace("Türkçe Vikipedi – Galatasaray (futbol takımı) 2026-27 sezonu", "")
                self.assertEqual((n, t, TR_UI.findall(s)), (n, t, []))
        self.assertEqual([t for _, t in self.r["gsen"]["names"]], ["Summary", "Matches", "Standings", "Statistics", "Top players", "Squad", "Transfers", "Honours", "Media", "Highlights"])
        self.assertRegex(self.r["turen"]["tabs"]["kadro"]["text"], r"squad as of 26 Dec 2026\. Source: PitchAPI, ESPN and Wikipedia")

    def test_waiting_failing_and_unknown_teams(self):
        s = self.r["states"]
        self.assertNotIn("fatal", s, s.get("fatal"))
        self.assertEqual((s["e1"], s["e2"], s["e3"], s["e4"]), ([], [], [], []))
        self.assertGreater(s["skel"], 0)
        self.assertNotRegex(s["loading"]["text"], r"bulunamadı| yok")                                                                       # yüklenirken "yok" denmez
        self.assertEqual((s["again"], s["wait"], s["back"]), (2, 3, True))                                                                 # düşen istek ve "bekle" yanıtı kendiliğinden yinelenir
        self.assertIn("Tekrar dene", s["down"]["text"])
        want = {"ozet": "Bu takım için henüz veri yok", "maclar": "Maç bilgisi yok", "puan": "Bu takımın oynadığı bir lig ya da grup bulunamadı.", "istat": "Bu takımın maç verisi kaynaklarda bulunamadı.",
                "liderler": "Bu takımın oyuncu verisi kaynaklarda bulunamadı.", "kadro": "Bu takımın kadrosu kaynaklarda bulunamadı.", "transfer": "Transfer listesi yok", "basarilar": "Wikipedia’da bu takım için kupa listesi bulunamadı."}
        for t, text in want.items():
            self.assertIn(text, s["none"][t]["text"])


if __name__ == "__main__":
    unittest.main()
