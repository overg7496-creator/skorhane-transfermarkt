#!/usr/bin/env python3
"""Import current Transfermarkt club squads through the local felipeall API.

The worker stores only normalized player fields in Supabase. Each competition
keeps a small per-day checkpoint, so a failed run resumes at the first club
that was not fully written. It never deletes players or replaces useful fields
with values missing from an upstream response.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import logging
import os
import random
import re
import sys
import time
import unicodedata
from html.parser import HTMLParser
from pathlib import Path
from datetime import datetime, timezone
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen
from typing import Any

try:
    from .profile_store_guard import block_roster_import_into_profile_store
except ImportError:  # Direct execution: python sync/sync_squads_and_clubs.py
    from profile_store_guard import block_roster_import_into_profile_store

LOG = logging.getLogger("skorhane.squads")
LOG.setLevel(logging.INFO)
_handler = logging.StreamHandler(sys.stdout)
_handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
if not LOG.handlers:
    LOG.addHandler(_handler)

SUPABASE_URL = os.getenv("SUPABASE_URL", "").rstrip("/")
SUPABASE_SERVICE_ROLE_KEY = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")
FELIPE_API_BASE = os.getenv("FELIPE_API_BASE", "http://127.0.0.1:8000").rstrip("/")
TM_LEAGUES = [x.strip().upper() for x in os.getenv(
    "TM_LEAGUES", "TR1,TR2,TR3A,TR3B,TR4A,TR4B,TR4C,GB1,ES1,L1,IT1,FR1"
).split(",") if x.strip()]
TM_SEASON = os.getenv("TM_SEASON", "2026").strip()
TM_SEASONS = list(dict.fromkeys(x.strip() for x in os.getenv("TM_SEASONS", TM_SEASON).split(",") if x.strip()))
TM_CURRENT_SEASON = os.getenv("TM_CURRENT_SEASON", "").strip()
TM_CONTINUE_COUNT = int(os.getenv("TM_CONTINUE_COUNT", "0"))
TM_WORKER_INDEX = int(os.getenv("TM_WORKER_INDEX", "0"))
TM_WORKER_COUNT = int(os.getenv("TM_WORKER_COUNT", "1"))
TM_ONLY_CLUB_IDS = {
    item.strip() for item in os.getenv("TM_ONLY_CLUB_IDS", "").split(",") if item.strip()
}
TM_TEAMS_ONLY = os.getenv("TM_TEAMS_ONLY", "0").strip().lower() in {"1", "true", "yes"}
SQUAD_AUTO_CONTINUE = os.getenv("SQUAD_AUTO_CONTINUE", "1").strip().lower() in {"1", "true", "yes"}
DELAY_MIN = float(os.getenv("REQUEST_DELAY_MIN_SECONDS", "1.5"))
DELAY_MAX = float(os.getenv("REQUEST_DELAY_MAX_SECONDS", "3.0"))
HTTP_TIMEOUT = int(os.getenv("HTTP_TIMEOUT_SECONDS", "45"))
MAX_RETRIES = int(os.getenv("HTTP_MAX_RETRIES", "3"))
EMPTY_SQUAD_RETRIES = int(os.getenv("EMPTY_SQUAD_RETRIES", "2"))
SQUAD_SYNC_MAX_RUNTIME_SECONDS = int(os.getenv("SQUAD_SYNC_MAX_RUNTIME_SECONDS", "20400"))


def valid_tm_club_ids(club_ids: set[str]) -> bool:
    """Accept only non-empty ASCII decimal Transfermarkt club identifiers."""
    return all(bool(club_id) and club_id.isascii() and club_id.isdigit() for club_id in club_ids)


def require_config() -> None:
    block_roster_import_into_profile_store(SUPABASE_URL)
    if not SUPABASE_URL or not SUPABASE_SERVICE_ROLE_KEY:
        raise RuntimeError("SUPABASE_URL ve SUPABASE_SERVICE_ROLE_KEY GitHub Secrets içinde tanımlanmalı.")
    if not FELIPE_API_BASE:
        raise RuntimeError("FELIPE_API_BASE tanımlı değil.")
    if not TM_LEAGUES:
        raise RuntimeError("TM_LEAGUES boş.")
    if not TM_SEASONS or any(not re.fullmatch(r"(?:19|20)\d{2}", season) for season in TM_SEASONS):
        raise RuntimeError("TM_SEASONS en az bir geçerli sezon başlangıç yılı içermeli (örn. 2026,2025,2024).")
    if TM_CURRENT_SEASON and not re.fullmatch(r"(?:19|20)\d{2}", TM_CURRENT_SEASON):
        raise RuntimeError("TM_CURRENT_SEASON geçerli bir sezon başlangıç yılı olmalı (örn. 2026).")
    if TM_CONTINUE_COUNT < 0 or TM_CONTINUE_COUNT > 20:
        raise RuntimeError("TM_CONTINUE_COUNT 0-20 arasında olmalı.")
    if TM_WORKER_COUNT < 1 or TM_WORKER_INDEX < 0 or TM_WORKER_INDEX >= TM_WORKER_COUNT:
        raise RuntimeError("TM_WORKER_INDEX / TM_WORKER_COUNT geçersiz; worker index 0 tabanlı olmalı.")
    if not valid_tm_club_ids(TM_ONLY_CLUB_IDS):
        raise RuntimeError("TM_ONLY_CLUB_IDS yalnızca sayısal Transfermarkt kulüp ID'leri içermeli.")
    if TM_ONLY_CLUB_IDS and TM_TEAMS_ONLY:
        raise RuntimeError("TM_ONLY_CLUB_IDS yalnızca kadro aktarımında kullanılabilir.")
    if DELAY_MIN < 0 or DELAY_MAX < DELAY_MIN:
        raise RuntimeError("REQUEST_DELAY_MIN_SECONDS / REQUEST_DELAY_MAX_SECONDS geçersiz.")
    if EMPTY_SQUAD_RETRIES < 0 or EMPTY_SQUAD_RETRIES > 5:
        raise RuntimeError("EMPTY_SQUAD_RETRIES 0-5 arasında olmalı.")
    if SQUAD_SYNC_MAX_RUNTIME_SECONDS < 60:
        raise RuntimeError("SQUAD_SYNC_MAX_RUNTIME_SECONDS en az 60 saniye olmalı.")


def api_get(path: str) -> Any:
    """Sequential API request with jitter and bounded Retry-After-aware retries."""
    url = f"{FELIPE_API_BASE}{path}"
    last_error: Exception | None = None
    for attempt in range(MAX_RETRIES + 1):
        time.sleep(random.uniform(DELAY_MIN, DELAY_MAX))
        try:
            request = Request(url, headers={"Accept": "application/json"}, method="GET")
            with urlopen(request, timeout=HTTP_TIMEOUT) as response:
                raw = response.read()
                if not raw:
                    raise RuntimeError(f"Felipe API boş yanıt döndürdü: {path}")
                return json.loads(raw.decode("utf-8"))
        except HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")[:800]
            last_error = RuntimeError(f"Felipe API HTTP {exc.code} ({path}): {body or exc.reason}")
            LOG.warning("%s; deneme %s/%s", last_error, attempt + 1, MAX_RETRIES + 1)
            if exc.code not in (408, 425, 429, 500, 502, 503, 504):
                break
            retry_after = exc.headers.get("Retry-After") if exc.headers else None
            try:
                wait = float(retry_after) if retry_after else min(180, 12 * (2 ** attempt))
            except ValueError:
                wait = min(180, 12 * (2 ** attempt))
            time.sleep(max(1.0, wait) + random.uniform(1.0, 3.0))
        except (URLError, TimeoutError, OSError, json.JSONDecodeError, RuntimeError) as exc:
            last_error = exc
            LOG.warning("Felipe API bağlantı/JSON hatası (%s); deneme %s/%s",
                        str(exc)[:800], attempt + 1, MAX_RETRIES + 1)
            if attempt < MAX_RETRIES:
                time.sleep(min(120, 8 * (2 ** attempt)) + random.uniform(1.0, 3.0))
    raise RuntimeError(f"Felipe API isteği tamamlanamadı: {last_error}")


class _TransfermarktSquadParser(HTMLParser):
    """Extract player IDs and names only from the main Transfermarkt squad table."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.in_squad_table = False
        self.squad_table_seen = False
        self.table_depth = 0
        self.current_player_id: str | None = None
        self.current_player_title = ""
        self.current_name_parts: list[str] = []
        self.players: list[dict[str, str]] = []
        self.seen_ids: set[str] = set()

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = dict(attrs)
        if tag == "table":
            classes = (attributes.get("class") or "").split()
            if not self.in_squad_table and not self.squad_table_seen and "items" in classes:
                self.in_squad_table = True
                self.squad_table_seen = True
                self.table_depth = 1
            elif self.in_squad_table:
                self.table_depth += 1
            return

        if not self.in_squad_table or tag != "a":
            return

        href = attributes.get("href") or ""
        match = re.search(r"/profil/spieler/(\d+)", href)
        if match:
            self.current_player_id = match.group(1)
            self.current_player_title = attributes.get("title") or ""
            self.current_name_parts = []

    def handle_data(self, data: str) -> None:
        if self.current_player_id:
            self.current_name_parts.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag == "a" and self.current_player_id:
            name = re.sub(r"\s+", " ", "".join(self.current_name_parts)).strip()
            name = name or self.current_player_title.strip()
            if name and self.current_player_id not in self.seen_ids:
                self.seen_ids.add(self.current_player_id)
                self.players.append({"id": self.current_player_id, "name": name})
            self.current_player_id = None
            self.current_player_title = ""
            self.current_name_parts = []
            return

        if tag == "table" and self.in_squad_table:
            self.table_depth -= 1
            if self.table_depth <= 0:
                self.in_squad_table = False
                self.table_depth = 0


