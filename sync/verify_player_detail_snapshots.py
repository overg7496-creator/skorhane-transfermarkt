#!/usr/bin/env python3
"""Verify fresh Transfermarkt detail snapshots for one fixed worker or the full 14-league cohort."""

from __future__ import annotations

import argparse
import json
import os
import sys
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
CUTOFF = datetime(2026, 11, 26, 12, 0, tzinfo=timezone.utc)
BATCH_SIZE = 100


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
            f"&record_type=in.({','.join(REQUIRED_RECORD_TYPES)})"
            f"&fetched_at=gte.{quote(CUTOFF.isoformat(), safe=':+-')}"
            "&limit=1000"
        )
        request = Request(
            f"{base}/rest/v1/tm_source_records?{query}",
            headers={
                "apikey": key,
                "Authorization": f"Bearer {key}",
                "Accept": "application/json",
            },
        )
        try:
            with urlopen(request, timeout=60) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except (HTTPError, URLError, TimeoutError, OSError, json.JSONDecodeError) as exc:
            raise RuntimeError(f"Supabase kayıt kontrolü başarısız: {exc}") from exc
        if not isinstance(payload, list):
            raise RuntimeError("Supabase kayıt kontrolü liste yerine geçersiz yanıt verdi.")
        for row in payload:
            if not isinstance(row, dict):
                continue
            tm_id = str(row.get("external_id") or "")
            record_type = str(row.get("record_type") or "")
            stamp = str(row.get("fetched_at") or "")
            if tm_id not in chunk or record_type not in REQUIRED_RECORD_TYPES:
                continue
            try:
                parsed = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
                if parsed.tzinfo is None:
                    parsed = parsed.replace(tzinfo=timezone.utc)
            except ValueError:
                continue
            if parsed >= CUTOFF:
                fresh.add((tm_id, record_type))
    return fresh


def main() -> int:
    parser = argparse.ArgumentParser()
    scope = parser.add_mutually_exclusive_group(required=True)
    scope.add_argument("--worker-id")
    scope.add_argument("--all", action="store_true")
    args = parser.parse_args()

    manifest = load_manifest()
    ids = assigned_ids(manifest, args.worker_id, args.all)
    fresh = fetch_records(ids)

    missing: dict[str, list[str]] = {kind: [] for kind in REQUIRED_RECORD_TYPES}
    for tm_id in ids:
        for kind in REQUIRED_RECORD_TYPES:
            if (tm_id, kind) not in fresh:
                missing[kind].append(tm_id)

    print(f"Kontrol kapsamı: {len(ids):,} benzersiz oyuncu")
    print(f"Kaynak kayıtları son kontrol tarihi: {CUTOFF.isoformat()}")
    for kind in REQUIRED_RECORD_TYPES:
        done = len(ids) - len(missing[kind])
        print(f"{kind}: {done:,}/{len(ids):,} güncel kayıt")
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
