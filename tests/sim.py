"""Fake leagues for tests: teams with known strength, goals drawn from Poisson."""
import numpy as np
import pandas as pd
from scipy.stats import poisson

TEAMS = {"Strong": 0.6, "Mid1": 0.0, "Mid2": 0.0, "Weak": -0.6}


def _true_probs(sh, sa):
    lam, mu = np.exp(0.2 + 0.25 + sh - sa * 0.5), np.exp(0.2 + sa - sh * 0.5)
    g = np.outer(poisson.pmf(np.arange(12), lam), poisson.pmf(np.arange(12), mu))
    g /= g.sum()
    return np.tril(g, -1).sum(), np.trace(g), np.triu(g, 1).sum(), lam, mu


def simulate(rounds=12, seed=1, start="2025-01-01", teams=None):
    """Every pair plays home and away each round. Odds = true chances plus a 5% margin."""
    teams = teams or TEAMS
    rng = np.random.default_rng(seed)
    rows, day = [], pd.Timestamp(start)
    for _ in range(rounds):
        for h, sh in teams.items():
            for a, sa in teams.items():
                if h == a:
                    continue
                ph, pd_, pa, lam, mu = _true_probs(sh, sa)
                rows.append(dict(date=day, home=h, away=a, hg=rng.poisson(lam), ag=rng.poisson(mu),
                                 odds_h=1 / (ph * 1.05), odds_d=1 / (pd_ * 1.05), odds_a=1 / (pa * 1.05)))
                day += pd.Timedelta(days=1)
    return pd.DataFrame(rows)
