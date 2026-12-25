"""Madde 1.a (21 Ara): skor3 Worker'ın uç (yol) bazında CPU ölçümü. Salt okunur.

1) GraphQL Analytics: durum bazında istek/CPU yüzdelikleri (eski rapor).
2) Workers Observability (Workers Logs) sorgu API'si: yol ve tetikleyici (fetch/scheduled) bazında olay sayısı, CPU p50/p99/en çok,
   ve sonucu "ok" olmayan (exceededCpu vb.) çağrılar. wrangler tail KULLANILMAZ; günlük içeriği değil, yalnız toplu sayılar okunur.
Anahtar çıktıya yazılmaz. Ücretsiz plan: Workers Logs günde 0,5 GB alır, sınırda kayıt almayı durdurur (ücret çıkmaz).
22 Ara (Madde 1-kota): Worker çağrıları (10 ms işlemci sınırı) ile merkez nesnesinin (Durable Object, çağrı başına 30 sn) çağrıları ayrı
tablolanır; nesnenin günlük ücretsiz kullanımı (istek, GB-sn, satır) Cloudflare'in kendi sayaçlarından okunur. MINUTES verilirse yalnız
son o kadar dakika ölçülür (yayından sonrasını ayırmak için).
"""
import datetime, json, os, re, sys, urllib.request

TOKEN = os.environ.get("CF_TOKEN", "")
ACCOUNT = os.environ.get("CF_ACCOUNT", "")
HOURS = max(1, min(24 * 7, int(os.environ.get("HOURS") or "24")))
MINUTES = max(0, min(1440, int(os.environ.get("MINUTES") or "0")))
WINDOW = f"son {MINUTES} dakika" if MINUTES else f"son {HOURS} saat"
SCRIPT = "skor3"
QUOTA_URL = "https://skor3.overg7496.workers.dev/quota-status"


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
    frm = now - (datetime.timedelta(minutes=MINUTES) if MINUTES else datetime.timedelta(hours=hours))
    q = """query($a:string!,$f:Time!,$t:Time!){viewer{accounts(filter:{accountTag:$a}){
      workersInvocationsAdaptive(limit:50,filter:{scriptName:"skor3",datetime_geq:$f,datetime_leq:$t},orderBy:[sum_requests_DESC]){
        sum{requests subrequests errors} quantiles{cpuTimeP50 cpuTimeP90 cpuTimeP99 cpuTimeP999 wallTimeP50 wallTimeP99} dimensions{status}}}}}"""
    data, err = post("https://api.cloudflare.com/client/v4/graphql", {"query": q, "variables": {"a": ACCOUNT, "f": frm.isoformat().replace("+00:00", "Z"), "t": now.isoformat().replace("+00:00", "Z")}})
    lines = [f"## skor3 – durum bazında, {WINDOW} ({frm:%Y-%m-%d %H:%M} – {now:%H:%M} UTC)", ""]
    if err or (data and data.get("errors")):
        return lines + ["GraphQL hatası: " + (err or json.dumps(data["errors"])[:400])]
    lines += ["| durum | istek | alt istek/istek | CPU p50 ms | CPU p90 ms | CPU p99 ms | CPU p99.9 ms | duvar p50 ms |", "|---|---|---|---|---|---|---|---|"]
    ms = lambda v: f"{(v or 0)/1000:.2f}"
    for r in data["data"]["viewer"]["accounts"][0]["workersInvocationsAdaptive"]:
        s, qq = r["sum"], r["quantiles"]
        per = s["subrequests"] / s["requests"] if s["requests"] else 0
        lines.append(f"| {r['dimensions']['status']} | {s['requests']} | {per:.2f} | {ms(qq['cpuTimeP50'])} | {ms(qq['cpuTimeP90'])} | {ms(qq['cpuTimeP99'])} | {ms(qq['cpuTimeP999'])} | {ms(qq['wallTimeP50'])} |")
    return lines


def scheduled_table(rows):
    """Dakikalık görev çağrıları, saat saat: Worker'ın 10 ms sınırı burada da geçerlidir (25 Ara: çağrıların %40'ı aşıyordu)."""
    out = ["| gün saat (UTC) | çağrı | CPU ort. ms | p50 | p90 | en çok | 10 ms üstü | başarısız |", "|---|---|---|---|---|---|---|---|"]
    hours, everything = {}, []
    for r in rows:
        hours.setdefault(r["datetime"][8:13].replace("T", " "), []).append(r)
    line = lambda name, rs: (lambda v: f"| {name} | {len(v)} | {sum(v)/len(v):.1f} | {v[len(v)//2]:.1f} | {v[int(len(v)*.9)]:.1f} | {v[-1]:.1f} | {sum(x > 10 for x in v)} | {sum(r['status'] != 'success' for r in rs)} |")(sorted((r["cpuTimeUs"] or 0) / 1000 for r in rs))
    for h in sorted(hours):
        out.append(line(h, hours[h])); everything += hours[h]
    return out + ([line("**toplam**", everything)] if everything else ["| (çağrı yok) | 0 | | | | | | |"])


