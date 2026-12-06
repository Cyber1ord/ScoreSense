"""Turns upcoming fixtures into rows the screen can show: model chance beside market odds."""
from datetime import datetime

import pandas as pd

from scoresense.backtest import remove_margin
from scoresense.model import DixonColes, markets

MODEL_VERSION = "dc-v1"


def _history(conn, league: str, today: str) -> pd.DataFrame:
    return pd.read_sql_query(
        "SELECT date, home, away, hg, ag FROM matches WHERE league = ? AND date < ?",
        conn, params=(league, today), parse_dates=["date"])


def fixture_rows(conn, today: str) -> list:
    """Upcoming fixtures (today or later), soonest first. Also saves each prediction once."""
    fixtures = conn.execute("SELECT * FROM fixtures WHERE date >= ? ORDER BY date, time, league", (today,)).fetchall()
    models = {}
    for league in {f["league"] for f in fixtures}:
        history = _history(conn, league, today)
        models[league] = DixonColes().fit(history, as_of=pd.Timestamp(today)) if len(history) else None

    rows = []
    for f in fixtures:
        row = {k: f[k] for k in ("date", "time", "league", "home", "away")}
        model = models[f["league"]]
        mk = markets(model.score_grid(f["home"], f["away"])) if model else None
        row["markets"] = mk
        # teams the model has never seen get a starting estimate; a misspelt name looks the same
        row["unseen"] = [t for t in (f["home"], f["away"]) if t not in model.index] if model else []
        row["p_h"], row["p_d"], row["p_a"] = (mk["h"], mk["d"], mk["a"]) if mk else (None, None, None)
        if all(f[k] is not None for k in ("odds_h", "odds_d", "odds_a")):
            row["m_h"], row["m_d"], row["m_a"] = remove_margin(f["odds_h"], f["odds_d"], f["odds_a"])
        else:
            row["m_h"] = row["m_d"] = row["m_a"] = None
        row["gap_h"] = (row["p_h"] - row["m_h"]) * 100 if mk and row["m_h"] is not None else None
        if mk and not row["unseen"]:  # never record a guess about an unknown team as a real prediction
            _save_prediction_once(conn, row)
        rows.append(row)
    conn.commit()
    return rows


def _save_prediction_once(conn, row: dict) -> None:
    """Keep a record made BEFORE kickoff, so the track record can be honest later."""
    seen = conn.execute("SELECT 1 FROM predictions WHERE fixture_date=? AND home=? AND away=? AND model_version=?",
                        (row["date"], row["home"], row["away"], MODEL_VERSION)).fetchone()
    if not seen:
        conn.execute("INSERT INTO predictions VALUES (?,?,?,?,?,?,?,?,?)",
                     (datetime.now().isoformat(timespec="seconds"), row["date"], row["league"], row["home"],
                      row["away"], row["p_h"], row["p_d"], row["p_a"], MODEL_VERSION))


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
