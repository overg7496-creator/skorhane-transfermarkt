#!/usr/bin/env python3
"""Build resumable fixed player-ID batches for prebuilding every imported profile."""

from __future__ import annotations

import json
import os
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
try:
    from .profile_store_guard import (
        require_verified_legacy_scope, block_canonical_player_data_writes,
        is_profile_store_url, require_local_verified_profile_scope,
    )
except ImportError:  # Direct execution: python sync/prepare_imported_detail_batches.py
    from profile_store_guard import (
        require_verified_legacy_scope, block_canonical_player_data_writes,
        is_profile_store_url, require_local_verified_profile_scope,
    )

BASE = os.getenv("SUPABASE_URL", "https://example.supabase.co").rstrip("/")
KEY = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")
PAGE_SIZE = 1000
LEAGUES = ("GB2","L2","ES2","IT2","FR2","NL1","PO1","BE1","SC1","A1","C1","BRA1","ARG1","SA1")
SEASONS = ("2023","2024","2025","2026")
SKIPPED_SCOPES = {("BRA1","2026"),("ARG1","2023"),("ARG1","2026")}
EXPECTED_SCOPES = {
    (league, season)
    for league in LEAGUES
    for season in SEASONS
    if (league, season) not in SKIPPED_SCOPES
}
BATCH_SIZE = max(50, min(int(os.getenv("DETAIL_PLAYER_BATCH_SIZE", "250")), 500))
ATTEMPTS = max(1, int(os.getenv("SUPABASE_HTTP_MAX_ATTEMPTS", "8")))
TIMEOUT = int(os.getenv("SUPABASE_HTTP_TIMEOUT_SECONDS", "120"))


def headers(extra: dict[str, str] | None = None) -> dict[str, str]:
    if not KEY:
        raise RuntimeError("SUPABASE_SERVICE_ROLE_KEY is required for detail batch planning.")
    value = {"apikey": KEY, "Accept": "application/json"}
    if not KEY.startswith("sb_secret_"):
        value["Authorization"] = "Bearer " + KEY
    if extra:
        value.update(extra)
    return value


def request_json(url: str, method: str = "GET", body: bytes | None = None) -> object:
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
            detail = exc.read().decode("utf-8", errors="replace")[:700]
            last_error = RuntimeError(f"HTTP {exc.code}: {detail or exc.reason}")
            if exc.code not in {408, 425, 429, 500, 502, 503, 504, 520, 522, 523, 524}:
                raise last_error from exc
        except (URLError, TimeoutError, OSError, json.JSONDecodeError) as exc:
            last_error = exc
        if attempt + 1 < ATTEMPTS:
            delay = min(45, 3 * (2**attempt))
            print(f"Supabase read retry {attempt + 1}/{ATTEMPTS} in {delay}s: {last_error}", flush=True)
            time.sleep(delay)
    raise RuntimeError(f"Supabase request failed after {ATTEMPTS} attempts: {last_error}") from last_error


def storage_budget() -> dict:
    value = request_json(BASE + "/rest/v1/rpc/tm_storage_budget_status", "POST", b"{}")
    if not isinstance(value, dict) or not {
        "database_bytes", "wal_bytes", "database_plus_wal_bytes",
        "soft_limit_bytes", "wal_soft_limit_bytes", "combined_soft_limit_bytes",
    }.issubset(value):
        raise RuntimeError("WAL-aware storage guard is missing; apply migrations 024 and 025 first.")
    return value


def stop_reason(value: dict) -> str | None:
    db_bytes = int(value.get("database_bytes") or 0)
    wal_bytes = int(value.get("wal_bytes") or 0)
    combined = int(value.get("database_plus_wal_bytes") or db_bytes + wal_bytes)
    checks = [
        (db_bytes >= int(value["soft_limit_bytes"]), f"DB={db_bytes/1048576:.1f} MiB >= 300 MiB"),
        (wal_bytes >= int(value["wal_soft_limit_bytes"]), f"WAL={wal_bytes/1048576:.1f} MiB >= 250 MiB"),
        (combined >= int(value["combined_soft_limit_bytes"]), f"DB+WAL={combined/1048576:.1f} MiB >= 550 MiB"),
    ]
    return "; ".join(message for reached, message in checks if reached) or None


