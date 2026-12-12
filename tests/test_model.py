import pandas as pd
import pytest

from scoresense.model import DixonColes, markets
from tests.sim import simulate


@pytest.fixture(scope="module")
def fitted():
    df = simulate()
    return DixonColes().fit(df, as_of=df["date"].max() + pd.Timedelta(days=1))


def test_grid_sums_to_one(fitted):
    assert fitted.score_grid("Strong", "Weak").sum() == pytest.approx(1.0, abs=1e-9)


def test_markets_consistent(fitted):
    m = markets(fitted.score_grid("Mid1", "Mid2"))
    assert m["h"] + m["d"] + m["a"] == pytest.approx(1.0, abs=1e-9)
    assert m["dc_1x"] == pytest.approx(m["h"] + m["d"])
    assert m["dnb_h"] == pytest.approx(m["h"] / (m["h"] + m["a"]))
    assert 0 < m["over25"] < 1 and 0 < m["btts"] < 1


def test_stronger_team_gets_higher_win_chance(fitted):
    strong_home = markets(fitted.score_grid("Strong", "Weak"))["h"]
    weak_home = markets(fitted.score_grid("Weak", "Strong"))["h"]
    assert strong_home > 0.5 > weak_home


def test_unseen_team_gets_valid_probabilities(fitted):
    m = markets(fitted.score_grid("Newly Promoted", "Mid1"))
    assert m["h"] + m["d"] + m["a"] == pytest.approx(1.0, abs=1e-9)
    # a below-average prior: worse than the average team at home
    assert m["h"] < markets(fitted.score_grid("Mid2", "Mid1"))["h"]


def test_fit_ignores_matches_on_or_after_as_of():
    df = simulate(rounds=6)
    as_of = df["date"].max() + pd.Timedelta(days=1)
    leak = pd.DataFrame([dict(date=as_of, home="Weak", away="Strong", hg=20, ag=0)])
    clean = DixonColes().fit(df, as_of)
    leaky = DixonColes().fit(pd.concat([df, leak], ignore_index=True), as_of)
    a = markets(clean.score_grid("Weak", "Strong"))
    b = markets(leaky.score_grid("Weak", "Strong"))
    assert a == pytest.approx(b)


def test_fit_with_no_earlier_matches_raises():
    df = simulate(rounds=1)
    with pytest.raises(ValueError):
        DixonColes().fit(df, as_of=df["date"].min())


def test_exact_gradient_matches_numeric_gradient():
    """The hand-written gradient is what makes backtests fast: it must agree with finite differences."""
    import numpy as np
    import pandas as pd
    from scipy.optimize import approx_fprime
    import scoresense.model as m
    captured = {}
    real_minimize = m.minimize

    def spy(fun, x0, **kw):
        captured["fun"], captured["x0"] = fun, x0
        return real_minimize(fun, x0, **kw)
    m.minimize = spy
    try:
        rng = np.random.default_rng(0)
        teams = list("ABCDEF")
        rows = [(pd.Timestamp("2025-01-01") + pd.Timedelta(days=int(i)), teams[i % 6], teams[(i * 5 + 1) % 6],
                 int(rng.poisson(1.5)), int(rng.poisson(1.1)), int(rng.integers(2, 9)), int(rng.integers(1, 7))) for i in range(150)]
        rows = [r for r in rows if r[1] != r[2]]
        df = pd.DataFrame(rows, columns=["date", "home", "away", "hg", "ag", "sot_h", "sot_a"])
        m.DixonColes().fit(df, as_of=pd.Timestamp("2026-01-01"), ridge=0.05, sot_weight=0.4)
    finally:
        m.minimize = real_minimize
    x = np.random.default_rng(1).normal(0, 0.1, len(captured["x0"]))
    x[-1] = 0.05
    exact = captured["fun"](x)[1]
    numeric = approx_fprime(x, lambda v: captured["fun"](v)[0], 1e-6)
    assert np.allclose(exact, numeric, atol=1e-4, rtol=1e-4)


def test_blank_shot_stats_filled_with_zeros_do_not_shrink_the_goals_the_model_expects():
    import numpy as np, pandas as pd
    rng = np.random.default_rng(3)
    teams = [f"T{i}" for i in range(8)]
    rows = []
    for d in range(160):
        h, a = rng.choice(8, 2, replace=False)
        rows.append(dict(date=pd.Timestamp("2026-01-01") + pd.Timedelta(days=d), home=teams[h], away=teams[a],
                         hg=int(rng.poisson(1.2)), ag=int(rng.poisson(0.9)), sot_h=0, sot_a=0))   # a feed that fills 0 for "unknown"
    df = pd.DataFrame(rows)
    m = DixonColes().fit(df, as_of=df["date"].max() + pd.Timedelta(days=1), half_life_days=240, ridge=3.0)
    goals = DixonColes().fit(df.drop(columns=["sot_h", "sot_a"]), as_of=df["date"].max() + pd.Timedelta(days=1), half_life_days=240, ridge=3.0)
    assert abs(m.base - goals.base) < 1e-6 and abs(m.home_adv - goals.home_adv) < 1e-6
