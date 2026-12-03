import json, os, time, urllib.request, urllib.error

H = {
    "User-Agent": "Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Mobile Safari/537.36",
    "Accept": "*/*",
    "Accept-Language": "de-DE,de;q=0.9,en;q=0.8",
}
FIS = "https://www.fis-ski.com/DB/services/public/icalendar-feed-fis-events.html"
TESTS = [
    ("fis-ics-wc.ics", FIS + "?seasoncode=2027&sectorcode=AL&categorycode=WC"),
    ("fis-ics-event.ics", FIS + "?seasoncode=2027&sectorcode=AL&eventid=62771"),
    ("fis-event-details.html", "https://www.fis-ski.com/DB/general/event-details.html?sectorcode=AL&eventid=62771&seasoncode=2027"),
    ("bw-calendar.html", "https://www.biathlonworld.com/calendar?CupLevel=1"),
    ("snow-biathlon.html", "https://www.snow-online.com/skimag/ibu-world-cup-biathlon-schedule-dates-and-venues.htm"),
]

os.makedirs("data", exist_ok=True)
report = []
for fname, url in TESTS:
    t = time.time()
    info = {"file": fname, "url": url}
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=H), timeout=40) as r:
            body = r.read()
            info.update({"status": r.status, "bytes": len(body), "type": r.headers.get("Content-Type"),
                         "ms": int((time.time() - t) * 1000)})
            with open("data/" + fname, "wb") as f:
                f.write(body)
    except urllib.error.HTTPError as e:
        info.update({"status": e.code, "error": str(e)})
    except Exception as e:
        info.update({"status": None, "error": str(e)})
    report.append(info)
    print(fname, "->", info.get("status"))

with open("data/test-report3.json", "w", encoding="utf-8") as f:
    json.dump(report, f, ensure_ascii=False, indent=1)
  