def scheduled(now):
    span = min(1440, MINUTES or HOURS * 60)
    out, rows = [f"## Dakikalık görev (zamanlanmış çağrılar), {WINDOW}", ""], []
    for left in range(span, 0, -360):  # tek sorguda en çok 1000 satır döner: 6 saatlik parçalar
        v = {"a": ACCOUNT, "s": SCRIPT, "f": (now - datetime.timedelta(minutes=left)).isoformat().replace("+00:00", "Z"), "t": (now - datetime.timedelta(minutes=max(0, left - 360))).isoformat().replace("+00:00", "Z")}
        data, err = post("https://api.cloudflare.com/client/v4/graphql", {"query": "query($a:string!,$s:string!,$f:Time!,$t:Time!){viewer{accounts(filter:{accountTag:$a}){workersInvocationsScheduled(limit:1000,filter:{scriptName:$s,datetime_geq:$f,datetime_lt:$t}){cpuTimeUs datetime status}}}}", "variables": v})
        if err or (data and data.get("errors")):
            return out + ["sorgu hatası " + (err or json.dumps(data["errors"])[:300]), ""]
        rows += data["data"]["viewer"]["accounts"][0]["workersInvocationsScheduled"]
    return out + scheduled_table(rows) + [""]


def durable(now):
    """Merkez nesnesinin ücretsiz sınırlara göre gerçek kullanımı (Cloudflare'in faturalama sayaçları; UTC günü)."""
    day = now.replace(hour=0, minute=0, second=0)
    out = [f"## Merkez nesnesi (Durable Object) – bugün ({day:%Y-%m-%d} 00:00 – {now:%H:%M} UTC)", ""]
    v = {"a": ACCOUNT, "f": day.isoformat().replace("+00:00", "Z"), "t": now.isoformat().replace("+00:00", "Z")}

    def q(name, body):
        text = "query($a:string!,$f:Time!,$t:Time!){viewer{accounts(filter:{accountTag:$a}){" + name + "(limit:100,filter:{datetime_geq:$f,datetime_leq:$t})" + body + "}}}"
        data, err = post("https://api.cloudflare.com/client/v4/graphql", {"query": text, "variables": v})
        if err or (data and data.get("errors")):
            return None, err or json.dumps(data["errors"])[:300]
        return data["data"]["viewer"]["accounts"][0][name], None
    rows, err = q("durableObjectsInvocationsAdaptiveGroups", "{sum{requests errors} quantiles{wallTimeP50 wallTimeP99} dimensions{status}}")
    req = sum(r["sum"]["requests"] for r in rows) if rows else 0
    out.append("İstekler sorgu hatası: " + err if err else f"- İstek: **{req}** / 100.000 (" + (", ".join(f"{r['dimensions']['status']} {r['sum']['requests']}" for r in rows) or "yok") + ")")
    rows, err = q("durableObjectsPeriodicGroups", "{sum{activeTime cpuTime duration rowsRead rowsWritten subrequests exceededCpuErrors exceededMemoryErrors}}")
    if err:
        out.append("Süre sorgu hatası: " + err)
    else:
        t = {}
        for r in rows:
            for k, x in r["sum"].items(): t[k] = t.get(k, 0) + (x or 0)
        out += [f"- Etkin süre: **{t.get('duration', 0):.0f} GB-sn** / 13.000 (etkin {t.get('activeTime', 0)/1e6:.0f} sn, işlemci {t.get('cpuTime', 0)/1e6:.0f} sn)",
                f"- SQLite okunan satır: {t.get('rowsRead', 0)} / 5.000.000; yazılan satır: {t.get('rowsWritten', 0)} / 100.000; alt istek: {t.get('subrequests', 0)}",
                f"- İşlemci sınırı hatası: {t.get('exceededCpuErrors', 0)}; bellek sınırı hatası: {t.get('exceededMemoryErrors', 0)}"]
    rows, err = q("durableObjectsSqlStorageGroups", "{max{storedBytes}}")
    out.append("Depo sorgu hatası: " + err if err else f"- SQLite boyutu: {sum((r['max']['storedBytes'] or 0) for r in rows)/1e6:.1f} MB / 5.000 MB")
    return out + [""]