def fetch_squad_from_transfermarkt_web(
    club_id: str, season_id: str, club_name: str
) -> dict[str, Any] | None:
    """Fallback to Transfermarkt's own season squad page when Felipe API has no roster."""
    if not re.fullmatch(r"\d+", str(club_id)) or not re.fullmatch(r"(?:19|20)\d{2}", str(season_id)):
        return None
    # Transfermarkt canonical URL slugs differ from the display names for some clubs.
    canonical_slugs = {
        "2420": "vitoria-guimaraes-sc",
        "7179": "cd-tondela",
        "4294": "sc-farense",
        "2503": "boavista-fc",
        "7378": "portimonense",
    }
    normalized_name = unicodedata.normalize("NFKD", club_name)
    ascii_name = normalized_name.encode("ascii", "ignore").decode("ascii").lower()
    slug = canonical_slugs.get(str(club_id)) or (
        re.sub(r"[^a-z0-9]+", "-", ascii_name).strip("-") or "club"
    )
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36"
        ),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "de-DE,de;q=0.9,en-US;q=0.8,tr;q=0.7",
        "Referer": "https://www.transfermarkt.de/",
    }
    # Transfermarkt .com often serves a JavaScript-only bot check to server
    # clients; the .de mirror serves the same official squad table as plain HTML.
    for domain in ("www.transfermarkt.de", "www.transfermarkt.com.tr", "www.transfermarkt.com"):
        url = (
            f"https://{domain}/{quote(slug, safe='-')}/kader/"
            f"verein/{quote(str(club_id), safe='')}/saison_id/{quote(str(season_id), safe='')}"
        )
        headers["Referer"] = f"https://{domain}/"
        try:
            request = Request(url, headers=headers, method="GET")
            with urlopen(request, timeout=30) as response:
                page = response.read().decode("utf-8", errors="replace")
                final_url = response.geturl()
            parser = _TransfermarktSquadParser()
            parser.feed(page)
            players = parser.players
            if not players:
                LOG.warning(
                    "%s Transfermarkt sayfasında kullanılabilir kadro tablosu bulunamadı "
                    "(kulüp=%s, sezon=%s, host=%s).",
                    club_name, club_id, season_id, domain,
                )
                continue

            LOG.warning(
                "%s kadrosu resmî Transfermarkt tarihsel sayfasından alındı "
                "(kulüp=%s, sezon=%s, host=%s, oyuncu=%s).",
                club_name, club_id, season_id, domain, len(players),
            )
            return {
                "id": str(club_id),
                "players": players,
                "_source": "transfermarkt_official_squad_page",
                "_source_url": final_url,
            }
        except Exception as exc:
            LOG.warning(
                "%s Transfermarkt tarihsel kadro sayfası erişilemedi "
                "(kulüp=%s, sezon=%s, host=%s): %s",
                club_name, club_id, season_id, domain, str(exc)[:300],
            )
    return None


def fetch_squad_from_verified_snapshot(
    club_id: str, season_id: str, club_name: str
) -> dict[str, Any] | None:
    """Use a source-attributed, exact-season roster snapshot for two known API gaps only."""
    if str(season_id) != "2025" or str(club_id) not in {"7179", "2420"}:
        return None

    snapshot_path = Path(__file__).with_name("fallback_rosters.json")
    try:
        snapshot = json.loads(snapshot_path.read_text(encoding="utf-8"))
        club = snapshot["clubs"][str(club_id)]
        players = club["players"]
        expected_count = int(club["expected_player_count"])
        source_url = as_text(club.get("source_url"))
    except (OSError, ValueError, KeyError, TypeError) as exc:
        LOG.warning(
            "%s doğrulanmış tarihsel kadro snapshot'ı okunamadı (kulüp=%s, sezon=%s): %s",
            club_name, club_id, season_id, str(exc)[:300],
        )
        return None

    player_ids = [as_text(player.get("id")) for player in players if isinstance(player, dict)]
    if (
        len(players) != expected_count
        or len(player_ids) != expected_count
        or len(set(player_ids)) != expected_count
        or any(not re.fullmatch(r"\d+", player_id or "") for player_id in player_ids)
        or any(not as_text(player.get("name")) for player in players)
        or not source_url.startswith("https://www.transfermarkt.")
    ):
        LOG.error(
            "%s tarihsel kadro snapshot'ı doğrulamadan geçmedi (kulüp=%s, sezon=%s, oyuncu=%s/%s).",
            club_name, club_id, season_id, len(players), expected_count,
        )
        return None

    enriched_players = [
        {
            **player,
            "_source": "transfermarkt_official_squad_snapshot",
            "_source_url": source_url,
        }
        for player in players
    ]
    LOG.warning(
        "%s kadrosu yalnızca doğrulanmış Transfermarkt 2025/26 snapshot'ından alındı "
        "(kulüp=%s, sezon=%s, oyuncu=%s).",
        club_name, club_id, season_id, len(enriched_players),
    )
    return {
        "id": str(club_id),
        "players": enriched_players,
        "_source": "transfermarkt_official_squad_snapshot",
        "_source_url": source_url,
    }


