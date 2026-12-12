"""Athletenprofile: Biathlon (IBU CISBIOS) und Ski alpin (FIS-Biografieseiten)."""
import json, os, re
from datetime import datetime, timezone, timedelta

BUDGET = 40          # Profile pro Lauf
REFRESH_DAYS = {"biathlon": 5, "alpine": 10}
A_DISC = {"Overall": "ALL", "Slalom": "SL", "Giant Slalom": "GS", "Super G": "SG",
          "Downhill": "DH", "Alpine Combined": "AC"}


def _tokens(html):
    html = html.replace("\\n", "\n")
    html = re.sub(r"<(script|style)[^>]*>.*?</\1>", "", html, flags=re.S)
    t = re.sub(r"<[^>]+>", "|", html)
    t = t.replace("&nbsp;", " ").replace("&amp;", "&")
    return [x.strip() for x in t.split("|") if x.strip()]


def _after(tok, key, n=1):
    try:
        return tok[tok.index(key) + n]
    except (ValueError, IndexError):
        return None


def parse_alpine(base_html, cups_html, name):
    tok = _tokens(base_html)
    out = {"club": None, "birth": None, "age": None, "skis": None, "boots": None,
           "podiums": [], "recent": [], "seasons": []}
    if "FIS Code" in tok:
        i = tok.index("FIS Code")
        parts = (name or "").split(" ", 1)
        family, given = parts[0], (parts[1] if len(parts) > 1 else "")
        c = tok[i - 3] if i >= 3 else None
        out["club"] = c if c and c not in (family, given) else None
    out["birth"] = _after(tok, "Birthdate")
    age = _after(tok, "Age")
    out["age"] = int(age) if age and age.isdigit() else None
    out["skis"] = _after(tok, "Skis")
    out["boots"] = _after(tok, "Boots")
    for k in ("skis", "boots"):
        if out[k] in ("– –", "--"):
            out[k] = None
    # Podien
    if "Podiums Individual" in tok:
        i = tok.index("Podiums Individual") + 6  # Season, Position 1-3, Podiums
        while i + 4 < len(tok) and re.fullmatch(r"20\d\d", tok[i]):
            out["podiums"].append([tok[i], int(tok[i + 1]), int(tok[i + 2]), int(tok[i + 3]), int(tok[i + 4])])
            i += 5
    # letzte Ergebnisse
    for i, x in enumerate(tok):
        if re.fullmatch(r"\d{2}-\d{2}-\d{4}", x) and i + 9 < len(tok) and tok[i + 5] == "WC":
            rank = tok[i + 9]
            pts = None
            j = i + 10
            while j < len(tok) and tok[j] not in ("-->", "show more") and not re.fullmatch(r"\d{2}-\d{2}-\d{4}", tok[j]):
                j += 1
            while j < len(tok) and tok[j] == "-->":
                j += 1
            if j < len(tok) and tok[j].isdigit():
                pts = int(tok[j])
            out["recent"].append({"date": x, "place": tok[i + 1], "disc": tok[i + 3], "rank": rank, "points": pts})
            if len(out["recent"]) >= 10:
                break
    # Weltcup-Wertungen je Saison
    ct = _tokens(cups_html or "")
    cur = None
    for i, x in enumerate(ct):
        if re.fullmatch(r"20\d\d", x) and i + 1 < len(ct) and ct[i + 1] in A_DISC:
            cur = {"s": x, "cups": {}}
            out["seasons"].append(cur)
        elif cur and x in A_DISC and i + 2 < len(ct) and ct[i + 1].isdigit() and ct[i + 2].isdigit():
            cur["cups"][A_DISC[x]] = [int(ct[i + 1]), int(ct[i + 2])]
    return out


def build_alpine(fetch, fis, cid, name):
    base = fetch("%s/general/athlete-biography.html?sectorcode=AL&competitorid=%s" % (fis, cid))
    cups = fetch("%s/general/athlete-biography.html?sectorcode=AL&competitorid=%s&type=cups&cupcode=WC" % (fis, cid))
    p = parse_alpine(base, cups, name)
    p.update({"sport": "alpine", "pid": "AL" + cid})
    return p