OWN = {"do-request": "istek", "do-second": "etkin saniye", "do-row-read": "okunan satır", "do-row-write": "yazılan satır"}


def compare_own(cf, own):
    """Cloudflare'in sayacı ile uygulamanın kendi sayacı (/quota-status) yan yana: koruma kendi sayacımıza göre çalıştığı için fark burada izlenir."""
    out = ["## Merkez hakları: Cloudflare sayacı ve bizim sayacımız (bugün)", "", "| hak | Cloudflare | bizim sayaç | fark | bütçemiz | plan sınırı | kullanılan |", "|---|---|---|---|---|---|---|"]
    for k, label in OWN.items():
        a, b = cf.get(k), own.get(k) or {}
        used, limit = b.get("used"), b.get("providerLimit")
        diff = f"%{(a - used) / used * 100:+.1f}" if a is not None and used else "?"
        out.append(f"| {label} | {'?' if a is None else round(a)} | {'?' if used is None else used} | {diff} | {b.get('budget') or '?'} | {limit or '?'} | {f'%{a / limit * 100:.1f}' if a is not None and limit else '?'} |")
    return out + [""]


def own_counters():
    try:
        with urllib.request.urlopen(urllib.request.Request(QUOTA_URL, headers={"Accept": "application/json", "User-Agent": "worker-metrics"}), timeout=30) as r:
            return {x["id"]: x for x in json.load(r).get("platform", [])}
    except Exception as e:  # noqa: BLE001 — rapor bu bölüm olmadan da çıkar
        return {"error": str(e)[:120]}


def day_totals(now):
    v = {"a": ACCOUNT, "f": now.replace(hour=0, minute=0, second=0).isoformat().replace("+00:00", "Z"), "t": now.isoformat().replace("+00:00", "Z")}
    text = "query($a:string!,$f:Time!,$t:Time!){viewer{accounts(filter:{accountTag:$a}){p:durableObjectsPeriodicGroups(limit:1,filter:{datetime_geq:$f,datetime_leq:$t}){sum{activeTime rowsRead rowsWritten}} i:durableObjectsInvocationsAdaptiveGroups(limit:1,filter:{datetime_geq:$f,datetime_leq:$t}){sum{requests}}}}}"
    data, err = post("https://api.cloudflare.com/client/v4/graphql", {"query": text, "variables": v})
    if err or not data or data.get("errors"):
        return {}
    a = data["data"]["viewer"]["accounts"][0]
    p, i = (a["p"] or [{"sum": {}}])[0]["sum"], (a["i"] or [{"sum": {}}])[0]["sum"]
    return {"do-request": i.get("requests"), "do-second": (p.get("activeTime") or 0) / 1e6, "do-row-read": p.get("rowsRead"), "do-row-write": p.get("rowsWritten")}


