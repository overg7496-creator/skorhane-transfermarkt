#!/usr/bin/env python3
"""R2 (skorhane-test) oyuncu arşivini SkorHane-Free Supabase'e aktarır (idempotent upsert, yalnızca R2'den okur).
Kullanım: r2_to_supabase.py --league DK1 [--limit N]
"""
import argparse, json, os, re, sys, time
from concurrent.futures import ThreadPoolExecutor
import boto3
sys.path.insert(0, os.path.dirname(__file__))
import sync_transfermarkt as T

NAMES={"AUS1":"A-League Men","TS1":"Chance Liga","DK1":"Superliga","KR1":"SuperSport HNL","ISR1":"Ligat ha'Al",
       "MEXA":"Liga MX","PL1":"Ekstraklasa","RO1":"SuperLiga","SER1":"Super liga","GR1":"Super League"}
_m=re.search(r"[0-9a-f]{32}",os.environ["R2_ACCOUNT_ID"])
acc=_m.group(0) if _m else os.environ["R2_ACCOUNT_ID"].strip()
s3=boto3.client("s3",endpoint_url=f"https://{acc}.r2.cloudflarestorage.com",
  aws_access_key_id=os.environ["R2_ACCESS_KEY_ID"],aws_secret_access_key=os.environ["R2_SECRET_ACCESS_KEY"],region_name="auto")
B="skorhane-test"

def get(key):
    try: return json.loads(s3.get_object(Bucket=B,Key=key)["Body"].read())
    except s3.exceptions.NoSuchKey: return None
    except Exception: return None

def paged(prefix,key):
    rows=[]; first=get(prefix+"page-1.json")
    if not isinstance(first,dict): return rows
    last=int(first.get("lastPageNumber") or 1); rows+=first.get(key) or []
    for n in range(2,last+1):
        d=get(f"{prefix}page-{n}.json")
        if isinstance(d,dict): rows+=d.get(key) or []
    return rows

def name_of(x): return (x.get("name") if isinstance(x,dict) else x) if x is not None else None

def flatten_match(m):
    f=dict(m)
    f["competition"]=name_of(m.get("competition")); f["club"]=name_of(m.get("club")); f["opponent"]=name_of(m.get("opponent"))
    return f

def load_player(root,pid):
    base=f"{root}players/{pid}/"
    with ThreadPoolExecutor(6) as ex:
        names=["profile","stats","market_value","transfers","achievements","national_career"]
        res=dict(zip(names,ex.map(lambda n:get(base+n+".json"),names)))
    res["injuries"]=paged(base+"injuries/","injuries")
    res["matches"]=paged(base+"matches/","matches")
    return res

