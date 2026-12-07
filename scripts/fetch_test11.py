import json, os, re, time, urllib.request, urllib.error

IBU = "https://bw.biathlonresults.com/modules/sportapi/api/"
FIS = "https://www.fis-ski.com/DB/general/athlete-biography.html"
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
ID = "BTGER21606199601"
TESTS = [
    ("ibu-AthletBio", IBU + "AthletBio?IBUId=" + ID, H_IBU),
    ("ibu-CISBIOC", IBU + "CISBIOC?IBUId=" + ID, H_IBU),
    ("ibu-CISBIOS", IBU + "CISBIOS?IBUId=" + ID, H_IBU),
    ("ibu-Athletes", IBU + "Athletes?FamilyName=Hettich&GivenName=", H_IBU),
    ("ibu-AthleteResults", IBU + "AthleteResults?IBUId=" + ID, H_IBU),
    ("ibu-Results-athlete", IBU + "Results?IBUId=" + ID, H_IBU),
    ("fis-bio-269077", FIS + "?sectorcode=AL&competitorid=269077", H_FIS),
    ("fis-bio-269077-cups", FIS + "?sectorcode=AL&competitorid=269077&type=cups&cupcode=WC", H_FIS),
    ("fis-bio-221779", FIS + "?sectorcode=AL&competitorid=221779", H_FIS),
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
            with open("data/t11-%s.%s" % (name, ext), "wb") as f:
                f.write(body)
            if name.startswith("fis"):
                txt = body.decode("utf-8", "replace").replace("\\n", "\n")
                links = sorted(set(re.findall(r'athlete-biography\.html\?[^"\'\s<>]+', txt)))
                info["links"] = [l for l in links if "competitorid=" in l][:12]
    except urllib.error.HTTPError as e:
        info.update({"status": e.code, "error": str(e)})
    except Exception as e:
        info.update({"status": None, "error": str(e)})
    report.append(info)
    print(name, "->", info.get("status"))
    time.sleep(1)
with open("data/test-report11.json", "w", encoding="utf-8") as f:
    json.dump(report, f, ensure_ascii=False, indent=1)
  