def fetch_squad_with_retries(
    path: str, club_name: str, *, club_id: str | None = None, season_id: str | None = None
) -> Any:
    """Fetch a season squad, retrying the normal route and falling back to raw model-free output."""
    raw_path = None
    if club_id and season_id:
        raw_path = f"/clubs/{quote(club_id, safe='')}/players-raw?" + urlencode({"season_id": season_id})
    raw_attempted = False
    last_response: Any = {"players": []}
    last_error: Exception | None = None

    def try_raw_route() -> Any | None:
        nonlocal raw_attempted
        if not raw_path or raw_attempted:
            return None
        raw_attempted = True
        try:
            candidate = api_get(raw_path)
        except Exception as exc:
            LOG.warning(
                "%s ham kadro yedeği de alınamadı (kulüp=%s, sezon=%s): %s",
                club_name, club_id, season_id, str(exc)[:400],
            )
            return None
        players = get_value(candidate, "players")
        if isinstance(players, list) and players:
            LOG.warning(
                "%s kadrosu ham, model doğrulamasız endpoint üzerinden alındı (kulüp=%s, sezon=%s, oyuncu=%s).",
                club_name, club_id, season_id, len(players),
            )
            return candidate
        LOG.warning(
            "%s ham kadro yedeği boş döndü (kulüp=%s, sezon=%s).",
            club_name, club_id, season_id,
        )

        # Last-resort source is the club's official Transfermarkt season squad page.
        if club_id and season_id:
            web_fallback = fetch_squad_from_transfermarkt_web(club_id, season_id, club_name)
            if web_fallback is not None:
                return web_fallback
            verified_snapshot = fetch_squad_from_verified_snapshot(
                club_id, season_id, club_name
            )
            if verified_snapshot is not None:
                return verified_snapshot
        return None

    for attempt in range(EMPTY_SQUAD_RETRIES + 1):
        try:
            last_response = api_get(path)
            last_error = None
        except Exception as exc:
            last_error = exc
            fallback = try_raw_route()
            if fallback is not None:
                return fallback
            if attempt < EMPTY_SQUAD_RETRIES:
                LOG.warning(
                    "%s kadro isteği başarısız (%s/%s); aynı sezon yeniden denenecek: %s",
                    club_name, attempt + 1, EMPTY_SQUAD_RETRIES + 1, str(exc)[:400],
                )
                continue
            raise

        players = get_value(last_response, "players")
        if isinstance(players, list) and players:
            return last_response

        fallback = try_raw_route()
        if fallback is not None:
            return fallback
        if attempt < EMPTY_SQUAD_RETRIES:
            LOG.warning(
                "%s kadrosu boş/geçersiz (%s/%s); aynı sezon yeniden isteniyor.",
                club_name, attempt + 1, EMPTY_SQUAD_RETRIES + 1,
            )

    if last_error is not None:
        raise last_error
    return last_response


def db_headers() -> dict[str, str]:
    headers = {
        "apikey": SUPABASE_SERVICE_ROLE_KEY,
        "Accept": "application/json",
        "Content-Type": "application/json",
    }
    # sb_secret_ keys are API keys, not JWTs: do not send them as Bearer tokens.
    if not SUPABASE_SERVICE_ROLE_KEY.startswith("sb_secret_"):
        headers["Authorization"] = f"Bearer {SUPABASE_SERVICE_ROLE_KEY}"
    return headers


def db_get(path: str) -> Any:
    request = Request(f"{SUPABASE_URL}/rest/v1/{path}", headers=db_headers(), method="GET")
    with urlopen(request, timeout=HTTP_TIMEOUT) as response:
        raw = response.read()
        return json.loads(raw.decode("utf-8")) if raw else []


def db_rpc(name: str, payload: dict[str, Any]) -> Any:
    request = Request(
        f"{SUPABASE_URL}/rest/v1/rpc/{name}",
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={**db_headers(), "Prefer": "return=minimal"},
        method="POST",
    )
    with urlopen(request, timeout=HTTP_TIMEOUT) as response:
        return response.read()


def read_storage_budget() -> dict[str, Any]:
    """Read live DB+WAL usage from the new project's service-only guard RPC."""
    request = Request(
        f"{SUPABASE_URL}/rest/v1/rpc/tm_storage_budget_status",
        data=b"{}",
        headers=db_headers(),
        method="POST",
    )
    with urlopen(request, timeout=HTTP_TIMEOUT) as response:
        raw = response.read()
    value = json.loads(raw.decode("utf-8")) if raw else None
    if not isinstance(value, dict):
        raise RuntimeError("tm_storage_budget_status beklenmeyen yanıt döndürdü.")
    required = {"database_bytes", "wal_bytes", "database_plus_wal_bytes"}
    if not required.issubset(value):
        raise RuntimeError(
            "WAL korumalı depolama migration'ı eksik; 024 ve 025 uygulanmadan toplu içe aktarma yapılamaz."
        )
    return value


def storage_budget_stop_reason(budget: dict[str, Any]) -> str | None:
    """Conservative soft stops before the SQL trigger's hard write ceiling."""
    db_bytes = int(budget.get("database_bytes") or 0)
    wal_bytes = int(budget.get("wal_bytes") or 0)
    combined = int(budget.get("database_plus_wal_bytes") or db_bytes + wal_bytes)
    db_soft = int(budget.get("soft_limit_bytes") or 300 * 1048576)
    wal_soft = int(budget.get("wal_soft_limit_bytes") or 250 * 1048576)
    combined_soft = int(budget.get("combined_soft_limit_bytes") or 550 * 1048576)
    reasons = []
    if db_bytes >= db_soft:
        reasons.append(f"DB {db_bytes / 1048576:.1f} MiB >= {db_soft / 1048576:.0f} MiB")
    if wal_bytes >= wal_soft:
        reasons.append(f"WAL {wal_bytes / 1048576:.1f} MiB >= {wal_soft / 1048576:.0f} MiB")
    if combined >= combined_soft:
        reasons.append(f"DB+WAL {combined / 1048576:.1f} MiB >= {combined_soft / 1048576:.0f} MiB")
    db_hard = int(budget.get("hard_limit_bytes") or 350 * 1048576)
    wal_hard = int(budget.get("wal_hard_limit_bytes") or 400 * 1048576)
    combined_hard = int(budget.get("combined_hard_limit_bytes") or 700 * 1048576)
    if db_bytes >= db_hard:
        reasons.append(f"DB hard stop {db_bytes / 1048576:.1f} MiB")
    if wal_bytes >= wal_hard:
        reasons.append(f"WAL hard stop {wal_bytes / 1048576:.1f} MiB")
    if combined >= combined_hard:
        reasons.append(f"DB+WAL hard stop {combined / 1048576:.1f} MiB")
    return "; ".join(reasons) if reasons else None


