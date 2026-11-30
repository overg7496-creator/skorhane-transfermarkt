#!/usr/bin/env python3
"""Verify fresh Transfermarkt detail snapshots for one fixed worker or the full 14-league cohort."""

from __future__ import annotations

import argparse
import json
import os
import random
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

MANIFEST_PATH = Path(__file__).resolve().parents[1] / "config" / "14-league-player-detail-workers.json"
REQUIRED_RECORD_TYPES = (
    "player_market_values",
    "player_transfers",
    "player_stats",
    "player_injuries",
)
PROFILE_RECORD_TYPE = "player_profile"
CUTOFF = datetime(2026, 11, 26, 12, 0, tzinfo=timezone.utc)
BATCH_SIZE = 100
VERIFY_PAGE_SIZE = 1000
HTTP_TIMEOUT = int(os.environ.get("SUPABASE_HTTP_TIMEOUT_SECONDS", "120"))
HTTP_ATTEMPTS = max(1, int(os.environ.get("SUPABASE_HTTP_MAX_ATTEMPTS", "8")))


def supabase_headers(key: str, extra: dict[str, str] | None = None) -> dict[str, str]:
    headers = {"apikey": key}
    # New sb_secret_ API keys are not JWTs and must not be sent as Bearer tokens.
    if not key.startswith("sb_secret_"):
        headers["Authorization"] = f"Bearer {key}"
    if extra:
        headers.update(extra)
    return headers


def fetch_json_with_retry(request: Request, *, operation: str) -> list[dict]:
    """Retry transient Supabase/PostgREST overload with bounded exponential backoff."""
    transient_statuses = {408, 425, 429, 500, 502, 503, 504, 520, 522, 523, 524}
    last_error: Exception | None = None
    for attempt in range(HTTP_ATTEMPTS):
        retry_after_seconds = 0.0
        try:
            with urlopen(request, timeout=HTTP_TIMEOUT) as response:
                payload = json.loads(response.read().decode("utf-8"))
            if not isinstance(payload, list):
                raise RuntimeError(f"{operation}: Supabase yanıtı liste değil.")
            return payload
        except HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")[:1000]
            last_error = RuntimeError(f"HTTP {exc.code}: {detail or exc.reason}")
            if exc.code not in transient_statuses:
                raise RuntimeError(f"{operation}: {last_error}") from exc
            try:
                retry_after_seconds = max(retry_after_seconds, float(exc.headers.get("Retry-After") or 0))
            except (TypeError, ValueError):
                pass
            try:
                error_payload = json.loads(detail)
                if isinstance(error_payload, dict):
                    retry_after_seconds = max(retry_after_seconds, float(error_payload.get("retry_after") or 0))
            except (TypeError, ValueError, json.JSONDecodeError):
                pass
        except (URLError, TimeoutError, OSError, json.JSONDecodeError) as exc:
            last_error = exc
        if attempt + 1 < HTTP_ATTEMPTS:
            backoff = min(45, 3 * (2 ** attempt))
            wait = min(180, max(backoff, retry_after_seconds)) + random.uniform(1.0, 4.0)
            print(
                f"{operation}: geçici Supabase hatası; "
                f"{attempt + 1}/{HTTP_ATTEMPTS} denemesi, {wait:.1f} sn bekleniyor: {last_error}",
                flush=True,
            )
            time.sleep(wait)
    raise RuntimeError(f"{operation}: {HTTP_ATTEMPTS} denemede başarısız: {last_error}") from last_error


def load_manifest() -> dict:
    try:
        data = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"İşçi manifesti okunamadı: {exc}") from exc
    if not isinstance(data, dict) or not isinstance(data.get("workers"), list):
        raise RuntimeError("İşçi manifestinin biçimi geçersiz.")
    return data


def assigned_ids(manifest: dict, worker_id: str | None, verify_all: bool) -> list[str]:
    workers = manifest["workers"]
    if verify_all:
        selected = workers
    else:
        selected = [item for item in workers if item.get("worker_id") == worker_id]
        if len(selected) != 1:
            raise RuntimeError(f"İşçi manifestinde {worker_id!r} tekil olarak bulunamadı.")
    ids: list[str] = []
    for worker in selected:
        ids.extend(str(value) for value in worker.get("player_ids", []))
    if not ids or len(ids) != len(set(ids)):
        raise RuntimeError("Kontrol kapsamındaki oyuncu listesi boş veya yinelenen ID içeriyor.")
    if any(not value.isdigit() for value in ids):
        raise RuntimeError("Kontrol kapsamındaki oyuncu ID'leri sayısal değil.")
    return ids


