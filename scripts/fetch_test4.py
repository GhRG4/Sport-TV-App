import json, os, re, time, urllib.request, urllib.error

H = {
    "User-Agent": "Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Mobile Safari/537.36",
    "Accept": "*/*",
    "Accept-Language": "de-DE,de;q=0.9,en;q=0.8",
}
BW = "https://www.biathlonworld.com"
FIS = "https://www.fis-ski.com/DB"
os.makedirs("data", exist_ok=True)
report = []

def fetch(fname, url):
    info = {"file": fname, "url": url}
    body = b""
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=H), timeout=40) as r:
            body = r.read()
            info.update({"status": r.status, "bytes": len(body)})
            with open("data/" + fname, "wb") as f:
                f.write(body)
    except urllib.error.HTTPError as e:
        info.update({"status": e.code, "error": str(e)})
    except Exception as e:
        info.update({"status": None, "error": str(e)})
    report.append(info)
    print(fname, "->", info.get("status"))
    return body

# Biathlon: Event-Auswahl und Rennseiten
fetch("bw-cal-event3.html", BW + "/calendar?CupLevel=1&EventId=BT2627SWRLCP03")
fetch("bw-cal-event3b.html", BW + "/calendar?EventId=BT2627SWRLCP03")
fetch("bw-race-2627.html", BW + "/competitions/world-cup/events/x/bt2627swrlcp02/race/x/bt2627swrlcp02swsp")
fetch("bw-race-2526.html", BW + "/competitions/world-cup/events/x/bt2526swrlcp01/race/x/bt2526swrlcp01smsp")
fetch("bw-cal-2526.html", BW + "/calendar?CupLevel=1&SeasonId=2526")

# Alpin: Vorjahr-Feed holen, erstes Rennen suchen, Ergebnisseite laden
ics = fetch("fis-ics-2026.ics", FIS + "/services/public/icalendar-feed-fis-events.html?seasoncode=2026&sectorcode=AL&categorycode=WC")
ids = re.findall(r"raceid=(\d+)", ics.decode("utf-8", "replace"))
if ids:
    rid = ids[0]
    fetch("fis-results-sample.html", FIS + "/general/results.html?sectorcode=AL&raceid=%s&seasoncode=2026" % rid)

with open("data/test-report4.json", "w", encoding="utf-8") as f:
    json.dump(report, f, ensure_ascii=False, indent=1)
  
