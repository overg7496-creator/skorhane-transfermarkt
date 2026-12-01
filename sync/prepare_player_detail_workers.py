#!/usr/bin/env python3
"""Build three sequential worker matrices after excluding already-complete players."""
from __future__ import annotations

import json
import os
import random
import sys
import time
from collections import Counter
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

try:
    from .profile_store_guard import block_canonical_player_data_writes
except ImportError:  # Direct execution
    from profile_store_guard import block_canonical_player_data_writes

MANIFEST = Path(__file__).resolve().parents[1] / "config" / "14-league-player-detail-workers.json"
REQUIRED = {"player_market_values", "player_transfers", "player_stats", "player_injuries"}
PROFILE = "player_profile"
BATCH = 50  # Small indexed reads reduce PostgREST/DB pressure; five snapshot types stay below the page cap.
PAGE_SIZE = 1000
HTTP_TIMEOUT = int(os.environ.get("SUPABASE_HTTP_TIMEOUT_SECONDS", "120"))
ATTEMPTS = max(1, int(os.environ.get("SUPABASE_HTTP_MAX_ATTEMPTS", "8")))


def supabase_headers(key: str, extra: dict[str, str] | None = None) -> dict[str, str]:
    headers = {"apikey": key}
    # New sb_secret_ API keys are not JWTs and must not be sent as Bearer tokens.
    if not key.startswith("sb_secret_"):
        headers["Authorization"] = f"Bearer {key}"
    if extra:
        headers.update(extra)
    return headers


def fetch_rows(base: str, key: str, ids: list[str], cutoff: str) -> list[dict]:
    """Fetch every matching source row, not just PostgREST's first max_rows page."""
    query = (
        "select=external_id,record_type"
        "&source=eq.felipeall"
        f"&external_id=in.({','.join(ids)})"
        f"&record_type=in.({','.join(sorted(REQUIRED | {PROFILE}))})"
        f"&fetched_at=gte.{quote(cutoff, safe=':-T')}"
        f"&limit={PAGE_SIZE}"
        "&order=external_id.asc,record_type.asc"
    )
    base_url = f"{base}/rest/v1/tm_source_records?{query}"
    all_rows: list[dict] = []
    offset = 0
    while True:
        request = Request(
            base_url,
            headers=supabase_headers(key, {
                "Accept": "application/json",
                "Range-Unit": "items",
                "Range": f"{offset}-{offset + PAGE_SIZE - 1}",
            }),
        )
        last_error: Exception | None = None
        payload: list[dict] | None = None
        for attempt in range(ATTEMPTS):
            retry_after_seconds = 0.0
            try:
                with urlopen(request, timeout=HTTP_TIMEOUT) as response:
                    payload = json.loads(response.read().decode("utf-8"))
                if not isinstance(payload, list):
                    raise RuntimeError("Supabase snapshot yanıtı liste değil.")
                break
            except HTTPError as exc:
                detail = exc.read().decode("utf-8", errors="replace")[:1000]
                last_error = RuntimeError(f"HTTP {exc.code}: {detail or exc.reason}")
                if exc.code not in {408, 425, 429, 500, 502, 503, 504, 520, 522, 523, 524}:
                    raise last_error from exc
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
            if attempt + 1 < ATTEMPTS:
                backoff = min(45, 3 * (2 ** attempt))
                wait = min(180, max(backoff, retry_after_seconds)) + random.uniform(1, 4)
                print(f"Supabase ön kontrol geçici hata: {last_error}; {wait:.1f} sn bekleniyor", flush=True)
                time.sleep(wait)
        if payload is None:
            raise RuntimeError(f"Supabase ön kontrol {ATTEMPTS} denemede başarısız: {last_error}") from last_error
        all_rows.extend(payload)
        if len(payload) < PAGE_SIZE:
            return all_rows
        offset += PAGE_SIZE


