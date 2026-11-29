#!/usr/bin/env python3
"""Repair missing current player valuations from Transfermarkt's CEAPI chart.

This is deliberately separate from the felipeall/native profile workers: CEAPI's
market-value history is a distinct upstream source. Only the newest positive EUR
point is written; empty, zero, malformed or blocked responses remain missing.
"""
from __future__ import annotations

import json
import os
import random
import re
import sys
import time
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

BASE_URL = os.environ.get("SUPABASE_URL", "").rstrip("/")
SERVICE_KEY = os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "")
CEAPI_BASE = os.environ.get("TM_CEAPI_BASE", "https://www.transfermarkt.com").rstrip("/")
WORKER_COUNT = 20
USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
)


def parse_eur(value: Any) -> int | None:
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float)):
        amount = int(value)
        return amount if amount > 0 else None
    text = str(value).strip().replace("€", "").replace("EUR", "").replace("\u00a0", "").replace(" ", "")
    if not text:
        return None
    # CEAPI chart y-values are euro integers; accept decimal strings too.
    text = text.replace(",", "")
    if not re.fullmatch(r"\d+(?:\.\d+)?", text):
        return None
    amount = int(float(text))
    return amount if amount > 0 else None


def parse_point_date(point: dict[str, Any]) -> datetime | None:
    stamp = point.get("x")
    if isinstance(stamp, (int, float)) and stamp > 0:
        seconds = float(stamp) / (1000 if stamp > 10_000_000_000 else 1)
        try:
            return datetime.fromtimestamp(seconds, tz=timezone.utc)
        except (OverflowError, OSError, ValueError):
            pass
    for key in ("datum_mw", "date", "dateISO", "valuationDate"):
        raw = point.get(key)
        if not raw:
            continue
        text = str(raw).strip()
        for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%m/%d/%Y", "%b %d, %Y", "%d.%m.%Y"):
            try:
                return datetime.strptime(text, fmt).replace(tzinfo=timezone.utc)
            except ValueError:
                continue
        try:
            parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
            return parsed.replace(tzinfo=timezone.utc) if parsed.tzinfo is None else parsed.astimezone(timezone.utc)
        except ValueError:
            continue
    return None


def extract_chart_rows(payload: Any) -> list[dict[str, Any]]:
    if isinstance(payload, list):
        return [row for row in payload if isinstance(row, dict)]
    if not isinstance(payload, dict):
        return []
    for key in ("list", "data", "marketValueDevelopment", "market_value_history", "history", "values"):
        candidate = payload.get(key)
        if isinstance(candidate, list):
            return [row for row in candidate if isinstance(row, dict)]
        if isinstance(candidate, dict):
            for nested in ("list", "data", "items", "values"):
                rows = candidate.get(nested)
                if isinstance(rows, list):
                    return [row for row in rows if isinstance(row, dict)]
    return []


def newest_positive_valuation(payload: Any) -> dict[str, Any] | None:
    rows = extract_chart_rows(payload)
    points: list[tuple[datetime, int, dict[str, Any]]] = []
    for row in rows:
        amount = parse_eur(row.get("y", row.get("value", row.get("marketValue"))))
        if amount is None:
            continue
        point_date = parse_point_date(row)
        if point_date is None:
            continue
        points.append((point_date, amount, row))
    if not points:
        return None
    point_date, amount, row = max(points, key=lambda item: item[0])
    display = row.get("mw") or row.get("displayValue") or row.get("formattedValue")
    return {
        "eur": amount,
        "text": str(display).strip() if display else f"€{amount:,}",
        "date": point_date.date().isoformat(),
        "raw": row,
    }


def http_json(url: str, *, method: str = "GET", body: dict[str, Any] | None = None,
              retries: int = 2) -> Any:
    headers = {
        "Accept": "application/json, text/plain, */*",
        "User-Agent": USER_AGENT,
        "Origin": "https://www.transfermarkt.com",
        "Referer": "https://www.transfermarkt.com/",
        "Accept-Language": "en-US,en;q=0.9",
    }
    data = json.dumps(body, ensure_ascii=False).encode("utf-8") if body is not None else None
    if data is not None:
        headers["Content-Type"] = "application/json"
    last_error: Exception | None = None
    for attempt in range(retries + 1):
        try:
            req = Request(url, data=data, headers=headers, method=method)
            with urlopen(req, timeout=30) as response:
                raw = response.read()
                if not raw:
                    raise RuntimeError(f"Boş HTTP yanıtı: {url}")
                try:
                    return json.loads(raw.decode("utf-8"))
                except json.JSONDecodeError as exc:
                    excerpt = raw[:250].decode("utf-8", errors="replace")
                    raise RuntimeError(f"JSON olmayan yanıt (HTTP {response.status}): {excerpt}") from exc
        except HTTPError as exc:
            details = exc.read(500).decode("utf-8", errors="replace")
            last_error = RuntimeError(f"HTTP {exc.code}: {details or exc.reason}")
            if exc.code not in (408, 425, 429, 500, 502, 503, 504) or attempt >= retries:
                raise last_error from exc
            retry_after = exc.headers.get("Retry-After") if exc.headers else None
            try:
                wait = float(retry_after)
            except (TypeError, ValueError):
                wait = 3 * (2 ** attempt)
            time.sleep(wait + random.uniform(0.5, 1.5))
        except (TimeoutError, URLError, OSError) as exc:
            last_error = exc
            if attempt >= retries:
                raise
            time.sleep(2 * (2 ** attempt) + random.uniform(0.5, 1.5))
    raise RuntimeError(str(last_error or "Bilinmeyen HTTP hatası"))


