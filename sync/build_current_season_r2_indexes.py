#!/usr/bin/env python3
"""Build strict 2026/27 current-squad indexes for six leagues in Cloudflare R2.

Only season-scoped competition club lists and club player lists are accepted.
The existing index is backed up before replacement. No Supabase calls are made.
"""
import json
import os
import re
import sys
import time
from collections import defaultdict
from datetime import datetime, timezone
from urllib.parse import quote

import requests

ACCOUNT = os.environ["CF_ACCOUNT_ID"]
TOKEN = os.environ["CLOUDFLARE_API_TOKEN"]
BUCKET = os.getenv("R2_BUCKET", "skorhane-test")
API = os.getenv("TRANSFERMARKT_API_BASE", "https://transfermarkt-api.fly.dev").rstrip("/")
SEASON = os.getenv("TM_SEASON_ID", "2026")
LEAGUES = [x.strip().upper() for x in os.getenv("TM_LEAGUES", "L2,TR3B,TR3K,TR4A,TR4B,TR4C").split(",") if x.strip()]
# TR3K is the project legacy alias for Transfermarkt official TR3A (2.Lig Kirmizi).
API_LEAGUE_IDS = {"TR3B": "TR3A", "TR3K": "TR3B"}
ROOT = "transfermarkt-full/v2"
R2 = f"https://api.cloudflare.com/client/v4/accounts/{ACCOUNT}/r2/buckets/{BUCKET}/objects/"
HEADERS = {"Authorization": f"Bearer {TOKEN}", "Accept": "application/json"}
API_HEADERS = {"Accept": "application/json", "User-Agent": "SkorHane-CurrentSquad-Indexer/1.0"}
session = requests.Session()
last_api_call = 0.0

def api_get(path):
    global last_api_call
    wait = 3.25 - (time.monotonic() - last_api_call)
    if wait > 0:
        time.sleep(wait)
    url = API + path
    last = None
    for attempt in range(8):
        try:
            response = session.get(url, headers=API_HEADERS, timeout=60)
            last_api_call = time.monotonic()
            if response.status_code == 429:
                delay = response.headers.get("Retry-After")
                time.sleep(max(3.5, float(delay) if delay and delay.isdigit() else 3.5 * (attempt + 1)))
                last = RuntimeError(f"HTTP 429 {path}")
                continue
            if response.status_code in (408, 500, 502, 503, 504):
                time.sleep(min(45, 2 ** attempt))
                last = RuntimeError(f"HTTP {response.status_code} {path}")
                continue
            response.raise_for_status()
            data = response.json()
            if not isinstance(data, dict):
                raise RuntimeError(f"Unexpected response type for {path}: {type(data).__name__}")
            return data
        except (requests.RequestException, ValueError) as exc:
            last = exc
            if attempt < 7:
                time.sleep(min(45, 2 ** attempt))
    raise RuntimeError(f"API request failed: {url}: {last}")

def r2_request(method, key, data=None):
    url = R2 + quote(key, safe="")
    last = None
    for attempt in range(8):
        try:
            response = session.request(method, url, headers=HEADERS, data=data, timeout=60)
            if response.status_code == 404 and method == "GET":
                return None
            if response.status_code in (408, 429, 500, 502, 503, 504):
                time.sleep(min(45, 2 ** attempt))
                last = RuntimeError(f"R2 HTTP {response.status_code}")
                continue
            response.raise_for_status()
            return response.content if method == "GET" else True
        except requests.RequestException as exc:
            last = exc
            time.sleep(min(45, 2 ** attempt))
    raise RuntimeError(f"R2 {method} failed for {key}: {last}")

def getv(obj, *keys):
    if not isinstance(obj, dict):
        return None
    for key in keys:
        value = obj.get(key)
        if value is not None and value != "":
            return value
    return None

def textv(value):
    if isinstance(value, dict):
        value = getv(value, "name", "displayName", "value")
    return str(value).strip() if value is not None else ""

def season_matches(value):
    raw = str(value or "").strip().replace("–", "/").replace("-", "/")
    m = re.search(r"(?:19|20)\d{2}", raw)
    return bool(m and m.group(0) == SEASON)

