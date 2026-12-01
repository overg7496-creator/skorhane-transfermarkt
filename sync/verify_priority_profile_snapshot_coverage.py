#!/usr/bin/env python3
"""Verify the seven priority leagues have one prepared snapshot per unique player."""

from __future__ import annotations

import json
import os
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

try:
    from .profile_store_guard import require_local_verified_profile_scope
except ImportError:
    from profile_store_guard import require_local_verified_profile_scope

BASE = os.getenv("SUPABASE_URL", "").rstrip("/")
KEY = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")
PROFILE_STORE_URL = "https://olhrzxtwpxdwsnifpnlu.supabase.co"
ATTEMPTS = max(1, int(os.getenv("SUPABASE_HTTP_MAX_ATTEMPTS", "8")))
TIMEOUT = int(os.getenv("SUPABASE_HTTP_TIMEOUT_SECONDS", "120"))


def rpc(name: str) -> dict:
    if not KEY:
        raise RuntimeError("SUPABASE_SERVICE_ROLE_KEY is required.")
    headers = {"apikey": KEY, "Accept": "application/json", "Content-Type": "application/json"}
    if not KEY.startswith("sb_secret_"):
        headers["Authorization"] = "Bearer " + KEY
    last_error: Exception | None = None
    for attempt in range(ATTEMPTS):
        request = Request(
            BASE + "/rest/v1/rpc/" + name,
            data=b"{}",
            headers=headers,
            method="POST",
        )
        try:
            with urlopen(request, timeout=TIMEOUT) as response:
                value = json.loads(response.read().decode("utf-8"))
            if not isinstance(value, dict):
                raise RuntimeError(f"{name} returned unexpected JSON: {value!r}")
            return value
        except HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")[:1000]
            last_error = RuntimeError(f"HTTP {exc.code}: {detail or exc.reason}")
            if exc.code not in {408, 425, 429, 500, 502, 503, 504, 520, 522, 523, 524}:
                raise last_error from exc
        except (URLError, TimeoutError, OSError, json.JSONDecodeError) as exc:
            last_error = exc
        if attempt + 1 < ATTEMPTS:
            delay = min(45, 3 * (2**attempt))
            print(f"Retry {attempt + 1}/{ATTEMPTS} in {delay}s: {last_error}", flush=True)
            time.sleep(delay)
    raise RuntimeError(f"{name} failed after {ATTEMPTS} attempts: {last_error}") from last_error


def main() -> int:
    if BASE != PROFILE_STORE_URL:
        raise RuntimeError("Coverage verifier may only target the dedicated profile store.")
    require_local_verified_profile_scope(
        BASE,
        os.getenv("PROFILE_STORE_LOCAL_SCOPE_ONLY", ""),
        "verify-priority-seven-player-profile-snapshots",
    )
    value = rpc("tm_priority_seven_profile_snapshot_coverage")
    expected = {
        "leagues": 7,
        "worker_partitions": 21,
        "memberships": value.get("players"),
        "snapshots_ready": value.get("players"),
        "missing_snapshots": 0,
        "queue_pending": 0,
    }
    problems = {
        key: {"expected": expected_value, "actual": value.get(key)}
        for key, expected_value in expected.items()
        if value.get(key) != expected_value
    }
    for league in value.get("by_league", []):
        if league.get("worker_partitions") != 3:
            problems[f"{league.get('competition_id')}_worker_partitions"] = {
                "expected": 3,
                "actual": league.get("worker_partitions"),
            }
        if league.get("players") != league.get("snapshots_ready") or league.get("queued") != 0:
            problems[f"{league.get('competition_id')}_snapshot_coverage"] = {
                "players": league.get("players"),
                "snapshots_ready": league.get("snapshots_ready"),
                "queued": league.get("queued"),
            }
    if len(value.get("by_league", [])) != 7:
        problems["by_league"] = {"expected": 7, "actual": len(value.get("by_league", []))}
    if problems:
        raise RuntimeError(f"Priority snapshot coverage is incomplete: {problems}; full status={value}")

    print(
        "ALL_PRIORITY_SEVEN_PROFILES_READY: "
        f"{value['snapshots_ready']}/{value['players']} unique players; "
        f"{value['clubs']} clubs; {value['worker_partitions']} isolated team workers; queue=0.",
        flush=True,
    )
    summary = os.getenv("GITHUB_STEP_SUMMARY", "")
    if summary:
        with open(summary, "a", encoding="utf-8") as handle:
            handle.write("# Prepared profile snapshots — verified\n\n")
            handle.write(f"- Unique players: **{value['snapshots_ready']}/{value['players']}**\n")
            handle.write(f"- Clubs: **{value['clubs']}**\n")
            handle.write("- Worker assignments: **21** (7 leagues × 3; club-level exclusive ownership)\n")
            handle.write("- Remaining priority queue: **0**\n\n")
            handle.write("| League | Clubs | Players | Snapshots ready | Worker partitions |\n")
            handle.write("|---|---:|---:|---:|---:|\n")
            for league in value["by_league"]:
                handle.write(
                    f"| {league['competition_name']} | {league['clubs']} | {league['players']} | "
                    f"{league['snapshots_ready']} | {league['worker_partitions']} |\n"
                )
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr, flush=True)
        raise