def db_request(path: str, *, method: str = "GET", body: dict[str, Any] | None = None) -> Any:
    if not BASE_URL or not SERVICE_KEY:
        raise RuntimeError("SUPABASE_URL ve SUPABASE_SERVICE_ROLE_KEY gerekli.")
    headers = {
        "apikey": SERVICE_KEY,
        "Authorization": f"Bearer {SERVICE_KEY}",
        "Accept": "application/json",
        "Content-Type": "application/json",
    }
    if method == "POST":
        headers["Prefer"] = "return=minimal"
    data = json.dumps(body, ensure_ascii=False).encode("utf-8") if body is not None else None
    req = Request(f"{BASE_URL}/rest/v1/{path}", data=data, headers=headers, method=method)
    with urlopen(req, timeout=45) as response:
        raw = response.read()
        if not raw:
            return None
        return json.loads(raw.decode("utf-8")) if "application/json" in response.headers.get("Content-Type", "") else raw.decode("utf-8", errors="replace")


def load_candidates() -> list[dict[str, Any]]:
    rows = db_request(
        "tm_detail_missing_field_candidates_by_team_worker"
        "?select=tm_id,name,needs_market_value"
        "&needs_market_value=eq.true&order=tm_id.asc&limit=1000"
    )
    if not isinstance(rows, list):
        raise RuntimeError("Eksik piyasa değeri aday listesi okunamadı.")
    unique: dict[str, dict[str, Any]] = {}
    for row in rows:
        tm_id = str(row.get("tm_id") or "").strip()
        if re.fullmatch(r"\d+", tm_id):
            unique[tm_id] = row
    return list(unique.values())


def fetch_chart(tm_id: str) -> Any:
    url = f"{CEAPI_BASE}/ceapi/marketValueDevelopment/graph/{quote(tm_id)}"
    time.sleep(random.uniform(1.4, 2.0))
    return http_json(url)


def save_valuation(tm_id: str, valuation: dict[str, Any]) -> None:
    payload = {
        "current_market_value_eur": valuation["eur"],
        "current_market_value_text": valuation["text"],
        "current_market_value_date": valuation["date"],
        "current_market_value_observed_at": datetime.now(timezone.utc).isoformat(),
        "market_value_payload": {
            "provider": "Transfermarkt CEAPI marketValueDevelopment",
            "player_id": tm_id,
            "latest": valuation["raw"],
        },
    }
    db_request("rpc/tm_upsert_player", method="POST", body={
        "p_tm_id": tm_id,
        "p_source": "transfermarkt_ceapi",
        "p_player": payload,
    })


def run_preflight() -> None:
    # A known first-team candidate must return a non-empty chart before workers fan out.
    test_id = os.environ.get("TM_CEAPI_PREFLIGHT_PLAYER_ID", "533354")
    payload = fetch_chart(test_id)
    rows = extract_chart_rows(payload)
    if not rows:
        raise RuntimeError(
            f"CEAPI ön kontrol başarısız: oyuncu {test_id} için grafik satırı dönmedi; "
            "20 işçi başlatılmadı."
        )
    latest = newest_positive_valuation(payload)
    if latest is None:
        raise RuntimeError(
            f"CEAPI erişilebilir ancak oyuncu {test_id} için tarihli pozitif değer bulunamadı; "
            "20 işçi başlatılmadı."
        )
    print(
        f"CEAPI ön kontrol başarılı: oyuncu={test_id}, "
        f"son değer={latest['text']}, tarih={latest['date']}, satır={len(rows)}",
        flush=True,
    )


def run_worker(worker_index: int) -> None:
    if not 0 <= worker_index < WORKER_COUNT:
        raise ValueError(f"WORKER_INDEX 0-19 arasında olmalı: {worker_index}")
    candidates = load_candidates()
    assigned = [
        row for row in candidates
        if int(row["tm_id"]) % WORKER_COUNT == worker_index
    ]
    print(
        f"CEAPI worker {worker_index + 1:02d}/{WORKER_COUNT}: "
        f"toplam aday={len(candidates)}, bu işçiye atanmış={len(assigned)}",
        flush=True,
    )
    repaired = 0
    no_data = 0
    errors = 0
    for index, player in enumerate(assigned, 1):
        tm_id = str(player["tm_id"])
        name = str(player.get("name") or tm_id)
        try:
            chart = fetch_chart(tm_id)
            valuation = newest_positive_valuation(chart)
            if valuation is None:
                no_data += 1
                print(f"DEĞER YOK | {name} | {tm_id}", flush=True)
                continue
            save_valuation(tm_id, valuation)
            repaired += 1
            print(
                f"GÜNCELLENDİ | {name} | {valuation['text']} | "
                f"{valuation['date']} | {tm_id}",
                flush=True,
            )
        except Exception as exc:
            errors += 1
            print(f"HATA | {name} | {tm_id} | {str(exc)[:500]}", flush=True)
    print(
        f"WORKER SONUÇ | {worker_index + 1:02d} | "
        f"onarıldı={repaired} | değer-yok={no_data} | hata={errors}",
        flush=True,
    )
    if errors:
        raise SystemExit(1)


def main() -> None:
    if len(sys.argv) < 2:
        raise SystemExit("Kullanım: repair_missing_market_values.py preflight|worker <0-19>")
    mode = sys.argv[1]
    if mode == "preflight":
        run_preflight()
    elif mode == "worker" and len(sys.argv) == 3:
        run_worker(int(sys.argv[2]))
    else:
        raise SystemExit("Geçersiz komut.")


if __name__ == "__main__":
    main()
