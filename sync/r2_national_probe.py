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
# genel doluluk örneği: TR1 ligindeki ilk 40 oyuncu
idx=json.loads(s3.get_object(Bucket=B,Key="transfermarkt-full/v2/TR1/players-index.json")["Body"].read()).get("players",[])
for p in idx[:40]:
  k=f"transfermarkt-full/v2/TR1/players/{p['id']}/national_career.json"
  try: d=json.loads(s3.get_object(Bucket=B,Key=k)["Body"].read()); total+=1; filled+=1 if (d.get("nationalTeams") or []) else 0
  except Exception: pass
print("TR1 sample national_career files:",total,"non-empty:",filled)
