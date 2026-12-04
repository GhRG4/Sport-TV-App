import json, os, time, urllib.request, urllib.error

H = {
    "User-Agent": "Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Mobile Safari/537.36",
    "Accept": "text/html,application/json,*/*",
    "Accept-Language": "de-DE,de;q=0.9",
}
ZDF = "https://www.zdf.de/video/livestreams/wintersport-biathlon-ski-alpin-skispringen-liveticker-ergebnisse-zeitplan-livestream-100/"
TESTS = [
    ("tv-tvmovie.html", "https://www.tvmovie.de/tv/wintersport-heute"),
    ("tv-zdf-0612.html", ZDF + "live-livestream-wintersport-biathlon-skispringen-6-dezember-2026-100"),
    ("tv-zdf-0412.html", ZDF + "live-livestream-wintersport-4-dezember-2026-biathlon-skispringen-langlauf-nordische-kombination-100"),
    ("tv-zdf-live.html", "https://www.zdfheute.de/sport/wintersport/video/live-livestream-wintersport-biathlon-skispringen-nordische-kombination-100.html"),
    ("tv-joyn.html", "https://ran.joyn.de/sports/wintersport"),
    ("tv-sportschau.html", "https://www.sportschau.de/wintersport"),
    ("tv-sportschau-live.html", "https://www.sportschau.de/live-und-ergebnisse"),
    ("tv-web-wochenende.html", "https://web.de/magazine/sport/wintersport"),
]

os.makedirs("data", exist_ok=True)
report = []
for fname, url in TESTS:
    t = time.time()
    info = {"file": fname, "url": url}
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=H), timeout=40) as r:
            body = r.read()
            info.update({"status": r.status, "bytes": len(body), "ms": int((time.time() - t) * 1000)})
            with open("data/" + fname, "wb") as f:
                f.write(body)
    except urllib.error.HTTPError as e:
        info.update({"status": e.code, "error": str(e)})
    except Exception as e:
        info.update({"status": None, "error": str(e)})
    report.append(info)
    print(fname, "->", info.get("status"))

with open("data/test-report6.json", "w", encoding="utf-8") as f:
    json.dump(report, f, ensure_ascii=False, indent=1)
  
