#!/usr/bin/env python3
"""Resume-safe Transfermarkt player archive worker for GitHub Actions.

Each league is split by stable player-index parity (worker 0/1). A player is
owned by exactly one worker. Existing R2 objects are validated and reused.
"""
import json, os, sys, time, random, math
from urllib.parse import quote
import requests

ACCOUNT = os.environ["CF_ACCOUNT_ID"]
BUCKET = os.environ.get("R2_BUCKET", "skorhane-test")
TOKEN = os.environ["CLOUDFLARE_API_TOKEN"]
LEAGUE = os.environ["LEAGUE_CODE"]
WORKER = int(os.environ["WORKER_PART"])
LEAGUE_SLOT = int(os.environ["LEAGUE_SLOT"])
RATE_LIMIT_BASE_EPOCH = float(os.environ["RATE_LIMIT_BASE_EPOCH"])
R2_WORKER_ID = int(os.environ["R2_WORKER_ID"])
R2_BASE_EPOCH = float(os.environ["R2_BASE_EPOCH"])
API = os.environ.get("TRANSFERMARKT_API_BASE", "https://transfermarkt-api.fly.dev").rstrip("/")
ROOT = f"transfermarkt-full/v2/{LEAGUE}/"
CF = f"https://api.cloudflare.com/client/v4/accounts/{ACCOUNT}/r2/buckets/{BUCKET}/objects/"
HEADERS = {"Authorization": f"Bearer {TOKEN}"}
API_HEADERS = {"Accept": "application/json", "User-Agent": "SkorHane-GitHub-Worker/1.0"}
session = requests.Session()

def wait_for_r2_slot():
    # The Cloudflare API object endpoint also rate-limits. Give each of the
    # 20 workers a permanent slot, 0.4s apart: max 2.5 R2 requests/second
    # across this run, with each worker reusing its slot every 8 seconds.
    interval = 0.4
    cycle = 20 * interval
    first_slot = R2_BASE_EPOCH + R2_WORKER_ID * interval
    now = time.time()
    if now <= first_slot:
        target = first_slot
    else:
        cycles = math.ceil((now - first_slot) / cycle)
        target = first_slot + cycles * cycle
    delay = target - time.time()
    if delay > 0:
        time.sleep(delay)

def r2_request(method, key, data=None, headers=None, timeout=60):
    url = CF + quote(key, safe="")
    last = None
    for attempt in range(12):
        wait_for_r2_slot()
        try:
            r = session.request(method, url, headers=headers or HEADERS,
                                data=data, timeout=timeout)
        except requests.RequestException as e:
            last = e
            time.sleep(min(60, 2 ** attempt) + random.uniform(0.5, 2.0))
            continue
        if r.status_code == 404 and method == "GET":
            return None
        if r.status_code == 429 or r.status_code in (408, 500, 502, 503, 504):
            retry_after = r.headers.get("Retry-After")
            try:
                server_wait = float(retry_after) if retry_after else 0.0
            except (TypeError, ValueError):
                server_wait = 0.0
            backoff = min(60, 2 ** min(attempt, 6))
            delay = max(server_wait, backoff if r.status_code != 429 else 5.0)
            delay += random.uniform(0.5, 2.0)
            last = RuntimeError(f"HTTP {r.status_code}: {r.text[:200]}")
            print(f"::warning::Cloudflare R2 {method} rate/server limit for {key}; retry {attempt + 1}/12 in {delay:.1f}s")
            time.sleep(delay)
            continue
        if r.status_code >= 400:
            raise RuntimeError(f"R2 {method} {key}: HTTP {r.status_code} {r.text[:300]}")
        return r if method != "GET" else r.content
    raise RuntimeError(f"R2 {method} {key} failed after retries: {last}")

def r2_get(key):
    result = r2_request("GET", key, timeout=45)
    return result

