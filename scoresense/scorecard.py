"""Scorecard: grades every forecast in the prediction ledger against the real score once the game is finished, and compares
the Market, My model, the App model and ViTiBet on the same games. Nothing here changes a prediction."""
import math
from datetime import date as _date, timedelta
from html import escape

from scoresense import kickoff

NEEDED = 150            # finished games before a winner is named
CLEAR = 0.003           # log-loss gap that counts as a real difference
TEAM_MIN = 8            # games before a team is listed as a pattern
BACKTEST = (("Market", 10822, 0.9897), ("My model", 10822, 0.9898), ("App model", 10822, 1.0094))   # football 1X2 backtest, Sep 2022 to May 2026
NAMES = {"market": "Market", "my_model": "My model", "app": "App model", "app_base": "App model (before news)", "vitibet": "ViTiBet"}


def _result_football(conn, day, home, away):
    d = _date.fromisoformat(day)
    lo, hi = (d - timedelta(days=1)).isoformat(), (d + timedelta(days=1)).isoformat()
    m = conn.execute("SELECT hg, ag FROM matches WHERE home=? AND away=? AND date BETWEEN ? AND ? AND hg IS NOT NULL", (home, away, lo, hi)).fetchone()
    if not m:
        return None
    return "h" if m[0] > m[1] else "a" if m[0] < m[1] else "d"


def _result_basket(conn, day, home, away):
    m = conn.execute("SELECT final_h, final_a FROM viti_bb WHERE date=? AND home=? AND away=? AND final_h IS NOT NULL", (day, home, away)).fetchone()
    if not m:
        m = conn.execute("SELECT hp, ap FROM bb_games WHERE date=? AND home=? AND away=? AND hp IS NOT NULL", (day, home, away)).fetchone()
    if not m or m[0] == m[1]:
        return None
    return "h" if m[0] > m[1] else "a"


def _latest(conn, sport, since):
    """{(date, home, away): {source: {selection: probability}}} using the last forecast stored for each."""
    out = {}
    q = ("SELECT date, home, away, source, selection, probability, created_at FROM prediction_ledger WHERE sport=? AND date>=? ORDER BY rowid")
    try:
        rows = conn.execute(q, (sport, since)).fetchall()
    except Exception:
        return out
    cut = {}
    for d, h, a, src, sel, p, made in rows:
        # only forecasts made BEFORE kick-off count (football: the fixture time; basketball has no time, so the game's own date)
        k = cut.get((d, h, a), 0)
        if k == 0:
            k = cut[(d, h, a)] = (kickoff.kickoff_utc(conn, d, h, a) if sport == "football" else None) or False
        try:
            if k:
                late = kickoff.aware(made) >= k
            else:
                late = len(str(made)) >= 10 and str(made)[4] == "-" and str(made)[:10] > d
        except Exception:
            late = False
        if late:
            continue
        out.setdefault((d, h, a), {}).setdefault(src, {})[sel] = p
    return out


def _fair2(oh, oa):
    if not oh or not oa or oh <= 1 or oa <= 1:
        return None
    ih, ia = 1 / oh, 1 / oa
    return ih / (ih + ia)


def graded(conn, sport, today, days=30):
    """[{key, res, teams, src: {'h','d','a' chances (basketball: h and a)}}] for finished games in the last `days` days."""
    since = (_date.fromisoformat(today) - timedelta(days=days)).isoformat()
    out = []
    for key, srcs in sorted(_latest(conn, sport, since).items()):
        d, h, a = key
        res = _result_football(conn, d, h, a) if sport == "football" else _result_basket(conn, d, h, a)
        if res is None:
            continue
        ch = {}
        for src, sel in srcs.items():
            if sport == "football":
                if all(k in sel for k in ("home", "draw", "away")):
                    ch[src] = {"h": sel["home"], "d": sel["draw"], "a": sel["away"]}
            elif "home" in sel:
                ch[src] = {"h": sel["home"], "a": 1 - sel["home"]}
        if sport == "basketball":
            try:
                o = conn.execute("SELECT odds_h, odds_a FROM bb_odds WHERE date=? AND home=? AND away=?", (d, h, a)).fetchone()
                p = _fair2(o[0], o[1]) if o else None
                if p is not None:
                    ch["market"] = {"h": p, "a": 1 - p}
                v = conn.execute("SELECT p1, p2 FROM viti_bb WHERE date=? AND home=? AND away=?", (d, h, a)).fetchone()
                if v and v[0] is not None and v[1] is not None and v[0] + v[1] > 0:
                    ch["vitibet"] = {"h": v[0] / (v[0] + v[1]), "a": v[1] / (v[0] + v[1])}
            except Exception:
                pass
            if "my_model" not in ch and "app" in ch:
                ch["my_model"] = ch["app"]          # with the AI news applied (or the plain model when there was none)
        out.append({"key": key, "res": res, "src": ch})
    return out


