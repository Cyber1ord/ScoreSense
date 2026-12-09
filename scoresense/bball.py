"""Basketball model: every team gets an attack and a defence rating in points, there is a home edge and a back-to-back penalty.
Fitted by weighted ridge regression on both teams' points (recent games count more). Gives the predicted score, margin, total
and the chance of a home win. Tested on past games with a walk-forward backtest, like the football model."""
from math import erf, sqrt

import numpy as np
import pandas as pd

TIRED_DAYS = 1   # played yesterday (rest of 1 day or less) counts as a back-to-back


def _phi(x):
    return 0.5 * (1 + erf(x / sqrt(2)))


def add_rest(g):
    """Days since each team's previous game, known from the schedule before tip-off. First game of the data: None."""
    g = g.sort_values("date").reset_index(drop=True)
    last, rh, ra = {}, [], []
    for r in g.itertuples():
        rh.append((r.date - last[r.home]).days if r.home in last else None)
        ra.append((r.date - last[r.away]).days if r.away in last else None)
        last[r.home] = last[r.away] = r.date
    return g.assign(rest_h=rh, rest_a=ra)


class BasketModel:
    def __init__(self, half_life_days=150.0, ridge=8.0):
        self.half_life, self.ridge = half_life_days, ridge
        self.teams, self.index = [], {}

    def fit(self, games, as_of):
        g = add_rest(games[games["date"] < as_of])
        self.teams = sorted(set(g["home"]) | set(g["away"]))
        self.index = {t: i for i, t in enumerate(self.teams)}
        n, k = len(g), len(self.teams)
        if n == 0:
            self.mu, self.home_edge, self.rest_pen, self.sd_margin, self.sd_total = 110.0, 0.0, 0.0, 12.0, 20.0
            self.off, self.dfn = np.zeros(0), np.zeros(0)
            return self
        age = (pd.Timestamp(as_of) - g["date"]).dt.days.to_numpy(float)
        w = 0.5 ** (age / self.half_life)
        hi = g["home"].map(self.index).to_numpy()
        ai = g["away"].map(self.index).to_numpy()
        tired_h = (g["rest_h"].fillna(9) <= TIRED_DAYS).to_numpy(float)
        tired_a = (g["rest_a"].fillna(9) <= TIRED_DAYS).to_numpy(float)
        # columns: mu, home edge, tired, attack[k], defence[k]; two rows per game (home points, away points)
        X = np.zeros((2 * n, 3 + 2 * k))
        y = np.concatenate([g["hp"].to_numpy(float), g["ap"].to_numpy(float)])
        r = np.arange(n)
        X[:, 0] = 1
        X[r, 1], X[n + r, 1] = 0.5, -0.5
        X[r, 2], X[n + r, 2] = tired_h, tired_a
        X[r, 3 + hi], X[n + r, 3 + ai] = 1, 1                        # attack of the team scoring
        X[r, 3 + k + ai], X[n + r, 3 + k + hi] = -1, -1              # defence of the team conceding (+ = leaks points)
        W = np.concatenate([w, w])
        pen = np.zeros(3 + 2 * k)
        pen[3:] = self.ridge
        A = X.T @ (X * W[:, None]) + np.diag(pen)
        beta = np.linalg.solve(A, X.T @ (W * y))
        self.mu, self.home_edge, self.rest_pen = float(beta[0]), float(beta[1]), float(beta[2])
        self.off, self.dfn = beta[3:3 + k], beta[3 + k:]
        pred = X @ beta
        res_h, res_a = (y - pred)[:n], (y - pred)[n:]
        wt = w / w.sum()
        self.sd_margin = float(max(5.0, np.sqrt(np.sum(wt * (res_h - res_a) ** 2))))
        self.sd_total = float(max(8.0, np.sqrt(np.sum(wt * (res_h + res_a) ** 2))))
        return self

    def _rating(self, team):
        i = self.index.get(team)
        return (self.off[i], self.dfn[i]) if i is not None else (0.0, 0.0)

    def predict(self, home, away, rest_h=None, rest_a=None):
        oh, dh = self._rating(home)
        oa, da = self._rating(away)
        th = 1.0 if rest_h is not None and rest_h <= TIRED_DAYS else 0.0
        ta = 1.0 if rest_a is not None and rest_a <= TIRED_DAYS else 0.0
        pts_h = self.mu + self.home_edge / 2 + oh - da + self.rest_pen * th
        pts_a = self.mu - self.home_edge / 2 + oa - dh + self.rest_pen * ta
        margin = pts_h - pts_a
        p = _phi(margin / self.sd_margin)
        return {"pts_h": pts_h, "pts_a": pts_a, "margin": margin, "total": pts_h + pts_a, "p_home": p, "p_away": 1 - p,
                "sd_margin": self.sd_margin, "sd_total": self.sd_total, "unseen": [t for t in (home, away) if t not in self.index]}

    def p_over(self, line, home, away, rest_h=None, rest_a=None):
        """Chance the two teams score more than the line in total (a normal curve around the predicted total)."""
        p = self.predict(home, away, rest_h, rest_a)
        return 1 - _phi((line - p["total"]) / p["sd_total"])

    def p_cover(self, spread, home, away, rest_h=None, rest_a=None):
        """Chance the home team wins by more than `spread` points (spread 5.5 = home wins by 6 or more)."""
        p = self.predict(home, away, rest_h, rest_a)
        return 1 - _phi((spread - p["margin"]) / p["sd_margin"])


def backtest(games, start, step_days=14, min_games=60, **kw):
    """Walk forward: fit on everything before each window, predict that window's games, never peek ahead."""
    g = add_rest(games)
    start = pd.Timestamp(start)
    end = g["date"].max() + pd.Timedelta(days=1)
    ll, br, hit, mae, n = [], [], [], [], 0
    t = start
    while t < end:
        nxt = t + pd.Timedelta(days=step_days)
        test = g[(g["date"] >= t) & (g["date"] < nxt)]
        if len(test) and (g["date"] < t).sum() >= min_games:
            m = BasketModel(**kw).fit(g, as_of=t)
            for r in test.itertuples():
                p = m.predict(r.home, r.away, None if pd.isna(r.rest_h) else r.rest_h, None if pd.isna(r.rest_a) else r.rest_a)
                win = 1.0 if r.hp > r.ap else 0.0
                pw = min(max(p["p_home"], 1e-6), 1 - 1e-6)
                ll.append(-(win * np.log(pw) + (1 - win) * np.log(1 - pw)))
                br.append((pw - win) ** 2)
                hit.append((pw > 0.5) == bool(win))
                mae.append(abs(p["margin"] - (r.hp - r.ap)))
        t = nxt
    n = len(ll)
    return {"n": n, "logloss": float(np.mean(ll)) if n else None, "brier": float(np.mean(br)) if n else None,
            "acc": float(np.mean(hit)) if n else None, "margin_mae": float(np.mean(mae)) if n else None}
