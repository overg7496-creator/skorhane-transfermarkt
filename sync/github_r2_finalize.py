#!/usr/bin/env python3
"""Rebuild league goal/assist aggregates from already archived R2 stats."""
import json, os, time
from concurrent.futures import ThreadPoolExecutor, as_completed
from urllib.parse import quote
import requests

ACCOUNT=os.environ["CF_ACCOUNT_ID"]
BUCKET=os.environ.get("R2_BUCKET","skorhane-test")
TOKEN=os.environ["CLOUDFLARE_API_TOKEN"]
BASE=f"https://api.cloudflare.com/client/v4/accounts/{ACCOUNT}/r2/buckets/{BUCKET}/objects/"
HEAD={"Authorization":f"Bearer {TOKEN}"}
LEAGUES=["AUS1","TS1","DK1","KR1","ISR1","MEXA","PL1","RO1","SER1","GR1"]
S=requests.Session()

def get(key):
    r=S.get(BASE+quote(key,safe=""),headers=HEAD,timeout=60)
    if r.status_code==404:return None
    r.raise_for_status()
    return json.loads(r.content.decode("utf-8"))

def put(key,obj):
    r=S.put(BASE+quote(key,safe=""),headers={**HEAD,"Content-Type":"application/json"},
            data=json.dumps(obj,ensure_ascii=False,separators=(",",":")).encode(),timeout=60)
    r.raise_for_status()

def one(args):
    league,p,season_id=args
    data=get(f"transfermarkt-full/v2/{league}/players/{p['id']}/stats.json")
    if not isinstance(data,dict):return None
    rows=data.get("stats") or []
    hits=[x for x in rows if str(x.get("competitionId"))==league and str(x.get("seasonId"))==str(season_id)]
    if not hits:return None
    return {"id":str(p["id"]),"name":p.get("name"),"clubName":p.get("clubName"),
            "goals":sum(int(x.get("goals") or 0) for x in hits),
            "assists":sum(int(x.get("assists") or 0) for x in hits),
            "appearances":sum(int(x.get("appearances") or 0) for x in hits),
            "minutes":sum(int(x.get("minutesPlayed") or 0) for x in hits)}

def main():
    for league in LEAGUES:
        root=f"transfermarkt-full/v2/{league}/"
        idx=get(root+"players-index.json") or {}
        meta=get(root+"meta.json") or {}
        season=(meta.get("season") or {})
        season_id=season.get("id")
        if not season_id:
            raise RuntimeError(f"{league}: season id missing in meta.json")
        tasks=[(league,p,season_id) for p in idx.get("players",[])]
        rows=[]
        with ThreadPoolExecutor(max_workers=12) as pool:
            futures=[pool.submit(one,t) for t in tasks]
            for f in as_completed(futures):
                row=f.result()
                if row:rows.append(row)
        rows.sort(key=lambda x:x["id"])
        now=time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime())
        aggregate={"players":rows,"updatedAt":now}
        put(root+"leaders-aggregate.json",aggregate)
        for metric,name in (("goals","goal-leaders.json"),("assists","assist-leaders.json")):
            leaders=sorted(rows,key=lambda x:(x.get(metric,0),x.get("appearances",0)),reverse=True)
            put(root+name,{"league":league,"season":season,"leaders":leaders,"updatedAt":now})
        states=[get(root+f"github-progress/worker-{n}.json") for n in (0,1)]
        if all(x and x.get("status")=="completed" for x in states):
            state=get(root+"state.json") or {}
            state["phase"]="completed"
            state["completedPlayers"]=len(idx.get("players",[]))
            state["playerCount"]=len(idx.get("players",[]))
            state["completedAt"]=now
            state["lastError"]=None
            put(root+"state.json",state)
        print(f"{league}: {len(idx.get('players',[]))} indexed players; {len(rows)} players with current-season stats")
if __name__=="__main__":
    main()
