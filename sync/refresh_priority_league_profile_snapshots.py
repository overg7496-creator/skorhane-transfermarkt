#!/usr/bin/env python3
"""Refresh prepared player-profile snapshots for one exclusive league/club worker."""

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
LEAGUES = {"TR1", "TR2", "GB1", "ES1", "L1", "IT1", "FR1"}
COMPETITION = os.getenv("TM_PRIORITY_COMPETITION", "").strip().upper()
WORKER_INDEX = int(os.getenv("TM_PRIORITY_WORKER_INDEX", "-1"))
WORKER_COUNT = int(os.getenv("TM_PRIORITY_WORKER_COUNT", "0"))
BATCH_SIZE = max(1, min(int(os.getenv("PROFILE_SNAPSHOT_BATCH_SIZE", "50")), 100))
MAX_RUNTIME = int(os.getenv("PROFILE_SNAPSHOT_MAX_RUNTIME_SECONDS", "20400"))
MAX_ATTEMPTS = max(1, int(os.getenv("SUPABASE_HTTP_MAX_ATTEMPTS", "8")))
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
    for attempt in range(MAX_ATTEMPTS):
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
        if attempt + 1 < MAX_ATTEMPTS:
            delay = min(45, 3 * (2**attempt))
            print(f"Supabase retry {attempt + 1}/{MAX_ATTEMPTS} in {delay}s: {last_error}", flush=True)
            time.sleep(delay)
    raise RuntimeError(f"Supabase request failed after {MAX_ATTEMPTS} attempts: {last_error}") from last_error


def rpc(name: str, payload: dict) -> dict:
    result = request_json(
        BASE + "/rest/v1/rpc/" + name,
        "POST",
        json.dumps(payload, separators=(",", ":")).encode("utf-8"),
    )
    if not isinstance(result, dict):
        raise RuntimeError(f"{name} returned an unexpected response: {result!r}")
    return result


def storage_budget() -> dict:
    result = rpc("tm_storage_budget_status", {})
    required = {
        "database_bytes", "wal_bytes", "database_plus_wal_bytes",
        "soft_limit_bytes", "wal_soft_limit_bytes", "combined_soft_limit_bytes",
    }
    if not required.issubset(result):
        raise RuntimeError("WAL-aware storage budget data is incomplete.")
    return result


def ensure_storage_safe(budget: dict, where: str) -> None:
    db_bytes = int(budget.get("database_bytes") or 0)
    wal_bytes = int(budget.get("wal_bytes") or 0)
    total = int(budget.get("database_plus_wal_bytes") or db_bytes + wal_bytes)
    if db_bytes >= int(budget["soft_limit_bytes"]):
        raise RuntimeError(f"Storage stop before {where}: database reached its 300 MiB soft limit.")
    if wal_bytes >= int(budget["wal_soft_limit_bytes"]):
        raise RuntimeError(f"Storage stop before {where}: WAL reached its 250 MiB soft limit.")
    if total >= int(budget["combined_soft_limit_bytes"]):
        raise RuntimeError(f"Storage stop before {where}: database + WAL reached its 550 MiB soft limit.")
    print(
        f"Storage OK: DB={db_bytes/1048576:.2f} MiB, WAL={wal_bytes/1048576:.2f} MiB, "
        f"DB+WAL={total/1048576:.2f} MiB",
        flush=True,
    )


def main() -> int:
    if BASE != PROFILE_STORE_URL:
        raise RuntimeError("Snapshot worker may only target the dedicated SkorHane-Free profile store.")
    require_local_verified_profile_scope(
        BASE,
        os.getenv("PROFILE_STORE_LOCAL_SCOPE_ONLY", ""),
        "refresh-priority-seven-player-profile-snapshots",
    )
    if COMPETITION not in LEAGUES or WORKER_COUNT != 3 or WORKER_INDEX not in {0, 1, 2}:
        raise RuntimeError("Expected one approved league and an exclusive worker index 0, 1 or 2.")
    if os.getenv("TM_SEASON", "2026") != "2026":
        raise RuntimeError("Snapshot worker is restricted to season 2026.")

    print(
        f"Starting prepared-profile snapshots: {COMPETITION}; worker={WORKER_INDEX+1}/3; "
        "club assignment=club_id modulo 3; no team overlap.",
        flush=True,
    )
    started = time.monotonic()
    processed_total = 0
    idle_rounds = 0
    while time.monotonic() - started < MAX_RUNTIME:
        ensure_storage_safe(storage_budget(), "snapshot batch")
        result = rpc(
            "tm_refresh_priority_league_player_profile_snapshots",
            {
                "p_competition_id": COMPETITION,
                "p_worker_index": WORKER_INDEX,
                "p_limit": BATCH_SIZE,
            },
        )
        if result.get("ok") is not True:
            raise RuntimeError(f"Snapshot RPC rejected this worker: {result}")
        processed = int(result.get("processed") or 0)
        remaining = int(result.get("remaining") or 0)
        scope_players = int(result.get("scope_players") or 0)
        snapshots_ready = int(result.get("snapshots_ready") or 0)
        deferred = int(result.get("errors_deferred") or 0)
        processed_total += processed
        print(
            f"{COMPETITION} worker {WORKER_INDEX}: batch={processed}, total={processed_total}, "
            f"remaining={remaining}, snapshots={snapshots_ready}/{scope_players}, "
            f"deferred_errors={deferred}",
            flush=True,
        )

        ensure_storage_safe(storage_budget(), "post-snapshot batch")
        if remaining == 0:
            if snapshots_ready != scope_players:
                raise RuntimeError(
                    f"Snapshot coverage mismatch for {COMPETITION} worker {WORKER_INDEX}: "
                    f"ready={snapshots_ready}, assigned_players={scope_players}."
                )
            print(
                f"TEAM_WORKER_SNAPSHOTS_READY competition={COMPETITION} "
                f"worker={WORKER_INDEX}/3 players={scope_players} processed={processed_total}",
                flush=True,
            )
            return 0

        if processed == 0:
            idle_rounds += 1
            if idle_rounds >= 6:
                raise RuntimeError(
                    f"Snapshot queue did not drain for {COMPETITION} worker {WORKER_INDEX}; "
                    f"remaining={remaining}, deferred_errors={deferred}."
                )
            time.sleep(20)
        else:
            idle_rounds = 0

    raise RuntimeError(
        f"Snapshot runtime limit reached for {COMPETITION} worker {WORKER_INDEX}; "
        f"processed={processed_total}. Remaining queue rows are preserved for a rerun."
    )


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr, flush=True)
        raise
