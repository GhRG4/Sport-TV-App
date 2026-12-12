#!/usr/bin/env python3
"""Holt Wintersport-Daten (Ski alpin: FIS, Biathlon: biathlonworld.com)
und schreibt data/alpine.json und data/biathlon.json."""
import json, os, re, sys, time, urllib.request, urllib.error
import gzip
import media
import standings
import profiles
from datetime import datetime, timezone, timedelta

UA = {
    "User-Agent": "Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Mobile Safari/537.36",
    "Accept": "*/*",
    "Accept-Language": "en;q=0.9",
    "Accept-Encoding": "identity",
}
FIS = "https://www.fis-ski.com/DB"
BW = "https://www.biathlonworld.com"
DATA = "data"
MAX_RESULT_FETCHES = 20
RESULT_FMT = 3


def fetch(url, tries=3):
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=40) as r:
                raw = r.read()
                if raw[:2] == b"\x1f\x8b":
                    raw = gzip.decompress(raw)
                return raw.decode("utf-8", "replace")
        except Exception as e:
            last = e
            time.sleep(2 * (i + 1))
    raise RuntimeError("Abruf fehlgeschlagen: %s (%s)" % (url, last))


def now_utc():
    return datetime.now(timezone.utc)


def iso(dt):
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def load(name):
    try:
        with open(os.path.join(DATA, name), encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def save_if_changed(name, payload):
    """Schreibt nur bei inhaltlicher Änderung (Zeitstempel zählt nicht)."""
    old = load(name)
    if old:
        a = {k: v for k, v in old.items() if k != "updated"}
        if a == payload:
            print(name, "unverändert")
            return False
    out = dict(payload)
    out["updated"] = iso(now_utc())
    os.makedirs(DATA, exist_ok=True)
    with open(os.path.join(DATA, name), "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
    print(name, "geschrieben")
    return True


# ---------------------------------------------------------------- Ski alpin
DISC = {"Slalom": "SL", "Giant Slalom": "GS", "Super G": "SG", "Downhill": "DH",
        "Alpine Combined": "AC", "Parallel": "PAR", "Parallel Giant Slalom": "PGS",
        "Parallel Slalom": "PSL", "Team Event": "TE"}


def season_code(now):
    return now.year + 1 if now.month >= 7 else now.year


def parse_ics(text):
    text = text.replace("\r\n ", "").replace("\n ", "").replace("\r\n", "\n")
    races = []
    for block in text.split("BEGIN:VEVENT")[1:]:
        block = block.split("END:VEVENT")[0]
        def g(key):
            m = re.search(r"^%s[^:\n]*:(.*)$" % key, block, re.M)
            return m.group(1).strip() if m else ""
        uid = g("UID")
        m = re.match(r"AL(\d+)", uid)
        if not m:
            continue
        rid = m.group(1)
        ds = g("DTSTART")
        try:
            start = datetime.strptime(ds, "%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc)
        except ValueError:
            continue
        desc = g("DESCRIPTION").replace("\\n", "\n").replace("\\,", ",")
        head = desc.split("Category:")[0].strip()
        status = "scheduled"
        low = head.lower()
        if "cancel" in low:
            status = "cancelled"
        elif "postpone" in low:
            status = "postponed"
        elif "reschedul" in low or "moved" in low:
            status = "changed"
        gm = re.search(r"Gender:\s*(Men|Women)", desc)
        gender = {"Men": "M", "Women": "W"}.get(gm.group(1)) if gm else None
        em = re.search(r"Event:\s*([^\n\\]+)", desc)
        disc_long = em.group(1).strip() if em else ""
        sm = re.match(r"(.*?)\s*\(([A-Z]{3})\)", g("SUMMARY"))
        place = sm.group(1).strip() if sm else g("LOCATION")
        country = sm.group(2) if sm else ""
        runs = re.findall(r"Run (\d) loc:\s*(\d{1,2}:\d{2})", desc)
        races.append({
            "id": "AL" + rid, "raceId": rid, "sport": "alpine", "gender": gender,
            "discipline": DISC.get(disc_long, disc_long), "disciplineName": disc_long,
            "place": place, "country": country, "start": iso(start),
            "localRuns": ["%s: %s" % (a, b) for a, b in runs],
            "status": status, "note": head if status != "scheduled" else "",
            "resultsUrl": "%s/general/results.html?sectorcode=AL&raceid=%s" % (FIS, rid),
            "results": None, "tv": None,
        })
    return races


def strip_tags(s):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", s)).strip()


def parse_results(html, top=10, extra_nation="GER"):
    rows = re.findall(r'<a[^>]*class="table-row"[^>]*athlete-biography[^>]*>.*?</a>', html, re.S)
    out = []
    for r in rows:
        divs = re.findall(r'<div class="(?:g-lg|pr-1 g-lg)[^"]*"[^>]*>(.*?)</div>', r, re.S)
        rank_m = re.search(r'justify-right pr-1 bold">\s*(\d+)\s*<', r)
        if not rank_m:
            continue  # nicht klassiert (DNF/DNS/ausgeschieden)
        name_m = re.search(r'athlete-name">\s*(.*?)\s*</div>', r, re.S)
        nat_m = re.search(r'country__name-short">([A-Z]{3})<', r)
        bib_m = re.search(r'justify-center hidden-sm-down gray">\s*(\d+)\s*<', r)
        if not (name_m and nat_m):
            continue
        after = r.split('country__name-short">', 1)[1]
        cells = [strip_tags(c) for c in re.findall(r'<div class="g-lg-2[^"]*"[^>]*>(.*?)</div>', after, re.S)]
        cells = [c for c in cells if c]
        dedup = []
        for c in cells:
            if not dedup or dedup[-1] != c:
                dedup.append(c)
        points = None
        if dedup and re.fullmatch(r"\d+", dedup[-1]):
            points = int(dedup.pop())
        if dedup and re.fullmatch(r"\d+\.\d\d", dedup[-1]):
            dedup.pop()  # FIS-Rennpunkte, nicht angezeigt
        rank = int(rank_m.group(1))
        diff = None
        if rank > 1 and dedup and dedup[-1].startswith("+"):
            diff = dedup.pop()
        total = dedup.pop() if dedup else None
        pid_m = re.search(r"competitorid=(\d+)", r)
        out.append({"rank": rank, "bib": int(bib_m.group(1)) if bib_m else None,
                    "pid": "AL" + pid_m.group(1) if pid_m else None,
                    "name": strip_tags(name_m.group(1)), "nation": nat_m.group(1),
                    "time": total, "diff": diff, "points": points})
    keep = [x for x in out if x["rank"] <= top or x["nation"] == extra_nation]
    return keep, len(out)


TIME_RE = re.compile(r"^\d{1,2}:\d{2}\.\d{2}$|^\d{1,3}\.\d{2}$")


def parse_results_full(html):
    """Alle Starter: klassierte mit Laufzeiten, dazu nicht klassierte mit Hinweis."""
    rows = re.findall(r'<a[^>]*class="table-row"[^>]*athlete-biography[^>]*>.*?</a>', html, re.S)
    out = []
    for r in rows:
        name_m = re.search(r'athlete-name">\s*(.*?)\s*</div>', r, re.S)
        nat_m = re.search(r'country__name-short">([A-Z]{3})<', r)
        if not (name_m and nat_m):
            continue
        before, after = r.split('country__name-short">', 1)
        year_m = re.findall(r">\s*((?:19|20)\d\d)\s*<", before)
        rank_m = re.search(r'justify-right pr-1 bold">\s*(\d+)\s*<', r)
        bib_m = re.search(r'justify-center hidden-sm-down gray">\s*(\d+)\s*<', r)
        cells = [strip_tags(c) for c in re.findall(r'<div class="g-lg-2[^"]*"[^>]*>(.*?)</div>', after, re.S)]
        cells = [c for c in cells if c]
        dedup = []
        for c in cells:
            if not dedup or dedup[-1] != c:
                dedup.append(c)
        pid_m = re.search(r"competitorid=(\d+)", r)
        row = {"name": strip_tags(name_m.group(1)), "nation": nat_m.group(1),
               "pid": "AL" + pid_m.group(1) if pid_m else None,
               "year": int(year_m[-1]) if year_m else None,
               "bib": int(bib_m.group(1)) if bib_m else None,
               "rank": int(rank_m.group(1)) if rank_m else None,
               "runs": [], "time": None, "diff": None, "points": None, "status": None}
        if row["rank"] is not None:
            if dedup and re.fullmatch(r"\d+", dedup[-1]):
                row["points"] = int(dedup.pop())
            if dedup and re.fullmatch(r"\d+\.\d\d", dedup[-1]):
                dedup.pop()
            if row["rank"] > 1 and dedup and dedup[-1].startswith("+"):
                row["diff"] = dedup.pop()
            if dedup:
                row["time"] = dedup.pop()
                row["runs"] = dedup
        else:
            toks = [c for c in dedup if c]
            if toks and all(TIME_RE.match(t) for t in toks):
                row["runs"] = toks[:1]
                row["status"] = "Lauf 2 nicht erreicht"
            elif toks:
                row["status"] = " ".join(toks)[:40]
            else:
                row["status"] = "ohne Wertung"
        out.append(row)
    return out


def write_result_file(race_id, rows, start_list=False):
    os.makedirs(os.path.join(DATA, 'results'), exist_ok=True)
    path = os.path.join(DATA, 'results', race_id + '.json')
    payload = {'id': race_id, 'rows': rows}
    if start_list:
        payload['startList'] = True
    new = json.dumps(payload, ensure_ascii=False, separators=(',', ':'), sort_keys=True)
    try:
        if open(path, encoding='utf-8').read() == new:
            return
    except Exception:
        pass
    with open(path, 'w', encoding='utf-8') as f:
        f.write(new)


def update_alpine():
    now = now_utc()
    sc = season_code(now)
    ics = fetch("%s/services/public/icalendar-feed-fis-events.html?seasoncode=%d&sectorcode=AL&categorycode=WC" % (FIS, sc))
    new = parse_ics(ics)
    if not new:
        raise RuntimeError("Alpin: keine Rennen im Kalender gefunden")
    old = load("alpine.json") or {}
    old_races = {r["id"]: r for r in old.get("races", [])}
    races = {}
    for r in new:
        prev = old_races.get(r["id"])
        if prev:
            r["results"] = prev.get("results")
            r["resultsCount"] = prev.get("resultsCount")
            r["resultsFinal"] = prev.get("resultsFinal", False)
            r["resultTries"] = prev.get("resultTries", 0)
            r["hasFull"] = prev.get("hasFull", False)
            r["listType"] = prev.get("listType")
            r["fmt"] = prev.get("fmt")
            if prev.get("results") and r["status"] == "scheduled":
                r["status"] = "finished"
        races[r["id"]] = r
    # Rennen, die früher im Kalender standen und jetzt fehlen
    for rid, prev in old_races.items():
        if rid not in races:
            prev = dict(prev)
            if prev.get("status") != "finished":
                prev["status"] = "removed"
                prev["note"] = "Nicht mehr im FIS-Kalender"
            races[rid] = prev
    # Ergebnisse nachladen
    fetched = 0
    for r in sorted(races.values(), key=lambda x: x["start"]):
        if r["status"] in ("cancelled", "removed", "postponed"):
            continue
        start = datetime.strptime(r["start"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
        if now < start + timedelta(hours=3):
            continue
        if r.get("resultsFinal") and r.get("hasFull") and r.get("fmt") == RESULT_FMT:
            continue
        if not r.get("results") and r.get("resultTries", 0) >= 3 and now > start + timedelta(days=7):
            continue
        recent = now < start + timedelta(hours=48)
        if r.get("results") and not recent and r.get("hasFull") and r.get("fmt") == RESULT_FMT:
            r["resultsFinal"] = True
            continue
        if fetched >= MAX_RESULT_FETCHES:
            break
        fetched += 1
        try:
            html = fetch("%s/general/results.html?sectorcode=AL&raceid=%s&seasoncode=%d" % (FIS, r["raceId"], sc))
            res, total = parse_results(html)
            if res:
                r["results"], r["resultsCount"] = res, total
                r["status"] = "finished"
                write_result_file(r["id"], parse_results_full(html))
                r["hasFull"], r["listType"], r["fmt"] = True, "result", RESULT_FMT
            else:
                r["resultTries"] = r.get("resultTries", 0) + 1
        except Exception as e:
            print("Ergebnisse", r["id"], "Fehler:", e)
    starts = 0
    for r in sorted(races.values(), key=lambda x: x["start"]):
        if starts >= 8 or r["status"] != "scheduled":
            continue
        start = datetime.strptime(r["start"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
        if not (now < start < now + timedelta(days=3)):
            continue
        starts += 1
        try:
            html = fetch("%s/general/results.html?sectorcode=AL&raceid=%s&seasoncode=%d" % (FIS, r["raceId"], sc))
            rows = parse_results_full(html)
            if len(rows) >= 10 and not any(x["rank"] for x in rows):
                for x in rows:
                    x["status"], x["runs"] = None, []
                rows.sort(key=lambda x: (x["bib"] is None, x["bib"] or 0))
                write_result_file(r["id"], rows, True)
                r["hasFull"], r["listType"] = True, "start"
        except Exception as e:
            print("Startliste", r["id"], "Fehler:", e)
    payload = {"sport": "alpine", "season": "%d/%02d" % (sc - 1, sc % 100),
               "races": sorted(races.values(), key=lambda x: x["start"])}
    save_if_changed("alpine.json", payload)
    return len(new)


# ---------------------------------------------------------------- Biathlon
BT_API = "https://bw.biathlonresults.com/modules/sportapi/api/"
BT_DISC = {"SP": "Sprint", "PU": "Verfolgung", "IN": "Einzel", "MS": "Massenstart",
           "RL": "Staffel", "SR": "Single-Mixed-Staffel"}
BT_HDR = {
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
    "Accept": "application/json, text/plain, */*",
    "Origin": "https://www.biathlonworld.com",
    "Referer": "https://www.biathlonworld.com/",
}


def bt_get(path):
    last = None
    for i in range(3):
        try:
            req = urllib.request.Request(BT_API + path, headers=BT_HDR)
            with urllib.request.urlopen(req, timeout=40) as r:
                return json.loads(r.read().decode("utf-8", "replace"))
        except Exception as e:
            last = e
            time.sleep(2 * (i + 1))
    raise RuntimeError("Biathlon-Abruf fehlgeschlagen: %s (%s)" % (path, last))


def bt_status(c):
    sch = (c.get("ScheduleStatus") or "").upper()
    if c.get("IsLive"):
        return "live"
    if "CANCEL" in sch:
        return "cancelled"
    if "POSTPON" in sch:
        return "postponed"
    if "DELAY" in sch or "RESCHED" in sch:
        return "changed"
    if sch == "FINISHED":
        return "finished"
    return "scheduled"


def t_tenths(t):
    try:
        parts = [float(x) for x in str(t).split(":")]
    except ValueError:
        return None
    v = 0.0
    for x in parts:
        v = v * 60 + x
    return int(round(v * 10))


def t_fmt(tenths):
    if tenths is None or tenths < 0:
        return None
    h, rest = divmod(tenths, 36000)
    m, rest = divmod(rest, 600)
    sec = rest / 10.0
    if h:
        return "%d:%02d:%04.1f" % (h, m, sec)
    return "%d:%04.1f" % (m, sec)


def bt_rows(res, start_list):
    rows = []
    items = res.get("Results") or []
    team = any(x.get("IsTeam") for x in items)
    cur = None
    prev_total = 0
    for x in items:
        if team and not x.get("IsTeam"):
            if cur is not None and x.get("Leg") and str(x.get("Bib")) == str(cur.get("_bib")):
                tot = t_tenths(x.get("TotalTime"))
                leg_t = (tot - prev_total) if tot is not None else None
                if tot is not None:
                    prev_total = tot
                lr, tr = x.get("LegRank"), x.get("TeamRankAfterLeg")
                cur["legs"].append({"leg": x.get("Leg"), "name": x.get("Name"), "nation": x.get("Nat"),
                                    "pid": x.get("IBUId"),
                                    "shoot": x.get("Shootings"), "time": t_fmt(leg_t),
                                    "legRank": int(lr) if str(lr or "").isdigit() else None,
                                    "teamRank": int(tr) if str(tr or "").isdigit() else None,
                                    "status": x.get("IRM")})
            continue
        rank = x.get("Rank")
        row = {"name": x.get("Name"), "nation": x.get("Nat"),
               "pid": None if x.get("IsTeam") else x.get("IBUId"),
               "bib": int(x["Bib"]) if str(x.get("Bib") or "").isdigit() else None,
               "rank": int(rank) if str(rank or "").isdigit() else None,
               "runs": [], "shoot": x.get("Shootings"), "time": None, "diff": None,
               "points": None, "status": None, "year": None}
        if start_list:
            row["rank"] = None
            row["startTime"] = x.get("StartTime")
            row["status"] = None
        else:
            row["time"] = x.get("TotalTime") or x.get("Result")
            beh = x.get("Behind")
            if row["rank"] and row["rank"] > 1 and beh:
                row["diff"] = beh if beh.startswith("+") else "+" + beh
            wc = x.get("WC")
            row["points"] = int(wc) if str(wc or "").isdigit() else None
            if x.get("IRM"):
                row["status"] = x["IRM"]
                row["time"] = None
        if team and not start_list:
            row["legs"] = []
            row["_bib"] = x.get("Bib")
            cur = row
            prev_total = 0
        rows.append(row)
    for r in rows:
        r.pop("_bib", None)
    if start_list:
        rows.sort(key=lambda r: (r["bib"] is None, r["bib"] or 0))
    return rows


def update_biathlon():
    now = now_utc()
    sc = season_code(now)
    sid = "%02d%02d" % ((sc - 1) % 100, sc % 100)
    events = [e for e in bt_get("Events?SeasonId=%s&Level=1" % sid) if e.get("Level") == 1]
    if not events:
        raise RuntimeError("Biathlon: keine Events gefunden")
    old = load("biathlon.json") or {}
    ev_map = {e["id"]: e for e in old.get("events", [])}
    race_map = {r["id"]: r for r in old.get("races", [])}
    for e in events:
        ev_map[e["EventId"]] = {
            "id": e["EventId"], "place": e.get("ShortDescription") or e.get("Organizer"),
            "country": e.get("Nat"), "name": e.get("Description"),
            "start": (e.get("StartDate") or "")[:10], "end": (e.get("EndDate") or "")[:10],
            "firstRace": e.get("FirstCompetitionDate"),
            "status": (e.get("EventStatus") or "").strip(), "notes": e.get("Notes"),
        }
    # Rennen je Event
    for e in events:
        end = datetime.strptime(e["EndDate"][:10], "%Y-%m-%d").replace(tzinfo=timezone.utc)
        start = datetime.strptime(e["StartDate"][:10], "%Y-%m-%d").replace(tzinfo=timezone.utc)
        if now > end + timedelta(days=7) and any(r.get("eventId") == e["EventId"] for r in race_map.values()):
            continue  # abgeschlossene Events nicht mehr neu abfragen
        if now < start - timedelta(days=40):
            continue
        try:
            comps = bt_get("Competitions?EventId=%s&Language=EN" % e["EventId"])
        except Exception as ex:
            print("Competitions", e["EventId"], "Fehler:", ex)
            continue
        for c in comps:
            rid = c["RaceId"]
            prev = race_map.get(rid, {})
            cat = c.get("catId")
            race_map[rid] = {
                "id": rid, "sport": "biathlon",
                "gender": {"SW": "W", "SM": "M", "MX": "X"}.get(cat),
                "discipline": BT_DISC.get(c.get("DisciplineId"), c.get("DisciplineId")),
                "disciplineName": c.get("Description"),
                "place": ev_map[e["EventId"]]["place"], "country": e.get("Nat"),
                "venue": c.get("Location"), "start": c.get("StartTime"),
                "eventId": e["EventId"], "status": bt_status(c),
                "scheduleStatus": c.get("ScheduleStatus"), "resultStatus": c.get("ResultStatus"),
                "note": "", "results": prev.get("results"), "hasFull": prev.get("hasFull", False),
                "listType": prev.get("listType"), "resultsFinal": prev.get("resultsFinal", False),
                "fmt": prev.get("fmt"),
                "tv": prev.get("tv"),
            }
    # Startlisten und Ergebnisse
    fetched = 0
    for r in sorted(race_map.values(), key=lambda x: x.get("start") or ""):
        if fetched >= MAX_RESULT_FETCHES:
            break
        if r["status"] in ("cancelled", "postponed") or not r.get("start"):
            continue
        st = datetime.strptime(r["start"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
        try:
            if r["status"] == "finished":
                if r.get("resultsFinal") and r.get("fmt") == RESULT_FMT:
                    continue
                fetched += 1
                res = bt_get("Results?RaceId=%s&Language=EN" % r["id"])
                if not res.get("IsResult"):
                    continue
                rows = bt_rows(res, False)
                if not rows:
                    continue
                write_result_file(r["id"], rows)
                ranked = [x for x in rows if x["rank"]]
                r["results"] = [{"rank": x["rank"], "bib": x["bib"], "pid": x.get("pid"), "name": x["name"], "nation": x["nation"],
                                 "time": x["time"], "diff": x["diff"], "points": x["points"]}
                                for x in ranked if x["rank"] <= 10 or x["nation"] == "GER"]
                r["resultsCount"] = len(ranked)
                r["hasFull"], r["listType"], r["fmt"] = True, "result", RESULT_FMT
                if now > st + timedelta(hours=48):
                    r["resultsFinal"] = True
            elif r["status"] in ("scheduled", "changed") and now < st < now + timedelta(days=7):
                fetched += 1
                res = bt_get("StartList?RaceId=%s&Language=EN" % r["id"])
                rows = bt_rows(res, True)
                if rows:
                    write_result_file(r["id"], rows, True)
                    r["hasFull"], r["listType"] = True, "start"
        except Exception as ex:
            print("Biathlon Details", r["id"], "Fehler:", ex)
    payload = {"sport": "biathlon", "season": sid,
               "events": sorted(ev_map.values(), key=lambda x: x.get("start") or ""),
               "races": sorted(race_map.values(), key=lambda x: x.get("start") or "")}
    save_if_changed("biathlon.json", payload)
    return len(events), len(race_map)


def write_status(status):
    os.makedirs(DATA, exist_ok=True)
    with open(os.path.join(DATA, "status.json"), "w", encoding="utf-8") as f:
        json.dump(status, f, ensure_ascii=False, separators=(",", ":"), sort_keys=True)


def main():
    errors = 0
    status = load("status.json") or {}
    for key, name, fn in (("alpine", "Alpin", update_alpine), ("biathlon", "Biathlon", update_biathlon)):
        entry = status.get(key, {})
        try:
            print(name, "OK:", fn())
            entry = {"checked": iso(now_utc()), "ok": True}
        except Exception as e:
            errors += 1
            print(name, "FEHLER:", e)
            entry = {"checked": entry.get("checked"), "lastTry": iso(now_utc()), "ok": False, "error": str(e)[:120]}
        status[key] = entry
    write_status(status)
    # Weltcupstand und Profile (Fehler hier lassen den Lauf nicht scheitern)
    sc = season_code(now_utc())
    sid = "%02d%02d" % ((sc - 1) % 100, sc % 100)
    try:
        scales = standings.compute_scales(DATA, load)
    except Exception as e:
        scales = {}
        print("Punkteskalen FEHLER:", e)
    try:
        standings.update_alpine_standings(fetch, FIS, sc, load("alpine.json"), save_if_changed, scales.get("alpine"))
    except Exception as e:
        print("Weltcupstand Alpin FEHLER:", e)
    try:
        standings.update_biathlon_standings(bt_get, sid, save_if_changed, scales.get("biathlon"))
    except Exception as e:
        print("Weltcupstand Biathlon FEHLER:", e)
    try:
        profiles.update_profiles(fetch, bt_get, FIS, DATA, load)
    except Exception as e:
        print("Profile FEHLER:", e)
    try:
        print("Medien:", media.update_media(fetch, load, save_if_changed, now_utc()))
    except Exception as e:
        print("Medien FEHLER:", e)
    # Nur wenn beide Quellen ausfallen, den Lauf als fehlgeschlagen markieren
    sys.exit(1 if errors == 2 else 0)


if __name__ == "__main__":
    main()