def build_biathlon(bt_get, pid):
    j = bt_get("CISBIOS?IBUId=%s" % pid)
    info = {}
    for grp in ("Personal", "Sport", "Equipment", "Stats"):
        for x in j.get(grp) or []:
            info[x.get("Description")] = x.get("Value")
    pod = j.get("Podiums") or {}
    def m(prefix):
        g, s, b, tot = (pod.get(prefix + "_O_P_G") or 0, pod.get(prefix + "_O_P_S") or 0,
                        pod.get(prefix + "_O_P_B") or 0, pod.get(prefix + "_O_P") or 0)
        return [g, s, b, tot]
    seasons = []
    for w in (j.get("WC") or [])[:8]:
        seasons.append({"s": w.get("Year"), "rank": w.get("Tot"), "score": w.get("Tot_Score"),
                        "sp": w.get("Spr"), "pu": w.get("Pur"), "in": w.get("Ind"), "ms": w.get("Mas")})
    champs = []
    for key, label in (("OWG", "Olympia"), ("WCH", "WM")):
        for w in (j.get(key) or [])[:4]:
            champs.append({"type": label, "year": w.get("Year"), "place": w.get("Place"), "in": w.get("Ind"),
                           "sp": w.get("Spr"), "pu": w.get("Pur"), "ms": w.get("Mas"), "rl": w.get("Rel"), "mx": w.get("MxRel")})
    recent = [{"race": x.get("Competition"), "place": x.get("Place"), "level": x.get("Level"), "season": x.get("Season"),
               "rank": x.get("Rank"), "pen": x.get("Pen")} for x in [y for y in (j.get("Recent") or []) if y.get("Level") in FIRST_LEAGUE][:10]]
    top = [{"race": x.get("Competition"), "place": x.get("Place"), "level": x.get("Level"), "season": x.get("Season"),
            "rank": x.get("Rank")} for x in [y for y in (j.get("TopResults") or []) if y.get("Level") in FIRST_LEAGUE][:6]]
    shoot = {"s": j.get("StatSeasons") or [], "all": j.get("StatShooting") or [],
             "prone": j.get("StatShootingProne") or [], "standing": j.get("StatShootingStanding") or []}
    return {"sport": "biathlon", "fmt": PROFILE_FMT, "pid": pid, "name": j.get("FullName"), "nation": j.get("NAT"),
            "photo": j.get("PhotoURI"), "birth": (j.get("Birthdate") or "")[:10], "age": j.get("Age"),
            "info": [[k, info.get(k)] for k in ("Born in", "Residence", "Club", "Biath.since", "WC debut", "WC Starts",
                                               "Skis", "Rifle", "Pers.Sponsor") if info.get(k)],
            "podiums": {"WC": m("WC"), "WCH": m("WCH"), "OWG": m("OWG")},
            "seasons": seasons, "champs": champs, "recent": recent, "top": top, "shoot": shoot}


def _wanted(data_dir, load):
    """Athleten aus den Weltcup-Wertungen, wichtigste zuerst."""
    cand = {}
    for sport in ("alpine", "biathlon"):
        d = load("standings-%s.json" % sport) or {}
        for g, cups in (d.get("cups") or {}).items():
            for code, c in cups.items():
                for r in c.get("rows", []):
                    pid = r.get("pid")
                    if not pid:
                        continue
                    e = cand.setdefault(pid, {"sport": sport, "name": r.get("name"), "nation": r.get("nation"), "best": 999})
                    e["best"] = min(e["best"], r.get("rank") or 999)
    return sorted(cand.items(), key=lambda kv: (kv[1]["nation"] != "GER", kv[1]["best"]))


FIRST_LEAGUE = ("WC", "WCH", "OWG")
PROFILE_FMT = 2


def update_profiles(fetch, bt_get, fis, data_dir, load, budget=BUDGET):
    now = datetime.now(timezone.utc)
    folder = os.path.join(data_dir, "athletes")
    os.makedirs(folder, exist_ok=True)
    todo, stale = [], []
    for pid, e in _wanted(data_dir, load):
        path = os.path.join(folder, pid + ".json")
        if not os.path.exists(path):
            todo.append((pid, e))
            continue
        try:
            old_p = json.load(open(path, encoding="utf-8"))
            if e["sport"] == "biathlon" and old_p.get("fmt") != PROFILE_FMT:
                todo.append((pid, e))
                continue
            fetched = datetime.strptime(old_p.get("fetched", ""), "%Y-%m-%dT%H:%M:%SZ")
            if now - fetched.replace(tzinfo=timezone.utc) > timedelta(days=REFRESH_DAYS[e["sport"]]):
                stale.append((pid, e))
        except Exception:
            stale.append((pid, e))
    done = 0
    for pid, e in todo + stale:
        if done >= budget:
            break
        try:
            if e["sport"] == "alpine":
                prof = build_alpine(fetch, fis, pid[2:], e["name"])
                prof.setdefault("name", e["name"])
                prof["name"], prof["nation"] = e["name"], e["nation"]
            else:
                prof = build_biathlon(bt_get, pid)
            prof["fetched"] = now.strftime("%Y-%m-%dT%H:%M:%SZ")
            with open(os.path.join(folder, pid + ".json"), "w", encoding="utf-8") as f:
                json.dump(prof, f, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
            done += 1
        except Exception as ex:
            print("Profil", pid, "Fehler:", ex)
    print("Profile: %d geschrieben, %d offen" % (done, max(0, len(todo) + len(stale) - done)))
