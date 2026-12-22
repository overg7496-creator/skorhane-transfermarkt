#!/usr/bin/env python3
"""PitchAPI maç deposu denetimi (Madde 11, 22 Aralık 2026).

Biten maçları depoya Worker'ın dakikalık görevi işler. Bu betik o görevi denetler; gerekirse eksik ligleri tamamlatır.
Kurallar:
  * Geçici ağ/sağlayıcı hatası artan aralıklarla yeniden denenir.
  * Kısmi başarı ya da kullanılmayan bir ayarın bozuk olması UYARIDIR, iş akışını kırmızı yapmaz.
  * Gerçek hata (Worker'a ulaşılamıyor, dakikalık görev durmuş) açık bir mesajla iş akışını kırmızı yapar.
Anahtar hiçbir çıktıya yazılmaz.
"""
import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone

BASE = os.environ.get("BASE", "https://skor3.overg7496.workers.dev").rstrip("/")
TICK_LIMIT_MIN = 90
RETRY_WAITS = [float(x) for x in os.environ.get("STORE_RETRY_WAITS", "5,15,30,60,120").split(",") if x]


class Unreachable(Exception):
    pass


def request(path, headers=None, timeout=90):
    """(HTTP kodu, JSON). 5xx, 429 ve ağ hataları yeniden denenir; bitince Unreachable."""
    last = ""
    for attempt in range(len(RETRY_WAITS) + 1):
        try:
            req = urllib.request.Request(BASE + path, headers={"User-Agent": "skorhane-store-check/1", **(headers or {})})
            with urllib.request.urlopen(req, timeout=timeout) as res:
                return res.status, json.loads(res.read().decode("utf-8"))
        except urllib.error.HTTPError as error:
            body = error.read().decode("utf-8", "replace")
            if error.code < 500 and error.code != 429:
                try:
                    return error.code, json.loads(body)
                except ValueError:
                    return error.code, {}
            last = "HTTP %d" % error.code
        except (urllib.error.URLError, OSError, ValueError) as error:
            last = type(error).__name__
        if attempt < len(RETRY_WAITS):
            time.sleep(RETRY_WAITS[attempt])
    raise Unreachable(last)


def season_year(now=None):
    now = now or datetime.now(timezone.utc)
    return now.year if now.month >= 7 else now.year - 1


def usable_token(raw):
    """Gizli değişken birden fazla satır içerebilir (15 Aralık'tan beri böyle). Her satır denenir; Worker'ın kabul ettiği kullanılır.
    Kabul denemesi kota harcamaz: geçersiz lig koduyla yetkili istek 400, yetkisiz istek 404 döner."""
    lines = [x.strip() for x in str(raw or "").replace("\r", "\n").split("\n")]
    candidates = []
    for line in lines + ["".join(lines)]:
        for value in (line, line.split("=", 1)[1].strip().strip("\"'") if "=" in line else ""):
            if len(value) >= 8 and value.isprintable() and value.isascii() and value not in candidates:
                candidates.append(value)
    for value in candidates:
        code, _ = request("/pitch-ingest?code=yok&season=1900", {"x-skorhane-ingest": value})
        if code == 400:
            return value
    return ""


def catch_up(leagues, token, year, rounds=40):
    """Eksik ligleri tamamlatır. Dönen: (işlenen maç sayısı, sorunlu ligler)."""
    done, trouble = 0, []
    for code in leagues:
        idle = 0
        for _ in range(rounds):
            try:
                status, out = request("/pitch-ingest?" + urllib.parse.urlencode({"code": code, "season": year, "max": 8}), {"x-skorhane-ingest": token})
            except Unreachable as error:
                trouble.append("%s (%s)" % (code, error))
                break
            if status != 200 or out.get("error"):
                trouble.append("%s (%s)" % (code, str(out.get("error") or "HTTP %d" % status)[:80]))
                break
            ingested, left = int(out.get("ingested") or 0), int(out.get("remaining") or 0)
            done += ingested
            idle = 0 if ingested else idle + 1
            if not left or idle >= 2:
                break
            time.sleep(1)
    return done, trouble


def say(kind, text):
    print("::%s::%s" % (kind, text) if kind in ("error", "warning", "notice") else text, flush=True)


def summary(lines):
    path = os.environ.get("GITHUB_STEP_SUMMARY")
    if path:
        with open(path, "a", encoding="utf-8") as handle:
            handle.write("\n".join(lines) + "\n")


def main(argv=None):
    args = argparse.ArgumentParser()
    args.add_argument("--leagues", default="", help="Virgülle ayrılmış lig kodları (el ile tamamlama)")
    wanted = [x.strip() for x in args.parse_args(argv).leagues.split(",") if x.strip()]
    try:
        status, info = request("/pitch-store-status")
    except Unreachable as error:
        say("error", "Worker'a ulaşılamadı (%s); %d deneme yapıldı." % (error, len(RETRY_WAITS) + 1))
        return 1
    if status != 200 or not isinstance(info.get("leagues"), list):
        say("error", "Depo durumu okunamadı (HTTP %d)." % status)
        return 1
    age = info.get("tickAgeMin")
    behind = [x for x in info["leagues"] if x.get("missing")]
    storage = info.get("storage") or {}
    lines = ["## Maç deposu", "", "| | |", "|---|---|", "| Lig | %s |" % info.get("leagueCount"), "| Biten maç | %s |" % info.get("completed"),
             "| Depodaki maç | %s |" % info.get("stored"), "| Eksik maç | %s |" % info.get("missing"), "| Son görev | %s dk önce |" % age]
    for line in lines[4:]:
        say("", line.strip("| ").replace(" | ", ": "))
    code = 0
    if age is None or age > TICK_LIMIT_MIN:
        say("error", "Worker'ın dakikalık görevi %s çalışmamış; biten maçlar depoya işlenmiyor." % ("hiç" if age is None else "%d dakikadır" % age))
        code = 1
    if storage.get("guardActive"):
        say("warning", "460 MB depolama koruması devrede: yeni maç yazılmıyor (beklenen davranış).")
    if info.get("staleLeagues"):
        say("warning", "6 saattir denetlenmeyen ligler: " + ", ".join(info["staleLeagues"]))
    targets = wanted or [x["code"] for x in behind]
    if targets and not storage.get("guardActive"):
        try:
            token = usable_token(os.environ.get("INGEST_TOKEN"))
        except Unreachable:
            token = ""
        if token:
            done, trouble = catch_up(targets, token, season_year())
            say("notice", "%d maç işlendi (%d lig)." % (done, len(targets)))
            if trouble:
                say("warning", "Sonraki çalışmada yeniden denenecek: " + ", ".join(trouble))
            lines += ["| Bu çalışmada işlenen | %d |" % done] + (["", "Yeniden denenecek: " + ", ".join(trouble)] if trouble else [])
        elif wanted:
            say("error", "INGEST_TOKEN gizli değişkeni Worker'daki değerle uyuşmuyor; el ile tamamlama yapılamadı.")
            code = 1
        else:
            say("notice", "%d ligde %d maç sırada; Worker'ın dakikalık görevi işleyecek." % (len(behind), info.get("missing") or 0))
    summary(lines)
    return code


if __name__ == "__main__":
    sys.exit(main())
