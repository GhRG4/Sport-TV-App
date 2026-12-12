"""Berichte (Sportschau) und Uebertragung (ZDF, ARD) zu den Rennen."""
import email.utils
import html as _html
import re
from datetime import datetime, timezone, timedelta

try:
    from zoneinfo import ZoneInfo
    BERLIN = ZoneInfo("Europe/Berlin")
except Exception:
    BERLIN = timezone(timedelta(hours=1))

SS = "https://www.sportschau.de"
FEEDS = [SS + "/wintersport/biathlon/index~rss2.xml", SS + "/wintersport/ski-alpin/index~rss2.xml",
         SS + "/wintersport/index~rss2.xml"]
ZDF_HUBS = ["https://www.zdfheute.de/sport/wintersport",
            "https://www.zdf.de/video/livestreams/wintersport-biathlon-ski-alpin-skispringen-liveticker-ergebnisse-zeitplan-livestream-100"]
MONTHS = {"januar": 1, "februar": 2, "maerz": 3, "april": 4, "mai": 5, "juni": 6, "juli": 7, "august": 8,
          "september": 9, "oktober": 10, "november": 11, "dezember": 12}
WEEKDAYS = ["montag", "dienstag", "mittwoch", "donnerstag", "freitag", "samstag", "sonntag"]
DISC = {"biathlon": {"Sprint": "sprint", "Verfolgung": "verfolgung", "Einzel": "einzel", "Massenstart": "massenstart",
                     "Staffel": "staffel", "Single-Mixed-Staffel": "staffel"},
        "alpine": {"GS": "riesenslalom", "SL": "slalom", "SG": "super g", "DH": "abfahrt", "AC": "kombination"}}
W_WORDS = ("frauen", "damen", "biathletinnen", "biathletin")
M_WORDS = ("maenner", "herren", "biathleten")


def norm(s):
    s = _html.unescape(str(s or "")).lower()
    for a, b in (("\u00e4", "ae"), ("\u00f6", "oe"), ("\u00fc", "ue"), ("\u00df", "ss")):
        s = s.replace(a, b)
    return " " + re.sub(r"[^a-z0-9]+", " ", s).strip() + " "


def has(blob, w):
    return (" " + w + " ") in blob


def score(race, blob):
    """Passt der Text zum Rennen? Punktzahl oder None (Widerspruch)."""
    sport = race["sport"]
    g = race.get("gender")
    hw = any(has(blob, w) for w in W_WORDS)
    hm = any(has(blob, w) for w in M_WORDS)
    s = 0
    if g == "W":
        if hm and not hw:
            return None
        s += 2 if hw else 0
    elif g == "M":
        if hw and not hm:
            return None
        s += 2 if hm else 0
    own = DISC[sport].get(race.get("discipline"))
    if own is None:
        return None
    others = [w for w in set(DISC[sport].values()) if w != own]
    if has(blob, own):
        s += 3
    elif any(has(blob, w) for w in others):
        return None
    if sport == "biathlon" and own == "staffel":
        if race.get("discipline") == "Single-Mixed-Staffel":
            if not has(blob, "single"):
                return None
        elif g == "X":
            if has(blob, "single") or not has(blob, "mixed"):
                return None
        elif has(blob, "mixed"):
            return None
    pl = " ".join(norm(race.get("place")).split()[:2])
    if pl and has(blob, pl):
        s += 2
    return s


