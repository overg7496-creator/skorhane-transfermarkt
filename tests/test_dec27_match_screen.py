"""Madde 23 (27 Ara): futbol maç ekranının tamamen yenilenmesi — üst skor alanı, yedi sekme, kadronun altı görünümü, oyuncu paneli ve gol ayrıntısı.

Yanıtlar gerçektir (tests/fixtures/match_screen/api.json.gz: Newcastle United 1-2 Manchester City bitmiş, Melbourne City–Auckland FC canlı, Manchester United–Nottingham Forest
başlamamış; 26-27 Aralık 2026). Beklenen sayılar ekrandan değil ham kayıttan hesaplanır. Bulunan kök nedenler: analiz sahaları sağ-sol ters çiziliyordu; engellenen şut isabetli
sayılıyordu (11 / 5); boş bölümler dolu bölümlerin üstüne yazılıyor, 1./2. yarı istatistikleri kayboluyordu; kaynağın 16 ölçütü Türkçe adı olmadığı için atılıyordu; canlıdaki kendi
kalesine gol normal gol sayılıyordu; "Çifte Şans" üç satırda da 12 yazıyordu; oyuncu istatistiği gelmeden ilk 11'e 6,0 puan yazılıyordu; oran kaynağı hata verince ekran durmadan
yeniden istek atıyordu; asistler maç biter bitmez siliniyordu."""
import gzip
import json
import re
import unittest
from concurrent.futures import ThreadPoolExecutor

from test_dec26_player_screen import PAGE, ROOT, TR_UI, has_playwright, run

WORKER = ROOT / "SkorHane-Worker.js"
RAW = json.loads(gzip.decompress((ROOT / "tests/fixtures/match_screen/api.json.gz").read_bytes()))
DETAIL = RAW["finished"]["api"]["/pitch-match-detail"]
PITCH, MATCH = DETAIL["pitch"], DETAIL["match"]
HOME, AWAY = PITCH["stats"]["home_team"]["id"], PITCH["stats"]["away_team"]["id"]
TABS = ["ozet", "kadro", "stat", "iddaa", "h2h", "bilgi", "puan"]
VIEWS = ["kadro", "heat", "shots", "network", "momentum", "ppda"]


def tr(value, digits=2):
    """Türkçe sayı: 0.98 → "0,98"."""
    return f"{float(value):.{digits}f}".replace(".", ",")


def shots():
    """Kaynağın şut kaydı: sıra numarası, takım, tür ve kendi yönündeki yer."""
    out = []
    for period in PITCH["shots"]["periods"]:
        for s in period["shots"]:
            kind = "goal" if s["event_type"] == "Goal" else "block" if s.get("is_blocked") else "post" if s["event_type"] == "Post" else "save" if s.get("is_on_target") else "miss"
            out.append((len(out), "home" if s["team_id"] == HOME else "away", kind, s))
    return out


