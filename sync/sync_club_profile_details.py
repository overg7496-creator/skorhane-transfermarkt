#!/usr/bin/env python3
"""Seed verified Transfermarkt club profile fields and honours into the isolated club-detail table.

This is deliberately a manual workflow. The database storage preflight must pass
before any club data is written. No player-profile tables are changed.
"""
from __future__ import annotations

import json
import logging
import re
from typing import Any
from urllib.parse import quote

import sync_squads_and_clubs as source

LOG = logging.getLogger("skorhane.club-profile-details")
LOG.setLevel(logging.INFO)
if not LOG.handlers:
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    LOG.addHandler(handler)

COMPETITIONS = ("TR1", "TR2", "GB1", "ES1", "L1", "IT1", "FR1")
SEASON = source.os.getenv("TM_CLUB_PROFILE_SEASON", "2026").strip()


def text_value(value: Any) -> str:
    if isinstance(value, dict):
        value = source.get_value(value, "name", "displayName", "value")
    return str(value).strip() if value is not None else ""


def numeric_year(value: Any) -> int | None:
    if value is None:
        return None
    match = re.search(r"\b(?:18|19|20)\d{2}\b", str(value))
    if not match:
        return None
    year = int(match.group(0))
    return year if 1800 <= year <= 2100 else None


def compact_achievement_rows(payload: Any) -> tuple[list[dict[str, Any]], int]:
    raw = source.get_value(payload, "achievements")
    if not isinstance(raw, list):
        raise RuntimeError("Transfermarkt kulüp başarı yanıtında achievements listesi yok.")
    rows: list[dict[str, Any]] = []
    championships = 0
    seen: set[str] = set()
    for item in raw:
        if not isinstance(item, dict):
            continue
        title = text_value(item.get("title"))
        if not title:
            continue
        key = title.casefold()
        if key in seen:
            continue
        seen.add(key)
        try:
            count = max(0, int(item.get("count") or 0))
        except (TypeError, ValueError):
            count = 0
        details: list[dict[str, Any]] = []
        for detail in item.get("details") or []:
            if not isinstance(detail, dict):
                continue
            compact_detail: dict[str, Any] = {}
            for field in ("season", "club", "competition"):
                value = detail.get(field)
                if isinstance(value, dict):
                    entity = {
                        "id": text_value(value.get("id")),
                        "name": text_value(value.get("name")),
                    }
                    if entity["id"] or entity["name"]:
                        compact_detail[field] = entity
                elif value is not None:
                    compact_detail[field] = text_value(value)
            if compact_detail:
                details.append(compact_detail)
        rows.append({"title": title, "count": count, "details": details})
        normalized = title.casefold()
        if re.search(r"winner|champion", normalized) and not re.search(
            r"runner[- ]?up|third place|participat", normalized
        ):
            championships += count
    return rows, championships


def storage_preflight() -> None:
    raw = source.db_rpc("tm_storage_budget_status", {})
    status = json.loads(raw.decode("utf-8") if isinstance(raw, bytes) else raw or "{}")
    db_bytes = int(status.get("database_bytes") or 0)
    wal_bytes = int(status.get("wal_bytes") or 0)
    combined_bytes = int(status.get("database_plus_wal_bytes") or db_bytes + wal_bytes)
    db_soft = int(status.get("soft_limit_bytes") or 300 * 1024 * 1024)
    wal_soft = int(status.get("wal_soft_limit_bytes") or 250 * 1024 * 1024)
    combined_soft = int(status.get("combined_soft_limit_bytes") or 550 * 1024 * 1024)
    if db_bytes >= db_soft or wal_bytes >= wal_soft or combined_bytes >= combined_soft:
        raise RuntimeError(
            "Storage preflight blocked club import: "
            f"DB={db_bytes/1048576:.1f} MiB (soft {db_soft/1048576:.1f}), "
            f"WAL={wal_bytes/1048576:.1f} MiB (soft {wal_soft/1048576:.1f}), "
            f"total={combined_bytes/1048576:.1f} MiB (soft {combined_soft/1048576:.1f})."
        )
    LOG.info(
        "Storage preflight OK: DB %.1f MiB, WAL %.1f MiB, total %.1f MiB.",
        db_bytes / 1048576, wal_bytes / 1048576, combined_bytes / 1048576,
    )


