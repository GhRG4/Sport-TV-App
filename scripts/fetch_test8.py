import json, os, time, urllib.request, urllib.error

BASE = "https://bw.biathlonresults.com/modules/sportapi/api/"
PLAIN = {"User-Agent": "Mozilla/5.0 (compatible; sportapp-test)"}
SITE = {
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
    "Accept": "application/json, text/plain, */*",
    "Origin": "https://www.biathlonworld.com",
    "Referer": "https://www.biathlonworld.com/",
}
TESTS = [
    ("events", "Events?SeasonId=2627&Level=1", SITE),
    ("events-plain", "Events?SeasonId=2627&Level=1", PLAIN),
    ("comp-01", "Competitions?EventId=BT2627SWRLCP01&Language=EN", SITE),
    ("comp-02", "Competitions?EventId=BT2627SWRLCP02&Language=EN", SITE),
    ("res-w-sprint", "Results?RaceId=BT2627SWRLCP01SWSP&Language=EN", SITE),
    ("res-w-sprint-plain", "Results?RaceId=BT2627SWRLCP01SWSP&Language=EN", PLAIN),
    ("res-m-sprint", "Results?RaceId=BT2627SWRLCP01SMSP&Language=EN", SITE),
    ("cup-w", "CupResults?CupId=BT2627SWRLCP__SWTS", SITE),
    ("cup-m", "CupResults?CupId=BT2627SWRLCP__SMTS", SITE),
    ("startlist-w", "StartList?RaceId=BT2627SWRLCP02SWSP&Language=EN", SITE),
]
os.makedirs("data", exist_ok=True)
report = []
for name, path, hdr in TESTS:
    url = BASE + path
    t = time.time()
    info = {"name": name, "url": url}
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=hdr), timeout=40) as r:
            body = r.read()
            info.update({"status": r.status, "bytes": len(body), "ms": int((time.time() - t) * 1000),
                         "cors": r.headers.get("Access-Control-Allow-Origin")})
            with open("data/bw8-%s.json" % name, "wb") as f:
                f.write(body)
    except urllib.error.HTTPError as e:
        info.update({"status": e.code, "error": str(e)})
    except Exception as e:
        info.update({"status": None, "error": str(e)})
    report.append(info)
    print(name, "->", info.get("status"))
with open("data/test-report8.json", "w", encoding="utf-8") as f:
    json.dump(report, f, ensure_ascii=False, indent=1)
  