def durable_detail(now):
    """Nesne nesne ve saat saat etkin süre / satır: hangi nesnenin hakkı tükettiği görülür (adlar koddaki sabit adlardır, kişisel veri değildir)."""
    day = now.replace(hour=0, minute=0, second=0)
    v = {"a": ACCOUNT, "f": day.isoformat().replace("+00:00", "Z"), "t": now.isoformat().replace("+00:00", "Z")}
    intro, err = post("https://api.cloudflare.com/client/v4/graphql", {"query": '{__type(name:"AccountDurableObjectsPeriodicGroupsDimensions"){fields{name}}}'})
    dims = [f["name"] for f in ((intro or {}).get("data") or {}).get("__type", {}).get("fields", [])] if intro and (intro.get("data") or {}).get("__type") else []
    out = ["## Merkez nesneleri: nesne ve saat dökümü (bugün)", "", "Alanlar: " + ", ".join(dims or [err or "okunamadı"]), ""]
    who = "name" if "name" in dims else "objectName" if "objectName" in dims else "objectId"
    for title, dim, top in (("nesne", who, 45), ("saat (UTC)", "datetimeHour", 30)):
        text = "query($a:string!,$f:Time!,$t:Time!){viewer{accounts(filter:{accountTag:$a}){durableObjectsPeriodicGroups(limit:1000,filter:{datetime_geq:$f,datetime_leq:$t}){sum{activeTime duration cpuTime rowsRead rowsWritten subrequests} dimensions{" + dim + "}}}}}"
        data, e2 = post("https://api.cloudflare.com/client/v4/graphql", {"query": text, "variables": v})
        if e2 or (data and data.get("errors")):
            out += [f"{title}: sorgu hatası " + (e2 or json.dumps(data["errors"])[:300]), ""]; continue
        rows = data["data"]["viewer"]["accounts"][0]["durableObjectsPeriodicGroups"]
        rows.sort(key=(lambda r: str(r["dimensions"][dim])) if dim == "datetimeHour" else (lambda r: -(r["sum"]["activeTime"] or 0)))
        out += [f"| {title} | etkin sn | GB-sn | işlemci sn | okunan satır | yazılan satır | alt istek |", "|---|---|---|---|---|---|---|"]
        for r in rows[:top]:
            x = r["sum"]; out.append(f"| {r['dimensions'][dim]} | {(x['activeTime'] or 0)/1e6:.0f} | {x['duration'] or 0:.0f} | {(x['cpuTime'] or 0)/1e6:.1f} | {x['rowsRead']} | {x['rowsWritten']} | {x['subrequests']} |")
        out.append("")
    # Örnek nesnelerin dakika dakika etkin süresi: iş bittikten sonra da sayılan bekleme (açık zamanlayıcı) burada görülür.
    for nm in [x for x in os.environ.get("DO_NAMES", "").split(",") if x]:
        text = "query($a:string!,$f:Time!,$t:Time!,$n:string!){viewer{accounts(filter:{accountTag:$a}){durableObjectsPeriodicGroups(limit:2000,orderBy:[datetimeMinute_ASC],filter:{datetime_geq:$f,datetime_leq:$t,name:$n}){sum{activeTime cpuTime rowsRead subrequests} dimensions{datetimeMinute}}}}}"
        data, e2 = post("https://api.cloudflare.com/client/v4/graphql", {"query": text, "variables": {**v, "n": nm}})
        if e2 or (data and data.get("errors")):
            out += [f"{nm}: sorgu hatası " + (e2 or json.dumps(data["errors"])[:300]), ""]; continue
        rows = data["data"]["viewer"]["accounts"][0]["durableObjectsPeriodicGroups"]
        out += [f"### {nm}: {len(rows)} dakika (dakika: etkin sn / işlemci ms / alt istek)", "", " ".join(f"{r['dimensions']['datetimeMinute'][11:16]}={(r['sum']['activeTime'] or 0)/1e6:.1f}/{(r['sum']['cpuTime'] or 0)/1e3:.0f}/{r['sum']['subrequests']}" for r in rows[-70:]), ""]
    return out