@unittest.skipUnless(has_playwright(), "playwright gerekli")
class MatchScreenTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        jobs = {k: ("match_screen.js", PAGE, k) for k in ("bitmis", "dar", "canli", "once", "ingilizce")}
        with ThreadPoolExecutor(3) as pool:
            done = {k: pool.submit(run, *a, playwright=True, timeout=170) for k, a in jobs.items()}
            cls.R = {k: f.result() for k, f in done.items()}

    def setUp(self):
        self.done, self.live, self.next = self.R["bitmis"], self.R["canli"], self.R["once"]

    def test_every_tab_and_view_is_clean(self):
        """360/390/430 px, açık ve koyu: bozuk değer, 11 px'ten küçük ya da kesik yazı, taşma, 44 px'ten küçük dokunma alanı ve betik hatası yok."""
        for name, r in self.R.items():
            self.assertNotIn("fatal", r, f"{name}: {r.get('fatal')}")
            self.assertEqual(r["errors"], [], name)
            tabs = r["tabs"]
            if name != "ingilizce":
                self.assertEqual(set(tabs), set(TABS) | (set() if name.startswith("once") else {"kadro:" + v for v in VIEWS}), name)  # başlamamış maçta boş analiz görünümü çizilmez
            for tab, s in tabs.items():
                for key in ("bad", "small", "wide", "low", "cut"):
                    self.assertEqual(s[key], [], f"{name} {tab} {key}")
                self.assertFalse(s["flow"], f"{name} {tab} yatay taşma")
                self.assertGreater(len(s["text"]), 220, f"{name} {tab} boş")
        self.assertEqual(self.R["dar"]["reduced"], 0, "hareketi azalt")

    def test_header_scorers_and_sticky_tabs(self):
        h = self.done["head"]
        self.assertEqual((h["crest"], json.loads(h["home"])[0]), (3, HOME))
        self.assertEqual(h["score"], "1 - 2 Maç Sonu İY 1-2")
        for part in ("Premier Lig · 17. Hafta", "Newcastle United", "Matthias Jaissle", "Manchester City", "Enzo Maresca", "Jacob Murphy 41'", "Erling Haaland 17'", "Jérémy Doku 44'"):
            self.assertEqual(h["all"].count(part), 1, part)
        # Aşağı kaydırınca sekmeler 54 px'te kalır, başlıkta kısa skor görünür; başa dönünce gizlenir
        self.assertEqual(self.done["sticky"], [True, 54, "Newcastle United – Manchester City 1 - 2 Maç Sonu", "1", "0"])

    def test_events_with_assists_and_running_score(self):
        e = self.done["events"]
        self.assertEqual(e[:3], ["Erling Haaland Asist · Joško Gvardiol 17 ' 0–1", "Jacob Murphy 41 ' 1–1", "Jérémy Doku Asist · Erling Haaland 44 ' 1–2"])
        self.assertEqual(len(e), len(MATCH["events"]))
        self.assertNotIn("Asist bilgisi yok", " ".join(e))

    def test_placeholder_ratings_never_replace_real_ones(self):
        """Eski sunucu yanıtı ilk 11'in tamamına 6,0 yazar; gerçek puanlar kalır, en yüksek puanlı oyuncu seçilir."""
        want = {p["player"]["name"]: p["player"]["rating"] for t in MATCH["lineups"] for p in t["startXI"]}
        self.assertEqual(dict(map(tuple, self.done["ratings"])), want)
        best = max(want, key=want.get)
        star = [x for x in self.done["best"] if "Maçın oyuncusu" in x]
        self.assertEqual(len(star), 1)
        self.assertIn(best.split()[-1], star[0])
        self.assertIn(tr(want[best], 1), star[0])

    def test_every_statistic_of_the_source_is_shown_for_each_half(self):
        for period in PITCH["stats"]["periods"]:
            raw = {}
            for g in period["groups"]:
                for i in g["items"]:
                    if i["home"] is not None and i["away"] is not None:
                        raw.setdefault(i["key"], (i["home"], i["away"], i["format_type"]))
            rows = {x[0]: x[1:] for x in self.done["stat"][period["period"].lower()]}
            self.assertEqual(len(rows), len(raw), period["period"])
            shown = sorted(" ".join(v) for v in rows.values())
            for key in ("total_shots", "blocked_shots", "corners", "fouls", "clearances", "player_throws"):
                self.assertIn(" ".join(raw[key][:2]), shown, key)
            (home, hp), (away, ap) = (re.match(r"(\d+) \((\d+)%\)", x).groups() for x in raw["accurate_passes"][:2])
            self.assertEqual(rows["İsabetli Pas"], [f"{home} %{hp}", f"%{ap} {away}"])
        rows = {x[0]: x[1:] for x in self.done["stat"]["all"]}
        self.assertEqual(rows["Topa Sahip Olma"], ["%50", "%50"])
        self.assertEqual(rows["İsabetli Şutların xG’si (xGOT)"], ["1,12", "1,07"])
        self.assertEqual(rows["Koşu Mesafesi"], ["120,9 km", "116,6 km"])

    def test_shot_map_side_kind_and_totals(self):
        """x=0 kendi kalesi, y=0 takımın sağ çizgisi: yukarı hücum eden takımda ekran x = 68 − y, y = 105 − x. Engellenen şut isabetli sayılmaz."""
        raw = {n: (side, kind, s) for n, side, kind, s in shots()}
        self.assertEqual(len(self.done["marks"]), len(raw))
        for n, (kind, side), cx, cy in self.done["marks"]:
            want_side, want_kind, s = raw[n]
            self.assertEqual((side, kind), (want_side, want_kind), n)
            x, y = (68 - s["y"], 105 - s["x"]) if side == "home" else (s["y"], s["x"])
            self.assertAlmostEqual(cx, x, delta=.06)
            self.assertAlmostEqual(cy, y, delta=.06)
        self.assertEqual({n for n, *_ in self.done["marksAway"]}, {n for n, (side, *_) in raw.items() if side == "away"})
        for n, _, cx, cy in self.done["marksAway"]:
            self.assertAlmostEqual(cx, 68 - raw[n][2]["y"], delta=.06)
            self.assertAlmostEqual(cy, 105 - raw[n][2]["x"], delta=.06)
        on = [sum(1 for side, kind, _ in raw.values() if side == t and kind in ("goal", "save")) for t in ("home", "away")]
        self.assertEqual(on, [5, 6])
        # Şut haritasındaki toplamlar İstatistik sekmesindekilerle aynı
        stat = {x[0]: x[1:] for x in self.done["stat"]["all"]}
        self.assertEqual(self.done["shotSum"][:3], [f"{stat[k][0]} {k} {stat[k][1]}" for k in ("Toplam Şut", "İsabetli Şut", "Beklenen Gol (xG)")])

    def test_a_shot_without_a_place_is_counted_but_not_drawn(self):
        self.assertEqual(self.R["dar"]["points"], [[1, 2]] * 5 + [None] * 3)
        (drawn, total), (after, still) = self.R["dar"]["noPlace"]
        self.assertEqual((after, still), (drawn - 1, total))

    def test_pass_network_puts_the_left_back_on_the_left(self):
        nodes = {n["player"]["id"]: n for n in PITCH["network"]["networks"][0]["nodes"]}
        self.assertEqual({i for i, *_ in self.done["nodes"]}, set(nodes))
        for i, cx, cy in self.done["nodes"]:
            # Üst üste binen daireler birkaç metre aralanır
            self.assertAlmostEqual(cx, 68 - nodes[i]["avg_y"], delta=4)
            self.assertAlmostEqual(cy, 105 - nodes[i]["avg_x"], delta=4)
        hall = next(i for i, n in nodes.items() if n["player"]["name"] == "Lewis Hall")
        self.assertLess(next(cx for i, cx, _ in self.done["nodes"] if i == hall), 20)
        self.assertGreater(self.done["heat"], 60)
        self.assertEqual(self.done["nav"], ["İlk 11", "Isı Haritası", "Şut Haritası", "Pas Ağı", "Baskı", "Takım Analizi"])
        self.assertEqual(self.done["bench"], sum(len(t["substitutes"]) for t in MATCH["lineups"]))

    def test_player_panel_shows_only_what_the_source_has(self):
        """Kaynağın verdiği her ölçüt yazılır (0 dahil); vermediği ölçüt için 0 uydurulmaz."""
        snake = lambda k: re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", k.replace("matchstats.headers.", "")).lower()
        for name, pid in (("haaland", "p_3WzTQX"), ("donnarumma", "p_1aixH1"), ("ramsey", "p_3hTtcc")):
            p, got = next(x for x in PITCH["players"] if x["id"] == pid), self.done[name]
            have = {}
            groups = p["stats"] if isinstance(p["stats"], list) else list(p["stats"].values())
            for g in groups:
                for st in (g.get("stats") or {}).values():
                    v = st.get("stat") or {}
                    if v.get("value") is not None and v.get("type") != "boolean" and not (v.get("total") == 0 and "ercentage" in str(v.get("type"))):
                        have[snake(st["key"])] = v
            shown = {k for k, *_ in got["raw"]}
            self.assertLessEqual(shown, set(have) | {"rating_title"}, name)
            self.assertLessEqual({k for k in have if k not in ("rating_title", "duel_lost")}, shown, name)
            self.assertGreater(len(got["rows"]), 24)
            for key in ("bad", "small", "wide", "low", "cut"):
                self.assertEqual(got["see"][key], [], f"{name} {key}")
            self.assertEqual(got["profile"][1], pid)
            # Üstteki geri oku paneli kapatır, maç açık kalır; aynı sekmeye ve yere dönülür
            self.assertEqual(got["back"], ["match", "kadro", True, True], name)
        rows = self.done["haaland"]["rows"]
        for line in ("Top kapma 0", "En yüksek hız 33,8 km/sa", "Koşu mesafesi 11,0 km", "Sprint 15", "İsabetli pas 22/28 %79", "Beklenen tehdit (xT) 0,24"):
            self.assertIn(line, rows)
        self.assertFalse([r for r in rows if r.startswith("Kazandığı faul")], "kaynakta yok")
        self.assertIn("8,6 Maçın oyuncusu", self.done["haaland"]["head"])

    def test_goal_detail_and_back(self):
        g, first = self.done["goal"], next(s for _, _, kind, s in shots() if kind == "goal" and s["minute"] == 17)
        for key in ("bad", "small", "wide", "low", "cut"):
            self.assertEqual(g["see"][key], [], key)
        self.assertEqual(g["chips"], ["17' E. Haaland", "41' J. Murphy", "44' J. Doku"])
        away = ((105 - first["x"]) ** 2 + (34 - first["y"]) ** 2) ** .5
        for fact in ("Asist Joško Gvardiol", f"Uzaklık {tr(away, 1)} m", f"Gol beklentisi {tr(first['expected_goals'])} xG", f"Şutun değeri {tr(first['expected_goals_on_target'])} xGOT"):
            self.assertIn(fact, g["facts"])
        # Kale ağzı vuranın gözünden: direkler 30,34 ve 37,66; üst direk 2,44 m
        kind, x, y = g["mouth"][0]
        self.assertEqual(kind, "goal")
        self.assertAlmostEqual(x, 37.66 - first["goal_crossed_y"], delta=.02)
        self.assertAlmostEqual(y, 2.44 - first["goal_crossed_z"], delta=.02)
        self.assertEqual(g["back"], ["match", "ozet", True, True])

    def test_head_to_head_totals(self):
        played = [m for m in PITCH["h2h"]["recent_matches"] if m["finished"]]
        won = {HOME: 0, AWAY: 0, "": 0}
        for m in played:
            d = m["score_home"] - m["score_away"]
            won[m["home"]["id"] if d > 0 else m["away"]["id"] if d < 0 else ""] += 1
        card = self.done["h2h"]["cards"][0]
        self.assertIn(f"{len(played)} maç", card)
        self.assertIn(f"{won[HOME]} Newcastle United {won['']} Beraberlik {won[AWAY]} Manchester City", card)
        at = sum(1 for m in played if m["home"]["id"] == HOME)
        self.assertEqual([self.done["h2h"][k] for k in ("all", "home", "away")], [f"Tümünü göster ({n})" for n in (len(played), at, len(played) - at)])

    def test_match_info_hides_what_is_unknown(self):
        info = " | ".join(self.done["info"])
        for part in ("Premier Lig 17. Hafta · 2026/27 sezonu", "26 Aralık 2026 Cumartesi 23:00 (Türkiye saati)", "Newcastle upon Tyne, İngiltere", "Hakem Stuart Attwell", "Seyirci 52.473", "beIN SPORTS / TOD"):
            self.assertIn(part, info)
        coming = " | ".join(self.next["info"])
        self.assertNotIn("Seyirci", coming)
        self.assertNotIn("Hakem", coming)
        self.assertNotIn("—", info + coming)
        self.assertEqual(self.next["infoNote"], ["Henüz açıklanmadı: hakem."])

    def test_standings_mark_both_teams_and_project_live_score(self):
        self.assertEqual(len(self.done["mine"]), 2)
        self.assertIn("9. 25 puan", self.done["places"])
        self.assertIn("2. 34 puan", self.done["places"])
        self.assertIn("9 puan fark", self.done["places"])
        self.assertEqual(len(self.live["mine"]), 2)
        self.assertRegex(self.live["mine"][0], r"Melbourne City FC .*\+3$")
        self.assertNotIn("+0", " ".join(self.live["mine"]) + self.live["places"])
        self.assertIn("Canlı Sıralama", self.live["places"])
        self.assertIn("▲1", self.live["places"])

    def test_live_own_goal_is_written_once(self):
        """51. dakikadaki kendi kalesine gol iki kaynaktan ve iki farklı türle gelir."""
        own = self.live["own"]
        self.assertEqual(own["score"], {"home": 2, "away": 0})
        self.assertEqual(own["events"], ["Lachlan Bayliss Kendi kalesine gol (K.K.) 51 ' 2–0"])
        self.assertEqual(own["head"].count("Bayliss (K.K.) 51'"), 1)
        self.assertIn(f"2 - 0 {RAW['later']['api']['/match']['match']['fixture']['status']['elapsed']}' İY 1-0", own["head"])
        self.assertEqual(own["pitch"], [[1, 1]], "sahada tek, kendi kalesine gol işareti")

    def test_pre_match_cards_come_from_the_team_records(self):
        U, f = RAW["upcoming"]["api"], self.next
        self.assertIn("19:30 Bugün 7 sa 30 dk sonra", f["head"])
        self.assertEqual([len(x) for x in f["form"]], [5, 5])
        rows = {x[0]: x[1:] for x in f["stat"]}
        for side, name in ((0, "Manchester United"), (1, "Nottingham Forest")):
            comp = next(c for c in U["/team-screen:" + name]["comps"] if c["code"] == "eng.1")
            self.assertIn(tr(comp["S"]["goals_pm"][0]), rows["Maç başı gol"][side])
            self.assertIn(tr(comp["S"]["conceded_pm"][0]), rows["Maç başı yenen gol"][side])
        self.assertGreater(len(rows), 20)
        self.assertEqual(f["note"][:15], "Tahminî kadro R")
        self.assertEqual(len(f["bench"]), 2, "iki takımın yedekleri")
        self.assertTrue(all(f["bench"]))

    def test_odds_are_labelled_and_honest(self):
        o = self.next["odds"]
        win = re.search(r"%(\d+) %(\d+) %(\d+) Oranlardan hesaplanan olasılık", o[0])
        odd = [float(x.replace(",", ".")) for x in re.search(r"1 ([\d,]+) .* X ([\d,]+) .* 2 ([\d,]+) ", o[0]).groups()]
        inv = [1 / x for x in odd]
        self.assertEqual([int(x) for x in win.groups()], [round(100 * x / sum(inv)) for x in inv])
        double = next(x for x in o if x.startswith("Çifte Şans"))
        self.assertRegex(double, r"1X [\d,]+ Manchester United ya da beraberlik 12 [\d,]+ Beraberlik dışında X2 [\d,]+ Beraberlik ya da Nottingham Forest")
        self.assertIn("Bunlar İddaa oranı değildir", self.next["oddsSource"])
        books = {m["details"].split(":")[-1].strip() for m in RAW["upcoming"]["api"]["/iddaa-odds"]["markets"] if m.get("details")}
        self.assertTrue(books)
        for name in books - {""}:
            self.assertNotIn(name, self.next["tabs"]["iddaa"]["text"], "yabancı bahis şirketinin adı yazılmaz")
        self.assertEqual(self.next["oddsShut"], ["Maç Sonucu"])
        self.assertIn("Oranlar şu anda alınamadı", self.next["oddsFail"])
        self.assertNotRegex(self.next["oddsFail"], r"HTTP|error|\{")
        self.assertIn("Maç Sonucu 1 2,10", self.next["oddsRetry"])

    def test_english_screen_has_no_turkish_words(self):
        r = self.R["ingilizce"]
        self.assertEqual(len(r["tabs"]), 3 * len(TABS) + 2 * len(VIEWS) + 2)  # başlamamış maçta analiz görünümü yok
        for name in r["names"].values():
            self.assertEqual(name, ["Summary", "Squad", "Statistics", "İddaa", "Head-to-head", "Match info", "Standings"])
        for key, s in r["tabs"].items():
            self.assertEqual(TR_UI.findall(s["text"]), [], key)