def fetch_league(league):
    source_league = API_LEAGUE_IDS.get(league, league)
    comp = api_get(f"/competitions/{quote(source_league, safe='')}/clubs?season_id={quote(SEASON, safe='')}")
    clubs = getv(comp, "clubs")
    actual_season = getv(comp, "season_id", "seasonId")
    if not isinstance(clubs, list) or not clubs:
        raise RuntimeError(f"{league}: season {SEASON} returned no clubs")
    if actual_season is not None and not season_matches(actual_season):
        raise RuntimeError(f"{league}: API season mismatch: requested={SEASON}, returned={actual_season}")
    competition_name = textv(getv(comp, "name")) or league
    rows = []
    seen_in_league = set()
    for club in clubs:
        club_id = textv(getv(club, "id", "clubId", "club_id"))
        club_name = textv(getv(club, "name", "clubName", "club_name"))
        if not club_id or not club_name:
            raise RuntimeError(f"{league}: club row missing id/name: {club!r}")
        payload = api_get(f"/clubs/{quote(club_id, safe='')}/players?season_id={quote(SEASON, safe='')}")
        players = getv(payload, "players")
        if not isinstance(players, list):
            raise RuntimeError(f"{league}/{club_name}: season squad response has no players array")
        for player in players:
            pid = textv(getv(player, "id", "playerId", "player_id", "tm_id"))
            name = textv(getv(player, "name", "playerName", "player_name"))
            if not pid.isdigit() or not name:
                raise RuntimeError(f"{league}/{club_name}: invalid player identity: {player!r}")
            if pid in seen_in_league:
                raise RuntimeError(f"{league}: duplicate player ID {pid} returned by multiple clubs")
            seen_in_league.add(pid)
            row = dict(player)
            row.update({
                "id": pid,
                "name": name,
                "clubId": club_id,
                "clubName": club_name,
                "competitionId": league,
                "sourceCompetitionId": source_league,
                "competitionName": competition_name,
                "seasonId": SEASON,
                "currentSeason": True,
                "source": {"provider": "Transfermarkt season-scoped club squad", "seasonId": SEASON, "currentSeason": True},
            })
            rows.append(row)
    return {
        "league": league,
        "competitionId": league,
        "sourceCompetitionId": source_league,
        "competitionName": competition_name,
        "seasonId": SEASON,
        "seasonLabel": f"{SEASON}/{str(int(SEASON) + 1)[-2:]}",
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "totalPlayers": len(rows),
        "players": rows,
    }

def main():
    if not SEASON.isdigit() or len(SEASON) != 4:
        raise RuntimeError("TM_SEASON_ID must be a four-digit season start year")
    if len(set(LEAGUES)) != len(LEAGUES):
        raise RuntimeError("Duplicate league codes configured")
    built = {}
    all_ids = defaultdict(list)
    for league in LEAGUES:
        print(f"FETCH {league} season={SEASON}", flush=True)
        index = fetch_league(league)
        built[league] = index
        for row in index["players"]:
            all_ids[row["id"]].append((league, row["clubName"], row["name"]))
        print(f"VALIDATED {league}: clubs squad players={index['totalPlayers']}", flush=True)

    conflicts = {pid: refs for pid, refs in all_ids.items() if len(refs) > 1}
    if conflicts:
        examples = list(conflicts.items())[:50]
        raise RuntimeError(
            "Cross-league/club duplicate player IDs detected; no index was changed. "
            + json.dumps(examples, ensure_ascii=False)
        )

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    # Validate every league before writing any canonical index.
    for league, index in built.items():
        canonical = f"{ROOT}/{league}/players-index.json"
        backup = f"{ROOT}/{league}/players-index-legacy-{stamp}.json"
        old = r2_request("GET", canonical)
        if old is not None:
            json.loads(old.decode("utf-8"))
            r2_request("PUT", backup, old)
            print(f"BACKUP {league}: {backup}", flush=True)
        body = json.dumps(index, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        r2_request("PUT", canonical, body)
        print(f"WRITE {league}: current-season-only players={index['totalPlayers']}", flush=True)

    total = sum(x["totalPlayers"] for x in built.values())
    print(f"SUCCESS season={SEASON}/{str(int(SEASON)+1)[-2:]} leagues={len(built)} unique_players={total}", flush=True)

if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"::error::{exc}", file=sys.stderr, flush=True)
        raise
