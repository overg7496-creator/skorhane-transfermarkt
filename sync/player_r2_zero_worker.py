#!/usr/bin/env python3
"""Player-only, field-by-field R2 completion worker. Never reads or writes team data."""
import argparse, json, math, os, random, time
from urllib.parse import quote
import requests

ACCOUNT=os.environ["CF_ACCOUNT_ID"]
TOKEN=os.environ["CLOUDFLARE_API_TOKEN"]
BUCKET=os.getenv("R2_BUCKET","skorhane-test")
LEAGUE=os.environ["LEAGUE_CODE"].upper()
LEAGUE_SLOT=int(os.environ["LEAGUE_SLOT"])
WORKER_SLOT=int(os.getenv("WORKER_SLOT",str(LEAGUE_SLOT)))
API=os.getenv("TRANSFERMARKT_API_BASE","https://transfermarkt-api.fly.dev").rstrip("/")
ROOT=f"transfermarkt-full/v2/{LEAGUE}/"
CF=f"https://api.cloudflare.com/client/v4/accounts/{ACCOUNT}/r2/buckets/{BUCKET}/objects/"
HEADERS={"Authorization":f"Bearer {TOKEN}"}
JSON_HEADERS={**HEADERS,"Content-Type":"application/json"}
API_HEADERS={"Accept":"application/json","User-Agent":"SkorHane-Player-R2-Zero/1.0"}
R2_SLOT_COUNT=20
R2_SLOT_INTERVAL=0.01
R2_BASE=float(os.getenv("R2_BASE_EPOCH",str(time.time()+3)))
API_BASE=float(os.getenv("API_BASE_EPOCH",str(time.time()+3)))
API_INTERVAL=float(os.getenv("API_INTERVAL","0.25"))
session=requests.Session()
api_calls=0

def wait_slot(base, slot, count, interval):
    first=base+slot*interval
    cycle=count*interval
    now=time.time()
    target=first if now<=first else first+math.ceil((now-first)/cycle)*cycle
    if target>time.time(): time.sleep(target-time.time())

def r2(method,key,payload=None):
    url=CF+quote(key,safe="/")
    for attempt in range(10):
        wait_slot(R2_BASE,WORKER_SLOT,R2_SLOT_COUNT,R2_SLOT_INTERVAL)
        try:
            resp=session.request(method,url,headers=JSON_HEADERS if method=="PUT" else HEADERS,
                data=(json.dumps(payload,ensure_ascii=False,separators=(",",":")).encode() if method=="PUT" else None),timeout=60)
        except requests.RequestException:
            time.sleep(min(45,2**attempt)+random.random()); continue
        if resp.status_code==404 and method=="GET": return None
        if resp.status_code in (408,429,500,502,503,504):
            time.sleep(max(float(resp.headers.get("Retry-After") or 0),min(45,2**attempt))+random.random()); continue
        resp.raise_for_status()
        if method=="GET":
            try: return json.loads(resp.content.decode("utf-8"))
            except (UnicodeDecodeError,json.JSONDecodeError): return None
        return True
    raise RuntimeError(f"R2 {method} retry limit: {key}")

def api(path):
    global api_calls
    for attempt in range(8):
        wait_slot(API_BASE,WORKER_SLOT,20,API_INTERVAL)
        try:
            resp=session.get(API+path,headers=API_HEADERS,timeout=60); api_calls+=1
            if resp.status_code==429:
                time.sleep(max(3.3,float(resp.headers.get("Retry-After") or 0))+random.random()); continue
            if resp.status_code in (408,500,502,503,504):
                time.sleep(min(45,2**attempt)+random.random()); continue
            resp.raise_for_status()
            data=resp.json()
            if not isinstance(data,dict): raise RuntimeError("API response is not an object")
            return data
        except (requests.RequestException,ValueError):
            if attempt==7: raise
            time.sleep(min(45,2**attempt)+random.random())
    raise RuntimeError(f"API retries exhausted: {path}")

def list_player_ids():
    """Derive the league player inventory from existing player objects when no index file exists."""
    url=f"https://api.cloudflare.com/client/v4/accounts/{ACCOUNT}/r2/buckets/{BUCKET}/objects"
    cursor=None
    ids=set()
    pages=0
    while True:
        params={"prefix":ROOT+"players/","per_page":1000}
        if cursor: params["cursor"]=cursor
        resp=session.get(url,headers=HEADERS,params=params,timeout=60)
        resp.raise_for_status()
        body=resp.json()
        if not isinstance(body,dict) or body.get("success") is not True or not isinstance(body.get("result"),list):
            raise RuntimeError(f"{LEAGUE}: R2 player inventory listing failed")
        for obj in body["result"]:
            key=obj.get("key") if isinstance(obj,dict) else None
            if isinstance(key,str):
                tail=key[len(ROOT):] if key.startswith(ROOT) else ""
                parts=tail.split("/")
                if len(parts)>=3 and parts[0]=="players" and parts[1].isdigit():
                    ids.add(parts[1])
        pages+=1
        info=body.get("result_info") or {}
        cursor=info.get("cursor") if info.get("is_truncated") else None
        if not cursor: break
        if pages>1000: raise RuntimeError(f"{LEAGUE}: R2 inventory pagination safety limit reached")
    if not ids:
        raise RuntimeError(f"{LEAGUE}: no player objects found under {ROOT}players/")
    return sorted(ids,key=int)

