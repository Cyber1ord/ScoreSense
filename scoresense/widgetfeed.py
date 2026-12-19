"""The list the phone's home-screen widget shows: the top teams to win, football and basketball.

A team is listed when the bookmaker pays at least MIN_ODDS for it to win, in a game that has not started and kicks off
within the next 24 hours. They are ranked by My model's chance to win (not by the price). Only the team and the price
are kept. A team with no bookmaker price is never listed. Written as a small JSON file the widget reads."""
import datetime as dt
import json
import os

from scoresense import kickoff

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
        for team, price, chance in ((h, oh, p.get("p_home")), (a, oa, p.get("p_away"))):
            if price and price >= MIN_ODDS and chance is not None:
                out.append((chance, team, round(float(price), 2)))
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
            "basketball": _top(_basketball(bb, conn, today, n))}


def save(path, feed):
    """Writes the feed whole or not at all, so the widget never reads half a file."""
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(feed, f)
    os.replace(tmp, path)
