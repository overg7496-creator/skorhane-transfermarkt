"""Geçici ölçüm (yalnız bu dalda): zamanlanmış çağrıların dakika dakika işlemci süresi. Salt okunur; anahtar yazılmaz."""
import datetime, json, os, urllib.request
T, A = os.environ["CF_TOKEN"], os.environ["CF_ACCOUNT"]
def post(q, v):
    r = urllib.request.Request("https://api.cloudflare.com/client/v4/graphql", data=json.dumps({"query": q, "variables": v}).encode(), headers={"Authorization": "Bearer " + T, "Content-Type": "application/json"})
    try: return json.load(urllib.request.urlopen(r, timeout=60))
    except urllib.error.HTTPError as e: return {"errors": e.read().decode()[:600]}
now = datetime.datetime.now(datetime.timezone.utc); z = lambda t: t.strftime("%Y-%m-%dT%H:%M:%SZ")
h = int(os.environ.get("HOURS") or 24); rows = []
for k in range(h, 0, -6):
    f, t = now - datetime.timedelta(hours=k), now - datetime.timedelta(hours=max(0, k - 6))
    d = post("query($a:string!,$f:Time!,$t:Time!){viewer{accounts(filter:{accountTag:$a}){workersInvocationsScheduled(limit:1000,filter:{scriptName:\"skor3\",datetime_geq:$f,datetime_leq:$t}){cpuTimeUs datetime status}}}}", {"a": A, "f": z(f), "t": z(t)})
    if d.get("errors"): print("HATA", str(d["errors"])[:600]); break
    rows += d["data"]["viewer"]["accounts"][0]["workersInvocationsScheduled"]
rows.sort(key=lambda r: r["datetime"]); print("## çağrı", len(rows))
print("SATIR " + " ".join(f"{r['datetime'][8:10]}T{r['datetime'][11:16]}={r['cpuTimeUs']/1000:.1f}" + ("" if r["status"] == "success" else "!" + r["status"]) for r in rows))
print("Ücretsiz plan sınırı")
