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
CREATE TABLE IF NOT EXISTS pred_goals (
    date TEXT, home TEXT, away TEXT, over25 REAL, btts REAL, eh REAL, ea REAL, top_scores TEXT,
    UNIQUE(date, home, away)
);
CREATE TABLE IF NOT EXISTS pred_noai (
    date TEXT, home TEXT, away TEXT, ai_h REAL, ai_d REAL, ai_a REAL, no_h REAL, no_d REAL, no_a REAL, fh REAL, fa REAL,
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


def save_noai(conn, row):
    """When the AI news changed the app model's numbers, keep BOTH lines side by side (with the AI and without), taken at the same moment,
    so the Model report can tell whether the AI made the app model better or worse."""
    if not row.get("noai") or not row.get("ai_scale") or row.get("p_h") is None:
        return
    fh, fa = row["ai_scale"]
    conn.execute("INSERT OR IGNORE INTO pred_noai VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                 (row["date"], row["home"], row["away"], row["p_h"], row["p_d"], row["p_a"], *row["noai"], fh, fa))


def ai_effect(conn):
    """Finished games where the AI news changed the app model: the app with AI, the app without AI and the market, scored on the same games."""
    sql = ("SELECT a.ai_h, a.ai_d, a.ai_a, a.no_h, a.no_d, a.no_a, m.m_h, m.m_d, m.m_a, x.hg, x.ag FROM pred_noai a "
           "LEFT JOIN pred_market m ON m.date=a.date AND m.home=a.home AND m.away=a.away "
           "JOIN matches x ON x.home=a.home AND x.away=a.away AND x.date BETWEEN date(a.date,'-1 day') AND date(a.date,'+1 day') "
           "WHERE x.hg IS NOT NULL")
    rows = conn.execute(sql).fetchall()
    out = {"n": len(rows), "n_mkt": 0}
    if not rows:
        return out
    res = [0 if r["hg"] > r["ag"] else 1 if r["hg"] == r["ag"] else 2 for r in rows]
    ll = lambda p, k: -math.log(max(p[k], 1e-9))
    ai = [ll((r["ai_h"], r["ai_d"], r["ai_a"]), k) for r, k in zip(rows, res)]
    no = [ll((r["no_h"], r["no_d"], r["no_a"]), k) for r, k in zip(rows, res)]
    hit = lambda cols: sum(max(range(3), key=lambda i: tuple(r[c] for c in cols)[i]) == k for r, k in zip(rows, res)) / len(rows)
    out.update(ai=sum(ai) / len(ai), no=sum(no) / len(no), ai_hit=hit(("ai_h", "ai_d", "ai_a")), no_hit=hit(("no_h", "no_d", "no_a")),
               d_ai_no=_paired([a - b for a, b in zip(ai, no)]))
    mk = [(r, k) for r, k in zip(rows, res) if r["m_h"] is not None]
    out["n_mkt"] = len(mk)
    if mk:
        ml = [ll((r["m_h"], r["m_d"], r["m_a"]), k) for r, k in mk]
        al = [ll((r["ai_h"], r["ai_d"], r["ai_a"]), k) for r, k in mk]
        out.update(mkt=sum(ml) / len(ml), ai_on_mkt=sum(al) / len(al),
                   mkt_hit=sum(max(range(3), key=lambda i: (r["m_h"], r["m_d"], r["m_a"])[i]) == k for r, k in mk) / len(mk),
                   d_ai_mkt=_paired([a - b for a, b in zip(al, ml)]))
    return out


def _paired(d):
    """(mean, 95% half-width) of paired log-loss differences."""
    n = len(d)
    m = sum(d) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in d) / (n - 1)) if n > 1 else 0.0
    return m, 1.96 * sd / math.sqrt(n)


def save_goals(conn, row, grid):
    """Keep the goals-side prediction too (over 2.5, both score, expected goals, five likeliest scores) so it can be graded."""
    if grid is None:
        return
    g = np.asarray(grid)
    n = g.shape[0]
    idx = np.add.outer(np.arange(n), np.arange(g.shape[1]))
    top = sorted(((g[i, j], i, j) for i in range(n) for j in range(g.shape[1])), reverse=True)[:5]
    eh = float((g.sum(axis=1) * np.arange(n)).sum()); ea = float((g.sum(axis=0) * np.arange(g.shape[1])).sum())
    conn.execute("INSERT OR IGNORE INTO pred_goals VALUES (?,?,?,?,?,?,?,?)",
                 (row["date"], row["home"], row["away"], float(g[idx >= 3].sum()), float(g[1:, 1:].sum()), eh, ea,
                  "|".join(f"{i}-{j}:{p:.4f}" for p, i, j in top)))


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


