"""Your style: what kinds of pick and what size of odds the user really plays (read from his graded slips), and a shortlist of the
games whose picks fit it, best first."""
from scoresense import learn

DEFAULT_FLOOR = 0.85
MIN_FLOOR = 0.85      # same rule as the slip builder: nothing under 85% is ever shortlisted
CEILING = 0.96        # above this the fair odds are under about 1.04: nothing a bookmaker will really pay
BEST_PER_GAME = 2


def profile(conn):
    """{'n': graded legs, 'kinds': kinds he plays (5%+ of his legs), 'odds_lo'/'odds_hi': his 10th and 75th percentile odds (the odds he usually plays up to),
    'floor': the chance a pick needs to look like one of his (what his longest usual odds imply)}."""
    odds, kinds = [], {}
    for r in conn.execute("SELECT home, away, market, pick, odds FROM my_picks WHERE result IN ('Won','Lost')"):
        if r["odds"] and r["odds"] > 1:
            odds.append(r["odds"])
        k = learn.kind_of(learn.leg_label(r["market"], r["pick"], r["home"], r["away"]))
        if k:
            kinds[k] = kinds.get(k, 0) + 1
    n = len(odds)
    total = sum(kinds.values()) or 1
    keep = {k for k, v in kinds.items() if v / total >= 0.05}
    if not n:
        return {"n": 0, "kinds": set(learn.KINDS), "odds_lo": None, "odds_hi": None, "floor": DEFAULT_FLOOR}
    odds.sort()
    lo, hi = odds[int(0.1 * (n - 1))], odds[int(0.75 * (n - 1))]
    return {"n": n, "kinds": keep or set(learn.KINDS), "odds_lo": lo, "odds_hi": hi, "floor": max(MIN_FLOOR, min(0.9, 1 / hi / 1.05))}


def shortlist(items, prof, limit=60):
    """items = [(match row, adjusted breakdown groups)]. Picks at or above his floor, in kinds he plays, best two per game, best chance first."""
    out = []
    for row, groups in items:
        found = []
        for g in groups:
            for x in g["rows"]:
                if prof["floor"] <= x["p"] <= CEILING and learn.kind_of(x["label"]) in prof["kinds"]:
                    found.append(x)
        for x in sorted(found, key=lambda x: -x["p"])[:BEST_PER_GAME]:
            out.append({"home": row["home"], "away": row["away"], "date": row["date"], "time": row.get("time") or "", "league": row["league"],
                        "label": x["label"], "p": x["p"], "src": x["src"], "fair_odds": 1 / x["p"], "kind": learn.kind_of(x["label"])})
    return sorted(out, key=lambda o: (-o["p"], o["date"], o["home"]))[:limit]