def subrequests(now):
    """Worker'ın dış sunuculardan aldığı yanıtlar: sunucu × HTTP kodu (yalnız toplu sayılar). Bir kaynak Worker'ı reddederse (403/429) burada görülür."""
    frm = now - (datetime.timedelta(minutes=MINUTES) if MINUTES else datetime.timedelta(hours=min(HOURS, 24)))
    out = [f"## Dış sunuculardan gelen yanıtlar, {WINDOW}", ""]
    gql = lambda text, v=None: post("https://api.cloudflare.com/client/v4/graphql", {"query": text, "variables": v or {}})
    name = "workersSubrequestsAdaptiveGroups"
    intro, err = gql('{__type(name:"AccountWorkersSubrequestsAdaptiveGroupsDimensions"){fields{name}}}')
    dims = [f["name"] for f in ((((intro or {}).get("data") or {}).get("__type") or {}).get("fields") or [])]
    out += ["Alanlar: " + (", ".join(dims) or err or "okunamadı"), ""]
    host = next((d for d in ("hostname", "requestHostname", "host", "originHostname") if d in dims), None)
    code = next((d for d in ("httpResponseStatus", "httpStatus", "statusCode", "originResponseStatus", "status") if d in dims), None)
    keys = [d for d in (host, code, "cacheStatus" if "cacheStatus" in dims else None) if d]
    if not keys:
        return out
    text = ("query($a:string!,$f:Time!,$t:Time!,$s:string!){viewer{accounts(filter:{accountTag:$a}){" + name + "(limit:400,orderBy:[sum_subrequests_DESC],filter:{scriptName:$s,datetime_geq:$f,datetime_leq:$t})"
            "{sum{subrequests} dimensions{" + " ".join(keys) + "}}}}}")
    data, e2 = gql(text, {"a": ACCOUNT, "s": SCRIPT, "f": frm.isoformat().replace("+00:00", "Z"), "t": now.isoformat().replace("+00:00", "Z")})
    if e2 or (data and data.get("errors")):
        return out + ["sorgu hatası " + (e2 or json.dumps(data["errors"])[:400]), ""]
    rows = data["data"]["viewer"]["accounts"][0][name]
    out += ["| " + " | ".join(keys) + " | istek |", "|" + "---|" * (len(keys) + 1)]
    out += ["| " + " | ".join(str(r["dimensions"][k]) for k in keys) + f" | {r['sum']['subrequests']} |" for r in rows]
    if host and code and "datetimeHour" in dims:  # başarısız yanıtlar saat saat: "ne zamandan beri" sorusunun yanıtı
        text = text.replace("limit:400,orderBy:[sum_subrequests_DESC]", "limit:2000,orderBy:[datetimeHour_ASC]").replace("dimensions{" + " ".join(keys) + "}", "dimensions{datetimeHour " + host + " " + code + "}")
        data, e3 = gql(text, {"a": ACCOUNT, "s": SCRIPT, "f": frm.isoformat().replace("+00:00", "Z"), "t": now.isoformat().replace("+00:00", "Z")})
        if e3 or (data and data.get("errors")):
            return out + ["", "saat dökümü hatası " + (e3 or json.dumps(data["errors"])[:300]), ""]
        by = {}
        for r in data["data"]["viewer"]["accounts"][0][name]:
            d = r["dimensions"]
            if d[host] and int(d[code] or 0) >= 400:
                by.setdefault((d[host], d[code]), []).append(f"{d['datetimeHour'][8:13].replace('T', ' ')}={r['sum']['subrequests']}")
        out += ["", "Başarısız yanıtlar, gün saat=istek:", ""] + [f"- {h} {c}: " + " ".join(v) for (h, c), v in sorted(by.items(), key=lambda x: -len(x[1]))[:25]]
    return out + [""]


def telemetry(now):
    base = f"https://api.cloudflare.com/client/v4/accounts/{ACCOUNT}/workers/observability/telemetry/query"
    to = int(now.timestamp() * 1000)
    frm = to - (MINUTES * 60 if MINUTES else HOURS * 3600) * 1000
    flt = [{"key": "$metadata.service", "operation": "eq", "type": "string", "value": SCRIPT}]
    out = [f"## skor3 – Workers Logs, {WINDOW}", ""]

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

    # Worker çağrısı ile merkez nesnesi çağrısı aynı serviste görünür; ayıran alan $workers.executionModel (stateless / durableObject).
    d, e = run("skor-cpu-by-trigger", [], ["$workers.executionModel", "$workers.eventType", "$workers.outcome"])
    out += table("Çalışma biçimi ve tetikleyici (stateless = Worker, 10 ms; durableObject = merkez, 30 sn)", d, e, ["$workers.executionModel", "$workers.eventType", "$workers.outcome"])
    for model, title in (("stateless", "Worker (10 ms sınırı): yol bazında"), ("durableObject", "Merkez nesnesi (çağrı başına 30 sn): yol bazında")):
        only = [{"key": "$workers.executionModel", "operation": "eq", "type": "string", "value": model}]
        d, e = run("skor-cpu-path-" + model, only, ["$workers.event.request.url"])
        out += table(title, d, e, ["$workers.event.request.url"])
    d, e = run("skor-cpu-not-ok", [{"key": "$workers.outcome", "operation": "neq", "type": "string", "value": "ok"}], ["$workers.event.request.url", "$workers.outcome", "$workers.executionModel"])
    out += table("Sonucu 'ok' olmayan çağrılar (exceededCpu vb.)", d, e, ["$workers.event.request.url", "$workers.outcome", "$workers.executionModel"])
    return out


def main():
    if not TOKEN or not ACCOUNT:
        print("CF_TOKEN / CF_ACCOUNT yok"); return 1
    now = datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0)
    lines = graphql(now, None) + [""] + scheduled(now) + durable(now) + compare_own(day_totals(now), own_counters()) + durable_detail(now) + subrequests(now) + ([] if os.environ.get("ONLY_DO") == "1" else telemetry(now))
    lines += ["", "Ücretsiz plan sınırı: Worker çağrısı başına 10 ms CPU, 50 alt istek; merkez nesnesinde çağrı başına 30 sn CPU. Workers Logs ücretsiz: günde 0,5 GB, 7 gün saklama."]
    text = "\n".join(lines)
    print(text)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as fh: fh.write(text + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
