"""Madde 1.a (21 Ara): skor3 Worker'ın uç (yol) bazında CPU ölçümü. Salt okunur.

1) GraphQL Analytics: durum bazında istek/CPU yüzdelikleri (eski rapor).
2) Workers Observability (Workers Logs) sorgu API'si: yol ve tetikleyici (fetch/scheduled) bazında olay sayısı, CPU p50/p99/en çok,
   ve sonucu "ok" olmayan (exceededCpu vb.) çağrılar. wrangler tail KULLANILMAZ; günlük içeriği değil, yalnız toplu sayılar okunur.
Anahtar çıktıya yazılmaz. Ücretsiz plan: Workers Logs günde 0,5 GB alır, sınırda kayıt almayı durdurur (ücret çıkmaz).
"""
import datetime, json, os, re, sys, urllib.request

TOKEN = os.environ.get("CF_TOKEN", "")
ACCOUNT = os.environ.get("CF_ACCOUNT", "")
HOURS = max(1, min(24 * 7, int(os.environ.get("HOURS") or "24")))
SCRIPT = "skor3"


def post(url, body):
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={"Authorization": "Bearer " + TOKEN, "Content-Type": "application/json"})
    try:
        return json.load(urllib.request.urlopen(req, timeout=60)), None
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", "replace")
        try:
            j = json.loads(raw)
            detail = json.dumps({k: v for k, v in j.items() if k != "_i"}, ensure_ascii=False)[:1200]
        except Exception:  # noqa: BLE001
            detail = raw[-600:]
        return None, f"HTTP {e.code}: {detail}"
    except Exception as e:  # noqa: BLE001
        return None, f"{type(e).__name__}: {str(e)[:200]}"


def norm_path(p):
    """Kimlik ve sayıları tek kalıba indir: /player-profile?tm=123 → /player-profile."""
    p = re.sub(r"^https?://[^/]+", "", str(p or "")).split("?")[0]
    p = re.sub(r"/\d{2,}(?=/|$)", "/:id", p)
    return p or "/"


def graphql(now, frm):
    hours = min(HOURS, 24)
    frm = now - datetime.timedelta(hours=hours)
    q = """query($a:string!,$f:Time!,$t:Time!){viewer{accounts(filter:{accountTag:$a}){
      workersInvocationsAdaptive(limit:50,filter:{scriptName:"skor3",datetime_geq:$f,datetime_leq:$t},orderBy:[sum_requests_DESC]){
        sum{requests subrequests errors} quantiles{cpuTimeP50 cpuTimeP90 cpuTimeP99 cpuTimeP999 wallTimeP50 wallTimeP99} dimensions{status}}}}}"""
    data, err = post("https://api.cloudflare.com/client/v4/graphql", {"query": q, "variables": {"a": ACCOUNT, "f": frm.isoformat().replace("+00:00", "Z"), "t": now.isoformat().replace("+00:00", "Z")}})
    lines = [f"## skor3 – durum bazında, son {hours} saat ({frm:%Y-%m-%d %H:%M} – {now:%H:%M} UTC)", ""]
    if err or (data and data.get("errors")):
        return lines + ["GraphQL hatası: " + (err or json.dumps(data["errors"])[:400])]
    lines += ["| durum | istek | alt istek/istek | CPU p50 ms | CPU p90 ms | CPU p99 ms | CPU p99.9 ms | duvar p50 ms |", "|---|---|---|---|---|---|---|---|"]
    ms = lambda v: f"{(v or 0)/1000:.2f}"
    for r in data["data"]["viewer"]["accounts"][0]["workersInvocationsAdaptive"]:
        s, qq = r["sum"], r["quantiles"]
        per = s["subrequests"] / s["requests"] if s["requests"] else 0
        lines.append(f"| {r['dimensions']['status']} | {s['requests']} | {per:.2f} | {ms(qq['cpuTimeP50'])} | {ms(qq['cpuTimeP90'])} | {ms(qq['cpuTimeP99'])} | {ms(qq['cpuTimeP999'])} | {ms(qq['wallTimeP50'])} |")
    return lines