def validate_roster_scope_coverage(found_scopes: set[tuple[str, str]]) -> None:
    missing = sorted(EXPECTED_SCOPES - found_scopes)
    if missing:
        preview = ", ".join(f"{league}/{season}" for league, season in missing[:18])
        more = "" if len(missing) <= 18 else f" (+{len(missing)-18} more)"
        raise RuntimeError(
            f"Roster import is not complete: found {len(found_scopes)}/{len(EXPECTED_SCOPES)} "
            f"verified league-season scopes. Missing: {preview}{more}. "
            "Player-detail refresh is blocked until the roster stage finishes."
        )


def all_player_ids() -> list[str]:
    ids: set[str] = set()
    found_scopes: set[tuple[str, str]] = set()
    offset = 0
    while True:
        url = (
            BASE + "/rest/v1/tm_team_season_squads?select=id,tm_id,competition_id,season_id"
            f"&order=id.asc&limit={PAGE_SIZE}&offset={offset}"
        )
        rows = request_json(url)
        if not isinstance(rows, list):
            raise RuntimeError("tm_team_season_squads did not return a JSON array.")
        for row in rows:
            if not isinstance(row, dict):
                continue
            tm_id = str(row.get("tm_id") or "").strip()
            if not tm_id.isdigit():
                raise RuntimeError(f"Invalid Transfermarkt ID in roster table: {tm_id!r}")
            ids.add(tm_id)
            league = str(row.get("competition_id") or "").strip().upper()
            season = str(row.get("season_id") or "").strip()
            if league and season:
                found_scopes.add((league, season))
        print(
            f"Scanned roster page: offset={offset}, rows={len(rows)}, "
            f"unique_players={len(ids)}, scopes={len(found_scopes)}/{len(EXPECTED_SCOPES)}",
            flush=True,
        )
        if len(rows) < PAGE_SIZE:
            break
        offset += len(rows)

    if os.getenv("REQUIRE_COMPLETE_ROSTER_SCOPE", "true").strip().lower() not in {"0","false","no"}:
        validate_roster_scope_coverage(found_scopes)
    return sorted(ids, key=int)


def paged_player_ids(table_name: str, select_fields: str = "tm_id") -> list[dict]:
    """Read all player-ID rows from the configured project using stable pagination."""
    if table_name not in {"tm_players", "tm_verified_player_profile_scope"}:
        raise ValueError("Unexpected local profile scope table.")
    rows_out: list[dict] = []
    offset = 0
    while True:
        url = (
            BASE + f"/rest/v1/{table_name}?select={select_fields}"
            f"&order=tm_id.asc&limit={PAGE_SIZE}&offset={offset}"
        )
        rows = request_json(url)
        if not isinstance(rows, list):
            raise RuntimeError(f"{table_name} did not return a JSON array.")
        rows_out.extend(row for row in rows if isinstance(row, dict))
        print(
            f"Verified-scope page: table={table_name}, offset={offset}, "
            f"rows={len(rows)}, total={len(rows_out)}",
            flush=True,
        )
        if len(rows) < PAGE_SIZE:
            break
        offset += len(rows)
    return rows_out


