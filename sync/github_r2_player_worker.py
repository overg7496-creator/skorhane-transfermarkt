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
API = os.environ.get("TRANSFERMARKT_API_BASE", "https://transfermarkt-api.fly.dev").rstrip("/")
ROOT = f"transfermarkt-full/v2/{LEAGUE}/"
CF = f"https://api.cloudflare.com/client/v4/accounts/{ACCOUNT}/r2/buckets/{BUCKET}/objects/"
HEADERS = {"Authorization": f"Bearer {TOKEN}"}
API_HEADERS = {"Accept": "application/json", "User-Agent": "SkorHane-GitHub-Worker/1.0"}
session = requests.Session()

def r2_get(key):
    r = session.get(CF + quote(key, safe=""), headers=HEADERS, timeout=45)
    if r.status_code == 404:
        return None
    if r.status_code >= 400:
        raise RuntimeError(f"R2 GET {key}: HTTP {r.status_code} {r.text[:300]}")
    return r.content

def r2_put(key, data):
    if not isinstance(data, bytes):
        data = data.encode("utf-8")
    h = dict(HEADERS)
    h["Content-Type"] = "application/json"
    r = session.put(CF + quote(key, safe=""), headers=h, data=data, timeout=60)
    if r.status_code >= 400:
        raise RuntimeError(f"R2 PUT {key}: HTTP {r.status_code} {r.text[:300]}")

def get_json(key):
    raw = r2_get(key)
    return None if raw is None else json.loads(raw.decode("utf-8"))

def wait_for_api_slot():
    # Ten league pairs share the provider's 2-requests-per-3-seconds IP limit.
    # Both workers in one league may use the same slot (max 2 requests).
    # Each league gets another slot every 10 * 3.35 seconds.
    interval = 3.35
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

def player_endpoints(pid):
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
    for name in ("injuries", "matches"):
        page = 1
        while True:
            key = ROOT + f"players/{pid}/{name}/page-{page}.json"
            existing = r2_get(key)
            if existing is not None:
                try: payload = json.loads(existing.decode("utf-8"))
                except Exception: payload = None
            else:
                payload = None
            if payload is None:
                payload = api_get(f"/players/{quote(str(pid), safe='')}/{name}?page_number={page}")
                r2_put(key, json.dumps(payload, ensure_ascii=False, separators=(",", ":")))
                changed += 1
            last = payload.get("lastPageNumber", 1) if isinstance(payload, dict) else 1
            try: last = max(1, int(last))
            except (TypeError, ValueError): last = 1
            if page >= last: break
            page += 1
    return changed

def main():
    # Fail closed before any player work if R2 token lacks read access.
    index = get_json(ROOT + "players-index.json")
    if not isinstance(index, dict) or not isinstance(index.get("players"), list):
        raise RuntimeError(f"{LEAGUE}: players-index.json missing or invalid")
    players = index["players"]
    owned = [(i, p) for i, p in enumerate(players) if i % 2 == WORKER]
    print(f"{LEAGUE} worker {WORKER}: {len(owned)} / {len(players)} unique players (parity partition)")
    completed = 0
    failed = 0
    started = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    progress_key = ROOT + f"github-progress/worker-{WORKER}.json"
    r2_put(progress_key, json.dumps({"league": LEAGUE, "worker": WORKER, "status": "running", "assigned": len(owned), "completed": 0, "failed": 0, "startedAt": started}))
    for i, p in owned:
        pid = str(p["id"])
        try:
            count = player_endpoints(pid)
            completed += 1
            if completed % 5 == 0:
                print(f"{LEAGUE} worker {WORKER}: processed {completed}/{len(owned)}; latest index={i}; objects_added={count}")
        except Exception as e:
            # Record error, continue with next player; failed/missing data can be resumed.
            failed += 1
            r2_put(ROOT + f"players/{pid}/github-worker-error-{WORKER}.json",
                   json.dumps({"league": LEAGUE, "playerId": pid, "error": str(e), "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}))
            print(f"::warning::{LEAGUE} worker {WORKER} player {pid}: {e}")
        if completed % 5 == 0 or failed:
            r2_put(progress_key, json.dumps({"league": LEAGUE, "worker": WORKER, "status": "running", "assigned": len(owned), "completed": completed, "failed": failed, "updatedAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}))
    status = "completed" if failed == 0 else "completed_with_errors"
    r2_put(progress_key, json.dumps({"league": LEAGUE, "worker": WORKER, "status": status, "assigned": len(owned), "completed": completed, "failed": failed, "startedAt": started, "finishedAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}))
    print(f"{LEAGUE} worker {WORKER} complete: {completed}/{len(owned)} assigned players; failed={failed}")
    if failed:
        raise SystemExit(1)

if __name__ == "__main__":
    main()
