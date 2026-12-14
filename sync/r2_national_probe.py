#!/usr/bin/env python3
"""Salt okuma: R2 arşivinde örnek oyuncuların national_career.json içeriğini özetler (Sorun 6 araştırması)."""
import json, os, re, boto3
_m=re.search(r"[0-9a-f]{32}",os.environ["R2_ACCOUNT_ID"]); acc=_m.group(0) if _m else os.environ["R2_ACCOUNT_ID"].strip()
s3=boto3.client("s3",endpoint_url=f"https://{acc}.r2.cloudflarestorage.com",aws_access_key_id=os.environ["R2_ACCESS_KEY_ID"],aws_secret_access_key=os.environ["R2_SECRET_ACCESS_KEY"],region_name="auto")
B="skorhane-test"
leagues=[p["Prefix"].split("/")[-2] for p in s3.list_objects_v2(Bucket=B,Prefix="transfermarkt-full/v2/",Delimiter="/").get("CommonPrefixes",[])]
print("leagues:",len(leagues))
ids={"401923":"Osimhen","454567":"Kökçü","861410":"Güler","845654":"Kenan Yıldız"}
total=0;filled=0
for L in leagues:
  for pid,name in ids.items():
    k=f"transfermarkt-full/v2/{L}/players/{pid}/national_career.json"
    try: d=json.loads(s3.get_object(Bucket=B,Key=k)["Body"].read())
    except Exception: continue
    nt=d.get("nationalTeams") or d.get("national") or d.get("career") or []
    print("FOUND",name,L,"keys:",list(d.keys())[:8],"rows:",len(nt) if isinstance(nt,list) else type(nt).__name__)
    print(json.dumps(nt[:4] if isinstance(nt,list) else nt,ensure_ascii=False)[:1200])
print("folders:",leagues)
for L in ["TR1","ES1","GB1","IT1","L1","FR1"]:
  pref=f"transfermarkt-full/v2/{L}/players/";players=set();nat=0;nonempty=0;tok=None;pages=0
  while pages<40:
    kw=dict(Bucket=B,Prefix=pref,MaxKeys=1000)
    if tok: kw["ContinuationToken"]=tok
    r=s3.list_objects_v2(**kw);pages+=1
    for o in r.get("Contents",[]):
      parts=o["Key"][len(pref):].split("/")
      if parts: players.add(parts[0])
      if o["Key"].endswith("/national_career.json"): nat+=1
    if not r.get("IsTruncated"): break
    tok=r.get("NextContinuationToken")
  print("COVERAGE",L,"players:",len(players),"national_career files:",nat)
