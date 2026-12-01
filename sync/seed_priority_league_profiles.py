#!/usr/bin/env python3
"""Seed current-season rosters for SkorHane's priority seven leagues.

Writes only to the dedicated profile-store Supabase project through a restricted RPC.
It deliberately does not call the legacy squad importer or write team/league tables.
"""
from __future__ import annotations

import json
import os
import re
import sys
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sync_squads_and_clubs as squad_sync  # noqa: E402

PROFILE_STORE_URL = "https://olhrzxtwpxdwsnifpnlu.supabase.co"
ALLOWED_COMPETITIONS = {
    "TR1": "Süper Lig",
    "TR2": "1. Lig",
    "GB1": "Premier League",
    "ES1": "LaLiga",
    "L1": "Bundesliga",
    "IT1": "Serie A",
    "FR1": "Ligue 1",
}
BATCH_SIZE = 150
HTTP_TIMEOUT = int(os.getenv("SUPABASE_HTTP_TIMEOUT_SECONDS", "120"))
HTTP_ATTEMPTS = max(1, int(os.getenv("SUPABASE_HTTP_MAX_ATTEMPTS", "8")))


def require_environment() -> tuple[str, str, str, str, int, int]:
    url = os.getenv("SUPABASE_URL", "").rstrip("/")
    key = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")
    season = os.getenv("TM_SEASON", "")
    competition_id = os.getenv("TM_PRIORITY_COMPETITION", "").strip().upper()
    if url != PROFILE_STORE_URL:
        raise RuntimeError("SUPABASE_URL must point only to the dedicated SkorHane-Free profile store.")
    if not key:
        raise RuntimeError("The dedicated profile-store service key is missing.")
    if os.getenv("PROFILE_STORE_LOCAL_SCOPE_ONLY", "").strip().lower() not in {"1", "true", "yes"}:
        raise RuntimeError("PROFILE_STORE_LOCAL_SCOPE_ONLY=true is required.")
    if season != "2026":
        raise RuntimeError("This seed is restricted to the 2026/27 season (Transfermarkt season id 2026).")
    if competition_id not in ALLOWED_COMPETITIONS:
        raise RuntimeError("TM_PRIORITY_COMPETITION must be one of the approved seven league IDs.")
    try:
        worker_index = int(os.getenv("TM_PRIORITY_WORKER_INDEX", ""))
        worker_count = int(os.getenv("TM_PRIORITY_WORKER_COUNT", ""))
    except ValueError as exc:
        raise RuntimeError("TM_PRIORITY_WORKER_INDEX and TM_PRIORITY_WORKER_COUNT are required integers.") from exc
    if worker_count != 3 or worker_index not in {0, 1, 2}:
        raise RuntimeError("Exactly three league workers are required: worker index must be 0, 1, or 2.")
    return url, key, season, competition_id, worker_index, worker_count


def db_headers(key: str) -> dict[str, str]:
    value = {"apikey": key, "Accept": "application/json", "Content-Type": "application/json"}
    if not key.startswith("sb_secret_"):
        value["Authorization"] = "Bearer " + key
    return value


def request_json(url: str, key: str, *, method: str = "GET", payload: dict | list | None = None):
    data = None if payload is None else json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    headers = db_headers(key)
    if data is not None:
        headers["Prefer"] = "return=minimal"
    last_error: Exception | None = None
    for attempt in range(HTTP_ATTEMPTS):
        request = Request(url, data=data, headers=headers, method=method)
        try:
            with urlopen(request, timeout=HTTP_TIMEOUT) as response:
                raw = response.read()
            return json.loads(raw.decode("utf-8")) if raw else None
        except HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")[:700]
            last_error = RuntimeError(f"Supabase HTTP {exc.code}: {detail or exc.reason}")
            if exc.code not in {408, 425, 429, 500, 502, 503, 504, 520, 522, 523, 524}:
                raise last_error from exc
        except (URLError, TimeoutError, OSError, json.JSONDecodeError) as exc:
            last_error = exc
        if attempt + 1 < HTTP_ATTEMPTS:
            pause = min(45, 3 * (2 ** attempt))
            print(f"Supabase retry {attempt + 1}/{HTTP_ATTEMPTS} in {pause}s: {last_error}", flush=True)
            time.sleep(pause)
    raise RuntimeError(f"Supabase request failed after {HTTP_ATTEMPTS} attempts: {last_error}") from last_error


