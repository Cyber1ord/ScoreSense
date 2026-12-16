"""Do the opinions on a game agree? Opinions: the Market (bookmaker, margin removed), My model (the app's own chances) and Vitibet's tips.
status: "differ" when two opinions back a different result or the Market and My model are more than GAP apart on the favourite (the raw App model counts as its own opinion);
"agree" when at least two opinions exist and they all back the same result within GAP; "" when there is only one opinion."""
GAP = 0.08


def _fav(p):
    """The favourite among home / draw / away (the model's dict also carries goal markets, which must not count)."""
    if not p:
        return None
    ks = [k for k in ("h", "d", "a") if p.get(k) is not None]
    return max(ks, key=lambda k: p[k]) if len(ks) >= 2 else None


MISS_MIN_EDGE, MISS_MIN_P, MISS_MAX_MARKET = 0.04, 0.25, 0.40      # a long shot: the market gives it 40% or less, and a model puts it at least 4 points higher


def edges(r, names=None):
    """How far each model sits above the market on its best outcome: [{model, outcome, p, market, gap, fair, miss}], biggest gap first.
    Needs the market chances; a model counts only where it is above the market."""
    if r.get("m_h") is None:
        return []
    mk = {"h": r["m_h"], "d": r["m_d"], "a": r["m_a"]}
    names = names or {}
    out = []
    for key, label in (("markets", "My model"), ("viti", "Vitibet"), ("elo", "ELO")):
        m = r.get(key)
        if not m or any(m.get(k) is None for k in "hda"):
            continue
        k = max("hda", key=lambda o: m[o] - mk[o])
        gap = m[k] - mk[k]
        if gap <= 0:
            continue
        out.append(dict(model=names.get(label, label), outcome=k, p=m[k], market=mk[k], gap=gap, fair=1 / m[k] if m[k] else None,
                        miss=mk[k] <= MISS_MAX_MARKET and gap >= MISS_MIN_EDGE and m[k] >= MISS_MIN_P))
    return sorted(out, key=lambda e: -e["gap"])


DRAW_HIGH, DRAW_GAP, DRAW_CLOSE = 0.27, 0.04, 0.12       # Draw watch: a high draw chance, or a model putting the draw 4 points above the market


def draw_watch(r, high=DRAW_HIGH, gap=DRAW_GAP):
    """None, or the game's draw view when it deserves a look: {p, market, gap, fair, reasons}. p is My model's draw chance (Vitibet's when My model has none)."""
    m = r.get("markets") or r.get("viti")
    if not m or m.get("d") is None:
        return None
    p, mk = m["d"], r.get("m_d")
    diff = None if mk is None else p - mk
    reasons = []
    if p >= high:
        reasons.append("draw chance is high")
    if diff is not None and diff >= gap:
        reasons.append(f"draw {diff * 100:+.0f} above the market")
    if not reasons:
        return None
    if m.get("h") is not None and m.get("a") is not None and abs(m["h"] - m["a"]) <= DRAW_CLOSE:
        reasons.append("teams close")
    return dict(p=p, market=mk, gap=diff, fair=1 / p if p else None, reasons=reasons)


def football(r):
    bl = r.get("blend")
    mine = {"h": bl[0], "d": bl[1], "a": bl[2]} if bl else r.get("markets")           # My model = the chances it really uses (the blend), not the raw app model
    app = r.get("markets")
    if app and mine and all(abs(app[k] - mine[k]) < 1e-9 for k in "hda"):
        app = None                                                                      # same numbers: one box is enough
    ops = {"Market": ({"h": r["m_h"], "d": r["m_d"], "a": r["m_a"]} if r.get("m_h") is not None else None),
           "My model": mine, "App model": app, "Vitibet": r.get("viti")}
    out = judge({k: v for k, v in ops.items() if v and _fav(v)}, ("h", "d", "a"))
    out["split"] = bool(r.get("split"))
    out["miss"] = any(e["miss"] for e in edges(r))
    out["dw"] = draw_watch(r) is not None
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