def telemetry(now):
    base = f"https://api.cloudflare.com/client/v4/accounts/{ACCOUNT}/workers/observability/telemetry/query"
    to = int(now.timestamp() * 1000)
    frm = to - HOURS * 3600 * 1000
    flt = [{"key": "$metadata.service", "operation": "eq", "type": "string", "value": SCRIPT}]
    out = [f"## skor3 – Workers Logs, son {HOURS} saat", ""]

    def run(qid, filters, group_key):
        body = {"queryId": qid, "timeframe": {"from": frm, "to": to}, "view": "calculations", "limit": 200,
                "parameters": {"datasets": ["cloudflare-workers"], "filters": flt + filters,
                               "calculations": [{"operator": "count", "alias": "n"},
                                                {"operator": "median", "key": "$workers.cpuTimeMs", "keyType": "number", "alias": "p50"},
                                                {"operator": "p99", "key": "$workers.cpuTimeMs", "keyType": "number", "alias": "p99"},
                                                {"operator": "max", "key": "$workers.cpuTimeMs", "keyType": "number", "alias": "max"},
                                                {"operator": "sum", "key": "$workers.cpuTimeMs", "keyType": "number", "alias": "sum"}],
                               "groupBys": [{"type": "string", "value": k} for k in group_key]}}
        return post(base, body)

    def table(title, data, err, keys):
        rows = []
        if err or not data or not data.get("success", True):
            return [f"### {title}", "", "Sorgu hatası: " + (err or json.dumps(data)[:500]), ""]
        res = data.get("result") or {}
        calcs = res.get("calculations") or []
        agg = {}
        for c in calcs:
            alias = c.get("alias") or c.get("calculation")
            for a in c.get("aggregates") or []:
                g = tuple(str(x.get("value")) for x in (a.get("groups") or []))
                agg.setdefault(g, {})[alias] = a.get("value")
        merged = {}
        for g, v in agg.items():
            g2 = tuple(norm_path(x) if i == 0 and keys[0].endswith(("path", "url")) else x for i, x in enumerate(g))
            m = merged.setdefault(g2, {"n": 0, "sum": 0.0, "p50": 0.0, "p99": 0.0, "max": 0.0})
            m["n"] += float(v.get("n") or 0); m["sum"] += float(v.get("sum") or 0)
            for k in ("p50", "p99", "max"): m[k] = max(m[k], float(v.get(k) or 0))
        for g, m in sorted(merged.items(), key=lambda kv: -kv[1]["sum"])[:40]:
            rows.append("| " + " | ".join(g) + f" | {int(m['n'])} | {m['p50']:.1f} | {m['p99']:.1f} | {m['max']:.1f} | {m['sum']/max(1,m['n']):.1f} | {m['sum']:.0f} |")
        if not rows:
            rows.append("(satır yok) ham yanıt başı: " + json.dumps({k: v for k, v in res.items() if k != "events"}, ensure_ascii=False)[:700])
        head = "| " + " | ".join(keys) + " | olay | CPU p50 | CPU p99 | CPU en çok | CPU ort. | CPU toplam ms |"
        return [f"### {title}", "", head, "|" + "---|" * (len(keys) + 6), *rows, "", f"(bytes_read: {(res.get('statistics') or {}).get('bytes_read', '?')})", ""]

    d, e = run("skor-cpu-by-path", [{"key": "$workers.eventType", "operation": "eq", "type": "string", "value": "fetch"}], ["$workers.event.request.url"])
    out += table("İstekler: yol bazında (CPU toplamına göre)", d, e, ["$workers.event.request.url"])
    d, e = run("skor-cpu-not-ok", [{"key": "$workers.outcome", "operation": "neq", "type": "string", "value": "ok"}], ["$workers.event.request.url", "$workers.outcome"])
    out += table("Sonucu 'ok' olmayan çağrılar (exceededCpu vb.)", d, e, ["$workers.event.request.url", "$workers.outcome"])
    # Alan adları değişirse görülsün: "request" içeren anahtarlar (yalnız adlar; değer okunmaz).
    kd, ke = post(base.replace("/query", "/keys"), {"timeframe": {"from": frm, "to": to}, "datasets": ["cloudflare-workers"], "filters": flt, "limit": 1000})
    names = sorted({str(k.get("key")) for k in ((kd or {}).get("result") or []) if "request" in str(k.get("key", ""))})
    out += ["### İstek alanları", "", ", ".join(names[:40]) or ("(alınamadı) " + str(ke)[:300]), ""]
    d, e = run("skor-cpu-by-trigger", [], ["$workers.eventType", "$workers.outcome"])
    out += table("Tetikleyici bazında (fetch / scheduled)", d, e, ["$workers.eventType", "$workers.outcome"])
    d, e = run("skor-cpu-cron", [{"key": "$workers.eventType", "operation": "eq", "type": "string", "value": "scheduled"}], ["$workers.event.cron"])
    out += table("Zamanlanmış iş (cron)", d, e, ["$workers.event.cron"])
    return out


def main():
    if not TOKEN or not ACCOUNT:
        print("CF_TOKEN / CF_ACCOUNT yok"); return 1
    now = datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0)
    lines = graphql(now, None) + [""] + telemetry(now)
    lines += ["", "Ücretsiz plan sınırı: istek başına 10 ms CPU, 50 alt istek. Workers Logs ücretsiz: günde 0,5 GB, 7 gün saklama."]
    text = "\n".join(lines)
    print(text)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as fh: fh.write(text + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