def valid(field,d):
    if not isinstance(d,dict): return False
    if field in ("profile","market_value"): return bool(d) and (field!="market_value" or any(k in d for k in ("marketValue","marketValueHistory","marketValueDetails")))
    if field in ("transfers","stats","achievements"): return isinstance(d.get({"stats":"stats","transfers":"transfers","achievements":"achievements"}[field]),list)
    if field=="national_career": return isinstance(d.get("nationalTeams"),list)
    if field=="injuries": return isinstance(d.get("injuries"),list)
    if field=="photo": return isinstance(d.get("imageUrl"),str) and d["imageUrl"].startswith("http") or d.get("available") is False
    return False

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--field",required=True,choices=["profile","photo","transfers","injuries","market_value","stats","achievements","national_career"])
    field=parser.parse_args().field
    index=r2("GET",ROOT+"players-index.json")
    if isinstance(index,dict) and isinstance(index.get("players"),list):
        players=[]; seen=set()
        for item in index["players"]:
            if not isinstance(item,dict) or item.get("id") is None: raise RuntimeError("Invalid player index row")
            pid=str(item["id"])
            if not pid.isdigit(): raise RuntimeError(f"Invalid player id {pid}")
            if pid not in seen: seen.add(pid); players.append(pid)
        inventory_source="players-index.json"
    else:
        players=list_player_ids()
        inventory_source="R2 player-object inventory fallback"
    print(f"{LEAGUE}: inventory={inventory_source} total_players={len(players)}",flush=True)
    selected=players
    done=existing=errors=unavailable=0
    for n,pid in enumerate(selected,1):
        base=ROOT+f"players/{pid}/"
        print(f"{LEAGUE} field={field} player={n}/{len(selected)} id={pid} START",flush=True)
        if field=="injuries":
            first_key=base+"injuries/page-1.json"
            first=r2("GET",first_key)
            if not valid("injuries",first):
                first=api(f"/players/{quote(pid,safe='')}/injuries?page_number=1")
                if not valid("injuries",first): raise RuntimeError(f"{pid}: invalid injuries page 1")
                r2("PUT",first_key,first); done+=1
            else: existing+=1
            last=max(1,int(first.get("lastPageNumber",1) or 1))
            for page in range(2,last+1):
                key=base+f"injuries/page-{page}.json"
                old=r2("GET",key)
                if valid("injuries",old): existing+=1; continue
                data=api(f"/players/{quote(pid,safe='')}/injuries?page_number={page}")
                if not valid("injuries",data): raise RuntimeError(f"{pid}: invalid injuries page {page}")
                r2("PUT",key,data); done+=1
        else:
            key=base+field+".json"
            old=r2("GET",key)
            if valid(field,old): existing+=1; continue
            if field=="photo":
                profile=r2("GET",base+"profile.json")
                if not isinstance(profile,dict) or not profile:
                    raise RuntimeError(f"{pid}: profile missing before photo stage")
                image=next((profile.get(k) for k in ("imageUrl","photoUrl","image","photo") if isinstance(profile.get(k),str) and profile[k].startswith("http")),None)
                if image:
                    payload={"playerId":pid,"imageUrl":image,"available":True}
                else:
                    payload={"playerId":pid,"imageUrl":None,"available":False,"reason":"No photo URL in source profile"}
                    unavailable+=1
            else:
                path=f"/players/{quote(pid,safe='')}/{field}"
                payload=api(path)
                if not valid(field,payload): raise RuntimeError(f"{pid}: invalid {field} response shape")
            r2("PUT",key,payload); done+=1
        print(f"{LEAGUE} field={field} progress={n}/{len(selected)} ({n*100//max(1,len(selected))}%) written={done} existing={existing} unavailable={unavailable} errors={errors} api={api_calls}",flush=True)
    print(json.dumps({"league":LEAGUE,"field":field,"players":len(selected),"written":done,"existing_valid":existing,"unavailable_source":unavailable,"errors":errors,"api_calls":api_calls},ensure_ascii=False),flush=True)

if __name__=="__main__": main()
