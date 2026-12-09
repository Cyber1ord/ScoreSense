import numpy as np
import pandas as pd

from scoresense.bball import BasketModel, backtest


def make_games(n_days=160, seed=1, hca=2.5, base=110.0, noise=11.0):
    """Synthetic league: 8 teams with known offence/defence, everyone plays most days."""
    rng = np.random.default_rng(seed)
    teams = [f"T{i}" for i in range(8)]
    off = dict(zip(teams, np.linspace(-5, 5, 8)))
    dfn = dict(zip(teams, np.linspace(4, -4, 8)))      # positive = leaks points
    rows = []
    day0 = pd.Timestamp("2025-10-20")
    for d in range(n_days):
        order = rng.permutation(teams)
        for i in range(0, 8, 2):
            h, a = order[i], order[i + 1]
            ph = base + hca / 2 + off[h] - dfn[a] / 2 + rng.normal(0, noise / 1.4)
            pa = base - hca / 2 + off[a] - dfn[h] / 2 + rng.normal(0, noise / 1.4)
            rows.append({"date": day0 + pd.Timedelta(days=d), "home": h, "away": a, "hp": round(ph), "ap": round(pa)})
    return pd.DataFrame(rows), off, dfn


def test_fit_recovers_home_edge_and_team_strength_order():
    g, off, dfn = make_games()
    m = BasketModel().fit(g, as_of=g["date"].max() + pd.Timedelta(days=1))
    assert 1.0 < m.home_edge < 4.5                      # true 2.5
    strong, weak = m.predict("T7", "T0"), m.predict("T0", "T7")
    assert strong["p_home"] > 0.7 and weak["p_home"] < 0.45
    assert strong["pts_h"] > strong["pts_a"] and strong["margin"] > 0


def test_probabilities_are_consistent_and_unseen_team_is_flagged():
    g, *_ = make_games()
    m = BasketModel().fit(g, as_of=g["date"].max() + pd.Timedelta(days=1))
    p = m.predict("T3", "T4")
    assert abs(p["p_home"] + p["p_away"] - 1) < 1e-9
    assert 150 < p["total"] < 280
    q = m.predict("T3", "Nobody")
    assert q["unseen"] == ["Nobody"]


def test_back_to_back_costs_points():
    g, *_ = make_games(n_days=200)
    m = BasketModel().fit(g, as_of=g["date"].max() + pd.Timedelta(days=1))
    rested = m.predict("T3", "T4", rest_h=3, rest_a=3)["margin"]
    tired = m.predict("T3", "T4", rest_h=1, rest_a=3)["margin"]
    assert tired <= rested


def test_walk_forward_beats_coin_flip_with_sane_scores():
    g, *_ = make_games(n_days=200)
    res = backtest(g, start="2026-02-01", step_days=14)
    assert res["n"] > 100 and res["logloss"] < 0.66 and res["acc"] > 0.6
    assert res["margin_mae"] < 14
