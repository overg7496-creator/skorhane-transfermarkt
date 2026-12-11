import os,json,requests
from urllib.parse import quote
A=os.environ["CF_ACCOUNT_ID"];T=os.environ["CLOUDFLARE_API_TOKEN"];RUN=os.environ["GITHUB_RUN_ID"];B="skorhane-test"
LS="A1 ARG1 BE1 BRA1 C1 ES1 ES2 FR1 FR2 GB1 GB2 IT1 IT2 L1 L2 NL1 PO1 SA1 SC1 TR1 TR2 TR3A TR3B TR4A TR4B TR4C AUS1 DK1 GR1 ISR1 KR1 MEXA PL1 RO1 SER1 TS1".split()
BASE=f"https://api.cloudflare.com/client/v4/accounts/{A}/r2/buckets/{B}/objects/";H={"Authorization":f"Bearer {T}","Content-Type":"application/json"};s=requests.Session()
def read(key):
 r=s.get(BASE+quote(key,safe="/"),headers=H,timeout=90);r.raise_for_status();return r.json()
def write(key,d):
 r=s.put(BASE+quote(key,safe="/"),headers=H,data=json.dumps(d,ensure_ascii=False,separators=(",",":")).encode(),timeout=120);r.raise_for_status()
owners={};locations={};flags={}
for l in LS:
 src=read(f"transfermarkt-full/v2/_player-fields-runs/prep-20261211/{l}.json")
 ps=src.get("players")
 if not isinstance(ps,list) or not ps:raise Exception(l+" prepared inventory missing/empty")
 for x in ps:
  pid=str(x.get("id") or "")
  if not pid.isdigit():raise Exception(l+" invalid player ID")
  locations.setdefault(pid,set()).add(l)
  if pid not in owners:
   owners[pid]=l;flags[pid]=x.get("supabase") or {}
for pid,ls in locations.items():
 if "PO1" in ls:ls.add("PT1")
 if "TR3A" in ls:ls.add("TR3B")
 if "TR3B" in ls:ls.add("TR3K")
groups={l:[] for l in LS}
for pid,l in owners.items():groups[l].append({"id":pid,"supabase":flags.get(pid,{}),"r2_leagues":sorted(locations[pid])})
total=sum(len(v) for v in groups.values())
if total!=len(owners):raise Exception("global unique player ownership assertion failed")
for l,players in groups.items():
 d={"schema":"skorhane.player-fields-run.v2","runTag":RUN,"league":l,"totalPlayers":len(players),"globallyUniquePlayers":total,"players":players}
 write(f"transfermarkt-full/v2/_player-fields-runs/{RUN}/{l}/manifest.json",d)
summary={"runTag":RUN,"leagueCount":len(LS),"uniquePlayers":total,"perLeague":{l:len(v) for l,v in groups.items()}}
write(f"transfermarkt-full/v2/_player-fields-runs/{RUN}/coordinator-summary.json",summary)
print(json.dumps(summary),flush=True)