def require_storage_budget(stage: str) -> dict[str, Any]:
    budget = read_storage_budget()
    reason = storage_budget_stop_reason(budget)
    LOG.info(
        "Depolama kontrolü (%s): DB=%.1f MiB, WAL=%.1f MiB, toplam=%.1f MiB.",
        stage,
        int(budget["database_bytes"]) / 1048576,
        int(budget["wal_bytes"]) / 1048576,
        int(budget["database_plus_wal_bytes"]) / 1048576,
    )
    if reason:
        raise RuntimeError(
            f"SKORHANE_SOFT_STORAGE_STOP ({stage}): {reason}. "
            "Kalan oyuncular checkpoint'te tutuldu; yeni kayıt yazılmadı."
        )
    return budget


def db_insert(path: str, payload: dict[str, Any]) -> dict[str, Any] | None:
    request = Request(
        f"{SUPABASE_URL}/rest/v1/{path}",
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={**db_headers(), "Prefer": "return=representation"},
        method="POST",
    )
    with urlopen(request, timeout=HTTP_TIMEOUT) as response:
        raw = response.read()
        rows = json.loads(raw.decode("utf-8")) if raw else []
        return rows[0] if isinstance(rows, list) and rows else None


def db_patch(path: str, payload: dict[str, Any]) -> None:
    request = Request(
        f"{SUPABASE_URL}/rest/v1/{path}",
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={**db_headers(), "Prefer": "return=minimal"},
        method="PATCH",
    )
    with urlopen(request, timeout=HTTP_TIMEOUT) as response:
        response.read()


def get_value(row: Any, *keys: str) -> Any:
    if not isinstance(row, dict):
        return None
    for key in keys:
        value = row.get(key)
        if value is not None and value != "":
            return value
    return None


def as_text(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, dict):
        value = get_value(value, "name", "displayName", "value")
    if value is None:
        return None
    result = str(value).strip()
    return result or None


def normalize_date(value: Any) -> str | None:
    raw = as_text(value)
    if not raw:
        return None
    if re.match(r"^\d{4}-\d{2}-\d{2}", raw):
        return raw[:10]
    for fmt in ("%d.%m.%Y", "%d/%m/%Y", "%Y/%m/%d"):
        try:
            return datetime.strptime(raw, fmt).date().isoformat()
        except ValueError:
            continue
    return None


def money_text(value: Any) -> str | None:
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        return None
    amount = int(value)
    if amount >= 1_000_000:
        return f"€{amount / 1_000_000:.2f}m"
    if amount >= 1_000:
        return f"€{amount / 1_000:.0f}k"
    return f"€{amount:,}"


def normalize_squad_player(
    row: dict[str, Any], *, competition_id: str, competition_name: str,
    club_id: str, club_name: str, season_id: str,
) -> tuple[str, dict[str, Any], dict[str, Any] | None] | None:
    """Map the documented ClubPlayer model to existing SkorHane RPC payloads."""
    tm_id = as_text(get_value(row, "id", "playerId", "player_id", "tm_id"))
    name = as_text(get_value(row, "name", "playerName", "player_name"))
    if not tm_id or not re.fullmatch(r"\d+", tm_id) or not name:
        return None

    current_value = get_value(row, "market_value", "marketValue", "current_market_value_eur")
    if isinstance(current_value, bool) or not isinstance(current_value, (int, float)):
        current_value = None

    team_name = as_text(get_value(row, "current_club", "currentClub")) or club_name
    squad_fields: dict[str, Any] = {
        "source": "felipeall",
        "source_detail": as_text(row.get("_source")) or "felipeall_api",
        "source_url": as_text(row.get("_source_url")) or None,
        "competition_id": competition_id,
        "competition_name": competition_name,
        "club_id": club_id,
        "club_name": club_name,
        "season_id": season_id,
    }
    optional_fields = {
        "shirt_number": get_value(row, "shirt_number", "shirtNumber"),
        "is_captain": get_value(row, "is_captain", "isCaptain"),
        "date_of_birth": normalize_date(get_value(row, "date_of_birth", "dateOfBirth")),
        "age": get_value(row, "age"),
        "nationality": get_value(row, "nationality"),
        "height": get_value(row, "height"),
        "foot": as_text(get_value(row, "foot")),
        "joined_on": normalize_date(get_value(row, "joined_on", "joinedOn", "joined_date", "joinedDate")),
        "signed_from": as_text(get_value(row, "signed_from", "signedFrom")),
        "contract_expires": normalize_date(get_value(row, "contract", "contract_expires", "contractExpires")),
    }
    for key, value in optional_fields.items():
        if value is None or value == "":
            continue
        if key == "nationality" and isinstance(value, list):
            squad_fields[key] = [str(item) for item in value if item]
        elif key in {"age", "height", "shirt_number"}:
            try:
                squad_fields[key] = int(value)
            except (TypeError, ValueError):
                continue
        elif key == "is_captain" and isinstance(value, bool):
            squad_fields[key] = value
        elif isinstance(value, (str, int, bool, list)):
            squad_fields[key] = value

    player: dict[str, Any] = {
        "name": name,
        "team_name": team_name,
        "profile_payload": {"squad_import": squad_fields},
        "is_active": True,
    }
    position = as_text(get_value(row, "position"))
    photo_url = as_text(get_value(row, "image_url", "imageUrl", "photo_url", "photoUrl"))
    if position:
        player["position"] = position
    if photo_url:
        player["photo_url"] = photo_url
    # Missing fields are omitted, never sent as empty values to the merge RPC.
    if current_value is not None:
        player["current_market_value_eur"] = int(current_value)
        player["current_market_value_text"] = money_text(current_value)
        player["current_market_value_observed_at"] = datetime.now(timezone.utc).isoformat()

    transfer: dict[str, Any] | None = None
    joined_on = normalize_date(get_value(row, "joined_on", "joinedOn", "joined_date", "joinedDate"))
    signed_from = as_text(get_value(row, "signed_from", "signedFrom"))
    if joined_on and signed_from:
        transfer = {
            "tm_id": tm_id,
            "transfer_date": joined_on,
            "from_club": signed_from,
            "to_club": club_name,
            "transfer_type": "transfer",
            "fee_text": None,
            "fee_eur": None,
            "payload": {
                "source": "felipeall",
                "joined_on": joined_on,
                "signed_from": signed_from,
                "club_id": club_id,
                "season_id": season_id,
            },
            "source": "felipeall",
        }
    return tm_id, player, transfer


def club_worker_index(club_id: str, worker_count: int) -> int:
    """Stable, deterministic assignment: each club ID belongs to exactly one shard."""
    if worker_count < 1:
        raise ValueError("worker_count en az 1 olmalı.")
    digest = hashlib.sha256(str(club_id).encode("utf-8")).digest()
    return int.from_bytes(digest[:8], "big") % worker_count


