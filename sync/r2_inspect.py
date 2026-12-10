#!/usr/bin/env python3
"""R2 (skorhane-test) düzenini ve örnek kayıtları yazdırır. Yalnızca okur."""
import json, os, boto3
import re
_m=re.search(r"[0-9a-f]{32}",os.environ["R2_ACCOUNT_ID"])
acc=_m.group(0) if _m else os.environ["R2_ACCOUNT_ID"].strip()
s3=boto3.client("s3",endpoint_url=f"https://{acc}.r2.cloudflarestorage.com",
  aws_access_key_id=os.environ["R2_ACCESS_KEY_ID"],aws_secret_access_key=os.environ["R2_SECRET_ACCESS_KEY"],region_name="auto")
B="skorhane-test"
def get(k):
    try: return json.loads(s3.get_object(Bucket=B,Key=k)["Body"].read())
    except Exception as e: return {"_err":str(e)[:120]}
def show(title,obj,n=900): print("==",title,"==");print(json.dumps(obj,ensure_ascii=False)[:n])
print("top prefixes:",[p["Prefix"] for p in s3.list_objects_v2(Bucket=B,Delimiter="/").get("CommonPrefixes",[])])
print("v2 prefixes:",[p["Prefix"] for p in s3.list_objects_v2(Bucket=B,Prefix="transfermarkt-full/v2/",Delimiter="/").get("CommonPrefixes",[])])
for L in ["DK1","TS1"]:
    root=f"transfermarkt-full/v2/{L}/"
    for k in ["meta.json","state.json"]: show(L+" "+k,get(root+k),700)
    idx=get(root+"players-index.json"); pl=idx.get("players",[]); print(L,"players-index count",len(pl)); show(L+" idx sample",pl[:2],500)
    ci=get(root+"clubs-index.json"); show(L+" clubs sample",ci.get("clubs",[])[:1],400)
    if pl:
        pid=pl[0]["id"]
        keys=[o["Key"] for o in s3.list_objects_v2(Bucket=B,Prefix=f"{root}players/{pid}/").get("Contents",[])]
        print("player files:",keys)
        for k in keys: show(k.split("/")[-1],get(k),1100)
