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
    def fit(self, matches: pd.DataFrame, as_of: pd.Timestamp, half_life_days: float = 240.0,
            ridge: float = 1e-3, sot_weight: float = 0.6):   # defaults chosen on 2023-24, confirmed on 2024-26
        """Learn team strengths from matches played strictly before `as_of`.

        half_life_days: how fast old matches fade (after this many days a match counts half).
        ridge: pulls every team towards average; bigger = more caution with teams that have few games.
        sot_weight: 0 uses goals only; 0.4 means 40% of the 'goals' a team gets credit for come from its
        shots on target (scaled to goals), which is a steadier signal of quality than lucky goals.
        """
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
        # what the Poisson part is trained on: goals, optionally blended with scaled shots on target
        th, ta = hg.astype(float), ag.astype(float)
        if sot_weight > 0 and "sot_h" in df and df["sot_h"].notna().any():
            sh, sa = df["sot_h"].to_numpy(dtype=float), df["sot_a"].to_numpy(dtype=float)
            ok = ~(np.isnan(sh) | np.isnan(sa)) & (np.nan_to_num(sh) + np.nan_to_num(sa) > 0)   # 0 shots on target for both sides is a feed filling a blank, not a real game
            conv = (hg[ok].sum() + ag[ok].sum()) / max(sh[ok].sum() + sa[ok].sum(), 1.0)   # goals per shot on target
            th = np.where(ok, (1 - sot_weight) * hg + sot_weight * conv * np.nan_to_num(sh), th)
            ta = np.where(ok, (1 - sot_weight) * ag + sot_weight * conv * np.nan_to_num(sa), ta)

        def unpack(x):
            # centre attack and defence on 0 so the numbers have one meaning
            return x[:n] - x[:n].mean(), x[n:2 * n] - x[n:2 * n].mean(), x[2 * n], x[2 * n + 1], x[2 * n + 2]

        def objective(x):
            att, dfn, base, home_adv, rho = unpack(x)
            lam = np.exp(base + home_adv + att[h] + dfn[a])
            mu = np.exp(base + att[a] + dfn[h])
            tau_raw = _tau(hg, ag, lam, mu, rho)
            tau = np.clip(tau_raw, 1e-10, None)
            ll = th * np.log(lam) - lam + ta * np.log(mu) - mu + np.log(tau)
            value = -(w * ll).sum() + ridge * (att @ att + dfn @ dfn)
            # exact gradient (same maths as the formula above, written out by hand)
            live = tau_raw > 1e-10
            c00, c01, c10, c11 = ((hg == 0) & (ag == 0)) & live, ((hg == 0) & (ag == 1)) & live, ((hg == 1) & (ag == 0)) & live, ((hg == 1) & (ag == 1)) & live
            t_lam = np.where(c00, -lam * mu * rho / tau, 0.0) + np.where(c01, lam * rho / tau, 0.0)
            t_mu = np.where(c00, -lam * mu * rho / tau, 0.0) + np.where(c10, mu * rho / tau, 0.0)
            t_rho = np.where(c00, -lam * mu / tau, 0.0) + np.where(c01, lam / tau, 0.0) + np.where(c10, mu / tau, 0.0) + np.where(c11, -1.0 / tau, 0.0)
            g_lam, g_mu = w * (th - lam + t_lam), w * (ta - mu + t_mu)
            g_att = np.bincount(h, g_lam, n) + np.bincount(a, g_mu, n)
            g_dfn = np.bincount(a, g_lam, n) + np.bincount(h, g_mu, n)
            g_att = -g_att + 2 * ridge * att
            g_dfn = -g_dfn + 2 * ridge * dfn
            grad = np.concatenate([g_att - g_att.mean(), g_dfn - g_dfn.mean(),
                                   [-(g_lam + g_mu).sum(), -g_lam.sum(), -(w * t_rho).sum()]])
            return value, grad

        x0 = np.concatenate([np.zeros(2 * n), [0.2, 0.25, -0.05]])
        bounds = [(None, None)] * (2 * n + 2) + [(-0.3, 0.3)]
        result = minimize(objective, x0, jac=True, method="L-BFGS-B", bounds=bounds)
        self.converged = bool(result.success)
        self.att, self.dfn, self.base, self.home_adv, self.rho = unpack(result.x)
        self.index = index
        return self

    def _strength(self, team: str):
        if team in self.index:
            i = self.index[team]
            return self.att[i], self.dfn[i]
        return UNSEEN_ATTACK, UNSEEN_DEFENCE

    def means(self, home: str, away: str) -> tuple:
        """(home goals, away goals) the model expects."""
        att_h, dfn_h = self._strength(home)
        att_a, dfn_a = self._strength(away)
        return math.exp(self.base + self.home_adv + att_h + dfn_a), math.exp(self.base + att_a + dfn_h)

    def score_grid(self, home: str, away: str, max_goals: int = 8, scale_h: float = 1.0, scale_a: float = 1.0) -> np.ndarray:
        """Chance of every final score. Row = home goals, column = away goals. scale_h / scale_a correct each side's expected goals (trained.py)."""
        lam, mu = self.means(home, away)
        lam, mu = lam * scale_h, mu * scale_a
        goals = np.arange(max_goals + 1)
        grid = np.outer(poisson.pmf(goals, lam), poisson.pmf(goals, mu))
        for i, j in [(0, 0), (0, 1), (1, 0), (1, 1)]:
            grid[i, j] *= float(_tau(np.array(i), np.array(j), np.array(lam), np.array(mu), self.rho))
        return grid / grid.sum()  # scores above max_goals are ignored, so renormalise


def top_scores(grid, n=3):
    """The likeliest final scores: [("1-1", 0.12), ...]."""
    flat = sorted(((grid[i, j], i, j) for i in range(grid.shape[0]) for j in range(grid.shape[1])), reverse=True)[:n]
    return [(f"{i}-{j}", float(p)) for p, i, j in flat]


def explain(model: "DixonColes", home: str, away: str, scale_h: float = 1.0, scale_a: float = 1.0, grid=None) -> dict:
    """The numbers behind one prediction, in plain terms (multipliers are against the league average team). grid: the final score grid, when it is not simply the model's own."""
    att_h, dfn_h = model._strength(home)
    att_a, dfn_a = model._strength(away)
    xg_h, xg_a = model.means(home, away)
    xg_h, xg_a = xg_h * scale_h, xg_a * scale_a
    grid = model.score_grid(home, away, scale_h=scale_h, scale_a=scale_a) if grid is None else grid
    return {"xg_h": xg_h, "xg_a": xg_a, "home_boost": math.exp(model.home_adv) - 1,
            "att_h": math.exp(att_h), "dfn_h": math.exp(dfn_h), "att_a": math.exp(att_a), "dfn_a": math.exp(dfn_a),
            "scores": top_scores(grid)}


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