def races_from(load):
    out = []
    for key, sport in (("alpine.json", "alpine"), ("biathlon.json", "biathlon")):
        for r in (load(key) or {}).get("races", []):
            if not r.get("start") or r.get("status") in ("cancelled", "removed", "postponed"):
                continue
            d = dict(r)
            d["sport"] = sport
            d["_t"] = datetime.strptime(r["start"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
            out.append(d)
    return out


def parse_feed(xml):
    items = []
    for it in re.findall(r"<item>(.*?)</item>", xml, re.S):
        def g(tag):
            m = re.search(r"<%s[^>]*>(.*?)</%s>" % (tag, tag), it, re.S)
            return re.sub(r"<!\[CDATA\[|\]\]>", "", m.group(1)).strip() if m else ""
        try:
            dt = email.utils.parsedate_to_datetime(g("pubDate")).astimezone(timezone.utc)
        except Exception:
            continue
        title = _html.unescape(g("title"))
        if "template" in title.lower():
            slug = g("link").split("/")[-1].split(",")[0]
            title = slug.replace("-", " ").strip().capitalize()
        items.append({"title": title, "link": g("link"), "desc": _html.unescape(g("description")), "dt": dt})
    return items


def kind_of(item):
    t, l = norm(item["title"]), item["link"].lower()
    if "livestream" in l:
        return None if "wintersport-im-ersten" in l else "live"
    if "zusammenfassung" in t:
        return "summary"
    if " re live " in t or " relive " in t:
        return "relive"
    if " stimmen " in t:
        return "voices"
    if any(w in t for w in (" analyse ", " siegerehrung ", " interview ")) or "/video/" in l or "interview" in l:
        return None
    return "report"


def match_reports(races, items, now):
    out = {}
    for r in races:
        if r["_t"] > now:
            continue
        best = {}
        for it in items:
            k = kind_of(it)
            if k in (None, "live"):
                continue
            if not (r["_t"] - timedelta(hours=2) <= it["dt"] <= r["_t"] + timedelta(hours=30)):
                continue
            blob = norm(it["title"] + " " + it["link"].split("/")[-1])
            if r["sport"] == "alpine" and "/biathlon/" in it["link"].lower():
                continue
            if r["sport"] == "biathlon" and "/ski-alpin/" in it["link"].lower():
                continue
            sc = score(r, blob)
            if sc is None or sc < 5:
                continue
            cur = best.get(k)
            if cur is None or (sc, -it["dt"].timestamp()) > cur[0]:
                best[k] = ((sc, -it["dt"].timestamp()), it)
        if best:
            out[r["id"]] = {k: {"t": v[1]["title"][:140], "u": v[1]["link"]} for k, v in best.items()}
    return out


def match_ard(races, items, now):
    out = {}
    for r in races:
        if not (now - timedelta(hours=3) < r["_t"] < now + timedelta(days=8)):
            continue
        wd = WEEKDAYS[r["_t"].astimezone(BERLIN).weekday()]
        for it in items:
            if kind_of(it) != "live" or ("-" + wd + "-") not in it["link"].lower():
                continue
            if not (r["_t"] - timedelta(days=14) <= it["dt"] <= r["_t"]):
                continue
            blob = norm(it["title"] + " " + it["desc"])
            sc = score(r, blob)
            if sc is None or sc < 5:
                continue
            out.setdefault(r["id"], []).append({"ch": "ARD", "t": None, "u": it["link"], "title": it["title"][:100]})
    return out


def slug_date(slug, now):
    m = re.search(r"(\d{1,2})-(%s)(?:-(\d{4}))?" % "|".join(MONTHS), norm(slug).strip().replace(" ", "-"))
    if not m:
        return None
    day, mon = int(m.group(1)), MONTHS[m.group(2)]
    years = [int(m.group(3))] if m.group(3) else [now.year - 1, now.year, now.year + 1]
    for y in years:
        try:
            d = datetime(y, mon, day, tzinfo=BERLIN).date()
        except ValueError:
            continue
        if now.date() - timedelta(days=60) <= d <= now.date() + timedelta(days=300):
            return d
    return None


def zdf_items(page, url, date):
    """Eintraege 'ca. HH:MM Uhr | Sportart | Disziplin | Uebertragung aus | Ort' einer ZDF-Seite."""
    page = re.sub(r"<(script|style)[^>]*>.*?</\1>", "", page.replace("\\n", "\n"), flags=re.S)
    toks = [_html.unescape(x.strip()) for x in re.sub(r"<[^>]+>", "|", page).split("|")]
    toks = [x for x in toks if x and x != "\xa0"]
    out = []
    for i, x in enumerate(toks):
        m = re.match(r"ca\. ?(\d{1,2})[:.](\d{2}) Uhr", x)
        if m and i + 4 < len(toks) and toks[i + 3].startswith("\u00dcbertragung"):
            out.append({"time": "%02d:%02d" % (int(m.group(1)), int(m.group(2))), "sport": toks[i + 1],
                        "disc": toks[i + 2], "place": toks[i + 4], "date": date, "url": url})
    return out


def match_zdf(races, entries, now):
    out = {}
    for r in races:
        if not (now - timedelta(hours=3) < r["_t"] < now + timedelta(days=14)):
            continue
        day = r["_t"].astimezone(BERLIN).date()
        for e in entries:
            if e["date"] != day:
                continue
            blob = norm(e["sport"] + " " + e["disc"] + " " + e["place"])
            if r["sport"] == "biathlon" and not has(blob, "biathlon"):
                continue
            if r["sport"] == "alpine" and not (has(blob, "alpiner") or has(blob, "alpin")):
                continue
            sc = score(r, blob)
            if sc is None or sc < 5:
                continue
            title = "%s \u00b7 %s" % (e["sport"], e["disc"])
            cur = out.setdefault(r["id"], [])
            if not any(c["ch"] == "ZDF" for c in cur):
                cur.append({"ch": "ZDF", "t": e["time"], "u": e["url"], "title": title[:100]})
            else:
                c = [c for c in cur if c["ch"] == "ZDF"][0]
                if e["time"] < (c["t"] or "99:99"):
                    c["t"] = e["time"]
    return out


def zdf_collect(fetch, now, limit=10):
    links = []
    for hub in ZDF_HUBS:
        try:
            h = fetch(hub)
        except Exception as e:
            print("ZDF-Hub", hub, "Fehler:", e)
            continue
        for l in re.findall(r'href="([^"]*livestream[^"]*)"', h):
            if "wintersport" not in l:
                continue
            if l.startswith("/"):
                l = ("https://www.zdfheute.de" if "zdfheute" in hub else "https://www.zdf.de") + l
            if l not in links:
                links.append(l)
    entries = []
    n = 0
    for l in links:
        d = slug_date(l.split("/")[-1], now)
        if d is None or not (now.date() - timedelta(days=1) <= d <= now.date() + timedelta(days=14)):
            continue
        if n >= limit:
            break
        n += 1
        try:
            page = fetch(l)
        except Exception as e:
            print("ZDF-Seite", l[-60:], "Fehler:", e)
            continue
        entries += zdf_items(page, l, d)
    return entries


def update_media(fetch, load, save, now):
    races = races_from(load)
    items = []
    for f in FEEDS:
        try:
            items += parse_feed(fetch(f))
        except Exception as e:
            print("Feed", f, "Fehler:", e)
    seen, uniq = set(), []
    for it in items:
        if it["link"] not in seen:
            seen.add(it["link"])
            uniq.append(it)
    # Berichte: bestehende Treffer behalten, neue ergaenzen
    old = (load("reports.json") or {}).get("items", {})
    new = match_reports(races, uniq, now)
    for rid, kinds in new.items():
        old.setdefault(rid, {}).update({k: v for k, v in kinds.items()})
    save("reports.json", {"items": old})
    # Uebertragung: nur kommende Rennen neu bestimmen, alte Eintraege behalten
    tv_old = (load("tv.json") or {}).get("items", {})
    tv = {}
    for rid, e in match_ard(races, uniq, now).items():
        tv.setdefault(rid, []).extend(e)
    try:
        for rid, e in match_zdf(races, zdf_collect(fetch, now), now).items():
            tv.setdefault(rid, [])[0:0] = e
    except Exception as e:
        print("ZDF Fehler:", e)
    upcoming = {r["id"] for r in races if now - timedelta(hours=3) < r["_t"] < now + timedelta(days=14)}
    merged = {k: v for k, v in tv_old.items() if k not in upcoming}
    merged.update(tv)
    save("tv.json", {"items": merged})
    return len(new), len(tv)
