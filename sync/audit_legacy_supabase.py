#!/usr/bin/env python3
"""Read-only audit of the old SkorHane Supabase before a size-safe migration."""

from __future__ import annotations

import json
import os
import re
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

OLD_SUPABASE_URL = os.environ.get(
    "OLD_SUPABASE_URL",
    "https://cbsspqhjkpvzceokjdhp.supabase.co",
).rstrip("/")
OLD_SERVICE_KEY = os.environ.get("OLD_SUPABASE_SERVICE_ROLE_KEY", "").strip()
TIMEOUT = int(os.environ.get("SUPABASE_HTTP_TIMEOUT_SECONDS", "90"))
RETRIES = int(os.environ.get("SUPABASE_HTTP_MAX_ATTEMPTS", "5"))
SAMPLE_PLAYERS = int(os.environ.get("LEGACY_AUDIT_SAMPLE_PLAYERS", "25"))

TABLES = (
    "tm_players",
    "tm_team_season_squads",
    "tm_player_season_stats",
    "tm_transfers",
    "tm_market_values",
    "tm_injuries",
    "tm_appearances",
    "tm_source_records",
    "tm_league_player_season_totals_cache",
    "tm_live_appearance_contributions",
)

PLAYER_SAMPLE_FIELDS = (
    "tm_id,name,team_name,position,photo_url,is_active,last_squad_seen_at,"
    "profile_payload,stats_payload,current_season_payload,transfers_payload,"
    "market_value_payload,injuries_payload,absences_payload,national_career_payload"
)


def headers() -> dict[str, str]:
    if not OLD_SERVICE_KEY:
        raise RuntimeError(
            "GitHub Actions secret OLD_SUPABASE_SERVICE_ROLE_KEY is missing. "
            "Add the old project's server-side service_role/secret key; never paste it into chat."
        )
    result = {
        "apikey": OLD_SERVICE_KEY,
        "Accept": "application/json",
        "Accept-Profile": "public",
    }
    # Supabase sb_secret_ keys are API keys, not JWTs; legacy service_role keys are JWTs.
    if not OLD_SERVICE_KEY.startswith("sb_secret_"):
        result["Authorization"] = "Bearer " + OLD_SERVICE_KEY
    return result


def request_json(path: str, extra_headers: dict[str, str] | None = None):
    request_headers = headers()
    if extra_headers:
        request_headers.update(extra_headers)
    request = Request(OLD_SUPABASE_URL + "/rest/v1/" + path, headers=request_headers)
    error: Exception | None = None
    for attempt in range(RETRIES):
        try:
            with urlopen(request, timeout=TIMEOUT) as response:
                body = response.read()
                return json.loads(body.decode("utf-8")), dict(response.headers), len(body)
        except HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")[:700]
            raise RuntimeError(f"Legacy REST HTTP {exc.code}: {detail}") from exc
        except (URLError, TimeoutError, OSError, json.JSONDecodeError) as exc:
            error = exc
            if attempt + 1 < RETRIES:
                time.sleep(min(30, 2 ** (attempt + 1)))
    raise RuntimeError(f"Legacy Supabase request failed after {RETRIES} attempts: {error}") from error


def parse_count(content_range: str | None) -> int | None:
    if not content_range:
        return None
    match = re.search(r"/(\d+|\*)$", content_range)
    if not match or match.group(1) == "*":
        return None
    return int(match.group(1))


def audit_table(table: str) -> dict:
    # One tiny row plus exact Content-Range count; no data is changed.
    try:
        _, response_headers, response_bytes = request_json(
            f"{quote(table)}?select=tm_id&limit=1",
            {"Prefer": "count=exact", "Range": "0-0"},
        )
        count = parse_count(
            response_headers.get("Content-Range") or response_headers.get("content-range")
        )
        return {"table": table, "rows": count, "sample_response_bytes": response_bytes, "error": None}
    except Exception as exc:
        return {"table": table, "rows": None, "sample_response_bytes": 0, "error": str(exc)[:700]}