def storage_budget(url: str, key: str) -> dict:
    value = request_json(url + "/rest/v1/rpc/tm_storage_budget_status", key, method="POST", payload={})
    if not isinstance(value, dict):
        raise RuntimeError("Storage-budget RPC returned an unexpected response.")
    db_bytes = int(value.get("database_bytes") or 0)
    wal_bytes = int(value.get("wal_bytes") or 0)
    combined = int(value.get("database_plus_wal_bytes") or db_bytes + wal_bytes)
    db_soft = int(value.get("soft_limit_bytes") or 300 * 1048576)
    wal_soft = int(value.get("wal_soft_limit_bytes") or 250 * 1048576)
    combined_soft = int(value.get("combined_soft_limit_bytes") or 550 * 1048576)
    if db_bytes >= db_soft or wal_bytes >= wal_soft or combined >= combined_soft:
        raise RuntimeError(
            "Profile-store soft storage limit reached; no new roster batch was sent "
            f"(DB={db_bytes/1048576:.1f} MiB, WAL={wal_bytes/1048576:.1f} MiB, "
            f"combined={combined/1048576:.1f} MiB)."
        )
    print(
        f"Storage OK: DB={db_bytes/1048576:.1f} MiB, WAL={wal_bytes/1048576:.1f} MiB, "
        f"combined={combined/1048576:.1f} MiB",
        flush=True,
    )
    return value


def register_batch(url: str, key: str, rows: list[dict]) -> dict:
    if not rows:
        return {"players_seen": 0, "new_players_added": 0, "memberships_upserted": 0}
    storage_budget(url, key)
    result = request_json(
        url + "/rest/v1/rpc/tm_register_priority_league_roster_batch",
        key,
        method="POST",
        payload={"p_rows": rows},
    )
    if not isinstance(result, dict) or result.get("ok") is not True:
        raise RuntimeError(f"Priority roster RPC rejected a batch: {str(result)[:500]}")
    return result


def normalized_player_payload(player: dict, club_name: str) -> dict:
    profile_payload = player.get("profile_payload")
    squad = profile_payload.get("squad_import") if isinstance(profile_payload, dict) else {}
    squad = squad if isinstance(squad, dict) else {}
    result = {
        "name": player.get("name"),
        "team_name": player.get("team_name") or club_name,
        "position": player.get("position"),
        "photo_url": player.get("photo_url"),
        "current_market_value_eur": player.get("current_market_value_eur"),
        "current_market_value_text": player.get("current_market_value_text"),
        "current_market_value_observed_at": player.get("current_market_value_observed_at"),
        "shirt_number": squad.get("shirt_number"),
        "age": squad.get("age"),
        "nationality": squad.get("nationality"),
        "contract_expires": squad.get("contract_expires"),
        "joined_on": squad.get("joined_on"),
        "signed_from": squad.get("signed_from"),
        "height": squad.get("height"),
        "foot": squad.get("foot"),
        "date_of_birth": squad.get("date_of_birth"),
        "is_captain": squad.get("is_captain"),
    }
    return {key: value for key, value in result.items() if value not in (None, "")}