def r2_put(key, data):
    if not isinstance(data, bytes):
        data = data.encode("utf-8")
    h = dict(HEADERS)
    h["Content-Type"] = "application/json"
    r2_request("PUT", key, data=data, headers=h, timeout=60)

def get_json(key):
    raw = r2_get(key)
    return None if raw is None else json.loads(raw.decode("utf-8"))

def wait_for_api_slot():
    # Ten league pairs share the provider's 2-requests-per-3-seconds IP limit.
    # Both workers in one league may use the same slot (max 2 requests).
    # Each league gets another slot every 10 * 3.35 seconds.
    interval = 3.15
    cycle = 10 * interval
    first_slot = RATE_LIMIT_BASE_EPOCH + LEAGUE_SLOT * interval
    now = time.time()
    if now <= first_slot:
        target = first_slot
    else:
        cycles = math.ceil((now - first_slot) / cycle)
        target = first_slot + cycles * cycle
    delay = target - time.time()
    if delay > 0:
        time.sleep(delay)

def api_get(path):
    url = API + path
    last = None
    for attempt in range(8):
        try:
            wait_for_api_slot()
            r = session.get(url, headers=API_HEADERS, timeout=60)
            if r.status_code == 429:
                wait = r.headers.get("Retry-After")
                try: delay = max(3.3, float(wait))
                except (TypeError, ValueError): delay = 3.3 * (attempt + 1)
                time.sleep(delay + random.uniform(0.1, 0.7))
                last = RuntimeError(f"HTTP 429: {r.text[:200]}")
                continue
            if r.status_code in (500, 502, 503, 504):
                time.sleep(min(30, 2 ** attempt) + random.uniform(0.1, 0.7))
                last = RuntimeError(f"HTTP {r.status_code}: {r.text[:200]}")
                continue
            r.raise_for_status()
            return r.json()
        except (requests.RequestException, ValueError) as e:
            last = e
            time.sleep(min(30, 2 ** attempt) + random.uniform(0.1, 0.7))
    raise RuntimeError(f"API failed after retries: {url}: {last}")

def fetch_if_missing(key, path):
    old = r2_get(key)
    if old is not None:
        try:
            json.loads(old.decode("utf-8"))
            return False
        except Exception:
            pass
    payload = api_get(path)
    r2_put(key, json.dumps(payload, ensure_ascii=False, separators=(",", ":")))
    return True

def player_core_endpoints(pid):
    """Fetch the player's identity, profile, stats, value, transfers and non-match history first."""
    p = quote(str(pid), safe="")
    fixed = [
        ("profile", f"/players/{p}/profile"),
        ("stats", f"/players/{p}/stats"),
        ("market_value", f"/players/{p}/market_value"),
        ("transfers", f"/players/{p}/transfers"),
        ("achievements", f"/players/{p}/achievements"),
        ("national_career", f"/players/{p}/national_career"),
    ]
    changed = 0
    for name, path in fixed:
        key = ROOT + f"players/{pid}/{name}.json"
        if fetch_if_missing(key, path): changed += 1

    page = 1
    while True:
        key = ROOT + f"players/{pid}/injuries/page-{page}.json"
        existing = r2_get(key)
        if existing is not None:
            try: payload = json.loads(existing.decode("utf-8"))
            except Exception: payload = None
        else:
            payload = None
        if payload is None:
            payload = api_get(f"/players/{p}/injuries?page_number={page}")
            r2_put(key, json.dumps(payload, ensure_ascii=False, separators=(",", ":")))
            changed += 1
        last = payload.get("lastPageNumber", 1) if isinstance(payload, dict) else 1
        try: last = max(1, int(last))
        except (TypeError, ValueError): last = 1
        if page >= last: break
        page += 1
    return changed

