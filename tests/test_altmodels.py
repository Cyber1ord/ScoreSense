import math

import pandas as pd
import pytest

from scoresense import altmodels as am
from scoresense.model import DixonColes
from tests.sim import simulate


@pytest.fixture(scope="module")
def hist():
    df = simulate(rounds=10)
    return df.rename(columns={}).reset_index(drop=True)


def _ok(p):
    assert len(p) == 3 and sum(p) == pytest.approx(1.0) and all(x > 0 for x in p)


def test_dyn_gives_sensible_chances_and_picks_a_learning_speed(hist):
    m = am.fit_dyn(hist)
    teams = sorted(set(hist["home"]))
    p = am.dyn_chances(m, teams[0], teams[1])
    _ok(p)
    assert m.eta_used in (0.02, 0.04, 0.08)


def test_dyn_strong_team_is_favoured(hist):
    m = am.fit_dyn(hist)
    pts = {}
    for r in hist.itertuples():
        pts[r.home] = pts.get(r.home, 0) + (3 if r.hg > r.ag else 1 if r.hg == r.ag else 0)
        pts[r.away] = pts.get(r.away, 0) + (3 if r.ag > r.hg else 1 if r.hg == r.ag else 0)
    best, worst = max(pts, key=pts.get), min(pts, key=pts.get)
    assert am.dyn_chances(m, best, worst)[0] > am.dyn_chances(m, worst, best)[0]


def test_pi_ratings_rank_and_sum_to_one(hist):
    p = am.fit_pi(hist)
    pts = {}
    for r in hist.itertuples():
        pts[r.home] = pts.get(r.home, 0) + (3 if r.hg > r.ag else 1 if r.hg == r.ag else 0)
        pts[r.away] = pts.get(r.away, 0) + (3 if r.ag > r.hg else 1 if r.hg == r.ag else 0)
    best, worst = max(pts, key=pts.get), min(pts, key=pts.get)
    _ok(p.chances(best, worst))
    assert p.chances(best, worst)[0] > p.chances(worst, best)[0]
    _ok(p.chances("Unknown A", "Unknown B"))


def test_adaptive_shrinkage_returns_a_working_model(hist):
    m, pick = am.fit_adapt(hist, pd.Timestamp(hist["date"].max()) + pd.Timedelta(days=1), 240.0, 1e-3)
    assert pick in (1e-3, 0.3)
    _ok(am.chances(m.score_grid(hist["home"].iloc[0], hist["away"].iloc[1])))


def test_bivariate_grid_keeps_the_means_and_adds_draws():
    flat = am.bivar_grid(1.5, 1.1, 0.0)
    cor = am.bivar_grid(1.5, 1.1, 0.25)
    assert flat.sum() == pytest.approx(1) and cor.sum() == pytest.approx(1)
    mean_h = lambda g: float((g.sum(axis=1) * range(9)).sum())
    assert mean_h(cor) == pytest.approx(mean_h(flat), abs=0.02)
    assert am.chances(cor)[1] > am.chances(flat)[1]               # shared goals make draws likelier


def test_estimate_cov_is_bounded(hist):
    m = DixonColes().fit(hist, as_of=pd.Timestamp(hist["date"].max()) + pd.Timedelta(days=1), half_life_days=240.0, ridge=1e-3)
    assert 0.0 <= am.estimate_cov(m, hist) <= 0.25


def test_stack_mix_and_weight():
    a, e = (0.6, 0.25, 0.15), (0.4, 0.3, 0.3)
    assert am.stack_mix(a, e, 1.0) == pytest.approx(a) and am.stack_mix(a, e, 0.0) == pytest.approx(e)
    assert am.best_stack_weight([]) == 0.5
    past = [(a, e, 0)] * 200            # the app model was right every time: it should get the larger share
    assert am.best_stack_weight(past) >= 0.9


def test_combo_mix_and_weights():
    a, e, m = (0.6, 0.25, 0.15), (0.4, 0.3, 0.3), (0.5, 0.3, 0.2)
    assert am.combo_mix(a, e, m, 0.0, 0.0) == pytest.approx(m)
    assert am.combo_mix(a, e, m, 1.0, 0.0) == pytest.approx(a)
    assert am.best_combo([]) == (0.0, 0.0)                        # too few games: plain market
    past = [(a, e, m, 0)] * 200 + [(e, a, m, 1)] * 10
    wa, we = am.best_combo(past)
    assert wa + we <= 1.0 and wa > 0                               # the app model was the one that was right
    market_right = [((0.3, 0.3, 0.4), (0.3, 0.4, 0.3), (0.8, 0.1, 0.1), 0)] * 200
    assert am.best_combo(market_right) == (0.0, 0.0)               # the market was right every time: nothing moves off it
