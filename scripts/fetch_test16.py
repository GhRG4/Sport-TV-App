import json, os, secrets, time, urllib.request, urllib.error

UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
ORIGIN = "https://ghrg4.github.io"
topic = "probe-" + secrets.token_hex(6)
base = "https://ntfy.sh/" + topic


def call(label, method, url, headers=None, data=None):
    h = {"User-Agent": UA}
    h.update(headers or {})
    req = urllib.request.Request(url, data=data, method=method, headers=h)
    info = {"label": label}
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            body = r.read().decode("utf-8", "replace")
            info.update({"status": r.status, "cors": r.headers.get("Access-Control-Allow-Origin"),
                         "allow": r.headers.get("Access-Control-Allow-Headers"), "body": body[:160]})
    except urllib.error.HTTPError as e:
        info.update({"status": e.code, "cors": e.headers.get("Access-Control-Allow-Origin"),
                     "body": e.read().decode("utf-8", "replace")[:200]})
    except Exception as e:
        info.update({"status": None, "error": str(e)})
    print(info)
    return info


rep = []
rep.append(call("1 ohne Absender", "POST", base + "?title=T1", data=b"ohne Origin"))
rep.append(call("2 mit Absender github.io", "POST", base + "?title=T2", {"Origin": ORIGIN}, b"mit Origin"))
rep.append(call("3 Vorabanfrage (OPTIONS) mit Absender", "OPTIONS", base,
                {"Origin": ORIGIN, "Access-Control-Request-Method": "POST",
                 "Access-Control-Request-Headers": "content-type"}))
rep.append(call("4 JSON-POST mit Absender", "POST", "https://ntfy.sh/",
                {"Origin": ORIGIN, "Content-Type": "application/json"},
                json.dumps({"topic": topic, "message": "json mit Origin"}).encode()))
rep.append(call("5 Gesundheit mit Absender", "GET", "https://ntfy.sh/v1/health", {"Origin": ORIGIN}))
time.sleep(2)
rep.append(call("6 Nachrichten im Thema", "GET", base + "/json?poll=1&since=all"))
os.makedirs("data", exist_ok=True)
with open("data/test-report16.json", "w", encoding="utf-8") as f:
    json.dump(rep, f, ensure_ascii=False, indent=1)