def clubs_for_worker(
    clubs: list[dict[str, Any]], worker_index: int, worker_count: int,
    *, only_club_ids: set[str] | None = None,
) -> list[dict[str, Any]]:
    """Return this worker's disjoint club partition; an optional allow-list blocks all other clubs."""
    if worker_count < 1 or worker_index < 0 or worker_index >= worker_count:
        raise ValueError("worker_index / worker_count geçersiz.")
    only_ids = set(only_club_ids or ())
    known_ids = {
        club_id for club in clubs
        if (club_id := as_text(get_value(club, "id", "clubId", "club_id")))
    }
    missing_ids = only_ids - known_ids
    if missing_ids:
        raise ValueError(
            "TM_ONLY_CLUB_IDS kaynak sezonun takım listesinde bulunamadı: "
            + ",".join(sorted(missing_ids))
        )
    wrong_worker = sorted(
        club_id for club_id in only_ids
        if club_worker_index(club_id, worker_count) != worker_index
    )
    if wrong_worker:
        raise ValueError(
            f"Bu worker'a ait olmayan kulüp ID'leri geldi (worker={worker_index}/{worker_count}): "
            + ",".join(wrong_worker)
        )

    assigned: list[dict[str, Any]] = []
    for club in clubs:
        club_id = as_text(get_value(club, "id", "clubId", "club_id"))
        # Invalid rows are routed to shard 0 only when no strict allow-list is active.
        if only_ids and club_id not in only_ids:
            continue
        if (not club_id and worker_index == 0 and not only_ids) or (
            club_id and club_worker_index(club_id, worker_count) == worker_index
        ):
            assigned.append(club)
    return assigned


def shard_record_key(season_id: str, worker_index: int, worker_count: int) -> str:
    """Keep checkpoints isolated; legacy single-worker keys remain backwards compatible."""
    if worker_count == 1:
        return str(season_id)
    return f"{season_id}:shard-{worker_index + 1}-of-{worker_count}"


def fetch_competition_clubs(
    competition_id: str, requested_season: str, *, allow_current_fallback: bool = False
) -> tuple[dict[str, Any], str]:
    """Fetch a season's team list; team-only seeding may use source's current season."""
    encoded_id = quote(competition_id, safe="")
    requested_path = f"/competitions/{encoded_id}/clubs?" + urlencode({"season_id": requested_season})
    primary_error: Exception | None = None
    competition: Any = None

    try:
        competition = api_get(requested_path)
    except Exception as exc:
        primary_error = exc
        if not allow_current_fallback or not any(code in str(exc) for code in ("HTTP 404", "HTTP 422")):
            raise

    clubs = get_value(competition, "clubs") if isinstance(competition, dict) else None
    if isinstance(clubs, list) and clubs:
        actual_season = as_text(get_value(competition, "season_id", "seasonId")) or requested_season
        return competition, actual_season

    if allow_current_fallback:
        LOG.warning(
            "%s/%s için seçilen sezon listesi boş; API'nin güncel sezon yanıtı deneniyor.",
            competition_id, requested_season,
        )
        try:
            current = api_get(f"/competitions/{encoded_id}/clubs")
        except Exception as fallback_error:
            detail = (
                f"istenen sezon hatası={str(primary_error or 'boş takım listesi')[:350]}; "
                f"güncel sezon hatası={str(fallback_error)[:350]}"
            )
            raise RuntimeError(f"{competition_id}: sezon ve güncel sezon takım listeleri alınamadı: {detail}") from fallback_error
        current_clubs = get_value(current, "clubs") if isinstance(current, dict) else None
        if isinstance(current_clubs, list) and current_clubs:
            actual_season = as_text(get_value(current, "season_id", "seasonId"))
            if not actual_season:
                raise RuntimeError(
                    f"{competition_id}: güncel sezon fallback takımları döndü fakat seasonId alanı yok; checkpoint yazılmadı."
                )
            LOG.warning(
                "%s güncel sezon fallback başarılı: istenen=%s, API sezonu=%s, takım=%s",
                competition_id, requested_season, actual_season, len(current_clubs),
            )
            return current, actual_season
        detail = (
            f"istenen sezon takım sayısı={len(clubs) if isinstance(clubs, list) else 'geçersiz'}; "
            f"güncel yanıt anahtarları={sorted(current.keys()) if isinstance(current, dict) else type(current).__name__}; "
            f"güncel takım sayısı={len(current_clubs) if isinstance(current_clubs, list) else 'geçersiz'}"
        )
        raise RuntimeError(
            f"{competition_id}/{requested_season}: seçilen sezon ve kaynak güncel sezon listeleri boş. {detail}"
        )

    detail = (
        f"yanıt anahtarları={sorted(competition.keys()) if isinstance(competition, dict) else type(competition).__name__}; "
        f"takım sayısı={len(clubs) if isinstance(clubs, list) else 'geçersiz'}"
    )
    raise RuntimeError(
        f"{competition_id}/{requested_season} liginde kulüp listesi geçerli/boş değil. {detail} "
        "Mevcut kayıtlar değiştirilmedi."
    )


def load_league_state(
    competition_id: str, season_id: str, *, worker_index: int = 0, worker_count: int = 1
) -> dict[str, Any]:
    record_key = shard_record_key(season_id, worker_index, worker_count)
    query = (
        "tm_source_records?select=payload"
        "&source=eq.felipeall&record_type=eq.squad_sync_state"
        f"&external_id=eq.{quote(competition_id, safe='')}"
        f"&record_key=eq.{quote(record_key, safe='')}&limit=1"
    )
    rows = db_get(query)
    if not isinstance(rows, list) or not rows or not isinstance(rows[0].get("payload"), dict):
        return {}
    return rows[0]["payload"]


def save_league_state(
    competition_id: str, season_id: str, payload: dict[str, Any], *,
    worker_index: int = 0, worker_count: int = 1,
) -> None:
    db_rpc("tm_upsert_source_record", {
        "p_source": "felipeall",
        "p_record_type": "squad_sync_state",
        "p_external_id": competition_id,
        "p_record_key": shard_record_key(season_id, worker_index, worker_count),
        "p_payload": payload,
    })


def save_player(
    tm_id: str, player: dict[str, Any], transfer: dict[str, Any] | None,
    *, historical_only: bool = False,
) -> None:
    # Older-season membership must never replace the current club/profile row.
    # For a player not yet in tm_players, create only a neutral identity stub;
    # the season-specific club association is stored below in its own table.
    stored_player = player
    if historical_only:
        stored_player = {
            key: player[key] for key in ("name", "position", "photo_url")
            if player.get(key) not in (None, "")
        }
    db_rpc("tm_upsert_player", {
        "p_tm_id": tm_id,
        "p_source": "felipeall",
        "p_player": stored_player,
    })
    if transfer:
        db_rpc("tm_upsert_transfer", {"p_row": transfer})

    # Store season-keyed roster membership separately from the latest player profile.
    squad = (player.get("profile_payload") or {}).get("squad_import") or {}
    if squad:
        db_rpc("tm_upsert_team_season_squad", {"p_row": {
            "competition_id": squad.get("competition_id"),
            "competition_name": squad.get("competition_name"),
            "season_id": squad.get("season_id"),
            "club_id": squad.get("club_id"),
            "club_name": squad.get("club_name"),
            "tm_id": tm_id,
            "player_name": player.get("name"),
            "position": player.get("position"),
            "photo_url": player.get("photo_url"),
            "shirt_number": squad.get("shirt_number"),
            "age": squad.get("age"),
            "nationality": squad.get("nationality"),
            "contract_expires": squad.get("contract_expires"),
            "market_value_eur": player.get("current_market_value_eur"),
            "payload": squad,
        }})


