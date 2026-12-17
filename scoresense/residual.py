"""A small correction ON TOP of the market line: does anything besides the price (rest days, absentees from the Premier League feed, the AI news
check) help predict the result? Fitted as a softmax with the market's log-chances as a fixed offset, so with all weights at zero it IS the market.
It is switched on only when walk-forward testing (each block of games scored with a fit that never saw it) shows a real gain over the market:
at least MIN_TEST scored games and the lower end of the 95% interval above zero. Until then it is computed, shown in the Model report, and unused."""
import math

import numpy as np
from scipy.optimize import minimize

from scoresense.backtest import shin_many

SCHEMA = """
CREATE TABLE IF NOT EXISTS sig_log (day TEXT, home TEXT, away TEXT, feat TEXT, value REAL, UNIQUE(day, home, away, feat));
"""
MIN_TEST = 1000        # scored games before a gain can switch the correction on
MIN_FEAT = 150         # games with a logged feature before it is allowed into the fit
RIDGE = 20.0
BASE = ("rest_diff", "short_h", "short_a")      # computable for every game from the results table
MIN_SIG = 300          # scored games before a logged signal (they exist only from the day logging began) can be admitted on its own proof
LOGGED = ("fpl_diff", "ai_diff", "af_out_diff", "af_rot_diff", "move_diff")      # only exist from the day they were first logged


def ensure(conn):
    conn.executescript(SCHEMA)


def log_signal(conn, day, home, away, feat, value):
    """Remember a feature for a game (kept, not recomputed, because news only exists as of the day it was read)."""
    try:
        ensure(conn)
        conn.execute("INSERT OR REPLACE INTO sig_log VALUES (?,?,?,?,?)", (day, home, away, feat, float(value)))
    except Exception:
        pass


def _rest_table(conn):
    """{(team, date): days since that team's previous game} for every game in the results table."""
    import datetime as dt
    last, out = {}, {}
    for r in conn.execute("SELECT date, home, away FROM matches ORDER BY date"):
        d = dt.date.fromisoformat(r["date"])
        for t in (r["home"], r["away"]):
            out[(t, r["date"])] = (d - last[t]).days if t in last else None
            last[t] = d
    return out


def feats(rh, ra, extra=None):
    """Feature vector (rest difference in weeks, home short rest, away short rest, then any logged features)."""
    rh = 7 if rh is None else min(rh, 14)
    ra = 7 if ra is None else min(ra, 14)
    base = [(rh - ra) / 7.0, 1.0 if rh <= 3 else 0.0, 1.0 if ra <= 3 else 0.0]
    return base + list(extra or [])


def dataset(conn):
    """Finished games with bookmaker odds: (date, market probs, result, base features, {logged feature: value})."""
    ensure(conn)
    rest = _rest_table(conn)
    log = {}
    for r in conn.execute("SELECT day, home, away, feat, value FROM sig_log"):
        log.setdefault((r[0], r[1], r[2]), {})[r[3]] = r[4]
    out = []
    games = conn.execute("SELECT date, home, away, hg, ag, odds_h, odds_d, odds_a FROM matches WHERE hg IS NOT NULL AND odds_h IS NOT NULL "
                         "AND odds_d IS NOT NULL AND odds_a IS NOT NULL ORDER BY date").fetchall()
    probs = shin_many([(r["odds_h"], r["odds_d"], r["odds_a"]) for r in games])   # all games at once: one root-find per game was the slow part
    for r, k in zip(games, probs):
        res = 0 if r["hg"] > r["ag"] else 1 if r["hg"] == r["ag"] else 2
        out.append((r["date"], k, res, feats(rest.get((r["home"], r["date"])), rest.get((r["away"], r["date"]))), log.get((r["date"], r["home"], r["away"]), {})))
    return out


def _fit(X, K, y):
    n, m = X.shape
    lk = np.log(np.clip(K, 1e-9, 1))

    def f(w):
        W = w.reshape(m, 2)
        z = lk.copy()
        z[:, 0] += X @ W[:, 0]
        z[:, 2] += X @ W[:, 1]
        z -= z.max(1, keepdims=True)
        e = np.exp(z)
        p = e / e.sum(1, keepdims=True)
        loss = -np.log(np.clip(p[np.arange(n), y], 1e-12, 1)).mean() + RIDGE / n * (w ** 2).sum()
        return loss
    return minimize(f, np.zeros(m * 2), method="L-BFGS-B").x.reshape(m, 2)


def _apply(W, x, k):
    z = np.log(np.clip(np.asarray(k, float), 1e-9, 1))
    z[0] += float(np.dot(x, W[:, 0]))
    z[2] += float(np.dot(x, W[:, 1]))
    z -= z.max()
    e = np.exp(z)
    return e / e.sum()


