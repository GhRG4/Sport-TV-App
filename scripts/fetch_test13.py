import json, os, re, time, urllib.request, urllib.error

H = {
    "User-Agent": "Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Mobile Safari/537.36",
    "Accept": "text/html,application/xml,*/*",
    "Accept-Language": "de-DE,de;q=0.9",
    "Accept-Encoding": "identity",
}
TESTS = [
    ("rss", "https://www.weltski.de/rss/index.rss"),
    ("news-biathlon", "https://www.weltski.de/de/news/sp44/biathlon/to140/"),
    ("news-alpin", "https://www.weltski.de/de/news/sp43/ski-alpin/to138/"),
    ("artikel", "https://www.weltski.de/de/sport-news/sp44//ne17524175/kink-fuenfte-im-sprint---daempfer-fuer-hettich-walz/index.html"),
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
                         "items": len(re.findall(r"<item>", txt)),
                         "article_links": len(set(re.findall(r"sport-news/sp\d+//ne\d+/", txt)))})
            with open("data/t13-%s.html" % name, "wb") as f:
                f.write(body)
    except urllib.error.HTTPError as e:
        info.update({"status": e.code, "error": str(e)})
    except Exception as e:
        info.update({"status": None, "error": str(e)})
    report.append(info)
    print(name, "->", info.get("status"), info.get("items"), info.get("article_links"))
    time.sleep(1)
with open("data/test-report13.json", "w", encoding="utf-8") as f:
    json.dump(report, f, ensure_ascii=False, indent=1)
  