def load_clubs() -> list[dict[str, str]]:
    query = (
        "tm_profile_seed_memberships?select=club_id,club_name,competition_id,season_id"
        f"&season_id=eq.{SEASON}&competition_id=in.({','.join(COMPETITIONS)})"
        "&order=club_name.asc"
    )
    rows = source.db_get(query)
    clubs: dict[str, dict[str, str]] = {}
    for row in rows if isinstance(rows, list) else []:
        club_id = str(row.get("club_id") or "").strip()
        name = str(row.get("club_name") or "").strip()
        if club_id.isdigit() and name:
            clubs.setdefault(club_id, {"club_id": club_id, "name": name})
    return sorted(clubs.values(), key=lambda row: row["name"].casefold())


def sync_club(club: dict[str, str]) -> bool:
    club_id, name = club["club_id"], club["name"]
    compact_profile: dict[str, Any] = {"club_id": club_id, "club_name": name}
    founded_year: int | None = None

    try:
        profile_response = source.api_get(f"/clubs/{quote(club_id, safe='')}/profile")
        profile = profile_response if isinstance(profile_response, dict) else {}
        stadium = source.get_value(profile, "stadium") or {}
        squad = source.get_value(profile, "squad") or {}
        league = source.get_value(profile, "league") or {}
        coach = source.get_value(profile, "coach") or {}
        founded_year = numeric_year(source.get_value(
            profile, "founded_year", "foundedYear", "foundation_year", "foundationYear", "foundedOn"
        ))
        fields = {
            "official_name": text_value(source.get_value(profile, "official_name", "officialName")),
            "short_name": text_value(source.get_value(profile, "short_name", "shortName")),
            "abbreviation": text_value(profile.get("abbreviation")),
            "club_code": text_value(source.get_value(profile, "club_code", "clubCode")),
            "logo_url": text_value(profile.get("image")),
            "country": text_value(source.get_value(league, "country_name", "countryName")),
            "league_name": text_value(league.get("name")),
            "league_tier": text_value(league.get("tier")),
            "coach_name": text_value(coach.get("name")),
            "stadium_name": text_value(stadium.get("name")) or text_value(source.get_value(profile, "stadium_name", "stadiumName")),
            "stadium_capacity": source.get_value(stadium, "capacity") or source.get_value(profile, "stadium_seats", "stadiumSeats"),
            "stadium_build_year": source.get_value(stadium, "build_year", "buildYear"),
            "squad_size": squad.get("size"),
            "average_age": source.get_value(squad, "average_age", "averageAge"),
            "current_market_value": source.get_value(profile, "current_market_value", "currentMarketValue"),
        }
        compact_profile.update({key: value for key, value in fields.items() if value not in (None, "")})
    except Exception as exc:
        LOG.warning("%s (%s) profil alanları alınamadı; başarı kaydı yine denenecek: %s", name, club_id, str(exc)[:220])

    achievements: list[dict[str, Any]] = []
    championships: int | None = None
    try:
        response = source.api_get(f"/clubs/{quote(club_id, safe='')}/achievements")
        achievements, championships = compact_achievement_rows(response)
    except Exception as exc:
        LOG.warning("%s (%s) başarıları alınamadı: %s", name, club_id, str(exc)[:220])

    source.db_rpc("tm_upsert_club_profile_detail", {
        "p_club_id": club_id,
        "p_name": name,
        "p_founded_year": founded_year,
        "p_championships": championships,
        "p_achievements": achievements,
        "p_profile": compact_profile,
    })
    LOG.info("%s (%s): %s başarı başlığı, %s şampiyonluk", name, club_id, len(achievements), championships)
    return bool(achievements or compact_profile)


def main() -> int:
    source.require_config()
    storage_preflight()
    clubs = load_clubs()
    if not clubs:
        raise RuntimeError("2026/27 Transfermarkt kulüp dizininde takım bulunamadı.")
    LOG.info("%s kulüp başarı ve profil kaydı kontrol edilecek.", len(clubs))
    success = 0
    for index, club in enumerate(clubs, 1):
        if sync_club(club):
            success += 1
        LOG.info("İlerleme: %s/%s", index, len(clubs))
    LOG.info("%s kulübün Transfermarkt ayrıntıları işlendi.", success)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
