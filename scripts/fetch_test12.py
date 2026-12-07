import json, os, re, time, urllib.request, urllib.error

FIS = "https://www.fis-ski.com/DB/general/results.html"
H = {
    "User-Agent": "Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Mobile Safari/537.36",
    "Accept": "text/html,*/*",
    "Accept-Language": "en;q=0.9",
    "Accept-Encoding": "identity",
}
# kommende Rennen: Abfahrt Damen (11.12.), Riesenslalom Herren (12.12.), Slalom Herren (13.12.)
RACES = ["131601", "131706", "131707"]
VARIANTS = [
    ("res", "?sectorcode=AL&raceid=%s&seasoncode=2027"),
    ("start", "?sectorcode=AL&raceid=%s&seasoncode=2027&type=startlist"),
]
os.makedirs("data", exist_ok=True)
report = []
for rid in RACES:
    for key, q in VARIANTS:
        url = FIS + q % rid
        info = {"race": rid, "variant": key, "url": url}
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=H), timeout=40) as r:
                body = r.read()
                info.update({"status": r.status, "bytes": len(body)})
                txt = body.decode("utf-8", "replace").replace("\\n", "\n")
                info["athlete_rows"] = len(re.findall(r'athlete-biography', txt))
                info["has_startlist_word"] = bool(re.search(r"start\s*list", txt, re.I))
                with open("data/t12-%s-%s.html" % (rid, key), "wb") as f:
                    f.write(body)
        except urllib.error.HTTPError as e:
            info.update({"status": e.code, "error": str(e)})
        except Exception as e:
            info.update({"status": None, "error": str(e)})
        report.append(info)
        print(rid, key, "->", info.get("status"), info.get("athlete_rows"))
        time.sleep(1)
with open("data/test-report12.json", "w", encoding="utf-8") as f:
    json.dump(report, f, ensure_ascii=False, indent=1)
  