def _names_matrix(data, names):
    """Matrix of the named features (base ones come from the rest-day vector, logged ones from the saved values, 0 when a game has none)."""
    out = []
    for d in data:
        base = dict(zip(BASE, d[3]))
        out.append([base[n] if n in base else d[4].get(n, 0.0) for n in names])
    return np.array(out, dtype=float).reshape(len(data), len(names))


def _walk(data, names):
    """Walk-forward test of market + the named features. Every block is scored with a fit that never saw it.
    Returns (scored games, gain, ci): gain > 0 means better than the market alone."""
    if len(data) < 400 or not names:
        return 0, 0.0, 0.0
    X = _names_matrix(data, names)
    K = np.array([d[1] for d in data])
    y = np.array([d[2] for d in data])
    n = len(data)
    edges = [int(n * f) for f in (.4, .55, .7, .85, 1.0)]
    diff = []
    for i in range(4):
        a, b = edges[i], edges[i + 1]
        W = _fit(X[:a], K[:a], y[:a])
        for j in range(a, b):
            p = _apply(W, X[j], K[j])
            diff.append(math.log(max(p[y[j]], 1e-9)) - math.log(max(K[j][y[j]], 1e-9)))   # corrected log-chance minus the market's: > 0 = better
    d = np.array(diff)
    return len(d), float(d.mean()), float(1.96 * d.std() / math.sqrt(len(d)))


def evaluate(conn, data=None):
    """Each signal is tested on its own against the market and admitted only on its own proof (enough scored games, low end of the 95% interval above zero).
    The rest-day features count as one group. Returns {"n", "gain", "ci", "live", "features" (the admitted ones), "signals": {name: {...}}, "games"};
    with nothing admitted the correction does not exist and the market passes through untouched."""
    data = data if data is not None else dataset(conn)
    out = {"n": 0, "gain": 0.0, "ci": 0.0, "live": False, "features": [], "games": len(data), "signals": {}}
    if len(data) < 400:
        return out
    n, g, c = _walk(data, list(BASE))
    base_live = n >= MIN_TEST and g - c > 0
    out["signals"]["rest"] = {"n": n, "gain": g, "ci": c, "live": base_live, "games": len(data)}
    out.update(n=n, gain=g, ci=c)
    admitted = list(BASE) if base_live else []
    for f in LOGGED:
        sub = [d for d in data if f in d[4]]
        if len(sub) < MIN_FEAT:
            continue
        fn, fg, fc = _walk(sub, [f])
        live = fn >= MIN_SIG and fg - fc > 0
        out["signals"][f] = {"n": fn, "gain": fg, "ci": fc, "live": live, "games": len(sub)}
        if live:
            admitted.append(f)
    out["features"], out["live"] = admitted, bool(admitted)
    if admitted and admitted != list(BASE):
        out["n"], out["gain"], out["ci"] = _walk(data, admitted)       # the admitted set together, shown for information
    return out


_cache = {}


def state(conn):
    """The test result plus, when the correction is live, a fit on all games. Cached for the number of finished games."""
    try:
        key = conn.execute("SELECT COUNT(*) FROM matches WHERE hg IS NOT NULL AND odds_h IS NOT NULL").fetchone()[0], conn.execute("SELECT COUNT(*) FROM sig_log").fetchone()[0] if conn.execute("SELECT 1 FROM sqlite_master WHERE name='sig_log'").fetchone() else 0
        if _cache.get("key") == key:
            return _cache["val"]
        data = dataset(conn)
        ev = evaluate(conn, data)
        W = mk = None
        if ev["live"]:
            W = _fit(_names_matrix(data, ev["features"]), np.array([d[1] for d in data]), np.array([d[2] for d in data]))
        _cache["key"], _cache["val"] = key, (ev, W, mk)
        return _cache["val"]
    except Exception:
        return ({"n": 0, "gain": 0.0, "ci": 0.0, "live": False, "features": [], "games": 0, "signals": {}}, None, None)


def adjust(conn, k, rh, ra, extra=None, st=None):
    """The market chances (h, d, a) after the correction, or unchanged while it has not proven itself.
    st: a state(conn) already fetched (fixture_rows asks once for all its games instead of once per game)."""
    ev, W, mk = st if st is not None else state(conn)
    if not ev["live"] or W is None or not k or k[0] is None:
        return tuple(k) if k else k
    base, extra = dict(zip(BASE, feats(rh, ra))), extra or {}
    x = np.array([base[f] if f in base else extra.get(f, 0.0) for f in ev["features"]])
    return tuple(float(v) for v in _apply(W, x, k))