@unittest.skipUnless(has_playwright(), "playwright gerekli")
class MatchRequestTests(unittest.TestCase):
    def test_a_failing_source_never_starts_a_request_storm(self):
        """Her uç sırayla ve hepsi birlikte hata verirken bütün sekmeler gezilir: aynı uç en çok 5 kez istenir (eskiden saniyede ~250)."""
        r = run("match_requests.js", PAGE, playwright=True, timeout=170)
        self.assertEqual(r.get("fatal"), None)
        self.assertEqual(r["errors"], [])
        for state in ("finished", "live", "upcoming"):
            self.assertGreater(len(r[state]), 12)
            for down, counts in r[state].items():
                self.assertLessEqual(max(counts.values(), default=0), 5, f"{state} {down} {counts}")


class MatchServerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.S = run("match_second_source.mjs", WORKER)

    def test_missing_assists_come_only_from_the_same_match(self):
        s, full = self.S, [[17, "Erling Haaland", "Joško Gvardiol", "p_2bWQwF", "ESPN"], [41, "Jacob Murphy", "", "", ""], [44, "Jérémy Doku", "Erling Haaland", "p_3WzTQX", "ESPN"]]
        self.assertEqual((s["filled"]["n"], s["filled"]["goals"]), (2, full))
        self.assertEqual((s["filled"]["attendance"], s["filled"]["venue"]["city"]), (52473, "Newcastle-upon-Tyne"))
        for key in ("live", "score", "other", "none"):
            self.assertEqual((s[key]["n"], s[key]["attendance"], [g[2] for g in s[key]["goals"]]), (0, None, ["", "", ""]), key)
        self.assertEqual(s["live"]["asked"], 0, "maç sürerken ikinci kaynağa gidilmez")
        self.assertEqual(s["again"]["goals"][0][2:], ["Kaynağın Asisti", "p_x", ""], "kaynağın kendi asisti değişmez")
        self.assertEqual(s["ownGoal"][0][2], "", "kendi kalesine golde asist yazılmaz")
        self.assertEqual((s["board"]["goals"], s["seen"]), (full, [["board-2026-12-26", "row", "p:m_393ypd", "2026-12-26"]]))
        self.assertEqual(s["same"], [True, True, False, True, False])

    def test_live_own_goal_type_and_no_invented_rating(self):
        self.assertEqual(self.S["own"], [["Goal", "Own Goal", True], ["Goal", "Normal Goal", False], ["Goal", "Penalty", False], ["Goal", "Own Goal", True]])
        self.assertEqual((self.S["starters"], self.S["invented"]), ([11, 11], []))

    def test_double_chance_labels(self):
        want = "1X 1.34 · 12 1.307 · X2 1.817"
        r = run("odds_labels.mjs", WORKER)
        self.assertEqual(r["belge"], [want])
        self.assertEqual(r["ters"], [want], "ev sahibi/konuk kaynakta ters")
        self.assertEqual(r["rakamli"], ["1X 1.5 · 12 1.2 · X2 1.6"])
        self.assertEqual((r["belirsiz"], r["eksik"]), ([], []), "kanıtlanamayan seçenek gösterilmez")
        self.assertEqual(r["uclu"], ["1 X 2"])


if __name__ == "__main__":
    unittest.main()
