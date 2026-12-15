"""The Lab: a small gradient-boosted correction on top of the bookmaker price, written in plain numpy so it trains and runs on the phone.
It starts from the market's chances and learns small corrections from rest days, recent form, shots, draw habits and how the price moved.
It is tested the same way as everything else: trained only on games before each test block, compared with the closing market on the same games.
Its corrections are used only when that test says it is clearly better (see verdict)."""
import math
from collections import defaultdict, deque

import numpy as np

from scoresense import backtest

FEATURES = ["close_h", "close_d", "close_a", "move_h", "move_d", "move_a", "has_open", "rest_h", "rest_a", "pts_h", "pts_a",
            "gd_h", "gd_a", "sot_h", "sot_a", "draws_h", "draws_a"]
BINS = 24
ROUNDS, DEPTH, RATE, MIN_LEAF, LAMBDA = 60, 2, 0.05, 120, 20.0     # small and cautious on purpose
TEST_DAYS = 120            # one retrain per block of this many days
MIN_TRAIN = 1500


def features(rows):
    """rows: list of dicts sorted by date, with date (datetime), home, away, odds_h/d/a, op_h/d/a, sot_h/sot_a, hg, ag.
    Returns (X, keep) where X has one row per kept game; every feature comes only from games played before it."""
    hist = defaultdict(lambda: deque(maxlen=20))     # team -> recent (date, points, gd, sot_diff, drew)
    X, keep = [], []
    for i, r in enumerate(rows):
        h, a = r["home"], r["away"]
        ok = all(r.get(k) for k in ("odds_h", "odds_d", "odds_a"))
        if ok:
            c = backtest.shin(r["odds_h"], r["odds_d"], r["odds_a"])
            has_open = all(r.get(k) for k in ("op_h", "op_d", "op_a"))
            o = backtest.shin(r["op_h"], r["op_d"], r["op_a"]) if has_open else c
            def side(t):
                q = hist[t]
                if not q:
                    return None
                last5, last10 = list(q)[-5:], list(q)[-10:]
                rest = min(14, (r["date"] - q[-1][0]).days)
                sots = [x[3] for x in last10 if x[3] is not None]
                return (rest, sum(x[1] for x in last5) / len(last5), sum(x[2] for x in last10) / len(last10),
                        (sum(sots) / len(sots)) if sots else 0.0, sum(x[4] for x in q) / len(q))
            sh, sa = side(h), side(a)
            if sh and sa:
                X.append([*c, *(c[k] - o[k] for k in range(3)), 1.0 if has_open else 0.0, sh[0], sa[0], sh[1], sa[1], sh[2], sa[2], sh[3], sa[3], sh[4], sa[4]])
                keep.append(i)
        if r.get("hg") is not None:
            hg, ag = r["hg"], r["ag"]
            sd = (r["sot_h"] - r["sot_a"]) if r.get("sot_h") is not None and r.get("sot_a") is not None else None
            hist[h].append((r["date"], 3 if hg > ag else 1 if hg == ag else 0, hg - ag, sd, hg == ag))
            hist[a].append((r["date"], 3 if ag > hg else 1 if hg == ag else 0, ag - hg, None if sd is None else -sd, hg == ag))
    return np.array(X, dtype=float), keep


def _softmax(F):
    z = F - F.max(1, keepdims=True)
    e = np.exp(z)
    return e / e.sum(1, keepdims=True)