def priority_seven_league_player_ids() -> list[str]:
    """Select only current-season players from the approved priority seven leagues."""
    competitions = {"TR1", "TR2", "GB1", "ES1", "L1", "IT1", "FR1"}
    ids: set[str] = set()
    found_competitions: set[str] = set()
    offset = 0
    while True:
        url = (
            BASE + "/rest/v1/tm_profile_seed_memberships?select=tm_id,competition_id,club_id"
            "&season_id=eq.2026"
            "&competition_id=in.(TR1,TR2,GB1,ES1,L1,IT1,FR1)"
            f"&order=tm_id.asc,competition_id.asc,club_id.asc&limit={PAGE_SIZE}&offset={offset}"
        )
        rows = request_json(url)
        if not isinstance(rows, list):
            raise RuntimeError("tm_profile_seed_memberships did not return a JSON array.")
        for row in rows:
            if not isinstance(row, dict):
                continue
            tm_id = str(row.get("tm_id") or "").strip()
            competition = str(row.get("competition_id") or "").strip().upper()
            if not tm_id.isdigit() or competition not in competitions:
                raise RuntimeError("Priority league membership contains an invalid player or league ID.")
            ids.add(tm_id)
            found_competitions.add(competition)
        print(
            f"Priority roster page: offset={offset}, rows={len(rows)}, "
            f"unique_players={len(ids)}, leagues={len(found_competitions)}/7",
            flush=True,
        )
        if len(rows) < PAGE_SIZE:
            break
        offset += len(rows)

    missing = sorted(competitions - found_competitions)
    if missing:
        raise RuntimeError(
            "Priority seven-league roster stage is incomplete; missing league memberships: "
            + ", ".join(missing)
        )
    return sorted(ids, key=int)


def priority_seven_league_worker_assignments() -> list[dict]:
    """Build 21 immutable league/club cohorts; a club and all its players belong to one worker."""
    competitions = {"TR1", "TR2", "GB1", "ES1", "L1", "IT1", "FR1"}
    groups: dict[tuple[str, int], dict] = {
        (competition, worker): {
            "competition": competition,
            "worker_index": worker,
            "worker_count": 3,
            "player_ids": set(),
            "club_ids": set(),
        }
        for competition in sorted(competitions)
        for worker in range(3)
    }
    owners: dict[str, tuple[str, str, int]] = {}
    found_competitions: set[str] = set()
    offset = 0
    while True:
        url = (
            BASE + "/rest/v1/tm_profile_seed_memberships?select=tm_id,competition_id,club_id"
            "&season_id=eq.2026"
            "&competition_id=in.(TR1,TR2,GB1,ES1,L1,IT1,FR1)"
            "&order=competition_id.asc,club_id.asc,tm_id.asc"
            f"&limit={PAGE_SIZE}&offset={offset}"
        )
        rows = request_json(url)
        if not isinstance(rows, list):
            raise RuntimeError("Priority team-worker memberships did not return a JSON array.")
        for row in rows:
            if not isinstance(row, dict):
                raise RuntimeError("Priority membership page contains a non-object row.")
            tm_id = str(row.get("tm_id") or "").strip()
            competition = str(row.get("competition_id") or "").strip().upper()
            club_id = str(row.get("club_id") or "").strip()
            if not tm_id.isdigit() or competition not in competitions or not club_id.isdigit():
                raise RuntimeError(
                    f"Invalid priority team-worker membership: league={competition!r}, "
                    f"club={club_id!r}, player={tm_id!r}"
                )
            worker_index = int(club_id) % 3
            owner = (competition, club_id, worker_index)
            previous = owners.get(tm_id)
            if previous is not None:
                raise RuntimeError(
                    f"Player {tm_id} appears more than once in priority memberships: "
                    f"{previous} and {owner}; dispatch blocked to prevent overlapping workers."
                )
            owners[tm_id] = owner
            found_competitions.add(competition)
            group = groups[(competition, worker_index)]
            group["player_ids"].add(tm_id)
            group["club_ids"].add(club_id)

        print(
            f"Team assignment page: offset={offset}, rows={len(rows)}, "
            f"unique_players={len(owners)}, leagues={len(found_competitions)}/7",
            flush=True,
        )
        if len(rows) < PAGE_SIZE:
            break
        offset += len(rows)

    missing = sorted(competitions - found_competitions)
    if missing:
        raise RuntimeError(
            "Priority-seven roster is incomplete; missing leagues: " + ", ".join(missing)
        )

    result = []
    assigned_players: set[str] = set()
    for key in sorted(groups):
        group = groups[key]
        player_ids = sorted(group["player_ids"], key=int)
        club_ids = sorted(group["club_ids"], key=int)
        if not player_ids or not club_ids:
            raise RuntimeError(
                f"Empty worker assignment: league={group['competition']}, "
                f"worker={group['worker_index']}."
            )
        if len(player_ids) > 1000:
            raise RuntimeError(
                f"{group['competition']} worker {group['worker_index']} has {len(player_ids)} players; "
                "a fixed worker may process at most 1000 player IDs."
            )
        overlap = assigned_players.intersection(player_ids)
        if overlap:
            raise RuntimeError(
                f"Player IDs were assigned to more than one worker: {sorted(overlap, key=int)[:10]}"
            )
        assigned_players.update(player_ids)
        result.append({
            **group,
            "player_ids": player_ids,
            "club_ids": club_ids,
            "player_count": len(player_ids),
            "club_count": len(club_ids),
        })

    if len(result) != 21 or len(assigned_players) != len(owners):
        raise RuntimeError(
            f"Expected 21 disjoint team workers; built={len(result)}, "
            f"players={len(assigned_players)}, membership_owners={len(owners)}."
        )
    print(
        f"Verified disjoint team assignment: {len(result)} workers, "
        f"{sum(x['club_count'] for x in result)} club assignments, "
        f"{len(assigned_players)} unique players.",
        flush=True,
    )
    return result


