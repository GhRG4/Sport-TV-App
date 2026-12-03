import json, os, re, time, urllib.request, urllib.error

UA = {"User-Agent": "Mozilla/5.0 (compatible; sportapp-test)"}
IBU = "https://biathlonresults.com/modules/sportapi/api/"
TESTS = [
    ("IBU Saisons", IBU + "Seasons"),
    ("IBU Events 2026/27 (Weltcup)", IBU + "Events?SeasonId=2627&Level=1"),
    ("IBU Events 2025/26 (Weltcup)", IBU + "Events?SeasonId=2526&Level=1"),
    ("FIS Kalenderseite Alpin", "https://www.fis-ski.com/DB/alpine-skiing/calendar-results.html"),
    ("FIS Kalender-PDF Herren (Stichprobe)", "https://assets.fis-ski.com/f/252177/x/dbc6f072ae/2627men_13-01-2026.pdf"),
]

def get(url):
    t = time.time()
    try:
        req = urllib.request.Request(url, headers=UA)
        with urllib.request.urlopen(req, timeout=30) as r:
            body = r.read()
            return {"ok": True, "status": r.status, "bytes": len(body),
                    "type": r.headers.get("Content-Type"),
                    "cors_header": r.headers.get("Access-Control-Allow-Origin"),
                    "ms": int((time.time() - t) * 1000)}, body
    except urllib.error.HTTPError as e:
        return {"ok": False, "status": e.code, "error": str(e)}, b""
    except Exception as e:
        return {"ok": False, "error": str(e)}, b""

report = []
for name, url in TESTS:
    info, body = get(url)
    info["name"], info["url"] = name, url
    text = body.decode("utf-8", "replace") if body else ""
    if info.get("type") and "pdf" not in info["type"]:
        info["sample"] = text[:400]
    if "Kalenderseite" in name and text:
        links = set(re.findall(r'(?:webcal|https?)://[^"\'\s<>]*(?:\.ics|calendar)[^"\'\s<>]*', text))
        info["ics_links_found"] = sorted(links)[:15]
    if "IBU Events" in name and body:
        try:
            j = json.loads(text)
            info["events_count"] = len(j) if isinstance(j, list) else None
            if isinstance(j, list) and j:
                info["first_event_keys"] = list(j[0].keys())
        except Exception as e:
            info["json_error"] = str(e)
    report.append(info)
    print(name, "->", info.get("status"), info.get("error", ""))

os.makedirs("data", exist_ok=True)
with open("data/test-report.json", "w", encoding="utf-8") as f:
    json.dump(report, f, ensure_ascii=False, indent=1)
