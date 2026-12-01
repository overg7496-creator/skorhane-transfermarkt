#!/usr/bin/env python3
"""Enqueue and create 21 exclusive priority-league/team profile-snapshot workers."""

from __future__ import annotations

import json
import os
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

BASE = os.getenv("SUPABASE_URL", "").rstrip("/")
KEY = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")
PROFILE_STORE_URL = "https://olhrzxtwpxdwsnifpnlu.supabase.co"
LEAGUES = ("TR1", "TR2", "GB1", "ES1", "L1", "IT1", "FR1")
ATTEMPTS = max(1, int(os.getenv("SUPABASE_HTTP_MAX_ATTEMPTS", "8")))
TIMEOUT = int(os.getenv("SUPABASE_HTTP_TIMEOUT_SECONDS", "120"))


def headers(extra: dict[str, str] | None = None) -> dict[str, str]:
    if not KEY:
        raise RuntimeError("SUPABASE_SERVICE_ROLE_KEY is required.")
    value = {"apikey": KEY, "Accept": "application/json"}
    if not KEY.startswith("sb_secret_"):
        value["Authorization"] = "Bearer " + KEY
    if extra:
        value.update(extra)
    return value


def request_json(url: str, method: str = "GET", body: bytes | None = None):
    last_error: Exception | None = None
    for attempt in range(ATTEMPTS):
        request = Request(
            url,
            data=body,
            method=method,
            headers=headers({"Content-Type": "application/json"} if body is not None else None),
        )
        try:
            with urlopen(request, timeout=TIMEOUT) as response:
                raw = response.read()
            return json.loads(raw.decode("utf-8")) if raw else None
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
    raise RuntimeError(f"Supabase request failed after {ATTEMPTS} attempts: {last_error}") from last_error


def main() -> int:
    if BASE != PROFILE_STORE_URL:
        raise RuntimeError("Snapshot planner may only target the dedicated SkorHane-Free profile store.")
    if os.getenv("PROFILE_STORE_LOCAL_SCOPE_ONLY", "").strip().lower() not in {"1", "true", "yes"}:
        raise RuntimeError("PROFILE_STORE_LOCAL_SCOPE_ONLY=true is required.")
    if os.getenv("TM_SEASON", "2026") != "2026":
        raise RuntimeError("Snapshot planner is restricted to season 2026.")

    result = request_json(
        BASE + "/rest/v1/rpc/tm_enqueue_priority_seven_player_profile_snapshots",
        "POST",
        b"{}",
    )
    if not isinstance(result, dict) or result.get("ok") is not True:
        raise RuntimeError(f"Priority snapshot enqueue failed: {str(result)[:1000]}")

    if int(result.get("leagues") or 0) != 7 or int(result.get("worker_partitions") or 0) != 21:
        raise RuntimeError(f"Incomplete team-worker snapshot scope: {result}")
    player_count = int(result.get("players") or 0)
    club_count = int(result.get("clubs") or 0)
    if player_count < 1 or club_count < 1:
        raise RuntimeError(f"No priority player/team assignments found: {result}")

    include = [
        {
            "batch_id": f"{league}-worker-{worker}",
            "competition": league,
            "worker_index": worker,
            "worker_count": 3,
        }
        for league in LEAGUES
        for worker in range(3)
    ]
    if len(include) != 21:
        raise RuntimeError("Snapshot plan must contain exactly 21 league/team workers.")

    output = os.getenv("GITHUB_OUTPUT", "")
    if not output:
        raise RuntimeError("GITHUB_OUTPUT is missing.")
    with open(output, "a", encoding="utf-8") as handle:
        handle.write("matrix=" + json.dumps({"include": include}, separators=(",", ":")) + "\n")
        handle.write(f"player_count={player_count}\n")
        handle.write(f"club_count={club_count}\n")
        handle.write("worker_count=21\n")

    print(
        "Priority snapshots queued: "
        f"leagues={result.get('leagues')}, clubs={club_count}, players={player_count}, "
        f"worker_partitions={result.get('worker_partitions')}, queue={result.get('queued')}.",
        flush=True,
    )
    summary = os.getenv("GITHUB_STEP_SUMMARY", "")
    if summary:
        with open(summary, "a", encoding="utf-8") as handle:
            handle.write("# Priority-seven prepared profile snapshot plan\n\n")
            handle.write(f"- Leagues: **{result.get('leagues')}**\n")
            handle.write(f"- Clubs: **{club_count}**\n")
            handle.write(f"- Unique players: **{player_count}**\n")
            handle.write("- Snapshot workers: **21** (7 leagues × 3 exclusive club groups)\n")
            handle.write("- A club's snapshot rows can only be processed by its club_id modulo 3 worker.\n")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr, flush=True)
        raise