def fetch_current_values(base: str, key: str, ids: list[str]) -> set[str]:
    """Return IDs with an actual positive current EUR value in tm_players."""
    present: set[str] = set()
    for offset in range(0, len(ids), BATCH):
        chunk = ids[offset:offset + BATCH]
        query = (
            "select=tm_id,current_market_value_eur"
            f"&tm_id=in.({','.join(chunk)})"
            f"&limit={PAGE_SIZE}"
        )
        request = Request(
            f"{base}/rest/v1/tm_players?{query}",
            headers=supabase_headers(key, {"Accept": "application/json"}),
        )
        last_error: Exception | None = None
        payload: list[dict] | None = None
        for attempt in range(ATTEMPTS):
            retry_after_seconds = 0.0
            try:
                with urlopen(request, timeout=HTTP_TIMEOUT) as response:
                    payload = json.loads(response.read().decode("utf-8"))
                if not isinstance(payload, list):
                    raise RuntimeError("Güncel piyasa değeri yanıtı liste değil.")
                break
            except HTTPError as exc:
                detail = exc.read().decode("utf-8", errors="replace")[:1000]
                last_error = RuntimeError(f"HTTP {exc.code}: {detail or exc.reason}")
                if exc.code not in {408, 425, 429, 500, 502, 503, 504, 520, 522, 523, 524}:
                    raise last_error from exc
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
            if attempt + 1 < ATTEMPTS:
                backoff = min(45, 3 * (2 ** attempt))
                wait = min(180, max(backoff, retry_after_seconds)) + random.uniform(1, 4)
                print(f"Güncel piyasa değeri ön kontrol geçici hata: {last_error}; {wait:.1f} sn bekleniyor", flush=True)
                time.sleep(wait)
        if payload is None:
            raise RuntimeError(f"Güncel piyasa değeri ön kontrolü {ATTEMPTS} denemede başarısız: {last_error}") from last_error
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