def save_competition_table(competition_id: str, season_id: str, payload: dict[str, Any]) -> None:
    """Persist a validated non-empty table; do not replace old data with empty responses."""
    candidates = []
    if isinstance(payload, dict):
        tables = payload.get("tables")
        if isinstance(tables, list):
            candidates = [
                row
                for table in tables if isinstance(table, dict)
                for row in (table.get("rows") or []) if isinstance(row, dict)
            ]
        if not candidates:
            for key in ("table", "standings", "rows", "data"):
                value = payload.get(key)
                if isinstance(value, list) and value:
                    candidates = value
                    break
                if isinstance(value, dict):
                    for nested in ("table", "standings", "rows"):
                        if isinstance(value.get(nested), list) and value[nested]:
                            candidates = value[nested]
                            break
                if candidates:
                    break
    if not candidates:
        LOG.warning("%s/%s puan tablosu boş/beklenmeyen biçimde; eski kayıt korunuyor.", competition_id, season_id)
        return
    db_rpc("tm_upsert_source_record", {
        "p_source": "felipeall",
        "p_record_type": "competition_table",
        "p_external_id": competition_id,
        "p_record_key": season_id,
        "p_payload": payload,
    })


def save_club_metadata(
    competition_id: str, competition_name: str, club_id: str, club_name: str,
    season_id: str, profile: dict[str, Any] | None = None,
) -> None:
    """Store compact club fields only; never persist the full upstream response."""
    squad = get_value(profile, "squad") or {}
    league = get_value(profile, "league") or {}
    stadium = get_value(profile, "stadium") or {}
    coach = get_value(profile, "coach") or {}
    payload: dict[str, Any] = {
        "club_id": club_id,
        "club_name": as_text(get_value(profile, "name")) or club_name,
        "competition_id": competition_id,
        "competition_name": competition_name,
        "season_id": season_id,
    }
    optional = {
        "official_name": as_text(get_value(profile, "official_name", "officialName")),
        "short_name": as_text(get_value(profile, "short_name", "shortName")),
        "abbreviation": as_text(get_value(profile, "abbreviation")),
        "club_code": as_text(get_value(profile, "club_code", "clubCode")),
        "logo_url": as_text(get_value(profile, "image")),
        "address_line_1": as_text(get_value(profile, "address_line_1", "addressLine1")),
        "address_line_2": as_text(get_value(profile, "address_line_2", "addressLine2")),
        "address_line_3": as_text(get_value(profile, "address_line_3", "addressLine3")),
        "colors": get_value(profile, "colors"),
        "current_market_value": get_value(profile, "current_market_value", "currentMarketValue"),
        "squad_size": get_value(squad, "size"),
        "average_age": get_value(squad, "average_age", "averageAge"),
        "average_market_value": get_value(squad, "average_market_value", "averageMarketValue"),
        "acquisition_value": get_value(squad, "acquisition_value", "acquisitionValue"),
        "top_18_players_market_value": get_value(squad, "top_18_players_market_value", "top18PlayersMarketValue"),
        "top_18_share_percentage": get_value(squad, "top_18_share_percentage", "top18SharePercentage"),
        "foreigners": get_value(squad, "foreigners"),
        "national_team_players": get_value(squad, "national_team_players", "nationalTeamPlayers"),
        "domestic_players": get_value(squad, "domestic_players", "domesticPlayers"),
        "league_name": as_text(get_value(league, "name")),
        "league_tier": as_text(get_value(league, "tier")),
        "country": as_text(get_value(league, "country_name", "countryName")),
        "country_id": as_text(get_value(league, "country_id", "countryId")),
        "coach_name": as_text(get_value(coach, "name")),
        "coach_id": as_text(get_value(coach, "id")),
        "coach_since": as_text(get_value(coach, "since")),
        "stadium_name": as_text(get_value(stadium, "name")) or as_text(get_value(profile, "stadium_name", "stadiumName")),
        "stadium_id": as_text(get_value(stadium, "id")),
        "stadium_capacity": get_value(stadium, "capacity") if get_value(stadium, "capacity") is not None else get_value(profile, "stadium_seats", "stadiumSeats"),
        "stadium_international_capacity": get_value(stadium, "international_capacity", "internationalCapacity"),
        "stadium_country": as_text(get_value(stadium, "country_name", "countryName")),
        "stadium_build_year": get_value(stadium, "build_year", "buildYear"),
        "stadium_renovation_year": get_value(stadium, "renovation_year", "renovationYear"),
        "stadium_field_surface": as_text(get_value(stadium, "field_surface", "fieldSurface")),
        "stadium_field_length": get_value(stadium, "field_length", "fieldLength"),
        "stadium_field_width": get_value(stadium, "field_width", "fieldWidth"),
        "stadium_website": as_text(get_value(stadium, "website")),
    }
    payload.update({key: value for key, value in optional.items() if value is not None and value != ""})
    db_rpc("tm_upsert_source_record", {
        "p_source": "felipeall",
        "p_record_type": "club_metadata",
        "p_external_id": club_id,
        "p_record_key": f"{competition_id}:{season_id}",
        "p_payload": payload,
    })



def completed_club_checkpoint(
    state: dict[str, Any], *, today: str, force: bool = False
) -> tuple[set[str], bool]:
    """Keep running/completed checkpoints across midnight; a new season uses a new record key."""
    if force:
        return set(), False
    status = state.get("status")
    same_day_legacy_checkpoint = state.get("sync_date") == today
    resumable = status in {"running", "completed"} or same_day_legacy_checkpoint
    if not resumable:
        return set(), False
    completed = {
        str(item) for item in state.get("completed_club_ids", [])
        if item is not None
    }
    return completed, True


def dispatch_squad_continuation() -> bool:
    """Dispatch the same workflow again so it can resume from saved club checkpoints."""
    token = os.getenv("GITHUB_TOKEN", "")
    repository = os.getenv("GITHUB_REPOSITORY", "")
    ref = os.getenv("GITHUB_REF_NAME", "main")
    if not token or not repository:
        LOG.error("Kadro aktarımında süre sınırı doldu ancak otomatik devam için GitHub token/repository yok.")
        return False
    if TM_CONTINUE_COUNT >= 20:
        LOG.error("Otomatik devam güvenlik sınırı (20 zincir) aşıldı; workflow elle yeniden başlatılmalı.")
        return False
    url = f"https://api.github.com/repos/{repository}/actions/workflows/import-missing-leagues.yml/dispatches"
    payload = json.dumps({
        "ref": ref,
        "inputs": {
            "tm_leagues": os.getenv("TM_LEAGUES", ",".join(TM_LEAGUES)),
            "tm_seasons": os.getenv("TM_SEASONS", ",".join(TM_SEASONS)),
            "continue_count": str(TM_CONTINUE_COUNT + 1),
        },
    }).encode("utf-8")
    request = Request(url, data=payload, headers={
        "Accept": "application/vnd.github+json",
        "Authorization": f"Bearer {token}",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "SkorHane-Squad-Queue",
        "Content-Type": "application/json",
    }, method="POST")
    try:
        with urlopen(request, timeout=30) as response:
            response.read()
            LOG.info("Eksik liglerde kalan kulüpler için otomatik devam çalışması kuyruğa alındı (HTTP %s).", response.status)
            return True
    except (HTTPError, URLError, TimeoutError) as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:1000] if isinstance(exc, HTTPError) else str(exc)
        LOG.error("Eksik lig otomatik devamı kuyruğa alınamadı; tekrar başlatılması gerekecek: %s", detail)
        return False