class _Tree:
    """A depth-limited regression tree on pre-binned features, fitted to first and second derivatives (Newton leaf values)."""

    def __init__(self, depth):
        self.depth, self.node = depth, None

    def fit(self, B, g, h, edges):
        self.node = self._grow(B, g, h, np.arange(len(g)), self.depth, edges)
        return self

    def _grow(self, B, g, h, idx, depth, edges):
        G, H = g[idx].sum(), h[idx].sum()
        leaf = -G / (H + LAMBDA)
        if depth == 0 or len(idx) < 2 * MIN_LEAF:
            return leaf
        best = (0.0, None, None)
        base = G * G / (H + LAMBDA)
        for f in range(B.shape[1]):
            gs = np.bincount(B[idx, f], weights=g[idx], minlength=BINS)
            hs = np.bincount(B[idx, f], weights=h[idx], minlength=BINS)
            cs = np.bincount(B[idx, f], minlength=BINS)
            gl, hl, cl = np.cumsum(gs)[:-1], np.cumsum(hs)[:-1], np.cumsum(cs)[:-1]
            gr, hr, cr = G - gl, H - hl, len(idx) - cl
            gain = gl * gl / (hl + LAMBDA) + gr * gr / (hr + LAMBDA) - base
            gain[(cl < MIN_LEAF) | (cr < MIN_LEAF)] = -1
            b = int(np.argmax(gain))
            if gain[b] > best[0]:
                best = (float(gain[b]), f, b)
        if best[1] is None:
            return leaf
        _, f, b = best
        left = idx[B[idx, f] <= b]
        right = idx[B[idx, f] > b]
        return (f, b, self._grow(B, g, h, left, depth - 1, edges), self._grow(B, g, h, right, depth - 1, edges))

    def predict(self, B):
        out = np.empty(len(B))
        def walk(node, idx):
            if not isinstance(node, tuple):
                out[idx] = node
                return
            f, b, l, r = node
            m = B[idx, f] <= b
            walk(l, idx[m]); walk(r, idx[~m])
        walk(self.node, np.arange(len(B)))
        return out


class Booster:
    """Multi-class boosting that starts from log(market) and adds small tree corrections."""

    def fit(self, X, y, rounds=ROUNDS):
        self.edges = [np.unique(np.quantile(X[:, f], np.linspace(0, 1, BINS + 1)[1:-1])) for f in range(X.shape[1])]
        B = self._bin(X)
        F = np.log(np.clip(X[:, :3], 1e-6, 1))
        Y = np.eye(3)[y]
        self.trees = []
        for _ in range(rounds):
            P = _softmax(F)
            round_trees = []
            for k in range(3):
                g, h = P[:, k] - Y[:, k], np.maximum(P[:, k] * (1 - P[:, k]), 1e-6)
                t = _Tree(DEPTH).fit(B, g, h, self.edges)
                F[:, k] += RATE * t.predict(B)
                round_trees.append(t)
            self.trees.append(round_trees)
        return self

    def _bin(self, X):
        return np.stack([np.minimum(np.searchsorted(self.edges[f], X[:, f], side="right"), BINS - 1) for f in range(X.shape[1])], 1)

    def predict(self, X):
        B = self._bin(X)
        F = np.log(np.clip(X[:, :3], 1e-6, 1))
        for round_trees in self.trees:
            for k in range(3):
                F[:, k] += RATE * round_trees[k].predict(B)
        return _softmax(F)


def _ll(P, y):
    return -np.log(np.clip(P[np.arange(len(y)), y], 1e-12, 1))


def evaluate(rows, progress=None):
    """Walk forward: train on everything before each block, predict the block. Returns a dict with log-loss of the closing market,
    the correction, and the paired gap with its 95% range; plus the per-game probabilities."""
    X, y, days, lg = _prepare(rows)
    if len(y) <= MIN_TRAIN + 200:
        return {"n": 0, "ready": False, "why": "not enough finished games with prices yet"}
    start = days[min(MIN_TRAIN, len(days) - 1)]
    P = np.full((len(y), 3), np.nan)
    edge = start
    blocks = []
    while edge <= days.max():
        blocks.append((edge, edge + TEST_DAYS))
        edge += TEST_DAYS
    for n, (lo, hi) in enumerate(blocks):
        te, tr = (days >= lo) & (days < hi), days < lo
        if te.sum() == 0 or tr.sum() < MIN_TRAIN:
            continue
        P[te] = Booster().fit(X[tr], y[tr]).predict(X[te])
        if progress:
            progress(n + 1, len(blocks))
    done = ~np.isnan(P[:, 0])
    if done.sum() < 200:
        return {"n": int(done.sum()), "ready": False, "why": "not enough finished games with prices yet"}
    M = X[done, :3]
    d = _ll(M, y[done]) - _ll(P[done], y[done])          # positive = the correction is better
    se = float(d.std(ddof=1) / math.sqrt(len(d)))      # normal range: light enough for a phone
    lo, hi = float(d.mean()) - 1.96 * se, float(d.mean()) + 1.96 * se
    res = {"n": int(done.sum()), "market_ll": float(_ll(M, y[done]).mean()), "lab_ll": float(_ll(P[done], y[done]).mean()),
           "gain": float(d.mean()), "low": float(lo), "high": float(hi),
           "market_hit": float((M.argmax(1) == y[done]).mean()), "lab_hit": float((P[done].argmax(1) == y[done]).mean())}
    per = []
    for league in sorted(set(lg[done])):
        m = lg[done] == league
        if m.sum() >= 150:
            dl = d[m]
            per.append({"league": league, "n": int(m.sum()), "gain": float(dl.mean()), "low": float(dl.mean() - 1.96 * dl.std(ddof=1) / math.sqrt(m.sum()))})
    res["leagues"] = per
    res["ready"] = res["low"] > 0
    res["why"] = ("clearly better than the market on games it had not seen" if res["ready"] else
                  "not clearly better than the market, so its corrections are not used")
    return res