def player_match_endpoints(pid):
    """Fetch full paginated career match history after core profile data is saved."""
    p = quote(str(pid), safe="")
    changed = 0
    page = 1
    while True:
        key = ROOT + f"players/{pid}/matches/page-{page}.json"
        existing = r2_get(key)
        if existing is not None:
            try: payload = json.loads(existing.decode("utf-8"))
            except Exception: payload = None
        else:
            payload = None
        if payload is None:
            payload = api_get(f"/players/{p}/matches?page_number={page}")
            r2_put(key, json.dumps(payload, ensure_ascii=False, separators=(",", ":")))
            changed += 1
        last = payload.get("lastPageNumber", 1) if isinstance(payload, dict) else 1
        try: last = max(1, int(last))
        except (TypeError, ValueError): last = 1
        if page >= last: break
        page += 1
    return changed

def player_archive_complete(pid):
    """Return True only when every required core and paginated archive object exists and parses."""
    fixed = ("profile", "stats", "market_value", "transfers", "achievements", "national_career")
    for name in fixed:
        raw = r2_get(ROOT + f"players/{pid}/{name}.json")
        if raw is None:
            return False
        try:
            payload = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            return False
        if payload is None:
            return False

    def pages_complete(kind):
        first = r2_get(ROOT + f"players/{pid}/{kind}/page-1.json")
        if first is None:
            return False
        try:
            payload = json.loads(first.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            return False
        if payload is None:
            return False
        last = payload.get("lastPageNumber", 1) if isinstance(payload, dict) else 1
        try:
            last = max(1, int(last))
        except (TypeError, ValueError):
            return False
        for page in range(2, last + 1):
            raw = r2_get(ROOT + f"players/{pid}/{kind}/page-{page}.json")
            if raw is None:
                return False
            try:
                page_payload = json.loads(raw.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                return False
            if page_payload is None:
                return False
        return True

    return pages_complete("injuries") and pages_complete("matches")


def r2_list_keys(prefix):
    """List existing player objects once, instead of issuing a GET for every file."""
    url = CF.rstrip("/")
    keys = set()
    cursor = None
    while True:
        params = {"prefix": prefix, "per_page": 1000}
        if cursor:
            params["cursor"] = cursor
        response = None
        last = None
        for attempt in range(12):
            wait_for_r2_slot()
            try:
                response = session.get(url, headers=HEADERS, params=params, timeout=90)
            except requests.RequestException as e:
                last = e
                time.sleep(min(60, 2 ** attempt) + random.uniform(0.5, 2.0))
                continue
            if response.status_code == 429 or response.status_code in (408, 500, 502, 503, 504):
                delay = min(60, 2 ** min(attempt, 6))
                if response.status_code == 429:
                    delay = max(5.0, delay)
                last = RuntimeError(f"HTTP {response.status_code}: {response.text[:200]}")
                time.sleep(delay + random.uniform(0.5, 2.0))
                continue
            if response.status_code >= 400:
                raise RuntimeError(f"R2 LIST {prefix}: HTTP {response.status_code} {response.text[:300]}")
            break
        else:
            raise RuntimeError(f"R2 LIST {prefix} failed after retries: {last}")
        body = response.json()
        if not body.get("success"):
            raise RuntimeError(f"R2 LIST {prefix} failed: {body.get('errors')}")
        for item in body.get("result", []):
            key = item.get("key")
            if key:
                keys.add(key)
        info = body.get("result_info") or {}
        if not info.get("is_truncated"):
            break
        cursor = info.get("cursor")
        if not cursor:
            raise RuntimeError(f"R2 LIST {prefix}: truncated response has no cursor")
    return keys


def player_archive_complete_from_keys(pid, keys):
    """Check required fixed keys and every injury/match page using one listing plus two page-1 reads."""
    fixed = ("profile", "stats", "market_value", "transfers", "achievements", "national_career")
    for name in fixed:
        if ROOT + f"players/{pid}/{name}.json" not in keys:
            return False

    for kind in ("injuries", "matches"):
        first_key = ROOT + f"players/{pid}/{kind}/page-1.json"
        if first_key not in keys:
            return False
        try:
            payload = get_json(first_key)
        except (UnicodeDecodeError, json.JSONDecodeError):
            return False
        if not isinstance(payload, dict):
            return False
        try:
            last = max(1, int(payload.get("lastPageNumber", 1)))
        except (TypeError, ValueError):
            return False
        for page in range(2, last + 1):
            if ROOT + f"players/{pid}/{kind}/page-{page}.json" not in keys:
                return False
    return True


def main():
    # Fail closed before any player work if R2 token lacks read access.
    index = get_json(ROOT + "players-index.json")
    if not isinstance(index, dict) or not isinstance(index.get("players"), list):
        raise RuntimeError(f"{LEAGUE}: players-index.json missing or invalid")
    # Deduplicate by Transfermarkt ID before partitioning so duplicate index rows
    # cannot send the same player to both workers.
    unique_players = []
    seen_ids = set()
    for player in index["players"]:
        if not isinstance(player, dict) or player.get("id") is None:
            raise RuntimeError(f"{LEAGUE}: invalid player row in players-index.json: {player!r}")
        pid = str(player["id"])
        if pid not in seen_ids:
            seen_ids.add(pid)
            unique_players.append(player)
    # Worker 0 audits every player exactly once and publishes a run-scoped
    # missing-player queue. Worker 1 waits for that queue. Both workers then
    # split ONLY the incomplete IDs, so completed players are never assigned.
    run_id = os.environ["GITHUB_RUN_ID"]
    queue_key = ROOT + f"github-work-queue/run-{run_id}/missing-player-ids.json"
    if WORKER == 0:
        # One paginated R2 listing discovers all present keys. Only the two
        # first-page JSON files per player are fetched to learn pagination ends.
        existing_keys = r2_list_keys(ROOT + "players/")
        print(f"{LEAGUE}: R2 key audit found {len(existing_keys)} player objects", flush=True)
        missing_ids = []
        for i, player in enumerate(unique_players):
            pid = str(player["id"])
            if player_archive_complete_from_keys(pid, existing_keys):
                print(f"{LEAGUE}: AUDIT complete; skip player={pid}; index={i}", flush=True)
            else:
                missing_ids.append(pid)
                print(f"{LEAGUE}: AUDIT incomplete; queue player={pid}; index={i}", flush=True)
        manifest = {
            "league": LEAGUE,
            "runId": run_id,
            "totalPlayers": len(unique_players),
            "completedSkipped": len(unique_players) - len(missing_ids),
            "missingPlayerIds": missing_ids,
            "createdAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        }
        r2_put(queue_key, json.dumps(manifest, ensure_ascii=False, separators=(",", ":")))
        print(f"{LEAGUE}: audit finished; incomplete={len(missing_ids)}; split sizes={len(missing_ids[::2])}/{len(missing_ids[1::2])}", flush=True)
    else:
        deadline = time.time() + 120 * 60
        manifest = None
        while time.time() < deadline:
            raw = r2_get(queue_key)
            if raw is not None:
                try:
                    candidate = json.loads(raw.decode("utf-8"))
                    if candidate.get("league") == LEAGUE and str(candidate.get("runId")) == run_id and isinstance(candidate.get("missingPlayerIds"), list):
                        manifest = candidate
                        break
                except (UnicodeDecodeError, json.JSONDecodeError, AttributeError):
                    pass
            print(f"{LEAGUE} worker 1: waiting for worker 0 missing-player audit...", flush=True)
            time.sleep(10)
        if manifest is None:
            raise RuntimeError(f"{LEAGUE}: timed out waiting for run-scoped missing-player queue from worker 0")

    if WORKER == 0:
        # Worker 0 has just created the manifest; read the exact same object
        # back so both workers consume the identical serialized queue.
        raw = r2_get(queue_key)
        manifest = json.loads(raw.decode("utf-8")) if raw is not None else None
    if not isinstance(manifest, dict) or manifest.get("league") != LEAGUE or str(manifest.get("runId")) != run_id:
        raise RuntimeError(f"{LEAGUE}: missing-player queue is absent or belongs to another run")

    missing_ids = [str(pid) for pid in manifest["missingPlayerIds"]]
    player_by_id = {str(player["id"]): (i, player) for i, player in enumerate(unique_players)}
    assigned_ids = missing_ids[WORKER::2]
    pending = [player_by_id[pid] for pid in assigned_ids if pid in player_by_id]
    skipped_completed = int(manifest.get("completedSkipped", len(unique_players) - len(missing_ids)))
    print(f"{LEAGUE} worker {WORKER}: total_unique={len(unique_players)}; incomplete_total={len(missing_ids)}; assigned_incomplete={len(pending)}; completed_skipped={skipped_completed}", flush=True)
    core_completed = 0
    completed = 0
    failed = 0
    started = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    progress_key = ROOT + f"github-progress/worker-{WORKER}.json"
    def write_progress(stage, current_pid=None):
        now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        r2_put(progress_key, json.dumps({
            "league": LEAGUE, "worker": WORKER, "status": "running",
            "assigned": len(pending), "totalPlayers": len(unique_players), "skippedCompleted": skipped_completed, "completed": core_completed,
            "coreCompleted": core_completed, "fullCompleted": completed,
            "failed": failed, "stage": stage, "currentPlayerId": current_pid,
            "startedAt": started, "updatedAt": now
        }))
    core_failed_ids = set()
    write_progress("starting_core")
    # Phase 1: finish the profile/stat/value/transfer/injury data for every
    # assigned player before spending API calls on long match-history pages.
    for i, player in pending:
        pid = str(player["id"])
        try:
            added = player_core_endpoints(pid)
            core_completed += 1
            write_progress("core_complete", pid)
            print(f"{LEAGUE} worker {WORKER}: core {core_completed}/{len(pending)}; player={pid}; index={i}; objects_added={added}", flush=True)
        except Exception as e:
            failed += 1
            core_failed_ids.add(pid)
            r2_put(ROOT + f"players/{pid}/github-worker-error-{WORKER}.json",
                   json.dumps({"league": LEAGUE, "playerId": pid, "stage": "core", "error": str(e), "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}))
            write_progress("core_error", pid)
            print(f"::warning::{LEAGUE} worker {WORKER} core player {pid}: {e}", flush=True)

    # Phase 2: collect full paginated career match history after all players'
    # core records have been saved, so one player's long history cannot hide
    # progress for the rest of the squad.
    for i, player in pending:
        pid = str(player["id"])
        try:
            match_added = player_match_endpoints(pid)
            completed += 1
            write_progress("match_history_complete", pid)
            print(f"{LEAGUE} worker {WORKER}: match history {completed}/{len(pending)}; player={pid}; match_objects_added={match_added}", flush=True)
        except Exception as e:
            failed += 1
            r2_put(ROOT + f"players/{pid}/github-worker-error-{WORKER}.json",
                   json.dumps({"league": LEAGUE, "playerId": pid, "stage": "matches", "error": str(e), "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}))
            write_progress("match_history_error", pid)
            print(f"::warning::{LEAGUE} worker {WORKER} match history player {pid}: {e}", flush=True)
    status = "completed" if failed == 0 else "completed_with_errors"
    r2_put(progress_key, json.dumps({
        "league": LEAGUE, "worker": WORKER, "status": status,
        "assigned": len(pending), "totalPlayers": len(unique_players), "skippedCompleted": skipped_completed, "completed": core_completed,
        "coreCompleted": core_completed, "fullCompleted": completed,
        "failed": failed, "stage": "finished", "startedAt": started,
        "finishedAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    }))
    print(f"{LEAGUE} worker {WORKER} complete: core={core_completed}/{len(pending)}; full={completed}/{len(pending)}; skipped={skipped_completed}; failed={failed}", flush=True)
    if failed:
        raise SystemExit(1)

if __name__ == "__main__":
    main()