def main() -> int:
    base = os.environ.get("SUPABASE_URL", "").rstrip("/")
    key = os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "")
    if not base or not key:
        raise RuntimeError("Supabase secrets eksik.")
    block_canonical_player_data_writes(base, "Player detail worker planning")
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    workers = manifest.get("workers")
    if not isinstance(workers, list) or len(workers) != 80:
        raise RuntimeError("Manifest tam olarak 80 işçi içermeli.")
    scope = manifest.get("scope") or {}
    cutoff = manifest.get("refresh_cutoff") or "2026-11-26T12:00:00Z"

    player_owner: dict[str, str] = {}
    team_owner: dict[str, str] = {}
    phases: dict[int, list[dict]] = {1: [], 2: [], 3: [], 4: []}
    league_workers = Counter()
    for worker in workers:
        wid = str(worker.get("worker_id") or "")
        phase = int(worker.get("phase") or 0)
        if phase not in phases:
            raise RuntimeError(f"Geçersiz dalga: {phase}")
        ids = [str(x) for x in worker.get("player_ids") or []]
        teams = worker.get("teams") or []
        if len(ids) != len(set(ids)):
            raise RuntimeError(f"{wid}: oyuncu listesinde yinelenen ID.")
        if any(not x.isdigit() for x in ids):
            raise RuntimeError(f"{wid}: sayısal olmayan oyuncu ID.")
        for pid in ids:
            if pid in player_owner:
                raise RuntimeError(f"Oyuncu {pid} iki işçiye atanmış.")
            player_owner[pid] = wid
        for team in teams:
            team_key = f"{worker['competition_id']}:{team['club_id']}"
            if team_key in team_owner:
                raise RuntimeError(f"Takım {team_key} iki işçiye atanmış.")
            team_owner[team_key] = wid
        phases[phase].append(worker)
        league_workers[worker["competition_id"]] += 1

    if any(len(phases[p]) != 20 for p in (1, 2, 3, 4)):
        raise RuntimeError("Her dalgada tam 20 işçi olmalı; toplam dört dalga gerekir.")
    if len(player_owner) != int(scope.get("unique_players") or -1):
        raise RuntimeError("Manifest oyuncu sayısı scope ile uyuşmuyor.")
    if len(team_owner) != int(scope.get("teams") or -1):
        raise RuntimeError("Manifest takım sayısı scope ile uyuşmuyor.")
    if len(league_workers) != 14:
        raise RuntimeError("Manifest 14 lig içermiyor.")

    all_ids = sorted(player_owner, key=int)
    fresh_types: dict[str, set[str]] = {}
    for offset in range(0, len(all_ids), BATCH):
        chunk = all_ids[offset:offset + BATCH]
        for row in fetch_rows(base, key, chunk, cutoff):
            pid = str(row.get("external_id") or "")
            kind = str(row.get("record_type") or "")
            if pid in player_owner and kind in (REQUIRED | {PROFILE}):
                fresh_types.setdefault(pid, set()).add(kind)

    positive_market_value_ids = fetch_current_values(base, key, all_ids)
    completed = {
        pid for pid, kinds in fresh_types.items()
        if REQUIRED.issubset(kinds)
        and (pid in positive_market_value_ids or PROFILE in kinds)
    }
    remaining_by_worker: dict[str, list[str]] = {}
    for worker in workers:
        wid = worker["worker_id"]
        remaining_by_worker[wid] = [pid for pid in worker["player_ids"] if pid not in completed]

    remaining_all = [pid for ids in remaining_by_worker.values() for pid in ids]
    if len(remaining_all) != len(set(remaining_all)):
        raise RuntimeError("Filtre sonrası oyuncu ataması çakışıyor.")

    outputs = {}
    lines = [
        "## 80 işçi / 4 dalga — yalnızca eksik oyuncular",
        "",
        f"- 14 lig / {len(team_owner):,} tekil takım",
        f"- İlk manifest oyuncusu: {len(player_owner):,}",
        f"- Pozitif piyasa değeri bulunan: {len(positive_market_value_ids):,}",
        f"- Önceden tamamlanmış ve atlanan: {len(completed):,}",
        f"- Bu çalışmada kalan: {len(remaining_all):,}",
        "- Her takım yalnızca tek işçiye bağlı; tamamlanan dört bölüm tekrar istenmeyecek.",
        "",
        "| Dalga | İşçi | Kalan oyuncu | Takım |",
        "|---|---:|---:|---:|",
    ]
    for phase in (1, 2, 3, 4):
        entries = []
        phase_players = 0
        phase_teams = 0
        for worker in phases[phase]:
            ids = remaining_by_worker[worker["worker_id"]]
            teams = worker.get("teams") or []
            phase_players += len(ids)
            phase_teams += len(teams)
            summary = " ; ".join(f"{t['club_name']} ({t['player_count']})" for t in teams)
            entries.append({
                "worker_id": worker["worker_id"],
                "phase": phase,
                "competition_id": worker["competition_id"],
                "competition_name": worker["competition_name"],
                "team_summary": summary,
                "player_ids": ",".join(ids),
                "player_count": len(ids),
                "team_count": len(teams),
            })
        outputs[f"phase{phase}"] = {"include": entries}
        lines.append(f"| {phase} | {len(entries)} | {phase_players:,} | {phase_teams} |")

    lines.extend(["", "### Lig başına işçi", ""])
    for league, count in sorted(league_workers.items()):
        lines.append(f"- {league}: {count} işçi")
    summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary_path:
        Path(summary_path).write_text("\n".join(lines) + "\n", encoding="utf-8")
    output_path = os.environ["GITHUB_OUTPUT"]
    with open(output_path, "a", encoding="utf-8") as handle:
        for name, value in outputs.items():
            handle.write(f"{name}={json.dumps(value, separators=(',', ':'))}\n")
    print(
        f"Doğrulandı: 80 işçi / 4x20 dalga / 14 lig / {len(team_owner)} tekil takım; "
        f"{len(completed)} tamamlanmış oyuncu atlandı; {len(remaining_all)} oyuncu kaldı."
    )
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"İşçi matrisi hazırlanamadı: {exc}", file=sys.stderr)
        raise SystemExit(1)