def importance(X, y):
    """How much each input mattered in a model trained on everything: the share of the log-loss gain from splits on it."""
    b = Booster().fit(X, y, rounds=ROUNDS)
    score = np.zeros(X.shape[1])
    def walk(node, w=1.0):
        if isinstance(node, tuple):
            score[node[0]] += w
            walk(node[2], w / 2); walk(node[3], w / 2)
    for rt in b.trees:
        for t in rt:
            walk(t.node)
    s = score / max(score.sum(), 1e-9)
    return sorted(zip(FEATURES, s), key=lambda x: -x[1])


def _prepare(rows):
    X, keep = features(rows)
    y = np.array([0 if rows[i]["hg"] > rows[i]["ag"] else 1 if rows[i]["hg"] == rows[i]["ag"] else 2 for i in keep])
    days = np.array([rows[i]["date"].toordinal() for i in keep])
    lg = np.array([rows[i]["league"] for i in keep])
    o = np.argsort(days, kind="stable")
    if not len(keep):
        return np.zeros((0, len(FEATURES))), np.zeros(0, dtype=int), np.zeros(0, dtype=int), np.zeros(0, dtype=str)
    return X[o], y[o], days[o], lg[o]


def _apply_cal(P, p):
    z = np.log(np.clip(P, 1e-6, 1)) * p[0]
    z[:, 1] += p[1]
    z[:, 0] += p[2]
    return _softmax(z)


def evaluate_calibration(rows):
    """The market's chances rescaled (one strength, one draw shift, one home shift) with settings learned only from earlier games."""
    from scipy.optimize import minimize
    X, y, days, _lg = _prepare(rows)
    if len(y) <= MIN_TRAIN + 200:
        return {"n": 0, "ready": False, "why": "not enough finished games with prices yet"}
    M, C, Y = [], [], []
    edge = days[MIN_TRAIN]
    while edge <= days.max():
        tr, te = days < edge, (days >= edge) & (days < edge + TEST_DAYS)
        if te.sum():
            p = minimize(lambda q: _ll(_apply_cal(X[tr, :3], q), y[tr]).mean(), [1, 0, 0], method="Nelder-Mead", options={"maxiter": 200}).x
            M.append(X[te, :3]); C.append(_apply_cal(X[te, :3], p)); Y.append(y[te])
        edge += TEST_DAYS
    M, C, Y = np.concatenate(M), np.concatenate(C), np.concatenate(Y)
    d = _ll(M, Y) - _ll(C, Y)
    se = float(d.std(ddof=1) / math.sqrt(len(d)))
    g = float(d.mean())
    return {"n": int(len(Y)), "market_ll": float(_ll(M, Y).mean()), "lab_ll": float(_ll(C, Y).mean()), "gain": g, "low": g - 1.96 * se, "high": g + 1.96 * se,
            "ready": g - 1.96 * se > 0, "why": "calibration only"}


KEY, STATE_KEY = "lab_result", "lab_state"