def import_player(league,season_id,club_hint,pid,idx_row):
    d=load_player(f"transfermarkt-full/v2/{league}/",pid)
    profile=d.get("profile") or {}
    if not profile and not d.get("stats"): return "empty"
    pos=(profile.get("position") or {}).get("main") if isinstance(profile.get("position"),dict) else profile.get("position")
    club=profile.get("club") if isinstance(profile.get("club"),dict) else {}
    row={"name":profile.get("name") or idx_row.get("name"),"team_name":club.get("name") or idx_row.get("clubName"),
         "position":pos,"photo_url":profile.get("imageUrl"),"profile_payload":profile,"is_active":True,
         "stats_payload":{"stats":(d.get("stats") or {}).get("stats") or []},
         "transfers_payload":{"transfers":(d.get("transfers") or {}).get("transfers") or []},
         "market_value_payload":d.get("market_value") or {},
         "injuries_payload":{"injuries":d.get("injuries") or []},
         "national_career_payload":d.get("national_career") or {}}
    mv=(d.get("market_value") or {}).get("marketValue") or profile.get("marketValue")
    if isinstance(mv,(int,float)) and mv>0: row["current_market_value_eur"]=mv
    T.upsert_player(pid,"r2-import",row)
    for t in (d.get("transfers") or {}).get("transfers") or []:
        fc,tc=t.get("clubFrom") or {},t.get("clubTo") or {}
        if not fc.get("name") and not tc.get("name"): continue
        fee=t.get("fee")
        T.rpc("tm_upsert_transfer",{"p_row":{"tm_id":pid,"transfer_date":T.normalize_date(t.get("date")) or "","from_club":fc.get("name") or "",
            "to_club":tc.get("name") or "","transfer_type":t.get("transferType"),"fee_text":T.safe_text(fee),
            "fee_eur":T.parse_money_eur(fee) if fee is not None else None,"payload":t,"source":"r2-import"}})
    for h in (d.get("market_value") or {}).get("marketValueHistory") or []:
        dt=T.normalize_date(h.get("date"))
        if not dt: continue
        T.rpc("tm_upsert_market_value",{"p_row":{"tm_id":pid,"valuation_date":dt,"value_eur":h.get("marketValue"),
            "display_value":T.safe_text(h.get("marketValue")),"club_name":h.get("clubName"),"payload":h,"source":"r2-import"}})
    if d.get("injuries"):
        T.rpc("tm_replace_player_injuries",{"p_tm_id":pid,"p_source":"r2-import","p_rows":d["injuries"]})
    for s in (d.get("stats") or {}).get("stats") or []:
        season=T.normalize_tm_season(T.safe_text(s.get("seasonId")))
        cname=T.safe_text(s.get("clubName")) or (f"Kulüp #{s.get('clubId')}" if s.get("clubId") else None)
        if not season or not cname: continue
        T.rpc("tm_upsert_season_stat",{"p_row":{"tm_id":pid,"season_id":season,"competition_id":T.safe_text(s.get("competitionId")) or "",
            "competition_name":T.safe_text(s.get("competitionName")) or "","club_id":T.safe_text(s.get("clubId")) or "","club_name":cname,
            "appearances":T.numeric(s,"appearances"),"starts":T.numeric(s,"starts"),"goals":T.numeric(s,"goals"),"assists":T.numeric(s,"assists"),
            "minutes":T.numeric(s,"minutesPlayed"),"yellow_cards":T.numeric(s,"yellowCards"),"second_yellow_cards":T.numeric(s,"secondYellowCards"),
            "red_cards":T.numeric(s,"redCards"),"goals_conceded":T.numeric(s,"goalsConceded"),"clean_sheets":T.numeric(s,"cleanSheets"),
            "payload":s,"source":"r2-import"}})
    by_season={}
    for m in d.get("matches") or []:
        by_season.setdefault(str(T.normalize_tm_season(m.get("season")) or m.get("season") or ""),[]).append(flatten_match(m))
    for season,ms in by_season.items():
        if season: T.persist_felipe_history_appearances(pid,season,ms)
    return "ok"

def main():
    ap=argparse.ArgumentParser(); ap.add_argument("--league",required=True); ap.add_argument("--limit",type=int,default=0); a=ap.parse_args()
    T.require_db(); L=a.league; root=f"transfermarkt-full/v2/{L}/"
    print("hedef proje:",T.SUPABASE_URL.split("//")[-1].split(".")[0],flush=True)
    meta=get(root+"meta.json") or {}; season_id=str((meta.get("season") or {}).get("id") or "")
    players=(get(root+"players-index.json") or {}).get("players") or []
    if a.limit: players=players[:a.limit]
    print(L,"oyuncu:",len(players),"sezon:",season_id,flush=True)
    # kadro satırları
    for p in players:
        if not p.get("clubId"): continue
        try: T.rpc("tm_upsert_team_season_squad",{"p_row":{"competition_id":L,"competition_name":NAMES.get(L,L),"season_id":season_id,
            "club_id":str(p["clubId"]),"club_name":p.get("clubName") or "","tm_id":str(p["id"]),"player_name":p.get("name") or "","position":None,"photo_url":None,
            "payload":p}})
        except Exception as e: print("kadro hatası",p.get("id"),str(e)[:120])
    ok=empty=err=0
    def work(p):
        try: return import_player(L,season_id,None,str(p["id"]),p)
        except Exception as e: print("hata",p.get("id"),str(e)[:160],flush=True); return "err"
    with ThreadPoolExecutor(4) as ex:
        for i,r in enumerate(ex.map(work,players),1):
            ok+=r=="ok"; empty+=r=="empty"; err+=r=="err"
            if i%25==0: print(f"{L}: {i}/{len(players)} ok={ok} boş={empty} hata={err}",flush=True)
    print(f"{L} bitti: ok={ok} boş={empty} hata={err}")
if __name__=="__main__": main()
