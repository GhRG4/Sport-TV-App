"""Weltcupstand: Ski alpin (FIS-Seiten) und Biathlon (IBU-Schnittstelle)."""
import json, re

A_NAMES = {"ALL": "Gesamt", "SL": "Slalom", "GS": "Riesenslalom", "SG": "Super-G", "DH": "Abfahrt", "AC": "Kombination"}
A_ORDER = ["ALL", "DH", "SG", "GS", "SL", "AC"]
B_CUPS = [("TS", "Gesamt"), ("SP", "Sprint"), ("PU", "Verfolgung"), ("IN", "Einzel"),
          ("MS", "Massenstart"), ("RL", "Staffel"), ("NC", "Nationen")]


def _num(v):
    v = str(v or "").strip()
    return int(v) if v.isdigit() else None


def parse_fis_cups(html):
    """Seite 'cup-standings' (Typ cups): je Athlet alle Wertungen mit Rang und Punkten."""
    html = html.replace("\\n", "\n")
    parts = re.split(r'(?=<(?:a|div)\s+class="table-row\s+reset-padding")', html)[1:]
    cups = {}
    for p in parts:
        if "athlete-biography" not in p or "type=cups" not in p:
            continue
        leaf = [x.strip() for x in re.findall(r"<div[^>]*>([^<]*)</div>", p)]
        leaf = [x for x in leaf if x != "&nbsp;"]
        nat = re.search(r'country__name-short">([A-Z]{3})<', p)
        m = re.search(r'athlete-biography[^>]*>\s*([^<]+?)\s*</a>', p)
        name = m.group(1) if m else next((x for x in leaf if x), None)
        if not name:
            continue
        rest = leaf[leaf.index(name) + 1:] if name in leaf else leaf
        pm = re.search(r"competitorid=(\d+)", p)
        pid = "AL" + pm.group(1) if pm else None
        i = 0
        while i < len(rest):
            lab = rest[i]
            code = rest[i + 1] if i + 1 < len(rest) else ""
            if not lab or not re.fullmatch(r"[A-Z]{2,4}", code or ""):
                i += 1
                continue
            rank = _num(rest[i + 2] if i + 2 < len(rest) else "")
            pts = _num(rest[i + 3] if i + 3 < len(rest) else "")
            i += 4
            if rank is None or pts is None:
                continue
            cups.setdefault(code, []).append({"rank": rank, "name": name, "pid": pid,
                                              "nation": nat.group(1) if nat else "", "points": pts})
    for rows in cups.values():
        rows.sort(key=lambda r: (r["rank"], r["name"]))
    return cups


def race_counts(alpine):
    """Gefahrene und geplante Rennen je Geschlecht und Disziplin (ohne abgesagte)."""
    out = {}
    for r in (alpine or {}).get("races", []):
        if r.get("status") in ("cancelled", "removed"):
            continue
        for d in (r.get("discipline"), "ALL"):
            c = out.setdefault((r.get("gender"), d), [0, 0])
            c[1] += 1
            if r.get("status") == "finished":
                c[0] += 1
    return out


def update_alpine_standings(fetch, fis_base, season, alpine, save, scale=None):
    counts = race_counts(alpine)
    result = {"sport": "alpine", "season": season, "cups": {}}
    for g in ("W", "M"):
        url = ("%s/alpine-skiing/cup-standings.html?sectorcode=AL&seasoncode=%s&cupcode=WC"
               "&disciplinecode=ALL&gendercode=%s&position=1-100" % (fis_base, season, g))
        cups = parse_fis_cups(fetch(url))
        if "ALL" not in cups:
            raise RuntimeError("Alpin-Wertung %s: keine Gesamtwertung gefunden" % g)
        out = {}
        for code in A_ORDER:
            if code in cups:
                done, total = counts.get((g, code), [0, 0])
                out[code] = {"name": A_NAMES.get(code, code), "done": done, "total": total, "rows": cups[code]}
                if scale:
                    out[code]["scale"] = scale
        result["cups"][g] = out
    save("standings-alpine.json", result)


def update_biathlon_standings(bt_get, sid, save, scales=None):
    result = {"sport": "biathlon", "season": sid, "cups": {}}
    plan = [("W", "SW", [c for c in B_CUPS]), ("M", "SM", [c for c in B_CUPS]), ("X", "MX", [("RL", "Mixed-Staffel")])]
    for g, pre, cups in plan:
        out = {}
        for code, label in cups:
            cup_id = "BT%sSWRLCP__%s%s" % (sid, pre, code)
            try:
                c = bt_get("CupResults?CupId=%s" % cup_id)
            except Exception as e:
                print("Wertung", cup_id, "Fehler:", e)
                continue
            rows = []
            for x in c.get("Rows") or []:
                rk = _num(x.get("Rank"))
                if rk is None:
                    continue
                bibs = x.get("Bibs") or []
                rows.append({"rank": rk, "name": x.get("Name"), "nation": x.get("Nat"),
                             "pid": x.get("IBUId") if code not in ("RL", "NC") else None,
                             "points": _num(x.get("Score")), "bib": bibs[0].get("Color") if bibs else None})
            if rows:
                out[code] = {"name": label, "done": c.get("RaceCount"), "total": c.get("TotalRaces"),
                             "asOf": c.get("AsOf"), "rows": rows}
                if scales and g in ("W", "M") and scales.get(code):
                    out[code]["scale"] = scales[code]
        if out:
            result["cups"][g] = out
    if not result["cups"]:
        raise RuntimeError("Biathlon-Wertungen: nichts gefunden")
    save("standings-biathlon.json", result)


B_CODES = {"Sprint": "SP", "Verfolgung": "PU", "Einzel": "IN", "Massenstart": "MS", "Staffel": "RL"}


def _mode_scale(counter):
    scale = []
    for rank in sorted(counter):
        pts, n = max(counter[rank].items(), key=lambda kv: (kv[1], kv[0]))
        if pts and pts > 0:
            scale.append([rank, pts])
    return scale


def compute_scales(data_dir, load):
    """Punkte je Platz, abgeleitet aus den echten Ergebnisdateien."""
    import os
    out = {}
    for sport in ("alpine", "biathlon"):
        d = load(sport + ".json") or {}
        pools = {}
        for r in d.get("races", []):
            if r.get("status") != "finished" or not r.get("hasFull") or r.get("listType") == "start":
                continue
            key = "ALL" if sport == "alpine" else B_CODES.get(r.get("discipline"))
            if not key:
                continue
            path = os.path.join(data_dir, "results", r["id"] + ".json")
            try:
                rows = json.load(open(path, encoding="utf-8")).get("rows", [])
            except Exception:
                continue
            pool = pools.setdefault(key, {})
            for x in rows:
                if x.get("rank") and x.get("points") is not None:
                    pool.setdefault(x["rank"], {}).setdefault(x["points"], 0)
                    pool[x["rank"]][x["points"]] += 1
        res = {k: _mode_scale(v) for k, v in pools.items()}
        out[sport] = res["ALL"] if sport == "alpine" and "ALL" in res else {k: v for k, v in res.items() if v}
    return out
          
