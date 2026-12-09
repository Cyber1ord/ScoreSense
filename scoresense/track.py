"""Follow-up: remember what App and Market said for every match put on the slip, then grade it once the real score is in."""
from datetime import date as _date, timedelta

SCHEMA = """
CREATE TABLE IF NOT EXISTS tracked (
    date TEXT, time TEXT, league TEXT, home TEXT, away TEXT,
    app_pick TEXT, app_p REAL, market_pick TEXT, market_p REAL,
    slip_pick TEXT, slip_src TEXT, odds_h REAL, odds_d REAL, odds_a REAL, added_at TEXT,
    UNIQUE(date, home, away)
);
"""
NAMES = {"h": "Home win", "d": "Draw", "a": "Away win"}


def _top(ch):
    return None if not ch else max("hda", key=ch.get)


def record(conn, r, slip_pick, slip_src, added_at=""):
    """Save both lines for a match as they stand now. The first snapshot is kept; a changed slip pick is updated."""
    app = None if r.get("unseen") else r.get("markets")
    mk = None if r.get("m_h") is None else {"h": r["m_h"], "d": r["m_d"], "a": r["m_a"]}
    o = r.get("odds") or {}
    conn.execute("INSERT OR IGNORE INTO tracked VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                 (r["date"], r["time"], r["league"], r["home"], r["away"],
                  _top(app), app and app[_top(app)], _top(mk), mk and mk[_top(mk)],
                  slip_pick, slip_src, o.get("h"), o.get("d"), o.get("a"), added_at))
    conn.execute("UPDATE tracked SET slip_pick=?, slip_src=? WHERE date=? AND home=? AND away=?",
                 (slip_pick, slip_src, r["date"], r["home"], r["away"]))


def _result(conn, t):
    """Real result 'h'/'d'/'a' and score, or None. Allows the date to differ by a day between sources."""
    d = _date.fromisoformat(t["date"])
    lo, hi = (d - timedelta(days=1)).isoformat(), (d + timedelta(days=1)).isoformat()
    m = conn.execute("SELECT hg, ag FROM matches WHERE home=? AND away=? AND date BETWEEN ? AND ? AND hg IS NOT NULL",
                     (t["home"], t["away"], lo, hi)).fetchone()
    if not m:
        return None
    return ("h" if m["hg"] > m["ag"] else "a" if m["hg"] < m["ag"] else "d"), f"{m['hg']}-{m['ag']}"


def graded(conn):
    """Every tracked match, newest first, with the real result when known and a hit flag for each line."""
    out = []
    for t in conn.execute("SELECT * FROM tracked ORDER BY date DESC, time DESC, home").fetchall():
        t = dict(t)
        res = _result(conn, t)
        t["result"], t["score"] = res if res else (None, None)
        for k in ("app", "market", "slip"):
            pick = t[f"{k}_pick"]
            t[f"{k}_hit"] = None if (res is None or pick is None) else pick == res[0]
        out.append(t)
    return out


def summary(items):
    """Hit counts per line over graded matches, plus who was right when App and Market disagreed."""
    s = {}
    for k in ("app", "market", "slip"):
        done = [t for t in items if t[f"{k}_hit"] is not None]
        s[k] = (sum(t[f"{k}_hit"] for t in done), len(done))
    diff = [t for t in items if t["app_hit"] is not None and t["market_hit"] is not None and t["app_pick"] != t["market_pick"]]
    s["differ"] = (sum(t["app_hit"] for t in diff), sum(t["market_hit"] for t in diff), len(diff))
    return s


def backfill(conn):
    """Picks already on the slip before tracking existed: keep the line that was followed, the other line is unknown."""
    for p in conn.execute("SELECT * FROM slip_picks WHERE NOT EXISTS (SELECT 1 FROM tracked t WHERE t.date=slip_picks.date AND t.home=slip_picks.home AND t.away=slip_picks.away)").fetchall():
        app = (p["pick"], p["chance"]) if p["source"] == "app" else (None, None)
        mk = (p["pick"], p["chance"]) if p["source"] == "market" else (None, None)
        conn.execute("INSERT OR IGNORE INTO tracked VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                     (p["date"], p["time"], p["league"], p["home"], p["away"], app[0], app[1], mk[0], mk[1],
                      p["pick"], p["source"], None, None, None, ""))
