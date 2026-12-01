#!/usr/bin/env python3
"""Refresh prepared player profiles using only the dedicated local profile Supabase."""

from __future__ import annotations

import json
import os
import random
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

SUPABASE_URL = os.environ["SUPABASE_URL"].rstrip("/")
SERVICE_ROLE_KEY = os.environ["SUPABASE_SERVICE_ROLE_KEY"]
BATCH_SIZE = max(1, min(int(os.getenv("PROFILE_SNAPSHOT_BATCH_SIZE", "200")), 200))
MAX_RUNTIME = int(os.getenv("PROFILE_SNAPSHOT_MAX_RUNTIME_SECONDS", "20400"))
HTTP_TIMEOUT = int(os.getenv("SUPABASE_HTTP_TIMEOUT_SECONDS", "120"))
MAX_ATTEMPTS = max(1, int(os.getenv("SUPABASE_HTTP_MAX_ATTEMPTS", "8")))


def headers(extra: dict[str, str] | None = None) -> dict[str, str]:
    result = {"apikey": SERVICE_ROLE_KEY, "Accept": "application/json"}
    if not SERVICE_ROLE_KEY.startswith("sb_secret_"):
        result["Authorization"] = "Bearer " + SERVICE_ROLE_KEY
    if extra:
        result.update(extra)
    return result


def rpc(name: str, payload: dict | None = None):
    request = Request(
        SUPABASE_URL + "/rest/v1/rpc/" + name,
        data=json.dumps(payload or {}).encode("utf-8"),
        method="POST",
        headers=headers({"Content-Type": "application/json"}),
    )
    last_error: Exception | None = None
    for attempt in range(MAX_ATTEMPTS):
        try:
            with urlopen(request, timeout=HTTP_TIMEOUT) as response:
                raw = response.read()
            return json.loads(raw.decode("utf-8")) if raw else None
        except HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")[:800]
            last_error = RuntimeError(f"HTTP {exc.code}: {detail or exc.reason}")
            if exc.code not in {408, 425, 429, 500, 502, 503, 504, 520, 522, 523, 524}:
                raise last_error from exc
        except (URLError, TimeoutError, OSError, json.JSONDecodeError) as exc:
            last_error = exc
        if attempt + 1 < MAX_ATTEMPTS:
            delay = min(60, 5 * (2**attempt)) + random.uniform(0.5, 3.0)
            print(
                f"Temporary Supabase error for {name}; retry {attempt + 1}/{MAX_ATTEMPTS} "
                f"in {delay:.1f}s: {last_error}",
                flush=True,
            )
            time.sleep(delay)
    raise RuntimeError(f"{name} failed after {MAX_ATTEMPTS} attempts: {last_error}") from last_error


def read_budget() -> dict:
    result = rpc("tm_storage_budget_status", {})
    if not isinstance(result, dict) or "database_bytes" not in result:
        raise RuntimeError(f"Unexpected storage budget response: {result!r}")
    return result


def report_budget(budget: dict, prefix: str) -> None:
    print(
        f"{prefix}: DB={float(budget.get('database_mb') or 0):.2f} MiB, "
        f"WAL={float(budget.get('wal_mb') or 0):.2f} MiB, "
        f"DB+WAL={float(budget.get('database_plus_wal_mb') or 0):.2f} MiB; "
        f"players={budget.get('player_count', 0)}, "
        f"profiles={budget.get('snapshot_count', 0)}, "
        f"queue={budget.get('queue_count', 0)}",
        flush=True,
    )


def storage_stop_reason(budget: dict) -> str | None:
    database = int(budget.get("database_bytes") or 0)
    wal = int(budget.get("wal_bytes") or 0)
    combined = int(budget.get("database_plus_wal_bytes") or database + wal)
    if database >= int(budget.get("soft_limit_bytes") or 300 * 1024 * 1024):
        return "database soft limit reached"
    if wal >= int(budget.get("wal_soft_limit_bytes") or 250 * 1024 * 1024):
        return "WAL soft limit reached"
    if combined >= int(budget.get("combined_soft_limit_bytes") or 550 * 1024 * 1024):
        return "database + WAL soft limit reached"
    return None


def main() -> int:
    # This RPC verifies IDs against this project's own tm_players table.
    scope = rpc("tm_sync_local_player_profile_scope", {"p_force_refresh": False})
    if not isinstance(scope, dict) or scope.get("verified") is not True:
        raise RuntimeError(f"Local profile scope was not confirmed: {scope!r}")
    print(
        "Local profile scope: "
        f"{scope.get('scope_count', 0)} players; "
        f"{scope.get('snapshots_ready', 0)} snapshots ready; "
        f"{scope.get('queued_in_scope', 0)} queued. "
        "No legacy Supabase connection is used.",
        flush=True,
    )

    started = time.monotonic()
    idle_batches = 0
    while time.monotonic() - started < MAX_RUNTIME:
        budget = read_budget()
        report_budget(budget, "Before batch")
        stop = storage_stop_reason(budget)
        if stop:
            print(f"::warning::{stop}; remaining profiles stay queued.", flush=True)
            return 0

        remaining_before = int(budget.get("queue_count") or 0)
        if remaining_before == 0 and budget.get("profiles_ready") is True:
            print(
                f"ALL LOCAL PLAYER PROFILES READY: "
                f"{budget.get('snapshot_count')}/{budget.get('player_count')}.",
                flush=True,
            )
            return 0

        result = rpc("tm_refresh_player_profile_snapshots", {"p_limit": BATCH_SIZE})
        if not isinstance(result, dict):
            raise RuntimeError(f"Unexpected refresh result: {result!r}")
        processed = int(result.get("processed") or 0)
        remaining = int(result.get("remaining") or 0)
        print(f"Prepared batch={processed}; remaining={remaining}.", flush=True)

        budget = read_budget()
        report_budget(budget, "After batch")
        stop = storage_stop_reason(budget)
        if stop:
            print(f"::warning::{stop}; remaining profiles stay queued.", flush=True)
            return 0

        if remaining == 0:
            if budget.get("profiles_ready") is True:
                print(
                    f"ALL LOCAL PLAYER PROFILES READY: "
                    f"{budget.get('snapshot_count')}/{budget.get('player_count')}.",
                    flush=True,
                )
                return 0
            # The next pass re-synchronizes scope and enqueues any newly inserted players.
            scope = rpc("tm_sync_local_player_profile_scope", {"p_force_refresh": False})
            if not isinstance(scope, dict) or scope.get("verified") is not True:
                raise RuntimeError(f"Local profile scope recheck failed: {scope!r}")

        if processed == 0:
            idle_batches += 1
            if idle_batches >= 3:
                raise RuntimeError(
                    f"Local profile queue is not draining; {remaining} jobs remain."
                )
            time.sleep(10)
        else:
            idle_batches = 0

    raise RuntimeError("Local player profile refresh reached its runtime limit; queued work is preserved.")


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr, flush=True)
        raise
