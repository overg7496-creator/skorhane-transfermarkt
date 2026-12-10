#!/usr/bin/env python3
"""Player-only missing-field worker. No team or club data is fetched."""
import json, math, os, random, sys, time
from urllib.parse import quote
import requests

ACCOUNT=os.environ["CF_ACCOUNT_ID"]
TOKEN=os.environ["CLOUDFLARE_API_TOKEN"]
BUCKET=os.getenv("R2_BUCKET","skorhane-test")
LEAGUE=os.environ["LEAGUE_CODE"].upper()
WORKER_ID=int(os.environ["WORKER_ID"])
RUN_TAG=os.environ["RUN_TAG"]
API=os.getenv("TRANSFERMARKT_API_BASE","https://transfermarkt-api.fly.dev").rstrip("/")
ROOT=f"transfermarkt-full/v2/{LEAGUE}/"
RUN_ROOT=f"transfermarkt-full/v2/_player-fields-runs/{RUN_TAG}/{LEAGUE}/"
CF=f"https://api.cloudflare.com/client/v4/accounts/{ACCOUNT}/r2/buckets/{BUCKET}/objects/"
HEADERS={"Authorization":f"Bearer {TOKEN}"}
JSON_HEADERS={**HEADERS,"Content-Type":"application/json"}
API_HEADERS={"Accept":"application/json","User-Agent":"SkorHane-PlayerFields-20Worker/1.0"}
API_INTERVAL=float(os.getenv("API_INTERVAL_SECONDS","3.15"))
R2_SLOT_COUNT=max(1,int(os.getenv("R2_SLOT_COUNT","20")))
R2_SLOT_INTERVAL=float(os.getenv("R2_SLOT_INTERVAL_SECONDS","0.4"))
R2_BASE_EPOCH=float(os.getenv("R2_BASE_EPOCH",str(time.time()+5)))
session=requests.Session()
last_api_call=0.0
api_calls=0

def wait_r2():
    cycle=R2_SLOT_COUNT*R2_SLOT_INTERVAL
    first=R2_BASE_EPOCH+WORKER_ID*R2_SLOT_INTERVAL
    now=time.time()
    target=first if now<=first else first+math.ceil((now-first)/cycle)*cycle
    if target>time.time(): time.sleep(target-time.time())

def r2_request(method,key,data=None,timeout=60):
    url=CF+quote(key,safe="/")
    last=None
    for attempt in range(10):
        wait_r2()
        try:
            r=session.request(method,url,headers=JSON_HEADERS if method=="PUT" else HEADERS,data=data,timeout=timeout)
        except requests.RequestException as e:
            last=e; time.sleep(min(45,2**attempt)+random.uniform(.2,1)); continue
        if r.status_code==404 and method=="GET": return None
        if r.status_code in (408,429,500,502,503,504):
            try: retry=float(r.headers.get("Retry-After") or 0)
            except (TypeError,ValueError): retry=0
            last=RuntimeError(f"R2 HTTP {r.status_code}: {r.text[:200]}")
            time.sleep(max(retry,min(45,2**min(attempt,6)))+random.uniform(.2,1)); continue
        if r.status_code>=400: raise RuntimeError(f"R2 {method} {key}: HTTP {r.status_code} {r.text[:300]}")
        return r.content if method=="GET" else True
    raise RuntimeError(f"R2 {method} {key} failed: {last}")

def r2_json(key):
    raw=r2_request("GET",key,timeout=45)
    if raw is None: return None
    try: return json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError,json.JSONDecodeError): return None

def r2_put(key,payload):
    data=json.dumps(payload,ensure_ascii=False,separators=(",",":")).encode("utf-8")
    r2_request("PUT",key,data,timeout=60)

def api_get(path):
    global last_api_call,api_calls
    delay=API_INTERVAL-(time.monotonic()-last_api_call)
    if last_api_call and delay>0: time.sleep(delay)
    last=None
    for attempt in range(8):
        try:
            last_api_call=time.monotonic()
            r=session.get(API+path,headers=API_HEADERS,timeout=60)
            api_calls+=1
            if r.status_code==429:
                try: wait=max(3.3,float(r.headers.get("Retry-After") or 0))
                except (TypeError,ValueError): wait=3.3*(attempt+1)
                last=RuntimeError(f"API 429 {path}"); time.sleep(wait+random.uniform(.2,.8)); continue
            if r.status_code in (408,500,502,503,504):
                last=RuntimeError(f"API {r.status_code} {path}")
                time.sleep(min(45,2**attempt)+random.uniform(.2,.8)); continue
            r.raise_for_status()
            data=r.json()
            if not isinstance(data,dict): raise RuntimeError(f"Unexpected response shape: {path}")
            return data
        except (requests.RequestException,ValueError) as e:
            last=e
            if attempt<7: time.sleep(min(45,2**attempt)+random.uniform(.2,.8))
    raise RuntimeError(f"API failed {path}: {last}")

