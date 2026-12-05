import json, os, re
from playwright.sync_api import sync_playwright

BW = "https://www.biathlonworld.com"
TARGETS = [
    ("cal", BW + "/calendar?CupLevel=1"),
    ("ctrl2021", BW + "/competitions/world-cup/events/bmw-ibu-world-cup-biathlon-oestersund-2021/bt2021swrlcp02/race/men-125-km-pursuit/bt2021swrlcp02smpu"),
    ("w-sprint", BW + "/competitions/world-cup/events/x/bt2627swrlcp01/race/x/bt2627swrlcp01swsp"),
    ("m-sprint", BW + "/competitions/world-cup/events/x/bt2627swrlcp01/race/x/bt2627swrlcp01smsp"),
]
os.makedirs("data", exist_ok=True)
report = []
with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(locale="de-DE", viewport={"width": 1100, "height": 900})
    for key, url in TARGETS:
        pg = ctx.new_page()
        calls = []
        def on_resp(r, calls=calls):
            try:
                if r.request.resource_type in ("xhr", "fetch"):
                    calls.append({"url": r.url[:200], "status": r.status})
            except Exception:
                pass
        pg.on("response", on_resp)
        info = {"key": key, "url": url}
        try:
            pg.goto(url, wait_until="networkidle", timeout=60000)
            pg.wait_for_timeout(3000)
            info["final_url"] = pg.url
            info["title"] = pg.title()
            text = pg.inner_text("body")
            info["text_len"] = len(text)
            info["text_head"] = re.sub(r"\s+", " ", text)[:1500]
            with open("data/bw-render-%s.html" % key, "w", encoding="utf-8") as f:
                f.write(pg.content())
        except Exception as e:
            info["error"] = str(e)[:300]
        info["xhr"] = calls[:40]
        report.append(info)
        print(key, info.get("final_url"), info.get("error", ""), len(calls))
        pg.close()
    b.close()
with open("data/test-report7.json", "w", encoding="utf-8") as f:
    json.dump(report, f, ensure_ascii=False, indent=1)
