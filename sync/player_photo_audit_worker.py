#!/usr/bin/env python3
"""Verify player image URLs in existing R2 profiles and fill missing photos only."""
import json, math, os, random, sys, time
from urllib.parse import quote
import requests

ACCOUNT=os.environ["CF_ACCOUNT_ID"]; TOKEN=os.environ["CLOUDFLARE_API_TOKEN"]
BUCKET=os.getenv("R2_BUCKET","skorhane-test"); LEAGUE=os.environ["LEAGUE_CODE"].upper()
WORKER_ID=int(os.environ["WORKER_ID"]); RUN_TAG=os.environ["RUN_TAG"]
API=os.getenv("TRANSFERMARKT_API_BASE","https://transfermarkt-api.fly.dev").rstrip("/")
ROOT=f"transfermarkt-full/v2/{LEAGUE}/"
RUN_ROOT=f"transfermarkt-full/v2/_player-fields-runs/{RUN_TAG}/{LEAGUE}/"
CF=f"https://api.cloudflare.com/client/v4/accounts/{ACCOUNT}/r2/buckets/{BUCKET}/objects/"
HEADERS={"Authorization":f"Bearer {TOKEN}"}; JSON_HEADERS={**HEADERS,"Content-Type":"application/json"}
API_HEADERS={"Accept":"application/json","User-Agent":"SkorHane-PhotoAudit-20Worker/1.0"}
API_INTERVAL=float(os.getenv("API_INTERVAL_SECONDS","1.55"))
R2_SLOT_COUNT=max(1,int(os.getenv("R2_SLOT_COUNT","5"))); R2_SLOT_INTERVAL=float(os.getenv("R2_SLOT_INTERVAL_SECONDS","0.1"))
R2_BASE_EPOCH=float(os.getenv("R2_BASE_EPOCH",str(time.time()+5)))
session=requests.Session(); last_api_start=0.0; api_calls=0

def wait_r2():
    cycle=R2_SLOT_COUNT*R2_SLOT_INTERVAL; first=R2_BASE_EPOCH+WORKER_ID*R2_SLOT_INTERVAL
    now=time.time(); target=first if now<=first else first+math.ceil((now-first)/cycle)*cycle
    if target>time.time(): time.sleep(target-time.time())

def r2_request(method,key,data=None):
    last=None
    for attempt in range(10):
        wait_r2()
        try: r=session.request(method,CF+quote(key,safe="/"),headers=JSON_HEADERS if method=="PUT" else HEADERS,data=data,timeout=60)
        except requests.RequestException as e:
            last=e; time.sleep(min(45,2**attempt)+random.uniform(.2,1)); continue
        if r.status_code==404 and method=="GET": return None
        if r.status_code in (408,429,500,502,503,504):
            try: delay=max(float(r.headers.get("Retry-After") or 0),min(45,2**attempt))
            except (TypeError,ValueError): delay=min(45,2**attempt)
            last=RuntimeError(f"R2 HTTP {r.status_code}"); time.sleep(delay+random.uniform(.2,1)); continue
        if r.status_code>=400: raise RuntimeError(f"R2 {method} {key}: HTTP {r.status_code} {r.text[:250]}")
        return r.content if method=="GET" else True
    raise RuntimeError(f"R2 failed: {last}")

def r2_json(key):
    raw=r2_request("GET",key)
    if raw is None:return None
    try:return json.loads(raw.decode("utf-8"))
    except Exception:return None

def put(key,data):
    r2_request("PUT",key,json.dumps(data,ensure_ascii=False,separators=(",",":")).encode("utf-8"))

def get_photo_profile(pid):
    global last_api_start,api_calls
    last=None
    for attempt in range(8):
        wait=API_INTERVAL-(time.monotonic()-last_api_start)
        if last_api_start and wait>0:time.sleep(wait)
        last_api_start=time.monotonic()
        try:
            r=session.get(API+f"/players/{quote(pid,safe='')}/profile",headers=API_HEADERS,timeout=60)
            api_calls+=1
            if r.status_code==404:return None
            if r.status_code==429 or r.status_code in (408,500,502,503,504):
                try:delay=max(3.3,float(r.headers.get("Retry-After") or 0))
                except (TypeError,ValueError):delay=3.3*(attempt+1)
                last=RuntimeError(f"API HTTP {r.status_code}")
                time.sleep(delay+random.uniform(.2,.8));continue
            r.raise_for_status()
            data=r.json()
            return data if isinstance(data,dict) else None
        except (requests.RequestException,ValueError) as e:
            last=e
            if attempt<7:time.sleep(min(45,2**attempt)+random.uniform(.2,.8))
    raise RuntimeError(f"Photo profile API failed for {pid}: {last}")

def has_image(data):
    if not isinstance(data,dict):return False
    return any(isinstance(data.get(k),str) and data[k].startswith("http") for k in ("imageUrl","photoUrl","image","photo"))

def main():
    manifest=r2_json(RUN_ROOT+"manifest.json")
    if not isinstance(manifest,dict) or manifest.get("schema")!="skorhane.player-fields-run.v1":raise RuntimeError("Manifest missing")
    players=manifest.get("players",[])
    stats={"checked":0,"kept_supabase_photo":0,"kept_r2_photo":0,"fetched_photo":0,"photo_unavailable":0,"errors":0}
    errors=[]; key_report=RUN_ROOT+f"photo-audit-worker-{WORKER_ID}.json"
    started=time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime())
    def save_progress(status):
        put(key_report,{"runTag":RUN_TAG,"league":LEAGUE,"workerId":WORKER_ID,"status":status,
            "totalPlayers":len(players),"apiCalls":api_calls,"counts":stats,"lastErrors":errors[-5:],
            "startedAt":started,"updatedAt":time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime())})
    save_progress("running")
    for i,p in enumerate(players,1):
        pid=str(p.get("id") or "")
        if not pid.isdigit():continue
        if (p.get("supabase") or {}).get("photo"):
            stats["kept_supabase_photo"]+=1
        else:
            key=ROOT+f"players/{pid}/profile.json"
            try:
                existing=r2_json(key)
                if has_image(existing):
                    stats["kept_r2_photo"]+=1
                elif isinstance(existing,dict) and "imageUrl" in existing:
                    stats["photo_unavailable"]+=1
                else:
                    data=get_photo_profile(pid)
                    if not isinstance(data,dict) or not (data.get("id") or data.get("name")):
                        stats["photo_unavailable"]+=1
                    else:
                        put(key,data)
                        if has_image(data):stats["fetched_photo"]+=1
                        else:stats["photo_unavailable"]+=1
            except Exception as e:
                stats["errors"]+=1;errors.append(f"{pid}: {str(e)[:250]}")
        stats["checked"]+=1
        if i%25==0 or i==len(players):
            save_progress("running")
            print(f"{LEAGUE} photo audit {i}/{len(players)} api={api_calls} errors={stats['errors']}",flush=True)
    save_progress("completed" if not stats["errors"] else "completed_with_errors")
    print(f"{LEAGUE} photo audit complete: {json.dumps(stats,ensure_ascii=False)} api={api_calls}",flush=True)
    if stats["errors"]:raise SystemExit(1)

if __name__=="__main__":
    try:main()
    except Exception as e:
        print(f"::error::{e}",file=sys.stderr,flush=True);raise