def seed_competition() -> int:
    url, key, season, competition_id, worker_index, worker_count = require_environment()
    competition_name = ALLOWED_COMPETITIONS[competition_id]
    print(
        f"Starting {competition_name} ({competition_id}), season {season}; "
        f"worker={worker_index + 1}/{worker_count}; destination=dedicated profile store only.",
        flush=True,
    )
    storage_budget(url, key)

    competition, actual_season = squad_sync.fetch_competition_clubs(
        competition_id, season, allow_current_fallback=False
    )
    if str(actual_season) != season:
        raise RuntimeError(
            f"{competition_id} returned season {actual_season}, expected exact season {season}; stopping safely."
        )
    clubs = squad_sync.get_value(competition, "clubs")
    if not isinstance(clubs, list) or not clubs:
        raise RuntimeError(f"{competition_id}/{season} returned no clubs; nothing marked complete.")

    validated_clubs: list[tuple[int, dict]] = []
    seen_club_ids: set[str] = set()
    for club in clubs:
        club_id = squad_sync.as_text(squad_sync.get_value(club, "id", "clubId", "club_id"))
        club_name = squad_sync.as_text(squad_sync.get_value(club, "name", "clubName", "club_name"))
        if club_id in seen_club_ids:
            raise RuntimeError(f"{competition_id}/{season} returned duplicate club ID {club_id}.")
        seen_club_ids.add(club_id)
        validated_clubs.append((int(club_id), club))

    # Stable disjoint assignment. A club's numeric Transfermarkt ID modulo three
    # decides its one and only worker; all players of that club stay on that worker.
    assigned_clubs = [
        club for numeric_id, club in sorted(validated_clubs, key=lambda item: item[0])
        if numeric_id % worker_count == worker_index
    ]
    if not assigned_clubs:
        raise RuntimeError(
            f"{competition_id}/{season} worker {worker_index + 1}/{worker_count} has no assigned clubs."
        )
    print(
        f"League clubs={len(validated_clubs)}; assigned_to_this_worker={len(assigned_clubs)}; "
        f"club_partition=club_id%{worker_count}={worker_index}; no team overlap.",
        flush=True,
    )

    batch: list[dict] = []
    membership_count = 0
    valid_player_count = 0
    invalid_player_count = 0
    completed_clubs = 0
    seen_memberships: set[tuple[str, str]] = set()

    for club in assigned_clubs:
        club_id = squad_sync.as_text(squad_sync.get_value(club, "id", "clubId", "club_id"))
        club_name = squad_sync.as_text(squad_sync.get_value(club, "name", "clubName", "club_name"))
        if not club_id or not club_id.isdigit() or not club_name:
            raise RuntimeError(f"{competition_id}/{season} contained a club without a numeric ID/name.")
        path = f"/clubs/{quote(club_id, safe='')}/players?" + urlencode({"season_id": season})
        print(f"Fetching {club_name} ({club_id}) roster...", flush=True)
        squad = squad_sync.fetch_squad_with_retries(
            path, club_name, club_id=club_id, season_id=season
        )
        players = squad_sync.get_value(squad, "players")
        if not isinstance(players, list) or not players:
            raise RuntimeError(
                f"{competition_name}: {club_name} returned an empty roster; league remains incomplete."
            )

        club_valid = 0
        for raw_player in players:
            if not isinstance(raw_player, dict):
                invalid_player_count += 1
                continue
            normalized = squad_sync.normalize_squad_player(
                raw_player,
                competition_id=competition_id,
                competition_name=competition_name,
                club_id=club_id,
                club_name=club_name,
                season_id=season,
            )
            if not normalized:
                invalid_player_count += 1
                continue
            tm_id, player, _transfer = normalized
            identity = (club_id, tm_id)
            if identity in seen_memberships:
                continue
            seen_memberships.add(identity)
            row = {
                "competition_id": competition_id,
                "competition_name": competition_name,
                "season_id": season,
                "club_id": club_id,
                "club_name": club_name,
                "tm_id": tm_id,
                "worker_index": worker_index,
                "worker_count": worker_count,
                "player": normalized_player_payload(player, club_name),
            }
            batch.append(row)
            club_valid += 1
            valid_player_count += 1
            if len(batch) >= BATCH_SIZE:
                result = register_batch(url, key, batch)
                membership_count += int(result.get("memberships_upserted") or 0)
                print(
                    f"Saved batch: seen={result.get('players_seen')}, "
                    f"new IDs={result.get('new_players_added')}, "
                    f"memberships={result.get('memberships_upserted')}",
                    flush=True,
                )
                batch.clear()
        if club_valid < 1:
            raise RuntimeError(f"{club_name} returned no valid numeric Transfermarkt player IDs.")
        if batch:
            result = register_batch(url, key, batch)
            membership_count += int(result.get("memberships_upserted") or 0)
            print(
                f"Saved {club_name}: memberships={result.get('memberships_upserted')}, "
                f"new IDs={result.get('new_players_added')}",
                flush=True,
            )
            batch.clear()
        completed_clubs += 1
        print(
            f"Completed {club_name}: valid_players={club_valid}; "
            f"clubs={completed_clubs}/{len(clubs)}",
            flush=True,
        )

    if batch:
        result = register_batch(url, key, batch)
        membership_count += int(result.get("memberships_upserted") or 0)
        batch.clear()

    print(
        f"LEAGUE_SEED_COMPLETE competition={competition_id} season={season} "
        f"worker={worker_index + 1}/{worker_count} "
        f"clubs={completed_clubs}/{len(assigned_clubs)} of_total={len(clubs)} "
        f"valid_player_memberships={valid_player_count} memberships_upserted={membership_count} "
        f"invalid_rows_skipped={invalid_player_count}",
        flush=True,
    )
    return valid_player_count


if __name__ == "__main__":
    try:
        count = seed_competition()
        print(f"SEED_SUCCESS players={count}", flush=True)
    except Exception as exc:
        print(f"SEED_FAILED: {str(exc)[:1200]}", file=sys.stderr, flush=True)
        raise