def _score(game, src):
    ch = game["src"][src]
    top = max(ch, key=ch.get)
    p = max(ch.get(game["res"], 0.0), 1e-6)
    return top == game["res"], -math.log(p)


def compare(games, sources):
    """Rows for the sources over the same games (those every listed source has); falls back to each source's own games."""
    have = [s for s in sources if any(s in g["src"] for g in games)]
    common = [g for g in games if all(s in g["src"] for s in have)] if have else []
    same = bool(common)
    rows = []
    for s in have:
        use = common if same else [g for g in games if s in g["src"]]
        sc = [_score(g, s) for g in use]
        n = len(sc)
        rows.append({"source": s, "name": NAMES.get(s, s), "n": n, "right": sum(x[0] for x in sc), "loss": sum(x[1] for x in sc) / n if n else None})
    n_all = len(common) if same else max((r["n"] for r in rows), default=0)
    return rows, same, n_all


def verdict(rows, n):
    if n < NEEDED:
        return f"Too early: {n} finished game{'s' if n != 1 else ''}, about {NEEDED} are needed before a winner is named."
    ok = sorted([r for r in rows if r["loss"] is not None], key=lambda r: r["loss"])
    if len(ok) < 2:
        return "Only one source has results so far."
    if ok[1]["loss"] - ok[0]["loss"] < CLEAR:
        return f"No clear winner: {ok[0]['name']} leads by under {CLEAR}, which is within noise."
    return f"{ok[0]['name']} is ahead on log loss."


def by_kind(fb, bb):
    out = []
    for label, games, src in (("Football 1X2 top pick (My model)", fb, "my_model"), ("Basketball winner (My model)", bb, "my_model")):
        use = [g for g in games if src in g["src"]]
        if use:
            out.append((label, sum(_score(g, src)[0] for g in use), len(use)))
    dc = [g for g in fb if "my_model" in g["src"]]
    if dc:
        hit = 0
        for g in dc:
            ch = g["src"]["my_model"]
            lose = min(ch, key=ch.get)
            hit += g["res"] != lose          # "best double chance" = everything except the least likely result
        out.append(("Football best double chance", hit, len(dc)))
    return out


def calibration(games, src="my_model"):
    bins = [(0.0, 0.5), (0.5, 0.6), (0.6, 0.7), (0.7, 0.8), (0.8, 1.01)]
    out = []
    for lo, hi in bins:
        use = [g for g in games if src in g["src"] and lo <= max(g["src"][src].values()) < hi]
        if use:
            said = sum(max(g["src"][src].values()) for g in use) / len(use)
            came = sum(_score(g, src)[0] for g in use) / len(use)
            out.append((f"{int(lo * 100)}-{min(int(hi * 100), 100)}%", len(use), said, came))
    return out


def by_team(conn, games, src="my_model"):
    teams = {}
    for g in games:
        if src not in g["src"]:
            continue
        ok = _score(g, src)[0]
        for t in (g["key"][1], g["key"][2]):
            r = teams.setdefault(t, [0, 0])
            r[0] += ok
            r[1] += 1
    return sorted(((t, a, n) for t, (a, n) in teams.items() if n >= TEAM_MIN), key=lambda x: x[1] / x[2])


