import numpy as np
import pandas as pd
import pytest

from scoresense.model import DixonColes, markets

TEAMS = {"Strong": 0.6, "Mid1": 0.0, "Mid2": 0.0, "Weak": -0.6}


def simulate(rounds=12, seed=1, start="2025-01-01"):
    """Fake league: every pair plays home and away each round; goals ~ Poisson."""
    rng = np.random.default_rng(seed)
    rows, day = [], pd.Timestamp(start)
    for _ in range(rounds):
        for h, sh in TEAMS.items():
            for a, sa in TEAMS.items():
                if h == a:
                    continue
                rows.append(dict(date=day, home=h, away=a,
                                 hg=rng.poisson(np.exp(0.2 + 0.25 + sh - sa * 0.5)),
                                 ag=rng.poisson(np.exp(0.2 + sa - sh * 0.5))))
                day += pd.Timedelta(days=1)
    return pd.DataFrame(rows)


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