def all_local_verified_profile_ids() -> list[str]:
    """Verify the full local scope, then select the priority leagues for the first detail pass."""
    scope_rows = paged_player_ids(
        "tm_verified_player_profile_scope", "tm_id,source_project_ref"
    )
    scope_ids: set[str] = set()
    for row in scope_rows:
        tm_id = str(row.get("tm_id") or "").strip()
        if not tm_id.isdigit():
            raise RuntimeError(f"Invalid ID in local verified profile scope: {tm_id!r}")
        if row.get("source_project_ref") != "olhrzxtwpxdwsnifpnlu":
            raise RuntimeError(
                "Local profile scope contains an ID marked for a different Supabase project."
            )
        scope_ids.add(tm_id)

    player_rows = paged_player_ids("tm_players", "tm_id")
    player_ids = {
        str(row.get("tm_id") or "").strip()
        for row in player_rows
        if str(row.get("tm_id") or "").strip().isdigit()
    }
    if not scope_ids:
        raise RuntimeError("The local verified player-profile scope is empty.")
    if scope_ids != player_ids:
        missing_players = sorted(scope_ids - player_ids, key=int)[:10]
        missing_scope = sorted(player_ids - scope_ids, key=int)[:10]
        raise RuntimeError(
            "Local profile scope and tm_players do not match exactly. "
            f"scope={len(scope_ids)}, players={len(player_ids)}, "
            f"missing_player_rows={missing_players}, missing_scope_rows={missing_scope}"
        )

    selection = os.getenv("PROFILE_SCOPE_SELECTION", "priority-seven").strip().lower()
    if selection == "priority-seven":
        ids = priority_seven_league_player_ids()
        outside_scope = sorted(set(ids) - scope_ids, key=int)[:10]
        if outside_scope:
            raise RuntimeError(
                f"Priority league membership includes unverified IDs: {outside_scope}"
            )
    elif selection in {"all", "all-local"}:
        ids = sorted(scope_ids, key=int)
    else:
        raise RuntimeError(
            "PROFILE_SCOPE_SELECTION must be 'priority-seven' or 'all-local'."
        )
    if not ids:
        raise RuntimeError("The selected local player-profile scope is empty.")
    print(
        f"Selected {len(ids)} local player IDs using scope selection '{selection}'.",
        flush=True,
    )
    return ids


