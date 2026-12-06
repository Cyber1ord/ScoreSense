"""Free team signals made from data we already hold: rest days, next games, league table, team profile."""
from datetime import date


def team_form(conn, team: str, today: str, n: int = 5) -> list:
    """Last n results as 'W' / 'D' / 'L', most recent first."""
    played = conn.execute(
        "SELECT home, hg, ag FROM matches WHERE (home = ? OR away = ?) AND date < ? ORDER BY date DESC LIMIT ?",
        (team, team, today, n)).fetchall()
    out = []
    for m in played:
        mine, theirs = (m["hg"], m["ag"]) if m["home"] == team else (m["ag"], m["hg"])
        out.append("W" if mine > theirs else "D" if mine == theirs else "L")
    return out


def rest_days(conn, team: str, on_date: str):
    """Days between the team's last match before on_date and on_date. None if no match."""
    row = conn.execute("SELECT MAX(date) AS d FROM matches WHERE (home=? OR away=?) AND date < ?",
                       (team, team, on_date)).fetchone()
    if row["d"] is None:
        return None
    return (date.fromisoformat(on_date) - date.fromisoformat(row["d"])).days


def next_games(conn, team: str, today: str, n: int = 3) -> list:
    rows = conn.execute("SELECT date, time, league, home, away FROM fixtures WHERE (home=? OR away=?) AND date >= ? "
                        "ORDER BY date, time LIMIT ?", (team, team, today, n)).fetchall()
    return [{"date": r["date"], "time": r["time"], "league": r["league"],
             "opponent": r["away"] if r["home"] == team else r["home"], "home": r["home"] == team} for r in rows]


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


def _split(conn, team: str, today: str, side: str) -> dict:
    mine, theirs = ("hg", "ag") if side == "home" else ("ag", "hg")
    out = {"w": 0, "d": 0, "l": 0, "gf": 0, "ga": 0}
    for m in conn.execute(f"SELECT {mine} AS f, {theirs} AS a FROM matches WHERE {side}=? AND date < ? "
                          "AND season=(SELECT season FROM matches WHERE (home=? OR away=?) AND date < ? "
                          "ORDER BY date DESC LIMIT 1)", (team, today, team, team, today)):
        out["w" if m["f"] > m["a"] else "d" if m["f"] == m["a"] else "l"] += 1
        out["gf"] += m["f"]
        out["ga"] += m["a"]
    return out


def team_profile(conn, team: str, today: str) -> dict:
    """Everything we know about one team, from our own data. Unknown team gives empty values, never an error."""
    last = conn.execute("SELECT league FROM matches WHERE (home=? OR away=?) AND date < ? ORDER BY date DESC LIMIT 1",
                        (team, team, today)).fetchone()
    league = last["league"] if last else None
    row = next((t for t in league_table(conn, league, today) if t["team"] == team), None) if league else None
    return {"team": team, "league": league,
            "pos": row["pos"] if row else None, "pts": row["pts"] if row else None,
            "played": row["played"] if row else 0, "gd": row["gd"] if row else None,
            "form": team_form(conn, team, today), "rest_days": rest_days(conn, team, today),
            "next": next_games(conn, team, today),
            "home": _split(conn, team, today, "home"), "away": _split(conn, team, today, "away")}
