"""The list the phone's home-screen widget shows: the top teams to win, football and basketball.

A team is listed when the bookmaker pays at least MIN_ODDS for it to win, in a game that has not started and kicks off
within the next 24 hours. They are ranked by My model's chance to win (not by the price). Only the team and the price
are kept. A team with no bookmaker price is never listed. Written as a small JSON file the widget reads."""
import datetime as dt
import json
import os

from scoresense import confidence, kickoff

MIN_ODDS = 1.80
TOP = 5
HOURS = 24


def _kick(row):
    """Kick-off as an aware UTC time from the row's UK-local date and time; None when the time is not known."""
    t = (row.get("time") or "").strip()
    try:
        d = dt.date.fromisoformat(str(row["date"]))
        hh, mm = (int(x) for x in t.split(":")[:2])
    except Exception:
        return None
    return dt.datetime(d.year, d.month, d.day, hh, mm, tzinfo=dt.timezone.utc) - dt.timedelta(hours=kickoff.uk_offset_hours(d))


def _football(rows, now):
    out = []
    for r in rows or []:
        o, b = r.get("odds"), r.get("blend")
        k = _kick(r)
        if not o or not b or k is None or not (now <= k <= now + dt.timedelta(hours=HOURS)):
            continue
        for team, price, p in ((r["home"], o.get("h"), b[0]), (r["away"], o.get("a"), b[2])):
            if price and price >= MIN_ODDS and p is not None:
                out.append((p, team, round(float(price), 2)))
    return out


def _fair(oh, oa):
    """The bookmaker's home-win chance with the margin taken out. The basketball model has not beaten this line (218 games: 0.539 against 0.515, lower is better),
    and where it claimed 3 to 30% more than the price its picks won 47%, not the 66% it said. Ranking by its own claim picked exactly those games."""
    if not oh or not oa or oh <= 1 or oa <= 1:
        return None
    return (1 / oh) / (1 / oh + 1 / oa)


def _basketball(bb, conn, today, now):
    days = {str(today), str((dt.date.fromisoformat(str(today)) + dt.timedelta(days=1)))}
    out = []
    try:
        prices = conn.execute("SELECT date, home, away, odds_h, odds_a FROM bb_odds").fetchall()
    except Exception:
        return out
    for d, h, a, oh, oa in prices:
        p = (bb or {}).get((d, h, a))
        if d not in days or not p:
            continue
        fair = _fair(oh, oa)
        if fair is None:
            continue
        for team, price, chance in ((h, oh, fair), (a, oa, 1 - fair)):
            if price and price >= MIN_ODDS and chance is not None:
                out.append((chance, team, round(float(price), 2)))
    return out


MIN_CHANCE = 0.50
MAX_PAYOUT = 1.30   # chance x price above this is a bad price (a typo or a wrong match), never a real edge: the leg is left out


def _ms(t):
    return int(t.timestamp() * 1000)


def _bb_kick(conn, d, h, a, today):
    """When a basketball game starts: Vitibet's listed time (UK clock, like the football list). A game with no listed time counts as unstarted only from the next day on."""
    try:
        r = conn.execute("SELECT time FROM viti_bb WHERE date=? AND home=? AND away=?", (d, h, a)).fetchone()
    except Exception:
        r = None
    k = _kick({"date": d, "time": (r[0] if r else "") or ""})
    if k is not None:
        return k
    if str(d) > str(today):
        day = dt.date.fromisoformat(str(d))
        return dt.datetime(day.year, day.month, day.day, tzinfo=dt.timezone.utc) - dt.timedelta(hours=kickoff.uk_offset_hours(day))
    return None


def _pool(rows, bb, conn, today, now):
    """Every game for the random picker, from every division the app has: one win leg each, the team My model likes more, at the bookmaker's price.
    Only games dated today, and only picks the model puts above 50%. Each leg carries its chance (p), grade and kick-off (k, ms), so the phone can drop games that have started."""
    out = []
    for r in rows or []:
        o, b, k = r.get("odds"), r.get("blend"), _kick(r)
        if not o or not b or k is None or k <= now or str(r.get("date")) != str(today):
            continue
        home = b[0] >= b[2]
        p, price = (b[0], o.get("h")) if home else (b[2], o.get("a"))
        if not price or p < MIN_CHANCE or p * float(price) > MAX_PAYOUT:
            continue
        g = confidence.grade(p, r.get("risk"), (r.get("mi") or {}).get("score"))
        out.append({"sport": "football", "d": str(r["date"]), "h": r["home"], "a": r["away"], "team": r["home"] if home else r["away"],
                    "label": "Home win" if home else "Away win", "odds": round(float(price), 2), "letter": g["letter"], "p": round(float(p), 4), "k": _ms(k), "lg": str(r.get("league") or "")})
    try:
        prices = conn.execute("SELECT date, home, away, odds_h, odds_a, league FROM bb_odds WHERE date = ?", (str(today),)).fetchall()
    except Exception:
        prices = []
    for d, h, a, oh, oa, lg in prices:
        pr = (bb or {}).get((d, h, a))
        fair = _fair(oh, oa)
        if not pr or fair is None:
            continue
        home = fair >= 0.5
        p, price = (fair, oh) if home else (1 - fair, oa)
        k = _bb_kick(conn, d, h, a, today)
        if not price or p < MIN_CHANCE or p * float(price) > MAX_PAYOUT or k is None or k <= now:
            continue
        g = confidence.grade(p)
        out.append({"sport": "basketball", "d": d, "h": h, "a": a, "team": h if home else a,
                    "label": "Home win" if home else "Away win", "odds": round(float(price), 2), "letter": g["letter"], "p": round(float(p), 4), "k": _ms(k), "lg": str(lg or "")})
    return out


def _top(items):
    best = {}
    for p, team, price in sorted(items, reverse=True):
        best.setdefault(team, (p, team, price))
    return [{"team": t, "odds": o} for _, t, o in sorted(best.values(), reverse=True)[:TOP]]


def build(football_rows, bb, conn, today, now=None):
    """{"updated", "football": [{"team","odds"}], "basketball": [...]}, each strongest first, at most TOP long."""
    n = kickoff.aware(now) if now is not None else dt.datetime.now(dt.timezone.utc)
    if isinstance(now, str):
        n = dt.datetime.fromisoformat(now)
    return {"updated": n.isoformat(timespec="minutes"),
            "football": _top(_football(football_rows, n)),
            "basketball": _top(_basketball(bb, conn, today, n)),
            "pool": _pool(football_rows, bb, conn, today, n)}


def save(path, feed):
    """Writes the feed whole or not at all, so the widget never reads half a file."""
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(feed, f)
    os.replace(tmp, path)
