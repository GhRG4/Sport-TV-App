import json, os, time, urllib.request, urllib.error

PLAIN = {"User-Agent": "Mozilla/5.0 (compatible; sportapp-test)"}
BROWSER = {
    "User-Agent": "Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Mobile Safari/537.36",
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "de-DE,de;q=0.9,en;q=0.8",
    "Referer": "https://www.biathlonresults.com/",
    "Origin": "https://www.biathlonresults.com",
}

def get(url, headers):
    t = time.time()
    try:
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=40) as r:
            body = r.read()
            return {"status": r.status, "bytes": len(body), "ms": int((time.time() - t) * 1000)}, body
    except urllib.error.HTTPError as e:
        try:
            b = e.read()
        except Exception:
            b = b""
        return {"status": e.code, "error": str(e), "body": b[:300].decode("utf-8", "replace")}, b
    except Exception as e:
        return {"status": None, "error": str(e)}, b""

os.makedirs("data", exist_ok=True)
report = []

# 1) IBU: Varianten
ibu_urls = [
    "https://biathlonresults.com/modules/sportapi/api/Events?SeasonId=2627&Level=1",
    "https://biathlonresults.com/modules/sportapi/api/events?SeasonId=2627&Level=1",
    "https://www.biathlonresults.com/modules/sportapi/api/Events?SeasonId=2627&Level=1",
    "https://biathlonresults.com/modules/sportapi/api/Events?SeasonId=2526&Level=1",
    "https://biathlonresults.com/modules/sportapi/api/CupResults?CupId=BT2526SWRLCP__SWTS",
    "https://biathlonresults.com/modules/sportapi/api/Athletes?FamilyName=boe&GivenName=",
]
for u in ibu_urls:
    for label, h in (("plain", PLAIN), ("browser", BROWSER)):
        info, body = get(u, h)
        info.update({"url": u, "headers": label})
        if info["status"] == 200:
            txt = body.decode("utf-8", "replace")
            info["sample"] = txt[:300]
            try:
                j = json.loads(txt)
                if isinstance(j, list):
                    info["count"] = len(j)
                    if j and isinstance(j[0], dict):
                        info["keys"] = list(j[0].keys())
            except Exception:
                pass
            if "Events" in u and "2627" in u and label == "browser":
                with open("data/ibu-events-2627.json", "wb") as f:
                    f.write(body)
        report.append(info)
        print(label, u, "->", info["status"])

# 2) FIS: Seiten komplett speichern
fis = [
    ("fis-alpine.html", "https://www.fis-ski.com/DB/alpine-skiing/calendar-results.html"),
    ("fis-alpine-wc.html", "https://www.fis-ski.com/DB/alpine-skiing/calendar-results.html?sectorcode=AL&seasoncode=2027&categorycode=WC"),
]
for fname, u in fis:
    info, body = get(u, BROWSER | {"Referer": "https://www.fis-ski.com/", "Origin": "https://www.fis-ski.com"})
    info.update({"url": u, "saved_as": fname})
    if body and info["status"] == 200:
        with open("data/" + fname, "wb") as f:
            f.write(body)
    report.append(info)
    print(fname, "->", info["status"])

with open("data/test-report2.json", "w", encoding="utf-8") as f:
    json.dump(report, f, ensure_ascii=False, indent=1)
  