def fetch_current_values(player_ids: list[str]) -> set[str]:
    base = os.environ.get("SUPABASE_URL", "").strip().rstrip("/")
    key = os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "").strip()
    if not base or not key:
        raise RuntimeError("SUPABASE_URL ve SUPABASE_SERVICE_ROLE_KEY tanımlı olmalı.")
    present: set[str] = set()
    for offset in range(0, len(player_ids), BATCH_SIZE):
        chunk = player_ids[offset : offset + BATCH_SIZE]
        query = f"select=tm_id,current_market_value_eur&tm_id=in.({','.join(chunk)})&limit=1000"
        request = Request(
            f"{base}/rest/v1/tm_players?{query}",
            headers=supabase_headers(key, {"Accept": "application/json"}),
        )
        payload = fetch_json_with_retry(request, operation="Güncel piyasa değeri kontrolü")
        for row in payload:
            if not isinstance(row, dict):
                continue
            tm_id = str(row.get("tm_id") or "")
            try:
                value = float(row.get("current_market_value_eur") or 0)
            except (TypeError, ValueError):
                value = 0
            if tm_id in chunk and value > 0:
                present.add(tm_id)
    return present


def fetch_records(player_ids: list[str]) -> set[tuple[str, str]]:
    base = os.environ.get("SUPABASE_URL", "").strip().rstrip("/")
    key = os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "").strip()
    if not base or not key:
        raise RuntimeError("SUPABASE_URL ve SUPABASE_SERVICE_ROLE_KEY tanımlı olmalı.")

    fresh: set[tuple[str, str]] = set()
    for offset in range(0, len(player_ids), BATCH_SIZE):
        chunk = player_ids[offset : offset + BATCH_SIZE]
        query = (
            "select=external_id,record_type,fetched_at"
            "&source=eq.felipeall"
            f"&external_id=in.({','.join(chunk)})"
            f"&record_type=in.({','.join((*REQUIRED_RECORD_TYPES, PROFILE_RECORD_TYPE))})"
            f"&fetched_at=gte.{quote(CUTOFF.isoformat(), safe=':-T')}"
            f"&limit={VERIFY_PAGE_SIZE}"
            "&order=external_id.asc,record_type.asc"
        )
        base_url = f"{base}/rest/v1/tm_source_records?{query}"
        page_offset = 0
        while True:
            request = Request(
                base_url,
                headers=supabase_headers(key, {
                    "Accept": "application/json",
                    "Range-Unit": "items",
                    "Range": f"{page_offset}-{page_offset + VERIFY_PAGE_SIZE - 1}",
                }),
            )
            payload = fetch_json_with_retry(request, operation="Supabase kayıt kontrolü")
            for row in payload:
                if not isinstance(row, dict):
                    continue
                tm_id = str(row.get("external_id") or "")
                record_type = str(row.get("record_type") or "")
                stamp = str(row.get("fetched_at") or "")
                if tm_id not in chunk or record_type not in (*REQUIRED_RECORD_TYPES, PROFILE_RECORD_TYPE):
                    continue
                try:
                    parsed = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
                    if parsed.tzinfo is None:
                        parsed = parsed.replace(tzinfo=timezone.utc)
                except ValueError:
                    continue
                if parsed >= CUTOFF:
                    fresh.add((tm_id, record_type))
            if len(payload) < VERIFY_PAGE_SIZE:
                break
            page_offset += VERIFY_PAGE_SIZE
    return fresh


def main() -> int:
    parser = argparse.ArgumentParser()
    scope = parser.add_mutually_exclusive_group(required=True)
    scope.add_argument("--worker-id")
    scope.add_argument("--all", action="store_true")
    args = parser.parse_args()

    manifest = load_manifest()
    ids = assigned_ids(manifest, args.worker_id, args.all)
    current_values = fetch_current_values(ids)
    fresh = fetch_records(ids)
    profile_required_ids = set(ids) - current_values

    missing: dict[str, list[str]] = {kind: [] for kind in (*REQUIRED_RECORD_TYPES, PROFILE_RECORD_TYPE)}
    for tm_id in ids:
        for kind in REQUIRED_RECORD_TYPES:
            if (tm_id, kind) not in fresh:
                missing[kind].append(tm_id)
        if tm_id in profile_required_ids and (tm_id, PROFILE_RECORD_TYPE) not in fresh:
            missing[PROFILE_RECORD_TYPE].append(tm_id)

    print(f"Kontrol kapsamı: {len(ids):,} benzersiz oyuncu")
    print(f"Kaynak kayıtları son kontrol tarihi: {CUTOFF.isoformat()}")
    for kind in REQUIRED_RECORD_TYPES:
        done = len(ids) - len(missing[kind])
        print(f"{kind}: {done:,}/{len(ids):,} güncel kayıt")
    profiles_done = len(profile_required_ids) - len(missing[PROFILE_RECORD_TYPE])
    print(
        f"Güncel piyasa değeri olmayan oyuncularda profil kaynağı: "
        f"{profiles_done:,}/{len(profile_required_ids):,} güncel kayıt"
    )
    print(f"Güncel piyasa değeri bulunan oyuncu: {len(current_values):,}/{len(ids):,}")
    unresolved = sum(len(values) for values in missing.values())
    if unresolved:
        print(f"EKSİK KAYIT TOPLAMI: {unresolved:,}")
        for kind, values in missing.items():
            if values:
                print(f"{kind} eksik ilk 30 ID: {', '.join(values[:30])}")
        return 1
    print("DÖRT BÖLÜMÜN TAMAMI VERİTABANINDA GÜNCEL KAYITLA DOĞRULANDI.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"Doğrulama hatası: {exc}", file=sys.stderr)
        raise SystemExit(2)
