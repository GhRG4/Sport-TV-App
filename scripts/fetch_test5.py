import json, os, time, urllib.request, urllib.error

H = {
    "User-Agent": "Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Mobile Safari/537.36",
    "Accept": "*/*",
    "Accept-Language": "de-DE,de;q=0.9,en;q=0.8",
}
BW = "https://www.biathlonworld.com"
FIS = "https://www.fis-ski.com/DB"
TESTS = [
    ("fis-results-131577.html", FIS + "/general/results.html?sectorcode=AL&raceid=131577&seasoncode=2027"),
    ("fis-results-131578.html", FIS + "/general/results.html?sectorcode=AL&raceid=131578&seasoncode=2027"),
    ("bw-next-event1.json", BW + "/_next/data/build/calendar.json?CupLevel=1&EventId=BT2627SWRLCP01"),
    ("bw-next-event3.json", BW + "/_next/data/build/calendar.json?CupLevel=1&EventId=BT2627SWRLCP03"),
    ("bresults-home.html", "https://www.biathlonresults.com/"),
]

os.makedirs("data", exist_ok=True)
report = []
for fname, url in TESTS:
    info = {"file": fname, "url": url}
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=H), timeout=40) as r:
            body = r.read()
            info.update({"status": r.status, "bytes": len(body), "type": r.headers.get("Content-Type")})
            with open("data/" + fname, "wb") as f:
                f.write(body)
    except urllib.error.HTTPError as e:
        info.update({"status": e.code, "error": str(e)})
    except Exception as e:
        info.update({"status": None, "error": str(e)})
    report.append(info)
    print(fname, "->", info.get("status"))

with open("data/test-report5.json", "w", encoding="utf-8") as f:
    json.dump(report, f, ensure_ascii=False, indent=1)
  