def run_all(conn, progress=None):
    """Both tests on the stored finished games with prices. Saves the answer so the page opens instantly."""
    import json
    from datetime import datetime
    rows = [dict(r) for r in conn.execute("SELECT * FROM matches WHERE hg IS NOT NULL ORDER BY date")]
    for r in rows:
        r["date"] = datetime.strptime(str(r["date"])[:10], "%Y-%m-%d")
    out = {"at": datetime.now().strftime("%d %b %H:%M"), "calibration": evaluate_calibration(rows), "boost": evaluate(rows, progress)}
    try:
        out["segments"] = segments(rows)[:14]
    except Exception:
        out["segments"] = []
    out["basketball"] = basketball_test(conn)
    try:
        X, y, _d, _l = _prepare(rows)
        out["importance"] = [(n, round(float(s), 3)) for n, s in importance(X, y)[:6]] if len(y) > MIN_TRAIN else []
    except Exception:
        out["importance"] = []
    conn.execute("INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", (KEY, json.dumps(out)))
    conn.commit()
    return out


def saved(conn):
    import json
    try:
        r = conn.execute("SELECT value FROM settings WHERE key=?", (KEY,)).fetchone()
        return json.loads(r[0]) if r else None
    except Exception:
        return None


def state(conn):
    try:
        r = conn.execute("SELECT value FROM settings WHERE key=?", (STATE_KEY,)).fetchone()
        return r[0] if r else ""
    except Exception:
        return ""


def set_state(conn, text):
    conn.execute("INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", (STATE_KEY, text))
    conn.commit()


def league_label(code):
    try:
        from scoresense.web import league_name
        return league_name(code)
    except Exception:
        return code


