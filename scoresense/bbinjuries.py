"""NBA and WNBA injury lists from ESPN's public feed (free, no key), saved on every refresh so they can be graded later.
Shown on the game card only. They change no chance: the market price the app uses for basketball already has the injuries in it."""
import json
from datetime import date, datetime, timedelta

from scoresense.bloader import ESPN, UA

LEAGUES = {"NBA": "nba", "WNBA": "wnba"}
SCHEMA = """
CREATE TABLE IF NOT EXISTS bb_injuries (
    snap TEXT, league TEXT, team TEXT, player TEXT, status TEXT, detail TEXT, back TEXT, fetched TEXT,
    UNIQUE(snap, team, player)
);
"""
OUT = "Out"


def ensure(conn):
    conn.executescript(SCHEMA)


def parse(text):
    """[(team, player, status, what, expected return date or '')] from ESPN's injuries answer."""
    out = []
    for t in json.loads(text).get("injuries") or []:
        for p in t.get("injuries") or []:
            name = (p.get("athlete") or {}).get("displayName")
            if not (t.get("displayName") and name and p.get("status")):
                continue
            d = p.get("details") or {}
            side = d.get("side") if d.get("side") not in (None, "Not Specified") else ""
            what = " ".join(x for x in (side, d.get("type") or "") if x).strip()
            out.append((t["displayName"], name, p["status"], what[:40], str(d.get("returnDate") or "")[:10]))
    return out


def run(conn, fetch, today):
    """Today's list for each league, replacing an earlier read of the same day. Returns (players saved, errors). A league out of season answers with an empty list."""
    ensure(conn)
    n, errs = 0, []
    now = datetime.now().isoformat(timespec="minutes")
    for lg, sport in LEAGUES.items():
        try:
            rows = parse(fetch(f"{ESPN}/{sport}/injuries", headers=UA))
        except Exception as err:
            errs.append(f"{lg} injuries: {str(err)[:120]}")
            continue
        if rows:
            conn.execute("DELETE FROM bb_injuries WHERE snap=? AND league=?", (today, lg))
        for team, player, status, what, back in rows:
            n += conn.execute("INSERT OR REPLACE INTO bb_injuries VALUES (?,?,?,?,?,?,?,?)", (today, lg, team, player, status, what, back, now)).rowcount
    conn.commit()
    return n, errs


def for_game(conn, day, home, away):
    """{"home": [...], "away": [...], "snap"} for a coming game under the score feed's team names, or None when no list from the two days before it exists."""
    try:
        d = date.fromisoformat(str(day))
        r = conn.execute("SELECT MAX(snap) FROM bb_injuries WHERE snap BETWEEN ? AND ?", ((d - timedelta(days=2)).isoformat(), d.isoformat())).fetchone()
        if not r or not r[0]:
            return None
        side = lambda t: [tuple(x) for x in conn.execute("SELECT player, status, detail, back FROM bb_injuries WHERE snap=? AND team=? ORDER BY status<>?, player", (r[0], t, OUT))]
        h, a = side(home), side(away)
    except Exception:
        return None
    return {"home": h, "away": a, "snap": r[0]} if h or a else None
