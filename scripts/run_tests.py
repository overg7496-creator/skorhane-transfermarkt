#!/usr/bin/env python3
"""tests/ paketini bağımsız parçalara bölüp aynı anda koşar.

Her test yine tam bir kez çalışır: keşfedilen test sayısı ile koşan test sayısı parça parça karşılaştırılır, eksik koşan parça hatadır.
Kullanım: python scripts/run_tests.py [eşzamanlı işlem sayısı]
"""
import concurrent.futures
import os
import re
import subprocess
import sys
import time
import unittest
from collections import OrderedDict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# Uzun modüller sınıf sınıf bölünür; en uzun parçalar önce başlar (toplam süreyi en uzun parça belirler).
SPLIT = {"test_8_issues", "test_dec21_search", "test_dec21_achievements", "test_site", "test_dec19_remaining", "test_dec22_board"}
FIRST = ["test_8_issues.GamesRedesignTests", "test_8_issues.GamesPlaythroughTests", "test_dec21_search.SearchScreenBrowserTests", "test_site.SiteBrowserTests",
         "test_dec21_achievements.SharedTabsTests", "test_8_issues.ScreenTests", "test_dec21_topbar", "test_dec21_match_events", "test_audit4_football", "test_dec20_media"]
TIMEOUT = 900


def cases(suite):
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from cases(item)
        else:
            yield item


def groups():
    found = OrderedDict()
    for case in cases(unittest.defaultTestLoader.discover("tests")):
        cls = type(case)
        if cls.__name__ == "_FailedTest":  # içe aktarılamayan modül: hatasıyla birlikte dur
            raise SystemExit(f"Test modülü yüklenemedi: {case.id()}\n{getattr(case, '_exception', '')}")
        name = cls.__module__ + ("." + cls.__name__ if cls.__module__ in SPLIT else "")
        found[name] = found.get(name, 0) + 1
    order = {name: i for i, name in enumerate(FIRST)}
    return sorted(found.items(), key=lambda g: (order.get(g[0], len(FIRST)), -g[1]))


def run(group):
    name, expected = group
    # Tarayıcıdaki uzun işler sürücünün beklediği sözle değil, yoklanarak beklenir (nedeni pw_wait.cjs'in başında).
    wait = f'--require "{(ROOT / "tests/js/pw_wait.cjs").as_posix()}"'
    env = dict(os.environ, PYTHONPATH=os.pathsep.join(["tests", os.environ.get("PYTHONPATH", "")]).rstrip(os.pathsep), NODE_OPTIONS=f"{os.environ.get('NODE_OPTIONS', '')} {wait}".strip())
    start = time.time()
    try:
        done = subprocess.run([sys.executable, "-m", "unittest", "-v", name], cwd=ROOT, env=env, text=True, errors="replace", stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=TIMEOUT)
        text, ok = done.stdout, done.returncode == 0
    except subprocess.TimeoutExpired as error:
        text, ok = str(error.stdout or "") + f"\n{TIMEOUT} saniyede bitmedi", False
    ran = sum(int(n) for n in re.findall(r"^Ran (\d+) tests?", text, re.M))
    if ran != expected and ok:
        text, ok = text + f"\n{name}: {expected} test bekleniyordu, {ran} test koştu", False
    return name, ok, ran, time.time() - start, text


def main():
    os.chdir(ROOT)
    sys.path.insert(0, str(ROOT))  # testlerin bir kısmı "tests." paket adıyla içe aktarır
    todo = groups()
    workers = int(sys.argv[1]) if len(sys.argv) > 1 else max(2, os.cpu_count() or 2)
    start, results, ci = time.time(), [], os.environ.get("GITHUB_ACTIONS") == "true"
    print(f"{sum(n for _, n in todo)} test, {len(todo)} parça, {workers} eşzamanlı işlem", flush=True)
    with concurrent.futures.ThreadPoolExecutor(workers) as pool:
        for job in concurrent.futures.as_completed([pool.submit(run, g) for g in todo]):
            name, ok, ran, seconds, text = job.result()
            results.append((name, ok, ran, seconds))
            print(f"{'::group::' if ci else ''}{'tamam' if ok else 'HATA '} {seconds:6.1f} sn {ran:4d} test  {name}", flush=True)
            if ci or not ok:
                print(text.rstrip(), flush=True)
            if ci:
                print("::endgroup::", flush=True)
            if not ok:  # kapanan grubun dışında da görünsün
                for block in re.findall(r"^(?:ERROR|FAIL): .*(?:\n.*){0,24}", text, re.M):
                    print(block, flush=True)
    bad = [r for r in results if not r[1]]
    slow = sorted(results, key=lambda r: -r[3])[:5]
    print("En uzun parçalar: " + ", ".join(f"{n} {s:.0f} sn" for n, _, _, s in slow))
    print(f"{sum(r[2] for r in results)} test {time.time() - start:.0f} saniyede koştu; {len(results) - len(bad)}/{len(results)} parça temiz")
    if bad:
        raise SystemExit("Düşen parçalar: " + ", ".join(n for n, *_ in bad))


if __name__ == "__main__":
    main()
