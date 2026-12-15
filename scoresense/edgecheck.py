"""Three honest checks on whether anything here really beats the bookmaker:
1. closing-line value: did the price you followed get better or worse before kick-off?
2. slip overlap: legs that are not independent (same game) and result legs that all lose on a draw.
3. model auditor: is each model still earning its place against the market on recent games?"""
import math
from datetime import date as _date

DRAW_LEGS = ("Win/Draw/Win", "Win with 1UP", "Win with 2UP")
AUDIT_MIN = 100            # recent graded games needed before a model is judged
AUDIT_WINDOW = 300


def clv(conn):
    """Games you followed on the slip (price taken, saved at the time) against the last price the app saw before kick-off, same feed.
    CLV = price taken / closing price - 1; above 0 means you got a better price than the close."""
    items = []
    try:
        rows = conn.execute("SELECT date, home, away, slip_pick, odds_h, odds_d, odds_a, added_at FROM tracked "
                            "WHERE slip_pick IN ('h','d','a') AND odds_h IS NOT NULL").fetchall()
    except Exception:
        return {"n": 0}
    sel = {"h": "home", "d": "draw", "a": "away"}
    for r in rows:
        taken = {"h": r[4], "d": r[5], "a": r[6]}[r[3]]
        try:
            last = conn.execute("SELECT odds, observed_at FROM odds_snapshots WHERE sport='football' AND market='1x2' AND date=? AND home=? AND away=? AND selection=? "
                                "ORDER BY rowid DESC LIMIT 1", (r[0], r[1], r[2], sel[r[3]])).fetchone()
        except Exception:
            return {"n": 0}
        if not last or not taken or taken <= 1 or (r[7] and last[1][:10] < r[7][:10]):
            continue
        items.append({"home": r[1], "away": r[2], "pick": r[3], "taken": taken, "close": last[0], "clv": taken / last[0] - 1})
    if not items:
        return {"n": 0}
    v = [i["clv"] for i in items]
    mean = sum(v) / len(v)
    se = (math.sqrt(sum((x - mean) ** 2 for x in v) / (len(v) - 1)) / math.sqrt(len(v))) if len(v) > 1 else float("nan")
    return {"n": len(v), "mean": mean, "beat": sum(1 for x in v if x > 0.001) / len(v), "low": mean - 1.96 * se if se == se else None,
            "high": mean + 1.96 * se if se == se else None, "items": items[-8:][::-1]}


def slip_overlap(conn):
    """Per pending or settled ticket: legs sharing a game (not independent, so the product overstates the chance), and how many result legs lose on a draw."""
    out = []
    try:
        legs = conn.execute("SELECT ticket, home, away, market, pick, odds, model_p, result FROM my_picks WHERE partial=0 ORDER BY rowid").fetchall()
    except Exception:
        return out
    by = {}
    for r in legs:
        by.setdefault(r[0], []).append(r)
    for t, ls in by.items():
        games = {}
        for r in ls:
            games.setdefault((r[1], r[2]), []).append(r)
        same = [g for g, x in games.items() if len(x) > 1]
        draw = sum(1 for r in ls if r[3] in DRAW_LEGS)
        p = lambda r: r[6] if r[6] is not None else (min(0.99, 1 / r[5] / 1.05) if r[5] and r[5] > 1 else None)
        naive = honest = 1.0
        ok = True
        for g, x in games.items():
            ps = [p(r) for r in x]
            if any(q is None for q in ps):
                ok = False
                break
            for q in ps:
                naive *= q
            honest *= min(ps)           # legs on one game cannot all win less often than the hardest one: the hardest leg is the ceiling
        out.append({"ticket": t, "legs": len(ls), "same_game": [f"{a} v {b}" for a, b in same], "draw_legs": draw,
                    "naive": naive if ok else None, "ceiling": honest if ok else None, "pending": any(r[7] == "Pending" for r in ls)})
    return [o for o in out if o["same_game"] or (o["draw_legs"] >= 5 and o["draw_legs"] >= 0.6 * o["legs"])][-10:][::-1]


