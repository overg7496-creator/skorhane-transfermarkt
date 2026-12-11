import os,json,requests
from urllib.parse import quote
A=os.environ["CF_ACCOUNT_ID"];T=os.environ["CLOUDFLARE_API_TOKEN"];RUN=os.environ["GITHUB_RUN_ID"];B="skorhane-test";SB=os.environ["SUPABASE_URL"].rstrip("/");K=os.environ["SUPABASE_SERVICE_ROLE_KEY"]
LS="A1 ARG1 BE1 BRA1 C1 ES1 ES2 FR1 FR2 GB1 GB2 IT1 IT2 L1 L2 NL1 PO1 SA1 SC1 TR1 TR2 TR3A TR3B TR4A TR4B TR4C AUS1 DK1 GR1 ISR1 KR1 MEXA PL1 RO1 SER1 TS1".split();s=requests.Session()
CF=f"https://api.cloudflare.com/client/v4/accounts/{A}/r2/buckets/{B}/objects";H={"Authorization":f"Bearer {T}"};SH={"apikey":K,"Authorization":f"Bearer {K}"}
def sb(tab,p):
 out=[];off=0
 while 1:
  r=s.get(f"{SB}/rest/v1/{tab}",headers=SH,params={**p,"limit":1000,"offset":off},timeout=90);r.raise_for_status();a=r.json()
  if not isinstance(a,list):raise Exception("Supabase invalid "+tab)
  out+=a
  if len(a)<1000:return out
  off+=len(a)
def listing(prefix):
 out=[];cur=None
 while 1:
  p={"prefix":prefix,"per_page":1000}
  if cur:p["cursor"]=cur
  r=s.get(CF,headers=H,params=p,timeout=90);r.raise_for_status();b=r.json()
  if b.get("success")!=True:raise Exception("R2 listing failed")
  out += [x["key"] for x in b.get("result",[]) if x.get("key")]
  z=b.get("result_info") or {};cur=z.get("cursor") if z.get("is_truncated") else None
  if not cur:return out
owners={};loc={}
for l in LS[:26]:
 rows=sb("tm_team_season_squads",{"select":"tm_id,season_id","competition_id":"eq."+l,"order":"season_id.desc"})
 if not rows:raise Exception(l+" no squads")
 season=str(rows[0]["season_id"]);ids={str(x["tm_id"]) for x in rows if str(x.get("season_id"))==season and str(x.get("tm_id","")).isdigit()}
 if not ids:raise Exception(l+" no current season IDs")
 for p in ids:owners.setdefault(p,l);loc.setdefault(p,set()).add(l)
 print(l,season,len(ids),flush=True)
for l in LS[26:]:
 root=f"transfermarkt-full/v2/{l}/";ids=set()
 for k in listing(root+"players/"):
  z=k[len(root):].split("/")
  if len(z)>2 and z[0]=="players" and z[1].isdigit():ids.add(z[1])
 if not ids:raise Exception(l+" empty R2 inventory")
 for p in ids:owners.setdefault(p,l);loc.setdefault(p,set()).add(l)
 print(l,"R2",len(ids),flush=True)
flags={};allids=list(owners)
for i in range(0,len(allids),100):
 rows=sb("tm_players",{"select":"tm_id,profile_payload,photo_url,stats_payload,transfers_payload,injuries_payload,market_value_payload,current_market_value_eur","tm_id":"in.("+",".join(allids[i:i+100])+")"})
 for x in rows:
  p=str(x["tm_id"]);flags[p]={"profile":bool(x.get("profile_payload")),"photo":bool(x.get("photo_url")),"career":bool(x.get("stats_payload")),"transfers":bool(x.get("transfers_payload")),"injuries":bool(x.get("injuries_payload")),"market":bool(x.get("market_value_payload") or x.get("current_market_value_eur"))}
groups={l:[] for l in LS}
for p,l in owners.items():groups[l].append({"id":p,"supabase":flags.get(p,{}),"r2_leagues":sorted(loc[p])})
if sum(len(v) for v in groups.values())!=len(owners):raise Exception("global dedupe mismatch")
for l,ps in groups.items():
 key=f"transfermarkt-full/v2/_player-fields-runs/{RUN}/{l}/manifest.json";d={"schema":"skorhane.player-fields-run.v2","runTag":RUN,"league":l,"players":ps}
 r=s.put(CF+"/"+quote(key,safe="/"),headers={**H,"Content-Type":"application/json"},data=json.dumps(d,separators=(",",":")),timeout=120);r.raise_for_status()
d={"runTag":RUN,"uniquePlayers":len(owners),"perLeague":{l:len(v) for l,v in groups.items()}}
key=f"transfermarkt-full/v2/_player-fields-runs/{RUN}/coordinator-summary.json"
r=s.put(CF+"/"+quote(key,safe="/"),headers={**H,"Content-Type":"application/json"},data=json.dumps(d),timeout=120);r.raise_for_status();print(json.dumps(d),flush=True)