def render(conn, running=False):
    """The Lab page body."""
    from html import escape
    res, st = saved(conn), state(conn)
    f4 = lambda x: f"{x:.4f}"
    head = ("<h1><i>Lab</i> tests</h1><p class='sub'>Models that try to beat the bookmaker price. Each is trained only on games before the games it is tested on, on this phone.</p>")
    if not res:
        verdict = ("<div class='card'><b>Verdict</b><div class='big' style='margin:6px 0'>Not tested yet</div>"
                   "<p class='mut'>Press Run tests now. Until a test clearly beats the market, My model stays on the market price.</p></div>")
        table = ""
    else:
        ready = any((res.get(k) or {}).get("ready") for k in ("calibration", "boost", "basketball"))
        verdict = (f"<div class='card'><b>Verdict</b><div class='big' style='margin:6px 0;color:var({'--ok' if ready else '--no'})'>{'Clearly better' if ready else 'Not used'}</div>"
                   f"<p class='mut'>{'A test beat the closing market with a clear margin.' if ready else 'No test has beaten the closing market with a clear margin. My model stays on the market price.'}</p></div>")
        def row(name, r):
            if not r.get("n"):
                return f"<tr><td style='text-align:left'>{name}</td><td colspan=3 class='mut'>{escape(r.get('why', ''))}</td></tr>"
            tag = "Yes" if r["ready"] else ("Worse" if r["high"] < 0 else "No")
            return f"<tr><td style='text-align:left'>{name}</td><td>{f4(r['lab_ll'])}</td><td>{r['gain']:+.4f}</td><td>{tag}</td></tr>"
        b = res["boost"]
        n = b.get("n") or res["calibration"].get("n") or 0
        mk = b.get("market_ll") or res["calibration"].get("market_ll")
        table = (f"<div class='card'><b>Tests ({n:,} games)</b><table class='pt'><tr><th style='text-align:left'></th><th>Log loss</th><th>vs market</th><th>Clear?</th></tr>"
                 f"<tr><td style='text-align:left'>Market (closing)</td><td>{f4(mk) if mk else '-'}</td><td>-</td><td>-</td></tr>"
                 + row("Calibration only", res["calibration"]) + row("Boosted corrections", b) + "</table>"
                 "<p class='mut'>Lower log loss is better. vs market: a positive number means better than the market. Clear means the 95% range stays above zero.</p></div>")
        lgs = b.get("leagues") or []
        if lgs:
            trs = "".join(f"<tr><td style='text-align:left'>{escape(league_label(r['league']))}</td><td>{r['n']}</td><td>{r['gain']:+.4f}</td><td>{'Yes' if r['low'] > 0 else 'No'}</td></tr>" for r in lgs)
            table += ("<div class='card'><b>Boosted corrections by league</b><table class='pt'><tr><th style='text-align:left'>League</th><th>Games</th><th>vs market</th><th>Clear?</th></tr>"
                      + trs + "</table><p class='mut'>Second divisions (Championship, Segunda) are where prices are usually thinnest.</p></div>")
        seg = res.get("segments") or []
        if seg:
            sr = "".join(f"<tr><td style='text-align:left'>{escape(league_label(r['league']))} {escape(r['outcome'])}<br><span class='mut'>{escape(r['band'])}</span></td>"
                         f"<td>{r['n']}</td><td>{r['said'] * 100:.0f}% / {r['happened'] * 100:.0f}%</td><td>{r['z']:+.1f}</td><td>{'Watch' if r['flag'] else '-'}</td></tr>" for r in seg[:8])
            nflag = sum(1 for r in seg if r["flag"])
            table += ("<div class='card'><b>Where the market may be off</b><table class='pt'><tr><th style='text-align:left'>Segment</th><th>Games</th><th>Said / happened</th><th>z</th><th></th></tr>"
                      + sr + f"</table><p class='mut'>{nflag} segment(s) pass the strict test (both halves of history agree and z above 3). With 50+ segments some look odd by luck, "
                      "so Watch means: check it on new games, not a tip. The saved forecasts will confirm or drop it.</p></div>")
        bb = res.get("basketball") or {}
        if bb.get("n", 0) >= bb.get("needed", 150) and "gain" in bb:
            table += (f"<div class='card'><b>Basketball vs the bookmaker ({bb['n']} games)</b><p class='mut'>App log loss {bb['app_ll']:.4f}, market {bb['market_ll']:.4f}, "
                      f"gain {bb['gain']:+.4f} (range {bb['low']:+.4f} to {bb['high']:+.4f}). {'Clearly better.' if bb['ready'] else 'Not clearly better, so basketball stays on the market price.'}</p></div>")
        else:
            table += (f"<div class='card'><b>Basketball vs the bookmaker</b><p class='mut'>Collecting: {bb.get('n', 0)} of {bb.get('needed', 150)} finished games with a saved forecast and price. "
                      "There is no free history of basketball prices, so the app saves them as it runs, and this test fills in by itself.</p></div>")
        imp = res.get("importance") or []
        if imp:
            table += ("<div class='card'><b>What the boosted model leaned on</b><p class='mut'>" + " · ".join(f"{escape(n)} {s * 100:.0f}%" for n, s in imp)
                      + "</p><p class='mut'>Inputs: the price and how it moved, rest days, recent form, shots on target, draw habits. Lineup news cannot be tested on past games, "
                        "so it is measured through the saved forecasts instead.</p></div>")
    busy = st.startswith("running")
    btn = (f"<form method='post' action='/lab/run'><button {'disabled' if busy else ''}>{'Running… ' + escape(st[8:]) if busy else 'Run tests now'}</button></form>")
    foot = (f"<div class='card'>{btn}<p class='mut'>{'Last run: ' + escape(res['at']) + '. ' if res else ''}A run takes a few minutes and keeps going if you leave the page. "
            "Results are saved, so this page opens instantly.</p>" + (f"<p class='mut'>{escape(st)}</p>" if st and not busy and st != 'Finished.' else "") + "</div>")
    reload = "<script>setTimeout(function(){location.reload();},8000);</script>" if busy else ""
    return head + verdict + table + foot + reload


# ---------------- where could an edge hide? ----------------
BANDS = [("favourite (over 50%)", 0.50, 1.01), ("middle (30 to 50%)", 0.30, 0.50), ("outsider (under 30%)", 0.0, 0.30)]
OUT = ("home win", "draw", "away win")


