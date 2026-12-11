import os,json,time,random,requests,sys
from urllib.parse import quote
A=os.environ["CF_ACCOUNT_ID"];T=os.environ["CLOUDFLARE_API_TOKEN"];L=os.environ["LEAGUE_CODE"];RUN=os.environ["GITHUB_RUN_ID"];B="skorhane-test";API=os.getenv("TRANSFERMARKT_API_BASE","https://transfermarkt-api.fly.dev").rstrip("/")
ROOT=f"transfermarkt-full/v2/{L}/";P=f"transfermarkt-full/v2/_player-fields-runs/{RUN}/{L}/";BASE=f"https://api.cloudflare.com/client/v4/accounts/{A}/r2/buckets/{B}/objects/"
H={"Authorization":f"Bearer {T}"};J={**H,"Content-Type":"application/json"};s=requests.Session();last=0
def get(k):
 r=s.get(BASE+quote(k,safe="/"),headers=H,timeout=60)
 if r.status_code==404:return None
 r.raise_for_status()
 try:return r.json()
 except:return None
def put(k,d):
 if get(k) is not None:return False
 r=s.put(BASE+quote(k,safe="/"),headers=J,data=json.dumps(d,ensure_ascii=False,separators=(",",":")).encode(),timeout=60);r.raise_for_status();return True
def api(path):
 global last
 w=1.55-(time.monotonic()-last)
 if last and w>0:time.sleep(w)
 err=None
 for n in range(8):
  try:
   last=time.monotonic();r=s.get(API+path,headers={"Accept":"application/json","User-Agent":"SkorHane-36-Worker/1.0"},timeout=60)
   if r.status_code==429:time.sleep(max(3.2,float(r.headers.get("Retry-After") or 0)));continue
   if r.status_code in (408,500,502,503,504):time.sleep(min(45,2**n));continue
   r.raise_for_status();d=r.json()
   if not isinstance(d,dict):raise Exception("API response not object")
   return d
  except Exception as e:err=e;time.sleep(min(45,2**n)+random.random())
 raise Exception("API failed "+path+": "+str(err))
def valid(f,d):
 if not isinstance(d,dict):return False
 if f=="profile":return bool(d) and any(k in d for k in ("id","name","imageUrl","playerName"))
 if f=="photo":return (isinstance(d.get("imageUrl"),str) and d["imageUrl"].startswith("http")) or d.get("available") is False
 if f=="market_value":return any(k in d for k in ("marketValue","marketValueHistory","marketValueDetails"))
 return isinstance(d.get({"transfers":"transfers","injuries":"injuries","stats":"stats","achievements":"achievements","national_career":"nationalTeams"}[f]),list)
def main():
 m=get(P+"manifest.json")
 if not isinstance(m,dict) or m.get("schema")!="skorhane.player-fields-run.v2" or m.get("league")!=L or m.get("runTag")!=RUN:raise Exception("invalid manifest")
 fields=["profile","photo","market_value","transfers","injuries","stats","achievements","national_career"];c={"written":0,"existing":0,"errors":0};errs=[]
 for i,x in enumerate(m["players"],1):
  pid=str(x["id"]);sup=x.get("supabase") or {};roots=set(x.get("r2_leagues",[]))|{L}
  if L=="TR3A":roots.add("TR3B")
  if L=="TR3B":roots.add("TR3K")
  try:
   for f in fields:
    sf={"market_value":"market","stats":"career"}.get(f,f)
    if f in ("profile","photo","market_value","transfers","injuries","stats") and sup.get(sf):c["existing"]+=1;continue
    fn=f
    found=False
    for lg in roots:
     kk=f"transfermarkt-full/v2/{lg}/players/{pid}/"+("injuries/page-1.json" if f=="injuries" else fn+".json")
     if valid(f,get(kk)):found=True;break
    if found:c["existing"]+=1;continue
    q=quote(pid,safe="")
    if f=="injuries":
     d=api(f"/players/{q}/injuries?page_number=1")
     if not valid(f,d):raise Exception("invalid injuries page 1")
     if put(f"{ROOT}players/{pid}/injuries/page-1.json",d):c["written"]+=1
     for pg in range(2,max(1,int(d.get("lastPageNumber",1) or 1))+1):
      kk=f"{ROOT}players/{pid}/injuries/page-{pg}.json"
      if get(kk) is not None:continue
      z=api(f"/players/{q}/injuries?page_number={pg}")
      if not valid(f,z):raise Exception("invalid injuries page")
      if put(kk,z):c["written"]+=1
     continue
    ep="profile" if f=="photo" else f
    d=api(f"/players/{q}/{ep}")
    if f=="photo":
     im=next((d.get(k) for k in ("imageUrl","photoUrl","image","photo") if isinstance(d.get(k),str) and d[k].startswith("http")),None)
     d={"playerId":pid,"imageUrl":im,"available":bool(im)}
     if not im:d["reason"]="No image URL in source profile"
    if not valid(f,d):raise Exception("invalid "+f+" response")
    if put(f"{ROOT}players/{pid}/{fn}.json",d):c["written"]+=1
    else:c["existing"]+=1
  except Exception as e:c["errors"]+=1;errs.append(pid+": "+str(e)[:180]);print("::warning::"+L+" "+pid+": "+str(e),flush=True)
  if i%10==0 or i==len(m["players"]):
   put(P+"progress.json",{"runTag":RUN,"league":L,"status":"running","processed":i,"total":len(m["players"]),"counts":c,"errors":errs[-5:]})
   print(L,i,"/",len(m["players"]),c,flush=True)
 result={"runTag":RUN,"league":L,"status":"completed" if not c["errors"] else "completed_with_errors","counts":c,"errors":errs[:30]}
 put(P+"result.json",result);print(json.dumps(result),flush=True)
 if c["errors"]:sys.exit(1)
if __name__=="__main__":main()
