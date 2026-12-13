"""Tuning report for the football model. Replays the last few months game by game with one setting changed at a time (fade speed of old games,
how hard unproven teams are pulled towards average, how much shots on target count next to goals) and scores each version by how much
chance it gave to what really happened (log loss, lower is better). It only REPORTS: nothing changes unless the person presses a button."""
import math
from datetime import datetime

import numpy as np
import pandas as pd

from scoresense import feedback
from scoresense.fixtures import ridge_for
from scoresense.model import DixonColes, markets

MIN_GAIN = 0.002            # a version must beat today's by at least this (log loss) ...
BASE_SOT = 0.6              # the shots-on-target weight the app uses now
RIDGE_TRIES = (3.0, 30.0)   # times the app's own pull towards average
SOT_TRIES = (0.0, 0.3)
HL_TRIES = (150.0, 240.0, 400.0)
STATE_KEY = "tune_state"


def configs(cur_hl):
    """[(param, value, settings)] with today's settings first; every other entry changes exactly one thing."""
    base = {"half_life_days": cur_hl, "ridge_mult": 1.0, "sot_weight": BASE_SOT}
    out = [("now", None, base)]
    out += [("half_life_days", hl, dict(base, half_life_days=hl)) for hl in HL_TRIES if hl != cur_hl]
    out += [("ridge", m, dict(base, ridge_mult=m)) for m in RIDGE_TRIES]
    out += [("sot_weight", s, dict(base, sot_weight=s)) for s in SOT_TRIES]
    return out


def worth(gain, better, leagues, min_gain=MIN_GAIN):
    """A change is worth considering only if it gains enough in total AND wins in most of the leagues tested."""
    return gain >= min_gain and better * 2 > leagues


def _replay(df, start, end, cfg, min_train, step):
    losses, t = [], start
    base_ridge = ridge_for(len(df))
    while t < end:
        w = df[(df["date"] >= t) & (df["date"] < t + step)]
        if len(w) and (df["date"] < t).sum() >= min_train:
            m = DixonColes().fit(df, as_of=t, half_life_days=cfg["half_life_days"], ridge=base_ridge * cfg["ridge_mult"], sot_weight=cfg["sot_weight"])
            for r in w.itertuples():
                mk = markets(m.score_grid(r.home, r.away))
                res = 0 if r.hg > r.ag else 1 if r.hg == r.ag else 2
                losses.append(-math.log(max((mk["h"], mk["d"], mk["a"])[res], 1e-9)))
        t += step
    return losses


def run(conn, today, days=120, min_train=300, step_days=14, top=3, progress=None):
    """Replays every version on the busiest leagues and saves one row per version. Returns the run id, or None when there is not enough recent data."""
    cur = feedback.half_life(conn)
    cfgs = configs(cur)
    start, end, step = pd.Timestamp(today) - pd.Timedelta(days=days), pd.Timestamp(today), pd.Timedelta(days=step_days)
    leagues = [r[0] for r in conn.execute("SELECT league FROM matches WHERE date >= ? GROUP BY league ORDER BY COUNT(*) DESC LIMIT ?", (start.strftime("%Y-%m-%d"), top))]
    data = {lg: pd.read_sql_query("SELECT date, home, away, hg, ag, sot_h, sot_a FROM matches WHERE league=? AND date < ?", conn, params=(lg, today), parse_dates=["date"])
            for lg in leagues}
    score, done, units = {}, 0, len(cfgs) * len(leagues)
    for i, (_, _, cfg) in enumerate(cfgs):
        for lg in leagues:
            losses = _replay(data[lg], start, end, cfg, min_train, step)
            if losses:
                score[(i, lg)] = (float(np.mean(losses)), len(losses))
            done += 1
            if progress:
                progress(done, units)
    usable = [lg for lg in leagues if all((i, lg) in score for i in range(len(cfgs)))]
    if not usable:
        return None
    total = lambda i: sum(score[(i, lg)][0] * score[(i, lg)][1] for lg in usable) / sum(score[(i, lg)][1] for lg in usable)
    base_ll, run_id = total(0), datetime.now().isoformat(timespec="seconds")
    for i, (param, value, _) in enumerate(cfgs):
        better = sum(score[(i, lg)][0] < score[(0, lg)][0] for lg in usable) if i else 0
        conn.execute("INSERT INTO tune_runs VALUES (?,?,?,?,?,?,?,?,?)",
                     (run_id, param, cur if param == "now" else value, total(i), sum(score[(i, lg)][1] for lg in usable), better, len(usable), base_ll, int(i == 0)))
    conn.commit()
    return run_id


def latest(conn):
    """{'run': id, 'rows': [dict]} for the newest run, or None."""
    try:
        r = conn.execute("SELECT run FROM tune_runs ORDER BY run DESC LIMIT 1").fetchone()
        if not r:
            return None
        rows = conn.execute("SELECT * FROM tune_runs WHERE run=? ORDER BY is_base DESC, param, value", (r[0],)).fetchall()
    except Exception:
        return None
    return {"run": r[0], "rows": [dict(x) for x in rows]}


def label(param, value):
    return {"now": "Today's settings", "half_life_days": f"Old games count half after {value:.0f} days", "ridge": f"Pull towards average x{value:g}",
            "sot_weight": f"Shots on target worth {value * 100:.0f}% of a goal's credit"}[param]


def state(conn):
    try:
        r = conn.execute("SELECT value FROM settings WHERE key=?", (STATE_KEY,)).fetchone()
    except Exception:
        return ""
    return r[0] if r else ""


def set_state(conn, text):
    conn.execute("INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", (STATE_KEY, text))
    conn.commit()
