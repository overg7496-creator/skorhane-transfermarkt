#!/usr/bin/env python3
"""Verify the exact legacy/new player-ID intersection before profile-store writes."""

from __future__ import annotations

import json
import os
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlparse
from urllib.request import Request, urlopen

LEGACY_REF = "cbsspqhjkpvzceokjdhp"
PROFILE_STORE_REF = "olhrzxtwpxdwsnifpnlu"
PAGE_SIZE = 1000
TIMEOUT = int(os.getenv("SUPABASE_HTTP_TIMEOUT_SECONDS", "30"))
MAX_ATTEMPTS = max(1, int(os.getenv("SUPABASE_HTTP_MAX_ATTEMPTS", "4")))


def headers(key: str, *, content_type: bool = False) -> dict[str, str]:
    if not key:
        raise RuntimeError("A Supabase service-role key is missing.")
    result = {"apikey": key, "Accept": "application/json"}
    if not key.startswith("sb_secret_"):
        result["Authorization"] = "Bearer " + key
    if content_type:
        result["Content-Type"] = "application/json"
    return result


def request_json(url: str, key: str, *, method: str = "GET", body: bytes | None = None):
    last_error: Exception | None = None
    for attempt in range(MAX_ATTEMPTS):
        request = Request(
            url,
            data=body,
            method=method,
            headers=headers(key, content_type=body is not None),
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
        if attempt + 1 < MAX_ATTEMPTS:
            delay = min(20, 2 ** (attempt + 1))
            print(f"Supabase request retry {attempt + 1}/{MAX_ATTEMPTS} in {delay}s: {last_error}", flush=True)
            time.sleep(delay)
    raise RuntimeError(f"Supabase request failed after {MAX_ATTEMPTS} attempts: {last_error}") from last_error


def project_ref(url: str) -> str:
    host = (urlparse(url).hostname or "").lower()
    suffix = ".supabase.co"
    return host[:-len(suffix)] if host.endswith(suffix) else ""


def read_player_ids(base_url: str, key: str, label: str) -> set[str]:
    if not base_url or not key:
        raise RuntimeError(f"{label}: URL or service-role key is missing.")
    ids: set[str] = set()
    offset = 0
    while True:
        query = urlencode({
            "select": "tm_id",
            "order": "tm_id.asc",
            "limit": str(PAGE_SIZE),
            "offset": str(offset),
        })
        rows = request_json(
            base_url.rstrip("/") + "/rest/v1/tm_players?" + query,
            key,
        )
        if not isinstance(rows, list):
            raise RuntimeError(f"{label}: tm_players returned a non-array response.")
        for row in rows:
            if not isinstance(row, dict):
                raise RuntimeError(f"{label}: malformed tm_players row.")
            tm_id = str(row.get("tm_id") or "").strip()
            if not tm_id.isdigit():
                raise RuntimeError(f"{label}: invalid tm_id value: {tm_id!r}")
            ids.add(tm_id)
        print(f"{label}: page offset={offset}, rows={len(rows)}, unique IDs={len(ids)}", flush=True)
        if len(rows) < PAGE_SIZE:
            break
        offset += len(rows)
    return ids


def parse_requested_player_ids(raw: str) -> set[str]:
    requested = {
        item.strip()
        for item in raw.replace(";", ",").replace(" ", ",").split(",")
        if item.strip()
    }
    if any(not item.isdigit() for item in requested):
        raise RuntimeError("PROFILE_SCOPE_PLAYER_IDS must contain only numeric Transfermarkt IDs.")
    return requested


def read_scope_ids(base_url: str, key: str) -> set[str]:
    """Read only the local scope allowlist and verify its project marker."""
    ids: set[str] = set()
    offset = 0
    while True:
        query = urlencode({
            "select": "tm_id,source_project_ref",
            "order": "tm_id.asc",
            "limit": str(PAGE_SIZE),
            "offset": str(offset),
        })
        rows = request_json(
            base_url.rstrip("/") + "/rest/v1/tm_verified_player_profile_scope?" + query,
            key,
        )
        if not isinstance(rows, list):
            raise RuntimeError("Local verified profile scope returned a non-array response.")
        for row in rows:
            if not isinstance(row, dict):
                raise RuntimeError("Local verified profile scope contains a malformed row.")
            tm_id = str(row.get("tm_id") or "").strip()
            if not tm_id.isdigit():
                raise RuntimeError(f"Local verified scope contains an invalid Transfermarkt ID: {tm_id!r}")
            if row.get("source_project_ref") != PROFILE_STORE_REF:
                raise RuntimeError("Local verified scope contains a different Supabase project marker.")
            ids.add(tm_id)
        if len(rows) < PAGE_SIZE:
            break
        offset += len(rows)
    return ids


def verify_local_scope() -> dict:
    """Verify the profile store against itself; never connect to legacy/core Supabase."""
    profile_url = os.getenv("SUPABASE_URL", "").rstrip("/")
    profile_key = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")
    if project_ref(profile_url) != PROFILE_STORE_REF:
        raise RuntimeError("SUPABASE_URL must point to the dedicated SkorHane-Free profile-store project.")
    if not profile_key:
        raise RuntimeError("Profile-store SUPABASE_SERVICE_ROLE_KEY is missing.")

    profile_ids = read_player_ids(profile_url, profile_key, "Local profile store")
    scope_ids = read_scope_ids(profile_url, profile_key)
    if not profile_ids or profile_ids != scope_ids:
        raise RuntimeError(
            "Local verified scope does not exactly match tm_players: "
            f"players={len(profile_ids)}, scope={len(scope_ids)}."
        )

    payload = json.dumps({"p_force_refresh": False}, separators=(",", ":")).encode("utf-8")
    result = request_json(
        profile_url + "/rest/v1/rpc/tm_sync_local_player_profile_scope",
        profile_key,
        method="POST",
        body=payload,
    )
    if not isinstance(result, dict) or result.get("verified") is not True:
        raise RuntimeError("Profile store did not confirm its local verified ID scope: " + repr(result))
    if int(result.get("scope_count") or 0) != len(profile_ids):
        raise RuntimeError(
            "Local scope count mismatch: "
            f"players={len(profile_ids)}, scope={result.get('scope_count')}"
        )

    summary = {
        "source": "same_profile_store",
        "profile_store_players": len(profile_ids),
        "verified_intersection": len(profile_ids),
        "scope_count": int(result.get("scope_count") or 0),
        "snapshots_ready_in_scope": int(result.get("snapshots_ready") or 0),
        "queued_in_scope": int(result.get("queued_in_scope") or 0),
        "queue_upserted": int(result.get("queue_upserted") or 0),
    }
    print("VERIFIED LOCAL PROFILE SCOPE: " + json.dumps(summary, ensure_ascii=False), flush=True)
    return summary


def verify_scope() -> dict:
    legacy_url = os.getenv("PROFILE_SCOPE_SOURCE_SUPABASE_URL", "").rstrip("/")
    legacy_key = os.getenv("PROFILE_SCOPE_SOURCE_SUPABASE_SERVICE_ROLE_KEY", "")
    profile_url = os.getenv("SUPABASE_URL", "").rstrip("/")
    profile_key = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")

    if project_ref(legacy_url) != LEGACY_REF:
        raise RuntimeError("PROFILE_SCOPE_SOURCE_SUPABASE_URL must point to the canonical legacy project.")
    if project_ref(profile_url) != PROFILE_STORE_REF:
        raise RuntimeError("SUPABASE_URL must point to the dedicated SkorHane-Free profile-store project.")
    if not profile_key:
        raise RuntimeError("Profile-store SUPABASE_SERVICE_ROLE_KEY is missing.")

    legacy_ids = read_player_ids(legacy_url, legacy_key, "Legacy canonical store")
    profile_ids = read_player_ids(profile_url, profile_key, "New profile store")
    full_intersection = legacy_ids & profile_ids
    requested_ids = parse_requested_player_ids(os.getenv("PROFILE_SCOPE_PLAYER_IDS", ""))
    if requested_ids:
        missing_legacy = sorted(requested_ids - legacy_ids, key=int)
        missing_profile = sorted(requested_ids - profile_ids, key=int)
        if missing_legacy or missing_profile:
            raise RuntimeError(
                "Requested single-player scope is not present in both databases; no scope changed: "
                f"missing_from_legacy={missing_legacy}, missing_from_profile_store={missing_profile}"
            )
        selected_ids = requested_ids
    else:
        selected_ids = full_intersection

    intersection = sorted(selected_ids & full_intersection, key=int)
    if not intersection:
        raise RuntimeError("Legacy/new ID intersection is empty; existing scope and queues were not changed.")

    payload = json.dumps({
        "p_tm_ids": intersection,
        "p_source_project_ref": LEGACY_REF,
    }, separators=(",", ":")).encode("utf-8")
    result = request_json(
        profile_url + "/rest/v1/rpc/tm_sync_verified_player_profile_scope",
        profile_key,
        method="POST",
        body=payload,
    )
    if not isinstance(result, dict) or result.get("verified") is not True:
        raise RuntimeError("Profile store did not confirm the verified ID scope: " + repr(result))
    expected = len(intersection)
    scope_count = int(result.get("scope_count") or 0)
    matching_count = int(result.get("matching_profile_store_player_rows") or 0)
    if scope_count != expected or matching_count != expected:
        raise RuntimeError(
            "Scope verification count mismatch; preload was not started: "
            f"intersection={expected}, scope={scope_count}, matching_profile_rows={matching_count}"
        )

    force_refresh = os.getenv("PROFILE_SCOPE_FORCE_REFRESH", "").strip().lower() in {"1", "true", "yes", "on"}
    force_refresh_result = None
    if force_refresh:
        force_refresh_result = request_json(
            profile_url + "/rest/v1/rpc/tm_enqueue_player_profile_snapshots",
            profile_key,
            method="POST",
            body=json.dumps({
                "p_tm_ids": intersection,
                "p_reason": "verified_scope_force_refresh",
            }, separators=(",", ":")).encode("utf-8"),
        )
        if not isinstance(force_refresh_result, dict):
            raise RuntimeError("Profile store did not confirm forced snapshot refresh queueing.")
        if int(force_refresh_result.get("rejected_unverified_or_missing") or 0) != 0:
            raise RuntimeError(
                "Some selected legacy player IDs were rejected by the profile scope: "
                + repr(force_refresh_result)
            )
        if int(force_refresh_result.get("requested") or 0) != expected:
            raise RuntimeError(
                "Forced refresh queue count differs from the verified scope: "
                + repr(force_refresh_result)
            )

    summary = {
        "legacy_players": len(legacy_ids),
        "profile_store_players": len(profile_ids),
        "verified_intersection": expected,
        "requested_player_ids": sorted(requested_ids, key=int),
        "force_refresh": force_refresh,
        "force_refresh_result": force_refresh_result,
        "scope_count": scope_count,
        "matching_profile_store_player_rows": matching_count,
        "snapshots_ready_in_scope": int(result.get("snapshots_ready_in_scope") or 0),
        "removed_unverified_queue_rows": int(result.get("removed_unverified_queue_rows") or 0),
        "newly_enqueued": int(result.get("newly_enqueued") or 0),
        "queued_in_scope": int(result.get("queued_in_scope") or 0),
    }
    print("VERIFIED PROFILE SCOPE: " + json.dumps(summary, ensure_ascii=False), flush=True)
    return summary


if __name__ == "__main__":
    verify_scope()