def audit(conn):
    """One line per model: is it earning its place? Uses the saved predictions that have been graded against the market."""
    from scoresense import feedback, stack
    out = []
    try:
        items = [t for t in feedback.graded_predictions(conn) if t["m_h"] is not None][:AUDIT_WINDOW]
    except Exception:
        items = []
    if len(items) < AUDIT_MIN:
        out.append({"name": "App model", "state": "collecting", "text": f"{len(items)} of {AUDIT_MIN} graded games with a saved market line before it can be judged."})
    else:
        ll = lambda p, r: -math.log(max(p[r], 1e-9))
        a = [ll((t["p_h"], t["p_d"], t["p_a"]), t["res"]) for t in items]
        m = [ll((t["m_h"], t["m_d"], t["m_a"]), t["res"]) for t in items]
        d = [x - y for x, y in zip(a, m)]
        mean = sum(d) / len(d)
        se = math.sqrt(sum((x - mean) ** 2 for x in d) / (len(d) - 1)) / math.sqrt(len(d))
        worse = mean - 1.96 * se > 0
        out.append({"name": "App model", "state": "off" if worse else "on",
                    "text": (f"Over the last {len(d)} graded games it is worse than the market by {mean:.3f} (clear). It should not be trusted on its own." if worse else
                             f"Over the last {len(d)} graded games the gap to the market is {mean:+.3f}, not clear either way.")})
    try:
        w, n, _how = stack.model_weight(conn)
    except Exception:
        w, n = None, 0
    if w is not None:
        out.append({"name": "Weight on the App inside My model", "state": "off" if w < 0.05 else "on",
                    "text": f"{w * 100:.0f}% (learned from {n} games). {'It is effectively switched off: My model is the market price.' if w < 0.05 else 'It still adds something to the market price.'}"})
    from scoresense import lab
    res = lab.saved(conn)
    if res:
        ready = any((res.get(k) or {}).get("ready") for k in ("calibration", "boost", "basketball"))
        out.append({"name": "Lab corrections", "state": "on" if ready else "off", "text": "A Lab test beat the market." if ready else "No Lab test has beaten the market, so none is used."})
    return out


def audit_card(conn):
    from html import escape
    rows = audit(conn)
    mark = {"on": ("ON", "ok"), "off": ("OFF", "no"), "collecting": ("WAITING", "no")}
    body = "".join(f"<div style='margin:8px 0'><span class='pill {mark[r['state']][1]}'>{mark[r['state']][0]}</span> <b>{escape(r['name'])}</b><br><span class='mut'>{escape(r['text'])}</span></div>" for r in rows)
    return ("<div class='card'><h3>Model auditor</h3>" + body + "<p class='mut'>Each model has to keep earning its place against the market on recent games. "
            "When one stops, it is shown here as OFF so you know not to lean on it.</p></div>")


def clv_card(conn):
    c = clv(conn)
    if not c["n"]:
        return ("<div class='card'><h3>Closing-line value</h3><p class='mut'>Waiting for data. When you put a game on My slip, the app saves the price you followed. "
                "After kick-off it compares that with the last price it saw. Doing better than the close, again and again, is the clearest sign of a real edge. "
                "It needs a few finished games with saved prices.</p></div>")
    from html import escape
    rng = f" (range {c['low'] * 100:+.1f}% to {c['high'] * 100:+.1f}%)" if c.get("low") is not None else ""
    rows = "".join(f"<tr><td style='text-align:left'>{escape(i['home'])} v {escape(i['away'])}<br><span class='mut'>{ {'h': 'Home', 'd': 'Draw', 'a': 'Away'}[i['pick']] }</span></td>"
                   f"<td>{i['taken']:.2f}</td><td>{i['close']:.2f}</td><td>{i['clv'] * 100:+.1f}%</td></tr>" for i in c["items"])
    return (f"<div class='card'><h3>Closing-line value</h3><div class='grid'><div><span class='mut'>Average</span><br><b style='font-size:24px'>{c['mean'] * 100:+.1f}%</b></div>"
            f"<div><span class='mut'>Beat the close</span><br><b style='font-size:24px'>{c['beat'] * 100:.0f}%</b></div></div>"
            f"<p class='mut'>{c['n']} game{'s' if c['n'] != 1 else ''}{rng}. Positive means the price you followed was better than the last price before kick-off. Few games move the average a lot, so wait for 100+.</p>"
            f"<table class='pt'><tr><th style='text-align:left'>Game</th><th>You</th><th>Close</th><th>CLV</th></tr>{rows}</table></div>")


def overlap_card(conn):
    from html import escape
    rows = slip_overlap(conn)
    if not rows:
        return ""
    pc = lambda x: "-" if x is None else f"{x * 100:.1f}%"
    body = ""
    for r in [x for x in rows if x["same_game"]]:
        body += (f"<div style='margin:8px 0'><b>{escape(r['ticket'])}</b> · {r['legs']} legs<br><span class='mut'>two or more legs on the same game ("
                 + ", ".join(escape(g) for g in r["same_game"][:2]) + f"): their chances are not independent, so multiplying them ({pc(r['naive'])}) is wrong; "
                 f"the true chance cannot be above {pc(r['ceiling'])}</span></div>")
    heavy = [x for x in rows if x["draw_legs"] >= 5 and x["draw_legs"] >= 0.6 * x["legs"]]
    if heavy:
        body += (f"<div style='margin:8px 0'><b>{len(heavy)} ticket(s)</b> are mostly result legs (Home or Away win) that all lose on a draw: "
                 "one drawn game can sink them together. Double chance legs cover that.</div>")
    return "<div class='card'><h3>Slip overlap check</h3>" + body + "<p class='mut'>Multiplying leg chances assumes the legs do not affect each other. That is only true for different games.</p></div>"
