"""Feedback loop: grade every saved prediction against the real result, keep a history of how the model is doing,
and (rarely, and only on clear evidence) retune how fast old games fade."""
import math
from datetime import date, timedelta

import numpy as np
import pandas as pd

from scoresense.model import DixonColes, markets

SCHEMA = """
CREATE TABLE IF NOT EXISTS pred_market (
    date TEXT, home TEXT, away TEXT, m_h REAL, m_d REAL, m_a REAL, risk_level TEXT, risk_score INTEGER,
    UNIQUE(date, home, away)
);
CREATE TABLE IF NOT EXISTS perf_log (
    made_at TEXT, n INTEGER, app_ll REAL, market_ll REAL, app_hit REAL, market_hit REAL, half_life REAL, note TEXT
);
"""
HALF_LIFE_KEY = "dc_half_life"
DEFAULT_HALF_LIFE = 240.0


def half_life(conn):
    r = conn.execute("SELECT value FROM settings WHERE key=?", (HALF_LIFE_KEY,)).fetchone()
    try:
        return float(r[0]) if r else DEFAULT_HALF_LIFE
    except ValueError:
        return DEFAULT_HALF_LIFE


def save_market(conn, row):
    """Keep what the bookmakers said and how risky the game looked, next to the saved prediction."""
    if row.get("m_h") is None and row.get("risk") is None:
        return
    conn.execute("INSERT OR IGNORE INTO pred_market VALUES (?,?,?,?,?,?,?,?)",
                 (row["date"], row["home"], row["away"], row.get("m_h"), row.get("m_d"), row.get("m_a"),
                  (row.get("risk") or {}).get("level"), (row.get("risk") or {}).get("score")))


def graded_predictions(conn):
    """Every saved prediction whose game has finished: our chances, the market's, the result."""
    out = []
    sql = ("SELECT p.fixture_date AS date, p.league, p.home, p.away, p.p_h, p.p_d, p.p_a, m.m_h, m.m_d, m.m_a, m.risk_level, "
           "x.hg, x.ag FROM predictions p LEFT JOIN pred_market m ON m.date=p.fixture_date AND m.home=p.home AND m.away=p.away "
           "JOIN matches x ON x.home=p.home AND x.away=p.away AND x.date BETWEEN date(p.fixture_date,'-1 day') AND date(p.fixture_date,'+1 day') "
           "WHERE x.hg IS NOT NULL ORDER BY p.fixture_date DESC")
    for r in conn.execute(sql).fetchall():
        res = 0 if r["hg"] > r["ag"] else 1 if r["hg"] == r["ag"] else 2
        out.append({**dict(r), "res": res, "score": f"{r['hg']}-{r['ag']}"})
    return out


def _ll(p, res):
    return -math.log(max(p[res], 1e-9))


def evaluate(conn):
    items = graded_predictions(conn)
    app = [(t, (t["p_h"], t["p_d"], t["p_a"])) for t in items]
    both = [(t, (t["m_h"], t["m_d"], t["m_a"])) for t in items if t["m_h"] is not None]
    out = {"n": len(items), "n_market": len(both), "by_risk": {}}
    if app:
        out["app_ll"] = float(np.mean([_ll(p, t["res"]) for t, p in app]))
        out["app_hit"] = float(np.mean([int(np.argmax(p)) == t["res"] for t, p in app]))
    if both:
        out["market_ll"] = float(np.mean([_ll(p, t["res"]) for t, p in both]))
        out["market_hit"] = float(np.mean([int(np.argmax(p)) == t["res"] for t, p in both]))
        out["app_ll_same"] = float(np.mean([_ll((t["p_h"], t["p_d"], t["p_a"]), t["res"]) for t, _ in both]))
    for lvl in ("Low", "Medium", "High"):
        g = [(t, p) for t, p in app if t["risk_level"] == lvl]
        if g:
            out["by_risk"][lvl] = (sum(int(np.argmax(p)) == t["res"] for t, p in g), len(g))
    return out