def main() -> int:
    team_workers: list[dict] | None = None
    if is_profile_store_url(BASE):
        require_local_verified_profile_scope(
            BASE,
            os.getenv("PROFILE_STORE_LOCAL_SCOPE_ONLY", ""),
            "refresh-imported-details",
        )
        ids = all_local_verified_profile_ids()
        if os.getenv("PROFILE_SCOPE_SELECTION", "priority-seven").strip().lower() != "priority-seven":
            raise RuntimeError("This team-worker workflow is restricted to PROFILE_SCOPE_SELECTION=priority-seven.")
        team_workers = priority_seven_league_worker_assignments()
        assigned_ids = {
            player_id
            for worker in team_workers
            for player_id in worker["player_ids"]
        }
        if assigned_ids != set(ids):
            missing = sorted(set(ids) - assigned_ids, key=int)[:20]
            extra = sorted(assigned_ids - set(ids), key=int)[:20]
            raise RuntimeError(
                "Team-worker membership does not match the verified priority player scope; "
                f"missing={missing}, extra={extra}."
            )
    else:
        block_canonical_player_data_writes(BASE, "Imported player detail batch planning")
        require_verified_legacy_scope(
            BASE,
            os.getenv("PROFILE_SCOPE_SOURCE_SUPABASE_URL", ""),
            os.getenv("PROFILE_SCOPE_VERIFIED", ""),
        )
        ids = all_player_ids()

    before = storage_budget()
    reason = stop_reason(before)
    if reason:
        raise RuntimeError(f"Storage soft stop before detail planning: {reason}")

    if not ids:
        raise RuntimeError("No imported roster players found; detail workers were not created.")

    if team_workers is not None:
        include = [
            {
                "batch_id": f"{worker['competition']}-worker-{worker['worker_index']}",
                "competition": worker["competition"],
                "worker_index": worker["worker_index"],
                "worker_count": worker["worker_count"],
                "player_count": worker["player_count"],
                "club_count": worker["club_count"],
                "club_ids": ",".join(worker["club_ids"]),
                "player_ids": ",".join(worker["player_ids"]),
            }
            for worker in team_workers
        ]
        if len(include) != 21:
            raise RuntimeError(f"Expected 21 league/team workers, created {len(include)}.")
    else:
        batches = [
            ids[index:index + BATCH_SIZE]
            for index in range(0, len(ids), BATCH_SIZE)
        ]
        if len(batches) > 256:
            raise RuntimeError(
                f"{len(ids)} players require {len(batches)} batches; reduce DETAIL_PLAYER_BATCH_SIZE "
                "or split the selected scope before dispatch."
            )
        include = [
            {
                "batch_id": f"players-{index + 1:03d}",
                "player_count": len(batch),
                "player_ids": ",".join(batch),
            }
            for index, batch in enumerate(batches)
        ]

    matrix = {"include": include}
    output = os.environ.get("GITHUB_OUTPUT")
    if not output:
        raise RuntimeError("GITHUB_OUTPUT is missing.")
    with open(output, "a", encoding="utf-8") as handle:
        handle.write("matrix=" + json.dumps(matrix, separators=(",", ":")) + "\n")
        handle.write(f"player_count={len(ids)}\n")
        handle.write(f"batch_count={len(include)}\n")

    after = storage_budget()
    report = (
        f"DB {after['database_mb']} MiB; WAL {after['wal_mb']} MiB; "
        f"DB+WAL {after['database_plus_wal_mb']} MiB"
    )
    print(f"Planned {len(ids)} unique players in {len(include)} fixed workers. {report}", flush=True)
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as handle:
            handle.write("# Imported player detail batches\n\n")
            handle.write(f"- Unique imported players: **{len(ids)}**\n")
            handle.write(f"- Fixed workers: **{len(include)}** (7 leagues × 3 team owners)\n")
            handle.write(f"- Storage: {report}\n")
            handle.write("- Each club is assigned by numeric club_id modulo 3; all players in that club stay on exactly one worker.\n")
            if team_workers is not None:
                for worker in team_workers:
                    handle.write(f"- {worker['competition']} worker {worker['worker_index']}: {worker['club_count']} clubs / {worker['player_count']} players\n")
            handle.write("- Prepared profile snapshots are rebuilt only after every detail worker succeeds.\n")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr, flush=True)
        raise
