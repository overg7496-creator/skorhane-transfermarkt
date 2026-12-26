"""Kararlılık döngüsü: kritik tarayıcı senaryolarını N kez çalıştırır, her denemenin sonucunu ve süresini kaydeder.
Bir senaryo bir denemede başarısız olup diğerinde geçerse KARARSIZ (flaky) sayılır; yeniden denemeyle "geçti" sayılmaz.
Kullanım: python3 tests/stability_runner.py [tekrar=15]  → tests/stability_report.json"""
import json, os, statistics, subprocess, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HTML = ROOT / "public" / "index.html"
WORKER = ROOT / "SkorHane-Worker.js"
NODE_PATH = subprocess.run(["npm", "root", "-g"], capture_output=True, text=True).stdout.strip()

# senaryo -> (betik, hedef, doğrulama fonksiyonu)
def ok_events(r):
    exp = ["74' DEP 0–1", "78' DEP 0–2", "87' EV 1–2", "90+3' DEP 1–3"]
    return (r["gaz_after_pitch_merge"] == exp and r["repeat50_goals"] == 4 and r["diff_score_dup"] == 4
            and r["same_player_two_goals"] == 2 and r["og_live_lag"] == ["1' DEP 0–1", "7' DEP 0–2", "9' DEP -"]
            and all(" yellow " in c for c in r["stream_cards"]) and r["order_45_2"] == "45+2,46")
def ok_scout(r): return r["byLeague"] == {"eng.1": 60, "esp.1": 60, "ger.1": 60, "tur.1": 60} and r["single_ger"] == [60, "ger.1"] and len(r["calls"]) == 2
def ok_ai(r): return (not r["open_text_has_old"]) and r["chat_call"] == ["chat:∅"] and not r["reopen_has_old"] and r["resume_loads"]
def ok_player(r): return r["race"]["recentCount"] == 8 and r["race"]["last"] and not r["switch_b_has_a_data"] and not r["error"]["stillLoadingForever"]
def ok_nat(r): return len(r["milli"]) == 3 and "A millî takım52 maç · 35 gol" in r["toplam"]
def ok_reels(r): return (r["valid_video"]["revealed"] and r["no_video_url"]["noplay"] and r["audio_only"]["overlay"] == "error"
                         and r["fast_switch_active_videos"] == 1 and r["after_close_videos_in_dom"] == 0)
def ok_league(r): return r["after80ms"] == "iskelet çizildi" and 0 < r["standings_visible_ms"] < 1200
def ok_worker(r): return r["final_guard"] == "FT 2-1 stale=false" and r["own_goal"] == "Own Goal 0-3 credit=t_2eQl9k"
def ok_football(r): return r.get("og_actor_header") == ["1-0"] and r.get("multi_header") == "2-1"

SCENARIOS = {
    "mac_olaylari": ("match_events_8.js", HTML, ok_events),
    "worker_olay_durum": ("worker_events_8.mjs", WORKER, ok_worker),
    "futbol_mantigi": ("football_logic.js", HTML, ok_football),
    "coklu_lig_kesif": ("scout_multi.js", HTML, ok_scout),
    "ai_temiz_acilis": ("ai_fresh.js", HTML, ok_ai),
    "oyuncu_profili_yaris": ("player_sections.js", HTML, ok_player),
    "milli_takim": ("national_career.js", HTML, ok_nat),
    "reels": ("reels_viewer.js", HTML, ok_reels),
    "lig_sayfasi": ("league_open.js", HTML, ok_league),
}

def run_once(script, target):
    env = dict(os.environ, NODE_PATH=NODE_PATH)
    t0 = time.time()
    p = subprocess.run(["node", str(ROOT / "tests" / "js" / script), str(target)], capture_output=True, text=True, timeout=300, env=env)
    dt = time.time() - t0
    if p.returncode != 0:
        return False, dt, (p.stderr or p.stdout).strip().splitlines()[-1:] if (p.stderr or p.stdout) else ["çıkış kodu " + str(p.returncode)]
    try:
        return True, dt, json.loads(p.stdout.strip().splitlines()[-1])
    except Exception as e:
        return False, dt, [f"JSON okunamadı: {e}"]

def main():
    reps = int(sys.argv[1]) if len(sys.argv) > 1 else 15
    only = sys.argv[2].split(",") if len(sys.argv) > 2 else list(SCENARIOS)
    report = {}
    for name in only:
        script, target, check = SCENARIOS[name]
        results, times, errors = [], [], []
        for i in range(reps):
            ran, dt, out = run_once(script, target)
            good = ran and bool(check(out))
            results.append(good); times.append(dt)
            if not good: errors.append({"deneme": i + 1, "hata": out if not ran else "doğrulama başarısız", "çıktı": out if ran else None})
        p95 = sorted(times)[max(0, int(round(0.95 * len(times))) - 1)]
        report[name] = {"tekrar": reps, "basarili": sum(results), "basarisiz": reps - sum(results),
                        "ilk_sonuc": "geçti" if results[0] else "başarısız",
                        "kararsiz": 0 < sum(results) < reps, "ort_sn": round(statistics.mean(times), 2), "p95_sn": round(p95, 2),
                        "hatalar": errors[:5]}
        print(name, report[name]["basarili"], "/", reps, "ort", report[name]["ort_sn"], "p95", report[name]["p95_sn"], flush=True)
    (ROOT / "tests" / "stability_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")

if __name__ == "__main__":
    main()