def tune_half_life(conn, today, days=120, candidates=(150.0, 240.0, 400.0), min_gain=0.002):
    """Replay the last `days` days with each fade speed; switch only if one is clearly better in total AND in most leagues."""
    cur = half_life(conn)
    cand = sorted(set(candidates) | {cur})
    start = pd.Timestamp(today) - pd.Timedelta(days=days)
    leagues = [r[0] for r in conn.execute("SELECT league FROM matches WHERE date >= ? GROUP BY league ORDER BY COUNT(*) DESC LIMIT 3", (start.strftime("%Y-%m-%d"),))]
    score = {c: {} for c in cand}
    for lg in leagues:
        df = pd.read_sql_query("SELECT date, home, away, hg, ag, sot_h, sot_a FROM matches WHERE league=? AND date < ?", conn, params=(lg, today), parse_dates=["date"])
        for c in cand:
            losses, t = [], start
            while t < pd.Timestamp(today):
                w = df[(df["date"] >= t) & (df["date"] < t + pd.Timedelta(days=14))]
                if len(w) and (df["date"] < t).sum() >= 300:
                    m = DixonColes().fit(df, as_of=t, half_life_days=c)
                    for r in w.itertuples():
                        mk = markets(m.score_grid(r.home, r.away))
                        p = (mk["h"], mk["d"], mk["a"]); res = 0 if r.hg > r.ag else 1 if r.hg == r.ag else 2
                        losses.append(_ll(p, res))
                t += pd.Timedelta(days=14)
            if losses:
                score[c][lg] = (float(np.mean(losses)), len(losses))
    usable = [lg for lg in leagues if all(lg in score[c] for c in cand)]
    if not usable:
        return cur, "not enough recent games to retune"
    tot = {c: sum(score[c][lg][0] * score[c][lg][1] for lg in usable) / sum(score[c][lg][1] for lg in usable) for c in cand}
    best = min(cand, key=lambda c: tot[c])
    wins = sum(score[best][lg][0] < score[cur][lg][0] for lg in usable)
    if best != cur and tot[cur] - tot[best] >= min_gain and wins * 2 > len(usable):
        conn.execute("INSERT OR REPLACE INTO settings(key, value) VALUES (?, ?)", (HALF_LIFE_KEY, str(best)))
        return best, f"fade speed changed {cur:.0f} to {best:.0f} days: log-loss {tot[cur]:.4f} to {tot[best]:.4f} over {len(usable)} leagues"
    return cur, f"kept fade speed {cur:.0f} days (best alternative gained {max(0.0, tot[cur] - tot[best]):.4f}, needs {min_gain})"


def self_check(conn, today, every_days=7, tune_every_days=28):
    """Weekly: grade the saved predictions and log it; monthly: re-check the fade speed. Returns the log line written, or None."""
    last = conn.execute("SELECT made_at FROM perf_log ORDER BY made_at DESC LIMIT 1").fetchone()
    if last and (date.fromisoformat(today) - date.fromisoformat(last[0][:10])).days < every_days:
        return None
    ev = evaluate(conn)
    note = "no finished predictions yet" if not ev["n"] else "checked"
    tl = conn.execute("SELECT made_at FROM perf_log WHERE note LIKE 'fade%' OR note LIKE 'kept%' ORDER BY made_at DESC LIMIT 1").fetchone()
    hl = half_life(conn)
    if not tl or (date.fromisoformat(today) - date.fromisoformat(tl[0][:10])).days >= tune_every_days:
        try:
            hl, note = tune_half_life(conn, today)
        except Exception as e:
            note = f"retune skipped: {e}"
    conn.execute("INSERT INTO perf_log VALUES (?,?,?,?,?,?,?,?)", (today, ev["n"], ev.get("app_ll"), ev.get("market_ll"),
                                                                    ev.get("app_hit"), ev.get("market_hit"), hl, note))
    conn.commit()
    return note


def history(conn, limit=12):
    return conn.execute("SELECT * FROM perf_log ORDER BY made_at DESC LIMIT ?", (limit,)).fetchall()
