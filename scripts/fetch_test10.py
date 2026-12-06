import json, os, re, time, urllib.request, urllib.error

IBU = "https://bw.biathlonresults.com/modules/sportapi/api/"
FIS = "https://www.fis-ski.com/DB/alpine-skiing/cup-standings.html"
H_IBU = {
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
    "Accept": "application/json, text/plain, */*",
    "Accept-Encoding": "identity",
    "Origin": "https://www.biathlonworld.com",
    "Referer": "https://www.biathlonworld.com/",
}
H_FIS = {
    "User-Agent": "Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Mobile Safari/537.36",
    "Accept": "text/html,*/*",
    "Accept-Language": "en;q=0.9",
    "Accept-Encoding": "identity",
}
BASE = "?sectorcode=AL&seasoncode=2027&cupcode=WC"
TESTS = [
    ("ibu-cups", IBU + "Cups?SeasonId=2627", H_IBU),
    ("ibu-sprint-w", IBU + "CupResults?CupId=BT2627SWRLCP__SWSP", H_IBU),
    ("ibu-pursuit-m", IBU + "CupResults?CupId=BT2627SWRLCP__SMPU", H_IBU),
    ("ibu-nations", IBU + "CupResults?CupId=BT2627SWRLCP__SWNC", H_IBU),
    ("ibu-nations-total", IBU + "CupResults?CupId=BT2627SWRLCP__NTSO", H_IBU),
    ("fis-default", FIS, H_FIS),
    ("fis-all-w", FIS + BASE + "&disciplinecode=ALL&gendercode=W&position=1-100", H_FIS),
    ("fis-all-m", FIS + BASE + "&disciplinecode=ALL&gendercode=M&position=1-100", H_FIS),
    ("fis-gs-w", FIS + BASE + "&disciplinecode=GS&gendercode=W&position=1-100", H_FIS),
]
os.makedirs("data", exist_ok=True)
report = []
for name, url, hdr in TESTS:
    t = time.time()
    info = {"name": name, "url": url}
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=hdr), timeout=40) as r:
            body = r.read()
            info.update({"status": r.status, "bytes": len(body), "ms": int((time.time() - t) * 1000)})
            ext = "json" if name.startswith("ibu") else "html"
            with open("data/t10-%s.%s" % (name, ext), "wb") as f:
                f.write(body)
            if name == "fis-default":
                txt = body.decode("utf-8", "replace")
                links = sorted(set(re.findall(r'cup-standings\.html\?[^"\'\s<>]+', txt)))
                info["links"] = links[:40]
    except urllib.error.HTTPError as e:
        info.update({"status": e.code, "error": str(e)})
    except Exception as e:
        info.update({"status": None, "error": str(e)})
    report.append(info)
    print(name, "->", info.get("status"))
    time.sleep(1)
with open("data/test-report10.json", "w", encoding="utf-8") as f:
    json.dump(report, f, ensure_ascii=False, indent=1)
  
