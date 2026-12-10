import math

import numpy as np
import pytest

from scoresense import mymodel


def grid(lh, la, n=10):
    pm = lambda l, k: math.exp(-l) * l ** k / math.factorial(k)
    g = np.array([[pm(lh, i) * pm(la, j) for j in range(n)] for i in range(n)])
    return g / g.sum()


def by_label(opts):
    return {o["label"]: o for o in opts}


def test_options_cover_the_kinds_of_pick_he_makes_and_are_chances():
    o = by_label(mymodel.options(grid(1.8, 0.9), 0.45))
    for name in ("Home win", "Away win", "Home or draw", "Draw or away", "Home team to score", "Away team to score",
                 "Over 1.5 goals", "Both halves under 1.5: No"):
        assert name in o and 0 < o[name]["p"] < 1
    assert o["Home win"]["family"] == "Result (1X2 / double chance)" and o["Home team to score"]["family"] == "Team to score (over 0.5)"
    assert o["Home team to score"]["p"] == pytest.approx(1 - math.exp(-1.8), abs=1e-3)
    assert o["Over 1.5 goals"]["p"] == pytest.approx(1 - math.exp(-2.7) * (1 + 2.7), abs=1e-3)
    two_halves = math.exp(-2.7 * 0.45) * (1 + 2.7 * 0.45) * math.exp(-2.7 * 0.55) * (1 + 2.7 * 0.55)
    assert o["Both halves under 1.5: No"]["p"] == pytest.approx(1 - two_halves, abs=1e-3)


def test_market_is_the_whole_result_line_because_blending_never_beat_it():
    assert mymodel.W_MARKET == 1.0     # backtest, 5,913 games: best weight on the market was 100%


def test_result_and_double_chance_lean_on_the_market_when_there_is_one():
    g = grid(1.8, 0.9)
    plain = by_label(mymodel.options(g, 0.45))["Home win"]["p"]
    blended = by_label(mymodel.options(g, 0.45, market=(0.70, 0.20, 0.10)))
    w = mymodel.W_MARKET
    assert blended["Home win"]["p"] == pytest.approx((1 - w) * plain + w * 0.70)
    assert blended["Home or draw"]["p"] == pytest.approx((1 - w) * by_label(mymodel.options(g, 0.45))["Home or draw"]["p"] + w * 0.90)
    assert blended["Home win"]["src"] == "Market" and by_label(mymodel.options(g, 0.45))["Home win"]["src"] == "App"
    assert blended["Over 1.5 goals"]["src"] == "App"           # goal markets have no bookmaker line here


def test_market_only_game_gets_result_options_and_no_goal_options():
    o = by_label(mymodel.options(None, 0.45, market=(0.6, 0.25, 0.15)))
    assert o["Home win"]["p"] == pytest.approx(0.6) and o["Draw or away"]["p"] == pytest.approx(0.4)
    assert "Over 1.5 goals" not in o and mymodel.options(None, 0.45) == []


def test_shortlist_keeps_picks_above_the_bar_best_first():
    opts = mymodel.options(grid(2.2, 0.6), 0.45)
    short = mymodel.shortlist(opts, 0.80)
    assert short and all(o["p"] >= 0.80 for o in short)
    assert [o["p"] for o in short] == sorted((o["p"] for o in short), reverse=True)


def test_goal_picks_are_anchored_to_the_market_over_under_line_when_there_is_one():
    g = grid(1.8, 0.9)
    plain = by_label(mymodel.options(g, 0.45))
    anch = by_label(mymodel.options(g, 0.45, over25=0.70))             # market says more goals than the app does
    k = mymodel.anchor_factor(2.7, 0.70)
    assert k > 1.0 and mymodel.poisson_over(2.7 * k, 3) == pytest.approx(0.70, abs=1e-4)
    assert anch["Over 1.5 goals"]["p"] > plain["Over 1.5 goals"]["p"]
    assert anch["Over 1.5 goals"]["p"] == pytest.approx(1 - math.exp(-2.7 * k) * (1 + 2.7 * k), abs=1e-3)
    assert anch["Home team to score"]["p"] == pytest.approx(1 - math.exp(-1.8 * k), abs=1e-3)
    assert anch["Over 1.5 goals"]["src"] == "App + O/U line"
    assert anch["Home win"]["p"] == plain["Home win"]["p"]             # result picks are not touched


def test_over_under_odds_to_a_chance_removes_the_margin():
    assert mymodel.over_chance(1.80, 2.00) == pytest.approx((1 / 1.8) / (1 / 1.8 + 1 / 2.0))
    assert mymodel.over_chance(None, 2.0) is None and mymodel.over_chance(0, 2.0) is None
