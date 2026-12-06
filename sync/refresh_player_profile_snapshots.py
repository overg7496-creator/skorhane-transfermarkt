#!/usr/bin/env python3
"""Drain the Supabase prepared player-profile snapshot queue in safe batches."""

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
BATCH_SIZE = max(1, min(int(os.environ.get("PROFILE_SNAPSHOT_BATCH_SIZE", "4")), 200))
HTTP_TIMEOUT = int(os.environ.get("SUPABASE_HTTP_TIMEOUT_SECONDS", "120"))
MAX_RUNTIME = int(os.environ.get("PROFILE_SNAPSHOT_MAX_RUNTIME_SECONDS", "20400"))
MAX_ATTEMPTS = int(os.environ.get("SUPABASE_HTTP_MAX_ATTEMPTS", "6"))


def refresh_batch() -> dict:
    url = SUPABASE_URL + "/rest/v1/rpc/tm_refresh_player_profile_snapshots"
    body = json.dumps({"p_limit": BATCH_SIZE}).encode("utf-8")
    request = Request(
        url,
        data=body,
        method="POST",
        headers={
            "apikey": SERVICE_ROLE_KEY,
            "Authorization": "Bearer " + SERVICE_ROLE_KEY,
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
    )
    last_error: Exception | None = None
    for attempt in range(MAX_ATTEMPTS):
        try:
            with urlopen(request, timeout=HTTP_TIMEOUT) as response:
                result = json.loads(response.read().decode("utf-8"))
            if not isinstance(result, dict):
                raise RuntimeError("Snapshot refresh RPC returned a non-object response.")
            return result
        except HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")[:600]
            if "SKORHANE_STORAGE_BUDGET_EXCEEDED" in detail:
                return {"storage_blocked": True, "detail": detail}
            if exc.code == 404 and (
                "tm_refresh_player_profile_snapshots" in detail
                or "Could not find the function" in detail
                or "not found" in detail.lower()
            ):
                return {"migration_missing": True, "detail": detail}
            last_error = RuntimeError(f"HTTP {exc.code}: {detail or exc.reason}")
            if exc.code not in {408, 425, 429, 500, 502, 503, 504, 520, 522, 523, 524}:
                raise last_error from exc
        except (URLError, TimeoutError, OSError, json.JSONDecodeError) as exc:
            last_error = exc
        if attempt + 1 < MAX_ATTEMPTS:
            delay = min(60, 5 * (2**attempt)) + random.uniform(0.5, 3.0)
            print(f"Temporary Supabase error; retry {attempt + 1}/{MAX_ATTEMPTS} in {delay:.1f}s: {last_error}", flush=True)
            time.sleep(delay)
    raise RuntimeError(f"Snapshot refresh failed after {MAX_ATTEMPTS} attempts: {last_error}") from last_error


def count_exact_rows(table_name: str) -> int:
    if table_name not in {"tm_players", "tm_player_profile_snapshots"}:
        raise ValueError("Unexpected table for snapshot readiness check.")
    url = SUPABASE_URL + "/rest/v1/" + table_name + "?select=tm_id&limit=1"
    request = Request(
        url,
        method="GET",
        headers={
            "apikey": SERVICE_ROLE_KEY,
            "Authorization": "Bearer " + SERVICE_ROLE_KEY,
            "Accept": "application/json",
            "Prefer": "count=exact",
            "Range": "0-0",
        },
    )
    last_error: Exception | None = None
    for attempt in range(MAX_ATTEMPTS):
        try:
            with urlopen(request, timeout=HTTP_TIMEOUT) as response:
                response.read()
                content_range = response.headers.get("Content-Range", "")
            total = content_range.rsplit("/", 1)[-1]
            if total == "*" or not total.isdigit():
                raise RuntimeError(
                    f"Supabase did not return an exact count for {table_name}: {content_range!r}"
                )
            return int(total)
        except HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")[:600]
            last_error = RuntimeError(f"HTTP {exc.code}: {detail or exc.reason}")
            if exc.code not in {408, 425, 429, 500, 502, 503, 504, 520, 522, 523, 524}:
                raise last_error from exc
        except (URLError, TimeoutError, OSError, RuntimeError) as exc:
            last_error = exc
        if attempt + 1 < MAX_ATTEMPTS:
            delay = min(60, 5 * (2**attempt)) + random.uniform(0.5, 3.0)
            print(f"Temporary count-check error; retry {attempt + 1}/{MAX_ATTEMPTS} in {delay:.1f}s: {last_error}", flush=True)
            time.sleep(delay)
    raise RuntimeError(
        f"Could not verify {table_name} row count after {MAX_ATTEMPTS} attempts: {last_error}"
    ) from last_error


def verify_snapshot_coverage() -> tuple[int, int]:
    player_count = count_exact_rows("tm_players")
    snapshot_count = count_exact_rows("tm_player_profile_snapshots")
    print(
        f"Prepared snapshot coverage: {snapshot_count}/{player_count} imported players",
        flush=True,
    )
    if snapshot_count < player_count:
        raise RuntimeError(
            f"Snapshot queue is empty but {player_count - snapshot_count} imported players "
            "still have no prepared profile. Apply database/022_profile_read_model_swr_idb.sql "
            "and rerun the snapshot queue; zero queued rows do not mean the backfill is complete."
        )
    return player_count, snapshot_count


def main() -> int:
    started = time.monotonic()
    total_processed = 0
    idle_batches = 0
    while time.monotonic() - started < MAX_RUNTIME:
        result = refresh_batch()
        if result.get("storage_blocked"):
            player_count = count_exact_rows("tm_players")
            snapshot_count = count_exact_rows("tm_player_profile_snapshots")
            print(
                f"::warning::Profile snapshot refresh deferred by the Supabase storage guard. "
                f"Existing coverage is {snapshot_count}/{player_count}; no rows were deleted or overwritten. "
                "The pending queue item will be retried after storage is available.",
                flush=True,
            )
            if snapshot_count < player_count:
                raise RuntimeError(
                    f"Storage guard blocked profile refresh while {player_count - snapshot_count} "
                    "players still lack prepared snapshots."
                )
            return 0
        if result.get("migration_missing"):
            print(
                "Profile snapshot migration is not installed yet; no data was changed. "
                "Apply database/021_prebuilt_player_profile_snapshots.sql and database/022_profile_read_model_swr_idb.sql, then run again.",
                file=sys.stderr,
                flush=True,
            )
            return 1
        processed = int(result.get("processed") or 0)
        remaining = int(result.get("remaining") or 0)
        total_processed += processed
        print(
            f"Prepared profile snapshots: batch={processed}, total={total_processed}, queued={remaining}",
            flush=True,
        )
        if remaining == 0:
            player_count, snapshot_count = verify_snapshot_coverage()
            print(
                f"All profile snapshots are ready. Players={player_count}, snapshots={snapshot_count}, "
                f"refreshed in this run={total_processed}",
                flush=True,
            )
            return 0
        if processed == 0:
            idle_batches += 1
            if idle_batches >= 3:
                raise RuntimeError(
                    f"Snapshot queue is not draining ({remaining} remain; latest batch processed 0)."
                )
            time.sleep(10)
        else:
            idle_batches = 0
    raise RuntimeError(
        f"Snapshot refresh runtime limit reached; {total_processed} processed in this run. "
        "The next scheduled run will continue from the remaining queue."
    )


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr, flush=True)
        raise
