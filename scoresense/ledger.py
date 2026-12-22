"""Prediction ledger: every forecast the app makes is stored with the time it was made, the model version and the inputs it
used, and is never changed afterwards. A forecast is added only when it moved by CHANGE or more from the last one stored for
the same game, market, selection and source, so the ledger shows how a forecast changed without filling up."""
import json
from datetime import datetime

from scoresense import housekeeping, kickoff, version

CHANGE = 0.005          # half a percentage point
CALIB_VERSION = "sidecal-1"      # bump when sidecal.py or the learned adjustments change how chances are made

SCHEMA = """
CREATE TABLE IF NOT EXISTS prediction_ledger (
    created_at TEXT, sport TEXT, date TEXT, home TEXT, away TEXT, market TEXT, selection TEXT, source TEXT,
    probability REAL, model_version TEXT, calibration_version TEXT, features TEXT
);
CREATE INDEX IF NOT EXISTS prediction_ledger_game ON prediction_ledger (sport, date, home, away, market, selection, source);
"""


def _model_version():
    return version.VERSION + (("+" + version.build_number()) if version.build_number() else "")


def _add(conn, now, sport, day, home, away, market, selection, source, p, feats):
    if p is None:
        return 0
    last = conn.execute("SELECT probability FROM prediction_ledger WHERE sport=? AND date=? AND home=? AND away=? AND market=? AND selection=? AND source=? "
                        "ORDER BY rowid DESC LIMIT 1", (sport, day, home, away, market, selection, source)).fetchone()
    if last and abs(last[0] - p) < CHANGE:
        return 0
    conn.execute("INSERT INTO prediction_ledger VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                 (now, sport, day, home, away, market, selection, source, float(p), _model_version(), CALIB_VERSION, feats))
    return 1


def record_football(conn, rows, now=None):
    """Store the 1X2 chances of the Market, the App model, the Elo rating and My model for each upcoming game."""
    conn.executescript(SCHEMA)
    now = now or datetime.now().isoformat(timespec="seconds")
    n = 0
    clock = kickoff.clock(datetime.now().date().isoformat())      # the real time (the `now` argument is only a label for the saved rows)
    day0 = datetime.now().date().isoformat()
    for r in rows:
        if not housekeeping.recordable(r["date"], day0):
            continue                      # weeks away: not on the record yet
        if kickoff.started(conn, r["date"], r["home"], r["away"], clock):
            continue                      # a forecast made after kick-off is not a forecast
        ai = r.get("ai") or {}
        feats = json.dumps({"market_source": r.get("market_src"), "blend_market_weight": r.get("blend_w"), "rest_h": r.get("rest_h"), "rest_a": r.get("rest_a"),
                            "ai_home_out": ai.get("home_n"), "ai_away_out": ai.get("away_n"), "unseen_teams": r.get("unseen") or [],
                            "odds": r.get("odds")}, sort_keys=True, default=str)
        for src, vals in (("market", ((r["m_pure"] or (None, None, None)) if "m_pure" in r else (r.get("m_h"), r.get("m_d"), r.get("m_a")))), ("app", (r.get("p_h"), r.get("p_d"), r.get("p_a"))),
                          ("my_model", r.get("blend") or (None, None, None)),
                          ("elo", tuple((r.get("elo") or {}).get(k) for k in "hda"))):
            for sel, p in zip(("home", "draw", "away"), vals):
                n += _add(conn, now, "football", r["date"], r["home"], r["away"], "1x2", sel, src, p, feats)
    conn.commit()
    return n


def record_basketball(conn, mine, now=None):
    """mine = {(date, home, away): prediction dict with p_home}; stores the app's home-win chance."""
    conn.executescript(SCHEMA)
    now = now or datetime.now().isoformat(timespec="seconds")
    n = 0
    for (day, home, away), m in (mine or {}).items():
        nw = m.get("news") or {}
        feats = json.dumps({"pts_home": m.get("pts_h"), "pts_away": m.get("pts_a"), "total": m.get("total"), "margin": m.get("margin"),
                            "ai_home_out": nw.get("home_n"), "ai_away_out": nw.get("away_n"), "rest_h": m.get("rest_h"), "rest_a": m.get("rest_a")}, default=str)
        p = m.get("p_home")
        n += _add(conn, now, "basketball", day, home, away, "winner", "home", "app", p, feats)
        n += _add(conn, now, "basketball", day, home, away, "winner", "away", "app", None if p is None else 1 - p, feats)
        pb = m.get("p_home_base")          # the same model line before the AI news: lets the news be tested on its own later
        if pb is not None:
            n += _add(conn, now, "basketball", day, home, away, "winner", "home", "app_base", pb, feats)
    conn.commit()
    return n
