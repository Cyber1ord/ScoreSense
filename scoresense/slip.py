"""Builds an accumulator ("slip") from the model's chances and the bookmaker's real odds."""
LABEL = {"h": "1", "d": "X", "a": "2"}
MIN_CHANCE = {"safe": 0.0, "balanced": 0.45, "adventurous": 0.30}   # lowest model chance allowed per pick


def _best_outcome(row, risk):
    mk, odds = row["markets"], row["odds"]
    if risk == "safe":
        key = max("hda", key=lambda k: mk[k])
    else:
        ok = [k for k in "hda" if mk[k] >= MIN_CHANCE[risk]] or ["h", "d", "a"]
        key = max(ok, key=lambda k: mk[k] * odds[k])   # chance x odds = expected return per 1 staked
    return key


def build_slip(rows, target, risk="balanced", max_picks=None, first_date="", last_date="9999-12-31"):
    """Pick one 1/X/2 per match until the combined odds reach `target`.
    Only matches with a model, real odds and known teams are used. Returns picks, combined odds, combined chance."""
    cands = []
    for r in rows:
        if not (first_date <= r["date"] <= last_date) or not r["markets"] or not r["odds"] or r["unseen"]:
            continue
        k = _best_outcome(r, risk)
        p, o = r["markets"][k], r["odds"][k]
        cands.append({"date": r["date"], "time": r["time"], "league": r["league"], "home": r["home"], "away": r["away"],
                      "pick": LABEL[k], "chance": p, "odds": o, "value": p * o})
    cands.sort(key=lambda c: -(c["chance"] if risk == "safe" else c["value"]))
    picks, odds, chance = [], 1.0, 1.0
    for c in cands:
        if odds >= target or (max_picks and len(picks) >= max_picks):
            break
        picks.append(c)
        odds *= c["odds"]
        chance *= c["chance"]
    return {"picks": picks, "odds": odds, "chance": chance, "reached": bool(picks) and odds >= target}