def is_list(data,key): return isinstance(data,dict) and isinstance(data.get(key),list)
def has_image(data):
    if not isinstance(data,dict): return False
    return any(isinstance(data.get(k),str) and data[k].startswith("http") for k in ("imageUrl","photoUrl","image","photo"))

def save(pid,label,path,key,validator,stats):
    last=None
    for attempt in range(3):
        try:
            data=api_get(path)
            if not validator(data):
                last=RuntimeError(f"invalid {label} response shape")
                time.sleep(2+attempt*2); continue
            r2_put(key,data)
            stats["fetched_"+label]+=1
            return data
        except Exception as e:
            last=e
            if attempt<2: time.sleep(2+attempt*2)
    raise RuntimeError(f"{label} failed for {pid}: {last}")

def read_valid_r2(key,validator):
    """Return an existing valid R2 field object, otherwise None."""
    data=r2_json(key)
    return data if validator(data) else None

def ensure_injuries(pid,sup_has,stats):
    # Supabase is authoritative when injury rows already exist.
    if sup_has:
        stats["kept_supabase_injuries"]+=1
        return
    # Do not trust a single manifest boolean: validate page 1 and every later page.
    key=ROOT+f"players/{pid}/injuries/page-1.json"
    first=read_valid_r2(key,lambda d:is_list(d,"injuries"))
    if first is None:
        first=api_get(f"/players/{quote(pid,safe='')}/injuries?page_number=1")
        if not is_list(first,"injuries"):
            raise RuntimeError("invalid injuries page 1")
        r2_put(key,first)
        stats["fetched_injuries_pages"]+=1
    else:
        stats["kept_r2_injuries"]+=1
    try:
        last_page=max(1,int(first.get("lastPageNumber",1)))
    except (TypeError,ValueError):
        last_page=1
    for page in range(2,last_page+1):
        page_key=ROOT+f"players/{pid}/injuries/page-{page}.json"
        existing=read_valid_r2(page_key,lambda d:is_list(d,"injuries"))
        if existing is not None:
            continue
        data=api_get(f"/players/{quote(pid,safe='')}/injuries?page_number={page}")
        if not is_list(data,"injuries"):
            raise RuntimeError(f"invalid injuries page {page}")
        r2_put(page_key,data)
        stats["fetched_injuries_pages"]+=1