def segments(rows):
    """Does the market's stated chance match what happened, in each league, outcome and price band? For every segment: games, said, happened,
    and a z-score. A segment is only flagged if both halves of the history agree in direction (each |z| above 1.5) and the whole is above 3,
    because with dozens of segments some always look odd by luck. Also the return on 1 unit at the closing price, with its 95% range."""
    X, keep = features(rows)
    if not len(keep):
        return []
    y = np.array([0 if rows[i]["hg"] > rows[i]["ag"] else 1 if rows[i]["hg"] == rows[i]["ag"] else 2 for i in keep])
    lg = np.array([rows[i]["league"] for i in keep])
    odds = np.array([[rows[i]["odds_h"], rows[i]["odds_d"], rows[i]["odds_a"]] for i in keep], dtype=float)
    days = np.array([rows[i]["date"].toordinal() for i in keep])
    half = days > np.median(days)
    out = []
    for league in sorted(set(lg)):
        for k in range(3):
            p = X[:, k]
            for name, lo, hi in BANDS:
                m = (lg == league) & (p >= lo) & (p < hi)
                if m.sum() < 150:
                    continue
                hit = (y[m] == k).astype(float)
                said = p[m]
                var = (said * (1 - said)).sum()
                def z(sel):
                    s = m & sel
                    if s.sum() < 40:
                        return 0.0
                    pp = p[s]
                    return float(((y[s] == k) - pp).sum() / math.sqrt(max((pp * (1 - pp)).sum(), 1e-9)))
                zt, z1, z2 = float((hit - said).sum() / math.sqrt(max(var, 1e-9))), z(~half), z(half)
                ret = np.where(y[m] == k, odds[m, k] - 1.0, -1.0)
                se = float(ret.std(ddof=1) / math.sqrt(len(ret)))
                flag = abs(zt) > 3 and z1 * z2 > 0 and min(abs(z1), abs(z2)) > 1.5
                out.append({"league": league, "outcome": OUT[k], "band": name, "n": int(m.sum()), "said": float(said.mean()), "happened": float(hit.mean()),
                            "z": zt, "z1": z1, "z2": z2, "roi": float(ret.mean()), "roi_low": float(ret.mean() - 1.96 * se), "roi_high": float(ret.mean() + 1.96 * se), "flag": bool(flag)})
    out.sort(key=lambda r: -abs(r["z"]))
    return out



BB_NEEDED = 150


def basketball_test(conn):
    """Basketball: the app's saved home-win chance against the bookmaker's (margin removed) on finished games, using only the forecast and price saved
    BEFORE the game. There is no free history of basketball prices, so this fills in as the app keeps running; it needs BB_NEEDED games."""
    from scoresense import bball
    out = {"n": 0, "needed": BB_NEEDED, "ready": False, "why": "collecting"}
    try:
        games = conn.execute("SELECT date, home, away, hp, ap FROM bb_games WHERE hp IS NOT NULL").fetchall()
        fc = conn.execute("SELECT date, home, away, probability FROM prediction_ledger WHERE sport='basketball' AND market='winner' AND selection='home' AND source='app' "
                          "ORDER BY rowid").fetchall()
        px = conn.execute("SELECT date, home, away, selection, odds FROM odds_snapshots WHERE sport='basketball' AND market='winner' ORDER BY rowid").fetchall()
    except Exception:
        return out
    teams = {t for g in games for t in (g[1], g[2])}
    first_fc = {}
    for d, h, a, p in fc:
        first_fc.setdefault((d, h, a), p)               # the earliest saved forecast per game
    last_px = {}
    for d, h, a, sel, o in px:
        last_px.setdefault((d, h, a), {})[sel] = o      # the latest saved price per game
    res = {(g[0], g[1], g[2]): (g[3] > g[4]) for g in games}
    ll_app, ll_mkt = [], []
    for key, p in first_fc.items():
        o = last_px.get(key)
        if not o or "home" not in o or "away" not in o:
            continue
        h, a = bball.find_team(key[1], teams), bball.find_team(key[2], teams)
        win = res.get((key[0], h, a))
        if win is None:
            continue
        ih, ia = 1 / o["home"], 1 / o["away"]
        pm = ih / (ih + ia)
        f = lambda q: -math.log(min(max(q if win else 1 - q, 1e-6), 1 - 1e-6))
        ll_app.append(f(p)); ll_mkt.append(f(pm))
    n = len(ll_app)
    out["n"] = n
    if n < BB_NEEDED:
        return out
    d = np.array(ll_mkt) - np.array(ll_app)
    se = float(d.std(ddof=1) / math.sqrt(n))
    g = float(d.mean())
    out.update({"app_ll": float(np.mean(ll_app)), "market_ll": float(np.mean(ll_mkt)), "gain": g, "low": g - 1.96 * se, "high": g + 1.96 * se,
                "ready": g - 1.96 * se > 0, "why": "tested on saved forecasts and prices"})
    return out
