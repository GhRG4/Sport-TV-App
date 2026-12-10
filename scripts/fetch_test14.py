import json, os, re, time, urllib.request, urllib.error

H = {
    "User-Agent": "Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Mobile Safari/537.36",
    "Accept": "text/html,application/xml,application/rss+xml,*/*",
    "Accept-Language": "de-DE,de;q=0.9",
    "Accept-Encoding": "identity",
}
S = "https://www.sportschau.de"
TESTS = [
    ("ss-wintersport", S + "/wintersport"),
    ("ss-biathlon", S + "/wintersport/biathlon"),
    ("ss-alpin", S + "/wintersport/ski-alpin"),
    ("ss-rss-wintersport", S + "/wintersport/index~rss2.xml"),
    ("ss-rss-biathlon", S + "/wintersport/biathlon/index~rss2.xml"),
    ("ss-rss-alpin", S + "/wintersport/ski-alpin/index~rss2.xml"),
    ("ss-rss-start", S + "/index~rss2.xml"),
    ("sport1-biathlon", "https://www.sport1.de/news/wintersport/biathlon"),
    ("sport1-alpin", "https://www.sport1.de/news/wintersport/ski-alpin"),
    ("zdfheute-winter", "https://www.zdfheute.de/sport/wintersport"),
]
os.makedirs("data", exist_ok=True)
report = []
for name, url in TESTS:
    info = {"name": name, "url": url}
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=H), timeout=40) as r:
            body = r.read()
            txt = body.decode("utf-8", "replace")
            info.update({"status": r.status, "bytes": len(body), "type": r.headers.get("Content-Type"),
                         "rss_items": len(re.findall(r"<item[ >]", txt))})
            with open("data/t14-%s.txt" % name, "wb") as f:
                f.write(body)
    except urllib.error.HTTPError as e:
        info.update({"status": e.code, "error": str(e)})
    except Exception as e:
        info.update({"status": None, "error": str(e)})
    report.append(info)
    print(name, "->", info.get("status"), info.get("bytes"), info.get("rss_items"))
    time.sleep(1)
with open("data/test-report14.json", "w", encoding="utf-8") as f:
    json.dump(report, f, ensure_ascii=False, indent=1)
  
