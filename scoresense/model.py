"""Dixon-Coles football model.

Idea in plain words: every team has an ATTACK number (how many goals it scores)
and a DEFENCE number (how many goals it lets in; higher = leaks more). The
expected goals of a match come from the home team's attack, the away team's
defence and a home-advantage bonus. Goals are then modelled as Poisson counts,
with a small fix (rho) for low scores like 0-0 and 1-1. Recent matches count
more than old ones (time decay).
"""
import math

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.stats import poisson

UNSEEN_ATTACK = -0.25   # a team we have no data for starts below average...
UNSEEN_DEFENCE = 0.25   # ...in attack and in defence


def _tau(hg, ag, lam, mu, rho):
    """Dixon-Coles correction: nudges the four low-score cells (0-0, 0-1, 1-0, 1-1)."""
    t = np.ones_like(lam, dtype=float)
    t = np.where((hg == 0) & (ag == 0), 1 - lam * mu * rho, t)
    t = np.where((hg == 0) & (ag == 1), 1 + lam * rho, t)
    t = np.where((hg == 1) & (ag == 0), 1 + mu * rho, t)
    t = np.where((hg == 1) & (ag == 1), 1 - rho, t)
    return t


class DixonColes:
    def fit(self, matches: pd.DataFrame, as_of: pd.Timestamp, half_life_days: float = 180.0):
        """Learn team strengths from matches played strictly before `as_of`."""
        df = matches[matches["date"] < as_of]
        if df.empty:
            raise ValueError("no matches before as_of")
        self.teams = sorted(set(df["home"]) | set(df["away"]))
        index = {t: i for i, t in enumerate(self.teams)}
        n = len(self.teams)
        h = df["home"].map(index).to_numpy()
        a = df["away"].map(index).to_numpy()
        hg = df["hg"].to_numpy()
        ag = df["ag"].to_numpy()
        age = (as_of - df["date"]).dt.days.to_numpy()
        w = np.exp(-math.log(2) * age / half_life_days)  # recent = bigger weight

        def unpack(x):
            # centre attack and defence on 0 so the numbers have one meaning
            return x[:n] - x[:n].mean(), x[n:2 * n] - x[n:2 * n].mean(), x[2 * n], x[2 * n + 1], x[2 * n + 2]

        def neg_log_likelihood(x):
            att, dfn, base, home_adv, rho = unpack(x)
            lam = np.exp(base + home_adv + att[h] + dfn[a])
            mu = np.exp(base + att[a] + dfn[h])
            tau = np.clip(_tau(hg, ag, lam, mu, rho), 1e-10, None)
            ll = hg * np.log(lam) - lam + ag * np.log(mu) - mu + np.log(tau)
            ridge = 1e-3 * (att @ att + dfn @ dfn)  # keeps teams with few games sane
            return -(w * ll).sum() + ridge

        # shortcut: numeric gradients (slow-ish for huge leagues), upgrade if backtests feel slow
        x0 = np.concatenate([np.zeros(2 * n), [0.2, 0.25, -0.05]])
        bounds = [(None, None)] * (2 * n + 2) + [(-0.3, 0.3)]
        result = minimize(neg_log_likelihood, x0, method="L-BFGS-B", bounds=bounds)
        self.att, self.dfn, self.base, self.home_adv, self.rho = unpack(result.x)
        self.index = index
        return self

    def _strength(self, team: str):
        if team in self.index:
            i = self.index[team]
            return self.att[i], self.dfn[i]
        return UNSEEN_ATTACK, UNSEEN_DEFENCE

    def score_grid(self, home: str, away: str, max_goals: int = 8) -> np.ndarray:
        """Chance of every final score. Row = home goals, column = away goals."""
        att_h, dfn_h = self._strength(home)
        att_a, dfn_a = self._strength(away)
        lam = math.exp(self.base + self.home_adv + att_h + dfn_a)
        mu = math.exp(self.base + att_a + dfn_h)
        goals = np.arange(max_goals + 1)
        grid = np.outer(poisson.pmf(goals, lam), poisson.pmf(goals, mu))
        for i, j in [(0, 0), (0, 1), (1, 0), (1, 1)]:
            grid[i, j] *= float(_tau(np.array(i), np.array(j), np.array(lam), np.array(mu), self.rho))
        return grid / grid.sum()  # scores above max_goals are ignored, so renormalise


def markets(grid: np.ndarray) -> dict:
    """Every market comes from the same score grid, so they never disagree."""
    h = float(np.tril(grid, -1).sum())   # home goals > away goals
    d = float(np.trace(grid))
    a = float(np.triu(grid, 1).sum())
    goals = np.add.outer(np.arange(grid.shape[0]), np.arange(grid.shape[1]))
    return {
        "h": h, "d": d, "a": a,
        "dc_1x": h + d, "dc_x2": d + a, "dc_12": h + a,
        "dnb_h": h / (h + a), "dnb_a": a / (h + a),
        "over25": float(grid[goals >= 3].sum()),
        "btts": float(grid[1:, 1:].sum()),
    }
