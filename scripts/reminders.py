"""Erinnerungen: Der Server plant die ntfy-Nachrichten (Browser duerfen dort nicht mehr senden)."""
import json
import os
import re
import urllib.error
import urllib.request
from datetime import datetime, timezone, timedelta

try:
    from zoneinfo import ZoneInfo
    BERLIN = ZoneInfo("Europe/Berlin")
except Exception:
    BERLIN = timezone(timedelta(hours=1))

NTFY = "https://ntfy.sh/"
APP_URL = "https://ghrg4.github.io/Sport-TV-App/"
DISC_DE = {"SL": "Slalom", "GS": "Riesenslalom", "SG": "Super-G", "DH": "Abfahrt", "AC": "Kombination",
           "PAR": "Parallel", "PGS": "Parallel-RS", "PSL": "Parallel-Slalom", "TE": "Teamevent"}
GEN_DE = {"M": "Herren", "W": "Damen", "X": "Mixed"}
MAX_PER_RUN = 40


def disc_name(r):
    return DISC_DE.get(r.get("discipline"), r.get("discipline")) if r["sport"] == "alpine" else r.get("discipline")


def race_title(r):
    t = disc_name(r) or "Rennen"
    if r["sport"] == "biathlon" and "staffel" not in t.lower():
        m = re.search(r"(\d+x)?\d+(?:\.\d+)?\s?km", r.get("disciplineName") or "", re.I)
        if m:
            t += " " + m.group(0).replace(".", ",").replace("km", " km").replace("  ", " ")
    return t


def http(method, url, data=None, headers=None):
    h = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) Chrome/124.0 Safari/537.36"}
    h.update(headers or {})
    req = urllib.request.Request(url, data=data, method=method, headers=h)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")[:300]


def publish(topic, title, message, delay_s):
    body = {"topic": topic, "title": title, "message": message, "click": APP_URL}
    if delay_s:
        body["delay"] = "%ds" % delay_s
    st, txt = http("POST", NTFY, json.dumps(body).encode(), {"Content-Type": "application/json"})
    if st != 200:
        raise RuntimeError("ntfy %s: %s" % (st, txt[:120]))
    return json.loads(txt)["id"]


def delete(topic, msg_id):
    http("DELETE", NTFY + topic + "/" + msg_id)


def apply_bells_env(save):
    """Glocken-Stand aus der App (Workflow-Eingabe) in data/bells.json ablegen."""
    raw = (os.environ.get("BELLS_JSON") or "").strip()
    if not raw:
        return False
    try:
        d = json.loads(raw)
    except ValueError:
        print("BELLS_JSON ungueltig")
        return False
    clean = {"on": bool(d.get("on", True)), "min": int(d.get("min", 15)) if int(d.get("min", 15)) in (5, 15, 30) else 15,
             "favs": [str(x) for x in d.get("favs", [])][:500], "off": [str(x) for x in d.get("off", [])][:500],
             "rules": [{"sport": str(q.get("sport", "")), "gender": str(q.get("gender", "")), "disc": str(q.get("disc", ""))}
                       for q in d.get("rules", [])][:50]}
    save("bells.json", clean)
    return True


def wanted(r, st):
    if r.get("status") in ("cancelled", "removed", "finished", "postponed"):
        return False
    rid = r["id"]
    if rid in st.get("favs", []):
        return True
    if rid in st.get("off", []):
        return False
    for q in st.get("rules", []):
        if q.get("sport") and q["sport"] != r["sport"]:
            continue
        if q.get("gender") and q["gender"] != r.get("gender"):
            continue
        if q.get("disc") and q["disc"] != disc_name(r):
            continue
        return True
    return False


def races(load):
    out = {}
    for key, sport in (("alpine.json", "alpine"), ("biathlon.json", "biathlon")):
        for r in (load(key) or {}).get("races", []):
            if not r.get("start"):
                continue
            d = dict(r)
            d["sport"] = sport
            d["_t"] = datetime.strptime(r["start"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
            out[r["id"]] = d
    return out


def sync(now, load, save, topic, test=False, pub=publish, dele=delete):
    """Glocken mit geplanten ntfy-Nachrichten abgleichen. Gibt eine kurze Zusammenfassung zurueck."""
    prev = load("ntfy-sched.json") or {}
    items = dict(prev.get("items", {}))
    info = {"items": items, "error": None, "test": prev.get("test")}
    if test:
        try:
            if not topic:
                raise RuntimeError("Secret NTFY_TOPIC fehlt")
            pub(topic, "Test Wintersport-App", "Erinnerungen vom Server funktionieren.", 0)
            info["test"] = {"at": now.strftime("%Y-%m-%dT%H:%M:%SZ"), "ok": True}
        except Exception as e:
            info["test"] = {"at": now.strftime("%Y-%m-%dT%H:%M:%SZ"), "ok": False, "error": str(e)[:160]}
    st = load("bells.json") or {}
    if not topic:
        info["error"] = "Secret NTFY_TOPIC fehlt im Repository"
        save("ntfy-sched.json", info)
        return "kein Thema"
    mins = int(st.get("min", 15))
    rs = races(load)
    now_ts = now.timestamp()
    deleted = added = 0
    try:
        for rid, e in list(items.items()):
            r = rs.get(rid)
            if e["fireAt"] < now_ts:
                del items[rid]
                continue
            keep = st.get("on", True) and r and wanted(r, st) and e.get("start") == r["start"] and e.get("min") == mins
            if not keep:
                dele(topic, e["msg"])
                del items[rid]
                deleted += 1
        if st.get("on", True):
            for r in sorted(rs.values(), key=lambda x: x["_t"]):
                if added >= MAX_PER_RUN:
                    break
                if r["id"] in items or not wanted(r, st):
                    continue
                fire = r["_t"].timestamp() - mins * 60
                delay = int(fire - now_ts)
                if delay < 20 or delay > 3 * 86400 - 900:
                    continue
                gen = " \u00b7 " + GEN_DE[r["gender"]] if r.get("gender") in GEN_DE else ""
                t = ("\u26f7\ufe0f " if r["sport"] == "alpine" else "\U0001f3af ") + "In %d Min.: %s%s" % (mins, race_title(r), gen)
                loc = r["_t"].astimezone(BERLIN).strftime("%H:%M")
                msg = " \u00b7 ".join(x for x in (r.get("place"), loc + " Uhr") if x)
                mid = pub(topic, t, msg, delay)
                items[r["id"]] = {"msg": mid, "start": r["start"], "min": mins, "fireAt": fire}
                added += 1
    except Exception as e:
        info["error"] = str(e)[:200]
        print("Erinnerungen Fehler:", e)
    save("ntfy-sched.json", info)
    return "%d geplant, %d geloescht, %d insgesamt%s" % (added, deleted, len(items), " (Fehler)" if info["error"] else "")
