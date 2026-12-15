"""Builds an accumulator ("slip") from chances and the bookmaker's real odds."""
LABEL = {"h": "1", "d": "X", "a": "2"}
FLOOR = 0.85   # no pick below this chance is ever put on a slip, whatever the risk setting
SOURCES = {"mine": "My model", "app": "App model", "market": "Market (bookmaker odds)", "agree": "Only where Market and App agree"}


def _market(r):
    return None if r.get("m_h") is None else {"h": r["m_h"], "d": r["m_d"], "a": r["m_a"]}


def _chances(r, source):
    """The chances to follow for this match, or None if the match cannot be used."""
    mk, mm = r["markets"], _market(r)
    if source == "market":
        return mm
    if not mk or r["unseen"]:
        return None
    if source == "agree" and (mm is None or max("hda", key=mk.get) != max("hda", key=mm.get)):
        return None
    return mk


def _best_outcome(ch, odds, risk, source):
    ok = [k for k in "hda" if ch[k] >= FLOOR]
    if not ok:
        return None
    if source == "agree" or risk == "safe":
        return max(ok, key=lambda k: ch[k])
    return max(ok, key=lambda k: ch[k] * odds[k])   # chance x odds = expected return per 1 staked


def build_slip(rows, target, risk="balanced", max_picks=None, first_date="", last_date="9999-12-31", source="app"):
    """Pick one 1/X/2 per match until the combined odds reach `target`.
    source: "app" (our model), "market" (bookmaker odds with the margin removed) or "agree" (only games where both pick the same result).
    Only matches with real odds are used. Returns picks, combined odds, combined chance."""
    cands = []
    for r in rows:
        if not (first_date <= r["date"] <= last_date) or not r["odds"]:
            continue
        ch = _chances(r, source)
        if ch is None:
            continue
        k = _best_outcome(ch, r["odds"], risk, source)
        if k is None:
            continue
        p, o = ch[k], r["odds"][k]
        cands.append({"date": r["date"], "time": r["time"], "league": r["league"], "home": r["home"], "away": r["away"],
                      "key": k, "pick": LABEL[k], "chance": p, "odds": o, "value": p * o, "source": source})
    cands.sort(key=lambda c: -(c["chance"] if risk == "safe" or source == "agree" else c["value"]))
    picks, odds, chance = [], 1.0, 1.0
    for c in cands:
        if odds >= target or (max_picks and len(picks) >= max_picks):
            break
        picks.append(c)
        odds *= c["odds"]
        chance *= c["chance"]
    return {"picks": picks, "odds": odds, "chance": chance, "reached": bool(picks) and odds >= target}


# How far ahead to look. "5" means today and the coming 4 days.
PERIODS = [("1", "Today"), ("t", "Tomorrow"), ("2", "2 days"), ("3", "3 days"), ("4", "4 days"), ("5", "5 days"),
           ("7", "1 week"), ("14", "2 weeks"), ("30", "1 month"), ("all", "All loaded")]
_OLD = {"today": "1", "tomorrow": "t", "week": "7"}


def period_span(code, custom, d0):
    """(first day, last day) for a period code, with an optional custom number of days that wins. Junk means one week."""
    from datetime import timedelta
    code = _OLD.get(code, code)
    try:
        n = int(custom)
        if n >= 1:
            return d0, d0 + timedelta(min(n, 365) - 1)
    except (TypeError, ValueError):
        pass
    if code == "t":
        return d0 + timedelta(1), d0 + timedelta(1)
    if code == "all":
        return d0, d0 + timedelta(400)
    if code.isdigit() and int(code) >= 1:
        return d0, d0 + timedelta(int(code) - 1)
    return d0, d0 + timedelta(6)


# ---- build by number of games --------------------------------------------------------------------------------------------------
CAP = 0.97      # a pick this sure pays next to nothing: never used
ICON = {"football": "⚽", "basketball": "🏀"}


def football_candidates(rows, source, floor, first_date="", last_date="9999-12-31", adjf=None):
    """One candidate per football game: My model's most likely pick (any kind, with its chance), or for the other lines the best 1/X/2.
    Real bookmaker odds are used where they exist (1X2); every other pick is priced at the fair odds 1/chance and flagged."""
    out = []
    for r in rows:
        if not (first_date <= r["date"] <= last_date):
            continue
        base = {"sport": "football", "date": r["date"], "time": r["time"], "league": r["league"], "home": r["home"], "away": r["away"]}
        best = None
        if source == "mine":
            for g in r.get("breakdown") or []:
                for x in g["rows"]:
                    p = adjf(x["p"], x["label"]) if adjf else x["p"]
                    if p is None or not floor <= p < CAP:
                        continue
                    if best is None or p > best[0]:
                        best = (p, x["label"], x.get("src") or "")
            if best:
                p, label, src = best
                k = {"Home win": "h", "Away win": "a"}.get(label)
                real = bool(k and r.get("odds") and r["odds"].get(k))
                out.append({**base, "label": label, "chance": p, "odds": r["odds"][k] if real else 1 / p, "real": real, "key": k, "src": src or "mine"})
        else:
            ch = _chances(r, source)
            if ch is None or not r.get("odds"):
                continue
            ok = [k for k in "hda" if floor <= ch[k] < CAP]
            if ok:
                k = max(ok, key=lambda k: ch[k])
                out.append({**base, "label": {"h": "Home win", "d": "Draw", "a": "Away win"}[k], "chance": ch[k], "odds": r["odds"][k], "real": True, "key": k, "src": source})
    return out


def count_build(cands, n, target=None):
    """The n most likely candidates (best first), or fewer if fewer qualify. With a target, stops once the combined odds reach it."""
    picks, odds, chance = [], 1.0, 1.0
    for c in sorted(cands, key=lambda c: -c["chance"]):
        if len(picks) >= n or (target and odds >= target):
            break
        picks.append(c)
        odds *= c["odds"]
        chance *= c["chance"]
    return {"picks": picks, "odds": odds, "chance": chance, "short": len(picks) < n and not (target and odds >= target), "wanted": n}