def latest_profile_season() -> str:
    """Return the true current season even when a worker imports one historical season only."""
    return TM_CURRENT_SEASON or max(TM_SEASONS, key=int)


def is_historical_season(api_season: str) -> bool:
    """Do not let an old season-only worker overwrite the latest player profile."""
    return str(api_season) != latest_profile_season()


def sync_squads_and_clubs(*, force: bool = False) -> int:
    """Import team metadata or season squads from disjoint, resumable worker shards."""
    require_config()
    require_storage_budget("başlangıç")
    today = datetime.now(timezone.utc).date().isoformat()
    started = time.monotonic()
    total_players = 0
    total_teams = 0
    failed_clubs: list[str] = []
    stopped_for_time = False
    latest_season = latest_profile_season()
    worker_index = TM_WORKER_INDEX
    worker_count = TM_WORKER_COUNT
    LOG.info(
        "%s başlıyor: ligler=%s | sezonlar=%s | worker=%s/%s",
        "Yalnızca takım listesi aktarımı" if TM_TEAMS_ONLY else "Kadro aktarımı",
        ",".join(TM_LEAGUES), ",".join(TM_SEASONS), worker_index + 1, worker_count,
    )

    for competition_id in TM_LEAGUES:
        for requested_season in TM_SEASONS:
            if time.monotonic() - started >= SQUAD_SYNC_MAX_RUNTIME_SECONDS:
                stopped_for_time = True
                LOG.warning("Güvenli süreye ulaşıldı; aynı worker checkpoint'ten devam edecek.")
                break

            try:
                competition, api_season = fetch_competition_clubs(
                    competition_id, requested_season, allow_current_fallback=TM_TEAMS_ONLY
                )
            except Exception as exc:
                if re.search(r"HTTP\s+(?:408|425|429|500|502|503|504)", str(exc), re.IGNORECASE):
                    stopped_for_time = True
                    LOG.warning("%s/%s upstream sınırı; checkpoint korunacak: %s",
                                competition_id, requested_season, str(exc)[:500])
                    break
                raise
            clubs = get_value(competition, "clubs")
            competition_name = as_text(get_value(competition, "name")) or competition_id
            all_club_ids = {
                club_id for item in clubs
                if (club_id := as_text(get_value(item, "id", "clubId", "club_id")))
            }
            assigned_clubs = clubs_for_worker(
                clubs, worker_index, worker_count,
                only_club_ids=TM_ONLY_CLUB_IDS or None,
            )
            assigned_club_ids = {
                club_id for item in assigned_clubs
                if (club_id := as_text(get_value(item, "id", "clubId", "club_id")))
            }
            state = load_league_state(
                competition_id, api_season, worker_index=worker_index, worker_count=worker_count
            )
            completed, has_checkpoint = completed_club_checkpoint(state, today=today, force=force)

            def persist_checkpoint(status: str, last_completed_club_id: str | None = None) -> None:
                payload = {
                    "status": status,
                    "sync_date": today,
                    "season_id": api_season,
                    "total_clubs": len(all_club_ids),
                    "assigned_club_count": len(assigned_club_ids),
                    "worker_index": worker_index,
                    "worker_count": worker_count,
                    "league_club_ids": sorted(all_club_ids),
                    "assigned_club_ids": sorted(assigned_club_ids),
                    "completed_club_ids": sorted(completed),
                    "last_error": None,
                }
                if last_completed_club_id:
                    payload["last_completed_club_id"] = last_completed_club_id
                save_league_state(
                    competition_id, api_season, payload,
                    worker_index=worker_index, worker_count=worker_count,
                )

            if not has_checkpoint:
                persist_checkpoint("running")

            if TM_ONLY_CLUB_IDS:
                LOG.info("Bu işçi için kesin kulüp allow-list'i: %s", ",".join(sorted(TM_ONLY_CLUB_IDS)))
            LOG.info(
                "%s (%s) sezon %s: toplam %s takım; bu worker'a %s takım; tamamlanan=%s",
                competition_name, competition_id, api_season, len(all_club_ids),
                len(assigned_club_ids), len(completed),
            )
            season_players_added = 0

            for club in assigned_clubs:
                club_id = as_text(get_value(club, "id", "clubId", "club_id"))
                club_name = as_text(get_value(club, "name", "clubName", "club_name"))
                if not club_id or not club_name:
                    failed_clubs.append(f"{competition_id}/{api_season}:kimliksiz-kulüp")
                    continue
                if club_id in completed:
                    continue
                # Check DB and WAL usage at each club boundary. The database trigger is
                # the final hard stop; this soft check leaves completed club checkpoints
                # intact and avoids starting another large roster batch at 300/250/550 MiB.
                require_storage_budget(f"{competition_id}/{api_season}/{club_id} öncesi")
                if time.monotonic() - started >= SQUAD_SYNC_MAX_RUNTIME_SECONDS:
                    stopped_for_time = True
                    LOG.warning("Süre sınırına ulaşıldı; %s kulübünde checkpoint bırakılıyor.", club_name)
                    break

                club_profile: dict[str, Any] | None = None
                try:
                    profile = api_get(f"/clubs/{quote(club_id, safe='')}/profile")
                    if isinstance(profile, dict) and as_text(get_value(profile, "id")):
                        club_profile = profile
                except Exception as exc:
                    if re.search(r"HTTP\s+(?:408|425|429|500|502|503|504)", str(exc), re.IGNORECASE):
                        if TM_ONLY_CLUB_IDS:
                            # Club profile metadata is optional for this exact-club recovery run.
                            # Do not skip a usable historical player roster because profile metadata failed.
                            LOG.warning(
                                "%s kulüp profili alınamadı; yalnızca atanmış kadro ID'si yine denenecek: %s",
                                club_name, str(exc)[:500],
                            )
                        else:
                            stopped_for_time = True
                            LOG.warning("%s kulüp profilinde upstream sınırı; checkpoint bırakılıyor: %s",
                                        club_name, str(exc)[:500])
                            break
                    else:
                        LOG.warning("%s kulüp profili alınamadı; isim/ID kaydı yine saklanacak: %s",
                                    club_name, str(exc)[:500])

                if stopped_for_time:
                    break

                if TM_TEAMS_ONLY:
                    # Phase 1 must not create player, squad, transfer, or season-stat records.
                    save_club_metadata(
                        competition_id, competition_name, club_id, club_name, api_season, club_profile
                    )
                    completed.add(club_id)
                    persist_checkpoint("running", last_completed_club_id=club_id)
                    total_teams += 1
                    LOG.info(
                        "%s: takım kaydı yazıldı (%s/%s; worker %s/%s).",
                        club_name, len(completed), len(assigned_club_ids), worker_index + 1, worker_count,
                    )
                    continue

                squad_path = f"/clubs/{quote(club_id, safe='')}/players?" + urlencode({"season_id": api_season})
                try:
                    squad = fetch_squad_with_retries(
                        squad_path, club_name, club_id=club_id, season_id=api_season
                    )
                except Exception as exc:
                    if re.search(r"HTTP\s+(?:408|425|429|500|502|503|504)", str(exc), re.IGNORECASE):
                        stopped_for_time = True
                        LOG.warning("%s kadrosunda upstream sınırı; checkpoint bırakılıyor: %s",
                                    club_name, str(exc)[:500])
                        break
                    raise
                players = get_value(squad, "players")
                if not isinstance(players, list) or not players:
                    failed_clubs.append(f"{competition_id}/{api_season}/{club_id}")
                    LOG.warning("%s kadrosu boş/geçersiz; checkpoint yazılmadı.", club_name)
                    continue

                saved_here = 0
                for row in players:
                    if not isinstance(row, dict):
                        continue
                    normalized = normalize_squad_player(
                        row, competition_id=competition_id, competition_name=competition_name,
                        club_id=club_id, club_name=club_name, season_id=api_season,
                    )
                    if not normalized:
                        LOG.warning("%s kadrosunda ID/adı eksik oyuncu atlandı.", club_name)
                        continue
                    tm_id, player_payload, transfer_payload = normalized
                    save_player(
                        tm_id, player_payload, transfer_payload,
                        historical_only=is_historical_season(api_season),
                    )
                    saved_here += 1

                if saved_here == 0:
                    failed_clubs.append(f"{competition_id}/{api_season}/{club_id}")
                    LOG.warning("%s kadrosundan kullanılabilir oyuncu çıkmadı.", club_name)
                    continue

                save_club_metadata(competition_id, competition_name, club_id, club_name, api_season, club_profile)
                completed.add(club_id)
                persist_checkpoint("running", last_completed_club_id=club_id)
                total_players += saved_here
                season_players_added += saved_here
                LOG.info("%s: %s oyuncu yazıldı (%s/%s kulüp).",
                         club_name, saved_here, len(completed), len(assigned_club_ids))
                require_storage_budget(f"{competition_id}/{api_season}/{club_id} sonrası")

            if assigned_club_ids.issubset(completed):
                persist_checkpoint("completed")
                if not TM_TEAMS_ONLY and (season_players_added > 0 or not has_checkpoint):
                    try:
                        table_payload = api_get(
                            f"/competitions/{quote(competition_id, safe='')}/table?"
                            + urlencode({"season_id": api_season})
                        )
                        if isinstance(table_payload, dict):
                            save_competition_table(competition_id, api_season, table_payload)
                    except Exception as exc:
                        if re.search(r"HTTP\s+(?:408|425|429|500|502|503|504)", str(exc), re.IGNORECASE):
                            stopped_for_time = True
                            LOG.warning("%s/%s tablo isteği ertelendi; sonraki çalışma deneyecek: %s",
                                        competition_id, api_season, str(exc)[:500])
                            break
                        LOG.warning("%s/%s tablosu alınamadı; kadro verisi korunuyor: %s",
                                    competition_id, api_season, str(exc)[:500])
            else:
                # Per-club checkpoints are already persisted; do not write a duplicate
                # state row when an empty/invalid roster intentionally remains pending.
                LOG.warning("%s/%s worker %s/%s kısmi: %s/%s atanmış takım.",
                            competition_id, api_season, worker_index + 1, worker_count,
                            len(assigned_club_ids & completed), len(assigned_club_ids))

        if stopped_for_time:
            break

    if failed_clubs:
        raise RuntimeError(
            f"İçe aktarma kısmi kaldı: {total_teams if TM_TEAMS_ONLY else total_players} kayıt işlendi; "
            f"{len(failed_clubs)} takım tamamlanamadı: " + ", ".join(failed_clubs[:20])
        )
    if stopped_for_time:
        if SQUAD_AUTO_CONTINUE and not TM_TEAMS_ONLY:
            if dispatch_squad_continuation():
                LOG.info("Sonraki çalışma checkpoint'ten devam edecek.")
            else:
                raise RuntimeError("Checkpoint kaydedildi ancak otomatik devam başlatılamadı.")
        else:
            raise RuntimeError("İşçi süre/upstream sınırına ulaştı; checkpoint kaydedildi, aynı shard yeniden çalıştırılmalı.")

    processed = total_teams if TM_TEAMS_ONLY else total_players
    LOG.info(
        "%s tamamlandı; bu worker'ın UPSERT ettiği %s %s.",
        "Takım listesi" if TM_TEAMS_ONLY else "Kadro aktarımı",
        processed, "takım" if TM_TEAMS_ONLY else "oyuncu",
    )
    return processed