def _scores(p, res):
    """Penalties for one 1X2 forecast: Brier (sum of squared misses) and ranked probability score (H, D, A are in order)."""
    o = [1.0 if k == res else 0.0 for k in range(3)]
    brier = sum((p[k] - o[k]) ** 2 for k in range(3))
    rps = 0.5 * ((p[0] - o[0]) ** 2 + (p[0] + p[1] - o[0] - o[1]) ** 2)
    return brier, rps, _ll(p, res)


def _avg(rows):
    return {"n": len(rows), "brier": float(np.mean([r[0] for r in rows])), "rps": float(np.mean([r[1] for r in rows])),
            "ll": float(np.mean([r[2] for r in rows]))} if rows else None


def calibration(conn, bins=5):
    """How honest the saved chances were. 1X2: Brier, RPS, log loss for APP and MARKET (same games), a reliability table
    (when we said x%, how often did it happen) and a split by league. Goals: over 2.5, both score, total-goals error, top scorelines."""
    items = graded_predictions(conn)
    out = {"n": len(items), "app": None, "market": None, "app_same": None, "bins": [], "leagues": {}, "goals": None}
    if not items:
        return out
    P = lambda t: (t["p_h"], t["p_d"], t["p_a"])
    out["app"] = _avg([_scores(P(t), t["res"]) for t in items])
    both = [t for t in items if t["m_h"] is not None]
    if both:
        out["market"] = _avg([_scores((t["m_h"], t["m_d"], t["m_a"]), t["res"]) for t in both])
        out["app_same"] = _avg([_scores(P(t), t["res"]) for t in both])
    edges = [i / bins for i in range(bins + 1)]
    acc = [[0, 0.0, 0] for _ in range(bins)]         # count, sum of chances said, times it happened
    for t in items:
        for k, pk in enumerate(P(t)):
            b = min(int(pk * bins), bins - 1)
            acc[b][0] += 1; acc[b][1] += pk; acc[b][2] += int(t["res"] == k)
    out["bins"] = [{"lo": edges[i], "hi": edges[i + 1], "n": n, "said": s / n, "was": h / n} for i, (n, s, h) in enumerate(acc) if n]
    by = {}
    for t in items:
        by.setdefault(t["league"], []).append(t)
    for lg, ts in by.items():
        out["leagues"][lg] = _avg([_scores(P(t), t["res"]) for t in ts])
    gs = conn.execute("SELECT g.*, x.hg, x.ag FROM pred_goals g JOIN matches x ON x.home=g.home AND x.away=g.away "
                      "AND x.date BETWEEN date(g.date,'-1 day') AND date(g.date,'+1 day') WHERE x.hg IS NOT NULL").fetchall()
    if gs:
        o25 = [(r["over25"], int(r["hg"] + r["ag"] >= 3)) for r in gs]
        bt = [(r["btts"], int(r["hg"] > 0 and r["ag"] > 0)) for r in gs]
        top1 = top3 = 0
        for r in gs:
            sc = [x.split(":")[0] for x in r["top_scores"].split("|")]
            actual = f"{r['hg']}-{r['ag']}"
            top1 += sc[0] == actual; top3 += actual in sc[:3]
        out["goals"] = {"n": len(gs),
                        "o25_brier": float(np.mean([(p - y) ** 2 for p, y in o25])), "o25_hit": float(np.mean([(p >= .5) == bool(y) for p, y in o25])),
                        "btts_brier": float(np.mean([(p - y) ** 2 for p, y in bt])), "btts_hit": float(np.mean([(p >= .5) == bool(y) for p, y in bt])),
                        "mae": float(np.mean([abs(r["eh"] + r["ea"] - r["hg"] - r["ag"]) for r in gs])),
                        "top1": top1 / len(gs), "top3": top3 / len(gs)}
    return out