def process(player,stats):
    pid=str(player["id"])
    sup=player.get("supabase") or {}
    p=quote(pid,safe="")

    # Photo: keep Supabase photo; otherwise reuse a valid R2 profile before fetching.
    profile_key=ROOT+f"players/{pid}/profile.json"
    if sup.get("photo"):
        stats["kept_supabase_photo"]+=1
    else:
        existing=read_valid_r2(profile_key,lambda d:isinstance(d,dict) and bool(d.get("id") or d.get("name") or d.get("imageUrl")))
        if existing is not None:
            stats["kept_r2_photo"]+=1
            if not has_image(existing):
                stats["photo_unavailable"]+=1
        else:
            data=save(pid,"photo_profile",f"/players/{p}/profile",profile_key,
                      lambda d:isinstance(d,dict) and bool(d.get("id") or d.get("name") or d.get("imageUrl")),stats)
            if not has_image(data):
                stats["photo_unavailable"]+=1

    # Market value: Supabase first, then a validated existing R2 object, then API.
    market_key=ROOT+f"players/{pid}/market_value.json"
    if sup.get("market"):
        stats["kept_market"]+=1
    elif read_valid_r2(market_key,lambda d:isinstance(d,dict) and any(k in d for k in ("marketValue","marketValueHistory","marketValueDetails"))) is not None:
        stats["kept_market"]+=1
    else:
        save(pid,"market_value",f"/players/{p}/market_value",market_key,
             lambda d:isinstance(d,dict) and any(k in d for k in ("marketValue","marketValueHistory","marketValueDetails")),stats)

    # Transfers: never copy data already present in Supabase or R2.
    transfers_key=ROOT+f"players/{pid}/transfers.json"
    if sup.get("transfers"):
        stats["kept_transfers"]+=1
    elif read_valid_r2(transfers_key,lambda d:is_list(d,"transfers")) is not None:
        stats["kept_transfers"]+=1
    else:
        save(pid,"transfers",f"/players/{p}/transfers",transfers_key,
             lambda d:is_list(d,"transfers"),stats)

    ensure_injuries(pid,bool(sup.get("injuries")),stats)

    # Career stats.
    career_key=ROOT+f"players/{pid}/stats.json"
    if sup.get("career"):
        stats["kept_career_stats"]+=1
    elif read_valid_r2(career_key,lambda d:is_list(d,"stats")) is not None:
        stats["kept_career_stats"]+=1
    else:
        save(pid,"career_stats",f"/players/{p}/stats",career_key,
             lambda d:is_list(d,"stats"),stats)

    # Achievements are not represented by a dedicated Supabase field/table in this schema.
    achievements_key=ROOT+f"players/{pid}/achievements.json"
    if read_valid_r2(achievements_key,lambda d:is_list(d,"achievements")) is not None:
        stats["kept_achievements"]+=1
    else:
        save(pid,"achievements",f"/players/{p}/achievements",achievements_key,
             lambda d:is_list(d,"achievements"),stats)

    # National team career.
    national_key=ROOT+f"players/{pid}/national_career.json"
    if sup.get("national"):
        stats["kept_national_career"]+=1
    elif read_valid_r2(national_key,lambda d:is_list(d,"nationalTeams")) is not None:
        stats["kept_national_career"]+=1
    else:
        save(pid,"national_career",f"/players/{p}/national_career",national_key,
             lambda d:is_list(d,"nationalTeams"),stats)

def main():
    manifest=r2_json(RUN_ROOT+"manifest.json")
    if not isinstance(manifest,dict) or manifest.get("schema")!="skorhane.player-fields-run.v1":
        raise RuntimeError("Run manifest missing or invalid")
    if manifest.get("league")!=LEAGUE or manifest.get("runTag")!=RUN_TAG:
        raise RuntimeError("Manifest league/runTag mismatch")
    players=manifest.get("players")
    if not isinstance(players,list): raise RuntimeError("Manifest players list missing")
    keys=["fetched_photo_profile","photo_unavailable","kept_supabase_photo","kept_r2_photo",
          "fetched_market_value","kept_market","fetched_transfers","kept_transfers",
          "fetched_injuries_pages","kept_r2_injuries","kept_supabase_injuries",
          "fetched_career_stats","kept_career_stats","fetched_achievements","kept_achievements",
          "fetched_national_career","kept_national_career"]
    stats={k:0 for k in keys}; errors=[]; started=time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime())
    progress_key=RUN_ROOT+f"progress-worker-{WORKER_ID}.json"
    def progress(status,done):
        r2_put(progress_key,{"runTag":RUN_TAG,"league":LEAGUE,"workerId":WORKER_ID,"status":status,
          "totalPlayers":len(players),"processed":done,"apiCalls":api_calls,"errors":len(errors),
          "counts":stats,"lastErrorExamples":errors[-5:],"startedAt":started,
          "updatedAt":time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime())})
    print(f"{LEAGUE} worker {WORKER_ID}: {len(players)} players; player-only fields",flush=True)
    progress("running",0)
    for i,player in enumerate(players,1):
        pid=str(player.get("id") or "")
        try:
            if not pid.isdigit(): raise RuntimeError("invalid player ID")
            process(player,stats)
        except Exception as e:
            errors.append(f"{pid}: {str(e)[:250]}")
            print(f"::warning::{LEAGUE} player {pid}: {e}",flush=True)
        if i%10==0 or i==len(players):
            progress("running",i)
            print(f"{LEAGUE} worker {WORKER_ID}: {i}/{len(players)}; API calls={api_calls}; errors={len(errors)}",flush=True)
    status="completed" if not errors else "completed_with_errors"
    progress(status,len(players))
    print(f"{LEAGUE} worker {WORKER_ID} finished: {json.dumps(stats,ensure_ascii=False)}; API calls={api_calls}; errors={len(errors)}",flush=True)
    if errors: raise SystemExit(1)

if __name__=="__main__":
    try: main()
    except Exception as exc:
        print(f"::error::{exc}",file=sys.stderr,flush=True)
        raise