def logged_run(force: bool = False) -> int:
    run = None
    started = time.monotonic()
    try:
        run = db_insert("tm_sync_runs", {
            "source": "felipeall",
            "mode": "import-league-teams-only" if TM_TEAMS_ONLY else "sync-squads-and-clubs",
            "status": "running",
        })
    except Exception as exc:
        LOG.warning("Çalışma kaydı açılamadı; kadro senkronizasyonu yine de denenecek: %s", exc)

    run_id = run.get("id") if isinstance(run, dict) else None
    try:
        count = sync_squads_and_clubs(force=force)
        if run_id:
            db_patch(f"tm_sync_runs?id=eq.{quote(str(run_id), safe='')}", {
                "status": "succeeded",
                "finished_at": datetime.now(timezone.utc).isoformat(),
                "message": (
                    f"Tamamlandı; UPSERT edilen takım: {count}"
                    if TM_TEAMS_ONLY else f"Tamamlandı; UPSERT edilen oyuncu: {count}"
                ),
                "details": {
                    "processed_count": count,
                    "worker_index": TM_WORKER_INDEX,
                    "worker_count": TM_WORKER_COUNT,
                    "teams_only": TM_TEAMS_ONLY,
                    "duration_seconds": round(time.monotonic() - started, 2),
                },
            })
        return count
    except Exception as exc:
        if run_id:
            try:
                db_patch(f"tm_sync_runs?id=eq.{quote(str(run_id), safe='')}", {
                    "status": "failed",
                    "finished_at": datetime.now(timezone.utc).isoformat(),
                    "error_count": 1,
                    "message": str(exc)[:1500],
                    "details": {"duration_seconds": round(time.monotonic() - started, 2)},
                })
            except Exception:
                pass
        raise


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--force", action="store_true", help="Bugünkü kulüp checkpoint'lerini yok say.")
    args = parser.parse_args()
    require_config()
    logged_run(force=args.force)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        LOG.exception("Kadro senkronizasyonu güvenli şekilde durdu: %s", exc)
        raise SystemExit(1)
