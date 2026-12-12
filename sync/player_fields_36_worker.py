import os,json,time,random,requests,sys
from urllib.parse import quote
A=os.environ["CF_ACCOUNT_ID"];T=os.environ["CLOUDFLARE_API_TOKEN"];L=os.environ["LEAGUE_CODE"];RUN=os.environ["GITHUB_RUN_ID"];B="skorhane-test";API=os.getenv("TRANSFERMARKT_API_BASE","https://transfermarkt-api.fly.dev").rstrip("/")
ROOT=f"transfermarkt-full/v2/{L}/";P=f"transfermarkt-full/v2/_player-fields-runs/{RUN}/{L}/";BASE=f"https://api.cloudflare.com/client/v4/accounts/{A}/r2/buckets/{B}/objects/"
H={"Authorization":f"Bearer {T}"};J={**H,"Content-Type":"application/json"};s=requests.Session();last=0;cf_last=0
def cf_request(method,k,**kwargs):
 global cf_last
 url=BASE+quote(k,safe="/")
 for n in range(12):
  try:
   # R2 REST API account limit: 1,200 requests per 5 minutes.
   # Workflow caps workers at 10 and each worker emits at most one R2
   # request every 10 seconds (~300 requests per 5 minutes aggregate).
   # Randomize each worker's first request to avoid a synchronized burst.
   if not cf_last:
    time.sleep(random.uniform(0.5,10.0))
   wait=10.0-(time.monotonic()-cf_last)
   if cf_last and wait>0:time.sleep(wait)
   cf_last=time.monotonic()
   r=s.request(method,url,headers=H if method=="GET" else J,timeout=90,**kwargs)
   if r.status_code==404:return None
   if r.status_code==429 or r.status_code in (408,500,502,503,504):
    ra=r.headers.get("Retry-After")
    delay=max(float(ra or 0),min(90,2.5*(2**min(n,5))))+random.uniform(5.0,30.0)
    print(f"R2 throttle {r.status_code}; retry {n+1}/12 after {delay:.1f}s",flush=True)
    time.sleep(delay);continue
   r.raise_for_status();return r
  except requests.RequestException as e:
   if n==11:raise
   delay=min(90,2.5*(2**min(n,5)))+random.uniform(1.0,5.0)
   print(f"R2 request error; retry {n+1}/12 after {delay:.1f}s: {e}",flush=True);time.sleep(delay)
 raise Exception("R2 request retry limit: "+method+" "+k)
def get(k):
 r=cf_request("GET",k)
 if r is None:return None
 try:return r.json()
 except:return None
def put(k,d):
 if get(k) is not None:return False
 body=json.dumps(d,ensure_ascii=False,separators=(",",":")).encode()
 cf_request("PUT",k,data=body)
 return True
def put_progress(k,d):
 body=json.dumps(d,ensure_ascii=False,separators=(",",":")).encode()
 cf_request("PUT",k,data=body)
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
 fields=["profile","photo","market_value","transfers","injuries","stats","achievements","national_career"]
 c={"written":0,"existing":0,"errors":0};errs=[]
 total=len(m["players"])
 old=get(P+"progress.json")
 checkpoint=0
 if isinstance(old,dict) and old.get("runTag")==RUN and old.get("league")==L:
  try:checkpoint=max(0,min(total,int(old.get("completedThrough",0))))
  except (TypeError,ValueError):checkpoint=0
 print(L,"RESUME",checkpoint,"/",total,flush=True)
 for i,x in enumerate(m["players"],1):
  if i<=checkpoint:continue
  pid=str(x["id"]);sup=x.get("supabase") or {};roots=set(x.get("r2_leagues",[]))|{L}
  print(L,"START",i,"/",total,"player",pid,flush=True)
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
  except Exception as e:
   c["errors"]+=1;errs.append(pid+": "+str(e)[:180])
   print("::warning::"+L+" "+pid+": "+str(e),flush=True)
   # Stop at the first failed player. The next attempt resumes from this player.
   put_progress(P+"progress.json",{"runTag":RUN,"league":L,"status":"retry_pending","processed":checkpoint,"completedThrough":checkpoint,"total":total,"counts":c,"lastFailedIndex":i,"errors":errs[-5:]})
   result={"runTag":RUN,"league":L,"status":"retry_pending","counts":c,"completedThrough":checkpoint,"lastFailedIndex":i,"errors":errs[:30]}
   put_progress(P+"result.json",result);print(json.dumps(result),flush=True)
   sys.exit(1)
  checkpoint=i
  print(L,"DONE",i,"/",total,c,flush=True)
  if i%10==0 or i==total:
   put_progress(P+"progress.json",{"runTag":RUN,"league":L,"status":"running","processed":i,"completedThrough":checkpoint,"total":total,"counts":c,"errors":[]})
 result={"runTag":RUN,"league":L,"status":"completed","counts":c,"completedThrough":checkpoint,"total":total,"errors":[]}
 put_progress(P+"progress.json",{"runTag":RUN,"league":L,"status":"completed","processed":checkpoint,"completedThrough":checkpoint,"total":total,"counts":c,"errors":[]})
 put_progress(P+"result.json",result);print(json.dumps(result),flush=True)
if __name__=="__main__":main()
