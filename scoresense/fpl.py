"""Premier League team news from the public Fantasy Premier League feed: who is injured, doubtful or suspended.
Shown beside a match as a warning. It is NOT fed into the prediction (there is no history to test it on)."""
import json

from scoresense.elo import Names

URL = "https://fantasy.premierleague.com/api/bootstrap-static/"
UA = {"User-Agent": "Mozilla/5.0 (Linux; Android 12) ScoreSense/1.0"}
SCHEMA = """
CREATE TABLE IF NOT EXISTS fpl_news (
    team TEXT, player TEXT, status TEXT, chance INTEGER, news TEXT, points INTEGER, minutes INTEGER, saved_at TEXT
);
"""
FPL_TEAMS = {"Man Utd": "Man United", "Spurs": "Tottenham", "Nott'm Forest": "Nott'm Forest", "Wolves": "Wolves"}
STATUS = {"i": "injured", "d": "doubtful", "s": "suspended", "u": "unavailable", "n": "not in squad"}


def parse(text):
    """Players who are not fully fit, with their club name as FPL spells it."""
    data = json.loads(text)
    teams = {t["id"]: t["name"] for t in data["teams"]}
    out = []
    for p in data["elements"]:
        if p.get("status") in (None, "a"):
            continue
        out.append({"team": teams.get(p["team"], ""), "player": p.get("web_name", ""), "status": p["status"],
                    "chance": p.get("chance_of_playing_next_round"), "news": (p.get("news") or "").strip(),
                    "points": p.get("total_points") or 0, "minutes": p.get("minutes") or 0})
    return out


def run_fpl(conn, fetch, today):
    """Replace the saved list with the current one. Returns (players saved, errors)."""
    conn.executescript(SCHEMA)
    try:
        rows = parse(fetch(URL, headers=UA))
    except Exception as err:
        return 0, [f"FPL: {err}"]
    known = {r[0] for r in conn.execute("SELECT DISTINCT home FROM matches WHERE league='E0'")}
    names = Names(known)
    conn.execute("DELETE FROM fpl_news")
    for r in rows:
        team = FPL_TEAMS.get(r["team"], r["team"])
        conn.execute("INSERT INTO fpl_news VALUES (?,?,?,?,?,?,?,?)",
                     (names.canon(team), r["player"], r["status"], r["chance"], r["news"], r["points"], r["minutes"], today))
    conn.commit()
    return len(rows), []


def team_news(conn, team, limit=5):
    """The players who matter most (by season points) among those flagged for `team`, plus when the list was saved."""
    try:
        rows = conn.execute("SELECT * FROM fpl_news WHERE team=? AND (chance IS NULL OR chance < 75) AND minutes > 0 "
                            "ORDER BY points DESC LIMIT ?", (team, limit)).fetchall()
    except Exception:
        return []
    return rows


def missing_points(conn, team):
    """How much of a club's scoring is flagged as out or doubtful: the flagged players' season points, in hundreds (a rough size of the loss)."""
    try:
        r = conn.execute("SELECT COALESCE(SUM(points),0) FROM fpl_news WHERE team=? AND (chance IS NULL OR chance < 75) AND minutes > 0", (team,)).fetchone()
        return (r[0] or 0) / 100.0
    except Exception:
        return 0.0
