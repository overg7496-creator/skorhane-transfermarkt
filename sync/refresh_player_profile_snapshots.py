#!/usr/bin/env python3
"""Prebuild every imported player profile from local Supabase rows, with a Free-plan storage stop."""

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
BATCH_SIZE = max(1, min(int(os.environ.get("PROFILE_SNAPSHOT_BATCH_SIZE", "1")), 200))
HTTP_TIMEOUT = int(os.environ.get("SUPABASE_HTTP_TIMEOUT_SECONDS", "120"))
MAX_RUNTIME = int(os.environ.get("PROFILE_SNAPSHOT_MAX_RUNTIME_SECONDS", "20400"))
MAX_ATTEMPTS = int(os.environ.get("SUPABASE_HTTP_MAX_ATTEMPTS", "6"))
DEFAULT_SOFT_LIMIT_BYTES = 300 * 1024 * 1024


def supabase_headers(extra: dict[str, str] | None = None) -> dict[str, str]:
    headers = {"apikey": SERVICE_ROLE_KEY, "Accept": "application/json"}
    # New sb_secret_ API keys are not JWTs and must not be sent as Bearer tokens.
    if not SERVICE_ROLE_KEY.startswith("sb_secret_"):
        headers["Authorization"] = "Bearer " + SERVICE_ROLE_KEY
    if extra:
        headers.update(extra)
    return headers


def rpc_json(name: str, payload: dict | None = None) -> dict:
    url = SUPABASE_URL + "/rest/v1/rpc/" + name
    body = json.dumps(payload or {}).encode("utf-8")
    request = Request(
        url,
        data=body,
        method="POST",
        headers=supabase_headers({"Content-Type": "application/json"}),
    )
    last_error: Exception | None = None
    for attempt in range(MAX_ATTEMPTS):
        try:
            with urlopen(request, timeout=HTTP_TIMEOUT) as response:
                result = json.loads(response.read().decode("utf-8"))
            if not isinstance(result, dict):
                raise RuntimeError(f"{name} RPC returned a non-object response.")
            return result
        except HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")[:800]
            if exc.code == 404 and (
                name in detail or "Could not find the function" in detail or "not found" in detail.lower()
            ):
                return {"rpc_missing": True, "detail": detail}
            last_error = RuntimeError(f"HTTP {exc.code}: {detail or exc.reason}")
            if exc.code not in {408, 425, 429, 500, 502, 503, 504, 520, 522, 523, 524}:
                raise last_error from exc
        except (URLError, TimeoutError, OSError, json.JSONDecodeError) as exc:
            last_error = exc
        if attempt + 1 < MAX_ATTEMPTS:
            delay = min(60, 5 * (2**attempt)) + random.uniform(0.5, 3.0)
            print(f"Temporary Supabase error for {name}; retry {attempt + 1}/{MAX_ATTEMPTS} in {delay:.1f}s: {last_error}", flush=True)
            time.sleep(delay)
    raise RuntimeError(f"{name} RPC failed after {MAX_ATTEMPTS} attempts: {last_error}") from last_error


def read_storage_budget() -> dict:
    result = rpc_json("tm_storage_budget_status", {})
    if result.get("rpc_missing"):
        raise RuntimeError(
            "Storage guard migration 024 is missing. Apply database/024_all_player_profiles_storage_budget.sql first."
        )
    if "database_bytes" not in result:
        raise RuntimeError(f"Storage budget RPC returned an unexpected response: {result}")
    return result


def enqueue_all_profiles() -> dict:
    result = rpc_json("tm_enqueue_all_player_profile_snapshots", {})
    if result.get("rpc_missing"):
        raise RuntimeError(
            "Full-profile enqueue RPC is missing. Apply database/024_all_player_profiles_storage_budget.sql first."
        )
    return result


def refresh_batch() -> dict:
    result = rpc_json("tm_refresh_player_profile_snapshots", {"p_limit": BATCH_SIZE})
    if result.get("rpc_missing"):
        return {"migration_missing": True, "detail": result.get("detail", "")}
    return result


def report_storage(budget: dict, prefix: str = "Storage") -> tuple[int, int]:
    used = int(budget.get("database_bytes") or 0)
    soft_limit = int(budget.get("soft_limit_bytes") or DEFAULT_SOFT_LIMIT_BYTES)
    hard_limit = int(budget.get("hard_limit_bytes") or 350 * 1024 * 1024)
    print(
        f"{prefix}: {used / 1048576:.2f} MiB / soft-stop {soft_limit / 1048576:.0f} MiB / "
        f"hard-stop {hard_limit / 1048576:.0f} MiB; "
        f"profiles {budget.get('snapshot_count', 0)}/{budget.get('player_count', 0)}; "
        f"queue {budget.get('queue_count', 0)}",
        flush=True,
    )
    return used, soft_limit


def main() -> int:
    started = time.monotonic()
    total_processed = 0
    idle_batches = 0

    budget = read_storage_budget()
    used, soft_limit = report_storage(budget, "Before preload")
    if used >= soft_limit:
        print(
            "::warning::Storage reached the 300 MiB soft stop. Profile building is paused; "
            "no new batches were written. Review storage before resuming.",
            flush=True,
        )
        return 0

    preload = enqueue_all_profiles()
    print(
        "All-player preload queue prepared: "
        f"players={preload.get('players')}, snapshots_ready={preload.get('snapshots_ready')}, "
        f"newly_enqueued={preload.get('newly_enqueued')}, queued={preload.get('queued')}",
        flush=True,
    )

    while time.monotonic() - started < MAX_RUNTIME:
        budget = read_storage_budget()
        used, soft_limit = report_storage(budget, "Before batch")
        if used >= soft_limit:
            print(
                "::warning::300 MiB soft stop reached. Remaining player profiles stay queued "
                "and will not be evicted; review storage before the next run.",
                flush=True,
            )
            return 0

        result = refresh_batch()
        if result.get("migration_missing"):
            print(
                "Profile snapshot refresh migration is not installed. Apply database/021, 022 and 024, then run again.",
                file=sys.stderr,
                flush=True,
            )
            return 1

        processed = int(result.get("processed") or 0)
        remaining = int(result.get("remaining") or 0)
        total_processed += processed
        print(
            f"Prepared profiles: batch={processed}, total_this_run={total_processed}, queued={remaining}",
            flush=True,
        )

        # Check the physical database size after every batch, before writing another one.
        budget = read_storage_budget()
        used, soft_limit = report_storage(budget, "After batch")
        if used >= soft_limit:
            print(
                "::warning::300 MiB soft stop reached after this batch. "
                f"{remaining} profiles remain queued; no further profile snapshots will be written.",
                flush=True,
            )
            return 0

        if remaining == 0:
            player_count = int(budget.get("player_count") or 0)
            snapshot_count = int(budget.get("snapshot_count") or 0)
            queue_count = int(budget.get("queue_count") or 0)
            if snapshot_count == player_count and queue_count == 0:
                print(
                    f"ALL PROFILES READY: {snapshot_count}/{player_count}; "
                    f"refreshed in this run={total_processed}.",
                    flush=True,
                )
                return 0

            # Re-enqueue any late player rows instead of treating an empty queue as complete.
            preload = enqueue_all_profiles()
            print(f"Coverage repair pass: {preload}", flush=True)
            if int(preload.get("newly_enqueued") or 0) == 0 and int(preload.get("queued") or 0) == 0:
                raise RuntimeError(
                    f"Snapshot coverage mismatch with empty queue: players={player_count}, snapshots={snapshot_count}."
                )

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