def sample_player_payloads() -> dict:
    rows, _, raw_bytes = request_json(
        f"tm_players?select={quote(PLAYER_SAMPLE_FIELDS, safe=',')}"
        f"&order=tm_id.asc&limit={SAMPLE_PLAYERS}",
        {"Range": f"0-{SAMPLE_PLAYERS - 1}"},
    )
    if not isinstance(rows, list):
        raise RuntimeError("tm_players sample response was not a JSON array.")
    sizes = [len(json.dumps(row, ensure_ascii=False, separators=(",", ":")).encode("utf-8")) for row in rows]
    active = sum(1 for row in rows if row.get("is_active") is True)
    return {
        "sample_rows": len(rows),
        "sample_active_rows": active,
        "sample_http_bytes": raw_bytes,
        "average_player_payload_bytes": round(sum(sizes) / len(sizes)) if sizes else 0,
        "estimated_all_players_payload_mib": None,
    }


def main() -> int:
    # Fail before making any network request when no old server-side key is configured.
    headers()
    print("READ-ONLY legacy Supabase audit starting", flush=True)
    table_results = [audit_table(table) for table in TABLES]
    print("Legacy table count results:", json.dumps(table_results, ensure_ascii=False), flush=True)
    try:
        player_sample = sample_player_payloads()
        sample_error = None
    except Exception as exc:
        player_sample = {
            "sample_rows": 0,
            "sample_active_rows": 0,
            "sample_http_bytes": 0,
            "average_player_payload_bytes": 0,
            "estimated_all_players_payload_mib": None,
        }
        sample_error = str(exc)[:1000]
        print(f"Player payload sample unavailable: {sample_error}", flush=True)

    players = next((row.get("rows") for row in table_results if row["table"] == "tm_players"), None)
    if isinstance(players, int) and player_sample["average_player_payload_bytes"]:
        projected = players * player_sample["average_player_payload_bytes"]
        player_sample["estimated_all_players_payload_mib"] = round(projected / 1048576, 2)

    report = {
        "source_project_ref": "cbsspqhjkpvzceokjdhp",
        "read_only": True,
        "tables": table_results,
        "player_sample": player_sample,
        "player_sample_error": sample_error,
        "warning": (
            "Payload estimate is only a first-pass sample. It is not permission to import; "
            "compare it with table counts and the 300 MiB destination soft limit first."
        ),
    }
    print(json.dumps(report, ensure_ascii=False, indent=2), flush=True)

    summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary_path:
        lines = [
            "# Eski SkorHane Supabase — salt okunur denetim",
            "",
            "| Tablo | Kayıt | Tek satır örnek yanıt | Durum |",
            "|---|---:|---:|---|",
        ]
        for row in table_results:
            lines.append(
                f"| {row['table']} | {row['rows'] if row['rows'] is not None else '—'} "
                f"| {row['sample_response_bytes']} bayt | {row['error'] or 'OK'} |"
            )
        lines += [
            "",
            f"- Oyuncu örneği: {player_sample['sample_rows']} kayıt",
            f"- Ortalama oyuncu JSON boyutu: {player_sample['average_player_payload_bytes']} bayt",
            f"- Bütün oyuncular için ilk tahmin: {player_sample['estimated_all_players_payload_mib']} MiB",
            "",
            "**Bu işlem eski veritabanına yazmadı; hiçbir kayıt değiştirilmedi.**",
        ]
        with open(summary_path, "w", encoding="utf-8") as handle:
            handle.write("\n".join(lines) + "\n")

    failures = [row for row in table_results if row["error"]]
    if failures or sample_error:
        print(f"Audit completed with {len(failures)} table access warning(s); player sample error={bool(sample_error)}.", flush=True)
        # Partial results are still useful: do not discard table-count diagnostics.
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr, flush=True)
        raise
