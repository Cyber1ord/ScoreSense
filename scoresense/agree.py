"""Do the opinions on a game agree? Opinions: the Market (bookmaker, margin removed), My model (the app's own chances) and Vitibet's tips.
status: "differ" when two opinions back a different result or the Market and My model are more than GAP apart on the favourite;
"agree" when at least two opinions exist and they all back the same result within GAP; "" when there is only one opinion."""
GAP = 0.08


def _fav(p):
    """The favourite among home / draw / away (the model's dict also carries goal markets, which must not count)."""
    if not p:
        return None
    ks = [k for k in ("h", "d", "a") if p.get(k) is not None]
    return max(ks, key=lambda k: p[k]) if len(ks) >= 2 else None


def football(r):
    ops = {"Market": ({"h": r["m_h"], "d": r["m_d"], "a": r["m_a"]} if r.get("m_h") is not None else None),
           "My model": r.get("markets"), "Vitibet": r.get("viti")}
    out = judge({k: v for k, v in ops.items() if v and _fav(v)}, ("h", "d", "a"))
    out["split"] = bool(r.get("split"))
    return out


def basketball(ph_market, ph_app, ph_viti):
    ops = {k: {"h": v, "a": 1 - v} for k, v in (("Market", ph_market), ("My model", ph_app), ("Vitibet", ph_viti)) if v is not None}
    return judge(ops, ("h", "a"))


def judge(ops, keys):
    """ops: name -> {outcome: chance}. Returns {"status", "viti_differs", "favs": {name: (outcome, chance)}}."""
    favs = {k: (_fav(v), v[_fav(v)]) for k, v in ops.items()}
    out = {"status": "", "viti_differs": False, "favs": favs}
    if len(ops) < 2:
        return out
    picks = {f for f, _ in favs.values()}
    differ = len(picks) > 1
    if not differ and "Market" in ops and "My model" in ops:
        top = favs["Market"][0]
        differ = abs(ops["Market"][top] - ops["My model"][top]) > GAP
    out["status"] = "differ" if differ else "agree"
    if "Vitibet" in favs:
        others = {f for k, (f, _) in favs.items() if k != "Vitibet"}
        out["viti_differs"] = bool(others) and favs["Vitibet"][0] not in others
    return out
