#!/usr/bin/env python3
"""Preflight the selected league/season pairs before writing any roster rows."""

from __future__ import annotations

import json
import os
import random
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

API_BASE = os.getenv("FELIPE_API_BASE", "http://127.0.0.1:8000").rstrip("/")
LEAGUES = [
    "GB2", "L2", "ES2", "IT2", "FR2", "NL1", "PO1",
    "BE1", "SC1", "A1", "C1", "BRA1", "ARG1", "SA1",
]
SEASONS = list(dict.fromkeys(
    value.strip()
    for value in os.getenv("TM_SEASONS", "2023,2024,2025,2026").split(",")
    if value.strip()
))


def get_json(path: str) -> dict:
    request = Request(
        API_BASE + path,
        headers={"Accept": "application/json"},
        method="GET",
    )
    last_error: Exception | None = None
    for attempt in range(4):
        time.sleep(random.uniform(1.0, 2.0))
        try:
            with urlopen(request, timeout=60) as response:
                payload = json.loads(response.read().decode("utf-8"))
            if not isinstance(payload, dict):
                raise RuntimeError("Felipe API beklenmeyen JSON türü döndürdü.")
            return payload
        except HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")[:600]
            if exc.code in (404, 422):
                raise
            last_error = RuntimeError(f"HTTP {exc.code}: {detail or exc.reason}")
            if exc.code not in (408, 425, 429, 500, 502, 503, 504):
                raise last_error from exc
        except (URLError, TimeoutError, OSError, json.JSONDecodeError, RuntimeError) as exc:
            last_error = exc
        if attempt < 3:
            delay = min(45, 5 * (2 ** attempt)) + random.uniform(0.5, 2.0)
            print(f"Geçici API hatası; {delay:.1f} sn sonra tekrar: {last_error}", flush=True)
            time.sleep(delay)
    raise RuntimeError(f"Kaynak API 4 denemede yanıt vermedi: {last_error}") from last_error


def validate_competition_payload(league: str, season: str, payload: dict) -> tuple[dict | None, str]:
    clubs = payload.get("clubs")
    actual_season = str(payload.get("seasonId") or payload.get("season_id") or "").strip()
    if not isinstance(clubs, list) or not clubs:
        return None, "takım listesi boş"
    if actual_season != season:
        return None, f"API sezonu {actual_season or 'belirsiz'}; istenen {season}"
    if any(not isinstance(club, dict) or not str(club.get("id") or "").isdigit() for club in clubs):
        return None, "takım listesindeki en az bir kulüp ID'si geçersiz"
    return {
        "league_code": league,
        "season": season,
        "club_count": len(clubs),
        "competition_name": str(payload.get("name") or league),
    }, "OK"


def preflight_pair(league: str, season: str) -> tuple[dict | None, str]:
    try:
        payload = get_json(
            f"/competitions/{quote(league, safe='')}/clubs?season_id={quote(season, safe='')}"
        )
    except HTTPError as exc:
        if exc.code in (404, 422):
            return None, f"API HTTP {exc.code}; bu sezon kaynaktan bulunamadı"
        raise

    return validate_competition_payload(league, season, payload)


def main() -> int:
    if not SEASONS or any(not value.isdigit() or len(value) != 4 for value in SEASONS):
        raise RuntimeError(f"TM_SEASONS geçersiz: {SEASONS}")

    matrix: list[dict] = []
    skipped: list[tuple[str, str, str]] = []
    for league in LEAGUES:
        for season in SEASONS:
            row, reason = preflight_pair(league, season)
            if row:
                matrix.append(row)
                print(
                    f"OK {league}/{season} | {row['competition_name']} | "
                    f"{row['club_count']} takım",
                    flush=True,
                )
            else:
                skipped.append((league, season, reason))
                print(f"SKIP {league}/{season} | {reason}", flush=True)

    if not matrix:
        raise RuntimeError("Hiçbir lig/sezon eşleşmesi doğrulanmadı; veritabanına hiçbir kayıt yazılmadı.")

    output_path = os.getenv("GITHUB_OUTPUT")
    if not output_path:
        raise RuntimeError("GITHUB_OUTPUT bulunamadı; dinamik worker matrisi yazılamaz.")
    with open(output_path, "a", encoding="utf-8") as output:
        output.write("matrix=" + json.dumps({"include": matrix}, ensure_ascii=False, separators=(",", ":")) + "\n")
        output.write(f"supported={len(matrix)}\n")
        output.write(f"skipped={len(skipped)}\n")

    summary_path = os.getenv("GITHUB_STEP_SUMMARY")
    if summary_path:
        with open(summary_path, "a", encoding="utf-8") as summary:
            summary.write("# 14 Lig / sezon kaynak ön kontrolü\n\n")
            summary.write(f"- Doğrulanan kapsam: **{len(matrix)}** lig/sezon\n")
            summary.write(f"- Kaynakta bulunmayan veya eşleşmeyen kapsam: **{len(skipped)}**\n\n")
            summary.write("| Lig | Sezon | Takım | Durum |\n|---|---:|---:|---|\n")
            for row in matrix:
                summary.write(
                    f"| {row['league_code']} | {row['season']} | {row['club_count']} | Eklenecek |\n"
                )
            for league, season, reason in skipped:
                summary.write(f"| {league} | {season} | — | Atlandı: {reason} |\n")

    print(
        f"Preflight tamamlandı: {len(matrix)} kapsam eklenecek, {len(skipped)} kapsam atlandı.",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr, flush=True)
        raise
