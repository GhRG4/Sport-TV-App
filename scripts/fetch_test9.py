import json, os, time, urllib.request, urllib.error

BASE = "https://bw.biathlonresults.com/modules/sportapi/api/"
HDR = {
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
    "Accept": "application/json, text/plain, */*",
    "Origin": "https://www.biathlonworld.com",
    "Referer": "https://www.biathlonworld.com/",
}
RACES = ["BT2627SWRLCP01MXRL", "BT2627SWRLCP02SWRL", "BT2627SWRLCP01MXSR"]
os.makedirs("data", exist_ok=True)
report = []
for rid in RACES:
    url = BASE + "Results?RaceId=%s&Language=EN" % rid
    info = {"race": rid, "url": url}
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=HDR), timeout=40) as r:
            body = r.read()
            info.update({"status": r.status, "bytes": len(body)})
            with open("data/bw9-%s.json" % rid, "wb") as f:
                f.write(body)
    except urllib.error.HTTPError as e:
        info.update({"status": e.code, "error": str(e)})
    except Exception as e:
        info.update({"status": None, "error": str(e)})
    report.append(info)
    print(rid, "->", info.get("status"))
    time.sleep(1)
with open("data/test-report9.json", "w", encoding="utf-8") as f:
    json.dump(report, f, ensure_ascii=False, indent=1)
  