def _pct(x):
    return f"{x * 100:.0f}%"


def _table(rows, best=None):
    t = "<table class='pt'><tr><th></th><th>Games</th><th>Right</th><th>Log loss</th></tr>"
    for r in rows:
        star = " ★" if best == r["source"] else ""
        right = f"{_pct(r['right'] / r['n'])}" if r["n"] else "–"
        loss = f"{r['loss']:.4f}{star}" if r["loss"] is not None else "–"
        t += f"<tr><td>{escape(r['name'])}</td><td>{r['n']}</td><td>{right}</td><td>{loss}</td></tr>"
    return t + "</table>"


def render(conn, today, days=30):
    fb, bb = graded(conn, "football", today, days), graded(conn, "basketball", today, days)
    out = ("<h1>Score<i>card</i></h1><p class='mut'>Every forecast the app saved before kick-off, marked against the real score. "
           f"Last {days} days, finished games only. Lower log loss is better.</p>")
    rows, same, n = compare(bb, ["market", "my_model", "app_base", "vitibet"])
    best = min((r for r in rows if r["loss"] is not None), key=lambda r: r["loss"])["source"] if rows and n >= NEEDED else None
    out += "<div class='card'><b>Basketball winner: who wins?</b>" + (_table(rows, best) if rows else "<p class='mut'>No finished basketball games with a saved forecast yet. They fill in as games finish.</p>")
    out += (f"<p class='mut'>{escape(verdict(rows, n))}" + ("" if same or not rows else " (Sources have different games here, so compare with care.)") + "</p>"
            "<p class='mut'>My model is the app's line with the AI injury news applied. The App model row appears for games predicted after the news was added.</p></div>")
    rows, same, n = compare(fb, ["market", "my_model", "app"])
    best = min((r for r in rows if r["loss"] is not None), key=lambda r: r["loss"])["source"] if rows and n >= NEEDED else None
    out += "<div class='card'><b>Football 1X2: live games</b>" + (_table(rows, best) if rows else "<p class='mut'>No finished football games with a saved forecast yet.</p>")
    out += f"<p class='mut'>{escape(verdict(rows, n))}</p>"
    out += ("<p><b>Backtest (Sep 2022 to May 2026)</b></p><table class='pt'><tr><th></th><th>Games</th><th>Log loss</th></tr>"
            + "".join(f"<tr><td>{n_}</td><td>{g:,}</td><td>{ll:.4f}</td></tr>" for n_, g, ll in BACKTEST) + "</table></div>")
    kinds = by_kind(fb, bb)
    if kinds:
        out += "<div class='card'><b>By kind of pick</b><table class='pt'>" + "".join(
            f"<tr><td>{escape(k)}</td><td>{_pct(r / n)}</td><td class='mut'>{r} of {n}</td></tr>" for k, r, n in kinds) + "</table>"
        cal = calibration(fb)
        if cal:
            out += "<p><b>Said v came true (football, My model's top pick)</b></p><table class='pt'><tr><th>Said</th><th>Games</th><th>Avg said</th><th>Came true</th></tr>" + "".join(
                f"<tr><td>{b}</td><td>{n}</td><td>{_pct(s)}</td><td>{_pct(c)}</td></tr>" for b, n, s, c in cal) + "</table>"
        out += "</div>"
    teams = by_team(conn, fb + bb)
    out += "<div class='card'><b>By team: where My model keeps missing</b>"
    if teams:
        out += "<table class='pt'>" + "".join(f"<tr><td>{escape(t)}</td><td>{a} of {n} right</td></tr>" for t, a, n in teams[:10]) + "</table>"
    out += f"<p class='mut'>A team is listed only after {TEAM_MIN} or more games, so one bad result is not treated as a pattern.</p></div>"
    return out


def mark(pick, res):
    """HTML pill for a finished game: pick and res are 'h'/'d'/'a'."""
    if pick is None or res is None:
        return ""
    ok = pick == res
    return f"<span class='pill {'ok' if ok else 'no'}'>{'✓ CAME TRUE' if ok else '✗ MISSED'}</span>"
