"""Free team signals made from data we already hold: rest days, next games, league table, team profile."""
from datetime import date

from scoresense.divisions import is_cup


def spellings(conn):
    """{name: every name its club goes by here}. ESPN's cups spell a club their own way ("Wolverhampton Wanderers"), the leagues as football-data does ("Wolves")."""
    out = {}
    for theirs, ours in conn.execute("SELECT theirs, ours FROM espn_names WHERE theirs<>ours"):
        out.setdefault(ours, {ours}).add(theirs)
    return {t: tuple(sorted(names)) for names in out.values() for t in names}


def games_of(conn, team, same=None):
    """(SQL that finds the club's games, its values, its names)"""
    names = (spellings(conn) if same is None else same).get(team, (team,))
    marks = ",".join("?" * len(names))
    return f"(home IN ({marks}) OR away IN ({marks}))", names * 2, names


def team_form(conn, team: str, today: str, n: int = 5) -> list:
    """Last n results as 'W' / 'D' / 'L', most recent first."""
    his, vals, names = games_of(conn, team)
    out = []
    for m in conn.execute(f"SELECT home, hg, ag FROM matches WHERE {his} AND date < ? ORDER BY date DESC LIMIT ?", (*vals, today, n)).fetchall():
        mine, theirs = (m["hg"], m["ag"]) if m["home"] in names else (m["ag"], m["hg"])
        out.append("W" if mine > theirs else "D" if mine == theirs else "L")
    return out


def rest_days(conn, team: str, on_date: str, same=None):
    """Days between the team's last match before on_date and on_date. None if no match. same: spellings(conn), when many teams are asked about."""
    his, vals, _ = games_of(conn, team, same)
    row = conn.execute(f"SELECT MAX(date) AS d FROM matches WHERE {his} AND date < ?", (*vals, on_date)).fetchone()
    if row["d"] is None:
        return None
    return (date.fromisoformat(on_date) - date.fromisoformat(row["d"])).days


def next_games(conn, team: str, today: str, n: int = 3) -> list:
    his, vals, names = games_of(conn, team)
    rows = conn.execute(f"SELECT date, time, league, home, away FROM fixtures WHERE {his} AND date >= ? ORDER BY date, time LIMIT ?", (*vals, today, n)).fetchall()
    return [{"date": r["date"], "time": r["time"], "league": r["league"],
             "opponent": r["away"] if r["home"] in names else r["home"], "home": r["home"] in names} for r in rows]


def league_table(conn, league: str, today: str) -> list:
    """Table for the current season of a league, using matches before today. Ranked by points, goal diff, goals."""
    latest = conn.execute("SELECT season FROM matches WHERE league=? AND date < ? ORDER BY date DESC LIMIT 1",
                          (league, today)).fetchone()
    if latest is None:
        return []
    teams = {}
    for m in conn.execute("SELECT home, away, hg, ag FROM matches WHERE league=? AND season=? AND date < ?",
                          (league, latest["season"], today)):
        for team, gf, ga in ((m["home"], m["hg"], m["ag"]), (m["away"], m["ag"], m["hg"])):
            t = teams.setdefault(team, {"team": team, "played": 0, "pts": 0, "gf": 0, "ga": 0})
            t["played"] += 1
            t["gf"] += gf
            t["ga"] += ga
            t["pts"] += 3 if gf > ga else 1 if gf == ga else 0
    table = sorted(teams.values(), key=lambda t: (-t["pts"], -(t["gf"] - t["ga"]), -t["gf"], t["team"]))
    for i, t in enumerate(table, 1):
        t["pos"], t["gd"] = i, t["gf"] - t["ga"]
    return table


def _split(conn, names, league: str, today: str, side: str) -> dict:
    """The club's league games of this season, at home or away."""
    mine, theirs = ("hg", "ag") if side == "home" else ("ag", "hg")
    out = {"w": 0, "d": 0, "l": 0, "gf": 0, "ga": 0}
    for m in conn.execute(f"SELECT {mine} AS f, {theirs} AS a FROM matches WHERE {side} IN ({','.join('?' * len(names))}) AND league=? AND date < ? "
                          "AND season=(SELECT season FROM matches WHERE league=? AND date < ? ORDER BY date DESC LIMIT 1)", (*names, league, today, league, today)):
        out["w" if m["f"] > m["a"] else "d" if m["f"] == m["a"] else "l"] += 1
        out["gf"] += m["f"]
        out["ga"] += m["a"]
    return out


def team_profile(conn, team: str, today: str) -> dict:
    """Everything we know about one team, from our own data. Unknown team gives empty values, never an error."""
    his, vals, names = games_of(conn, team)
    last = [r["league"] for r in conn.execute(f"SELECT league FROM matches WHERE {his} AND date < ? ORDER BY date DESC LIMIT 60", (*vals, today))]
    league = next((lg for lg in last if not is_cup(lg)), last[0] if last else None)         # its own league, even right after a cup game
    row = next((t for t in league_table(conn, league, today) if t["team"] in names), None) if league else None
    return {"team": team, "league": league,
            "pos": row["pos"] if row else None, "pts": row["pts"] if row else None,
            "played": row["played"] if row else 0, "gd": row["gd"] if row else None,
            "form": team_form(conn, team, today), "rest_days": rest_days(conn, team, today),
            "next": next_games(conn, team, today),
            "home": _split(conn, names, league, today, "home"), "away": _split(conn, names, league, today, "away")}
