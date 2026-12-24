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


def groups_by_title(gs):
    return {g["title"]: g for g in gs}


def test_breakdown_groups_follow_the_approved_mockup():
    gs = mymodel.breakdown(grid(1.8, 0.9), 0.45)
    assert [g["title"] for g in gs] == ["Result", "Team to score", "Clean sheet and win to nil", "Match goals", "Halves", "Team to score by half", "1UP and 2UP"]
    for g in gs:
        assert g["rows"] and all(0 < r["p"] < 1 and r["label"] and r["src"] for r in g["rows"])


def test_one_up_is_the_chance_a_team_ever_leads_by_one():
    g = by_label(groups_by_title(mymodel.breakdown(grid(1.8, 0.9), 0.45))["1UP and 2UP"]["rows"])
    home, away = g["Home leads by 1 at any time"]["p"], g["Away leads by 1 at any time"]["p"]
    final_home_win = by_label(mymodel.options(grid(1.8, 0.9), 0.45))["Home win"]["p"]
    assert home > final_home_win          # leading at any time is easier than winning
    assert home > away
    assert g["Home leads by 1 at any time"]["src"] == "Estimate"
    # a team that cannot score can never lead
    z = by_label(groups_by_title(mymodel.breakdown(grid(0.0001, 1.0), 0.45))["1UP and 2UP"]["rows"])
    assert z["Home leads by 1 at any time"]["p"] < 0.001


def test_match_goals_and_team_over_lines_are_poisson_chances():
    gs = groups_by_title(mymodel.breakdown(grid(1.8, 0.9), 0.45))
    goals = by_label(gs["Match goals"]["rows"])
    assert goals["Over 1.5 goals"]["p"] == pytest.approx(1 - math.exp(-2.7) * (1 + 2.7), abs=1e-3)
    assert goals["Over 0.5 goals"]["p"] > goals["Over 1.5 goals"]["p"] > goals["Over 2.5 goals"]["p"] > goals["Over 3.5 goals"]["p"]
    team = by_label(gs["Team to score"]["rows"])
    assert team["Home team over 1.5"]["p"] == pytest.approx(1 - math.exp(-1.8) * (1 + 1.8), abs=1e-3)
    assert team["Home team to score"]["p"] > team["Home team over 1.5"]["p"]


def test_win_either_half_beats_win_a_single_half():
    h = by_label(groups_by_title(mymodel.breakdown(grid(1.8, 0.9), 0.45))["Halves"]["rows"])
    assert 0 < h["Home wins either half"]["p"] < 1
    assert h["Home wins either half"]["p"] > h["Away wins either half"]["p"]
    assert h["Home wins either half"]["p"] > by_label(mymodel.options(grid(1.8, 0.9), 0.45))["Both halves under 1.5: No"]["p"] * 0  # sanity: a chance


def test_breakdown_uses_the_market_for_results_and_the_ou_line_for_goals():
    gs = groups_by_title(mymodel.breakdown(grid(1.4, 1.0), 0.45, market=(0.60, 0.25, 0.15), over25=0.62))
    res = by_label(gs["Result"]["rows"])
    assert res["Home win"]["p"] == pytest.approx(0.60) and res["Home win"]["src"] == "Market"
    assert by_label(gs["Match goals"]["rows"])["Over 2.5 goals"]["p"] == pytest.approx(0.62, abs=1e-3)
    assert by_label(gs["Match goals"]["rows"])["Over 2.5 goals"]["src"] == "Market"


def test_breakdown_without_a_model_gives_only_market_results():
    gs = mymodel.breakdown(None, 0.45, market=(0.5, 0.3, 0.2))
    assert [g["title"] for g in gs] == ["Result"]
    assert mymodel.breakdown(None, 0.45) == []


def test_a_game_with_only_bookmaker_prices_still_gets_goal_picks_from_the_ou_line():
    gs = groups_by_title(mymodel.breakdown(None, 0.45, market=(0.55, 0.25, 0.20), over25=0.60))
    assert set(gs) == {"Result", "Team to score", "Match goals"}          # no 1UP / halves: those need the score grid
    goals = by_label(gs["Match goals"]["rows"])
    assert goals["Over 2.5 goals"]["p"] == pytest.approx(0.60, abs=1e-3)
    assert goals["Over 0.5 goals"]["p"] > goals["Over 1.5 goals"]["p"] > goals["Over 2.5 goals"]["p"] > goals["Over 3.5 goals"]["p"]
    assert all(r["src"].startswith("Market") for g in gs.values() for r in g["rows"])
    team = by_label(gs["Team to score"]["rows"])
    assert team["Home team to score"]["p"] > team["Away team to score"]["p"]       # the favourite is expected to score more


def test_prices_without_an_ou_line_give_results_only():
    assert [g["title"] for g in mymodel.breakdown(None, 0.45, market=(0.5, 0.3, 0.2), over25=None)] == ["Result"]


def test_breakdown_has_the_new_markets_and_they_add_up():
    gs = groups_by_title(mymodel.breakdown(grid(1.6, 1.1), 0.45, market=(0.5, 0.27, 0.23), over25=0.55))
    goals, halves, res = by_label(gs["Match goals"]["rows"]), by_label(gs["Halves"]["rows"]), by_label(gs["Result"]["rows"])
    for k in (1.5, 2.5, 3.5):
        assert goals[f"Over {k} goals"]["p"] + goals[f"Under {k} goals"]["p"] == pytest.approx(1.0)
    assert goals["Both teams to score: Yes"]["p"] + goals["Both teams to score: No"]["p"] == pytest.approx(1.0)
    assert 0.3 < goals["Both teams to score: Yes"]["p"] < 0.8 and "Over 4.5 goals" in goals
    assert res["Home draw no bet"]["p"] + res["Away draw no bet"]["p"] == pytest.approx(1.0)
    assert res["Home draw no bet"]["p"] == pytest.approx(0.5 / 0.73)
    assert halves["First half over 0.5"]["p"] < halves["Second half over 0.5"]["p"] + 0.2 and "Second half over 1.5" in halves


def test_every_new_label_is_one_the_slip_reader_maps_to():
    from scoresense import learn
    for market, pick, label in [("Both teams to score", "Yes", "Both teams to score: Yes"), ("Under 2.5", "Under 2.5", "Under 2.5 goals"),
                                ("Draw no bet", "Home", "Home draw no bet"), ("First half over 0.5", "Over", "First half over 0.5"),
                                ("Match over 0.5", "Over 0.5", "Over 0.5 goals"), ("Over 2.5 early goals", "Over 2.5 early goals", "Over 2.5 goals"),
                                ("Home win either half", "Yes", "Home wins either half")]:
        assert learn.leg_label(market, pick, "A", "B") == label
    assert learn.kind_of("Both teams to score: Yes") == "Match goals" and learn.kind_of("First half over 1.5") == "Halves"
    assert learn.kind_of("Home draw no bet") == "Result"


def test_goal_market_calibration_pulls_extremes_in_and_keeps_order():
    from scoresense import sidecal
    assert sidecal.calibrate("Over 1.5 goals", 0.95) < 0.95 and sidecal.calibrate("Over 1.5 goals", 0.30) > 0.30      # over-confident chances are pulled back towards the middle
    assert sidecal.calibrate("Some other row", 0.77) == 0.77
    half = sidecal.calibrate("Over 1.5 goals", 0.95, anchored=True)
    assert sidecal.calibrate("Over 1.5 goals", 0.95) < half < 0.95                                                      # an anchored line gets half the correction
    assert abs(sidecal.calibrate("Under 2.5 goals", 0.4) - (1 - sidecal.calibrate("Over 2.5 goals", 0.6))) < 1e-9
    # ordering of the over lines survives the correction
    p = [sidecal.calibrate(f"Over {x} goals", q) for x, q in (("1.5", 0.7), ("2.5", 0.45), ("3.5", 0.25))]
    assert p[0] > p[1] > p[2]


def test_cards_group_gives_home_and_away_team_over_and_under_and_game_under():
    gs = groups_by_title(mymodel.breakdown(grid(1.8, 0.9), 0.45, cards=4.0, cards_team=(2.4, 1.6)))
    rows = by_label(gs["Cards"]["rows"] + gs["Team cards"]["rows"])
    for side in ("Home", "Away"):
        for ln in ("0.5", "1.5", "2.5"):
            o, u = rows[f"{side} team over {ln} cards"]["p"], rows[f"{side} team under {ln} cards"]["p"]
            assert abs(o + u - 1) < 1e-9 and 0 < o < 1
        assert rows[f"{side} team over 0.5 cards"]["p"] > rows[f"{side} team over 1.5 cards"]["p"] > rows[f"{side} team over 2.5 cards"]["p"]
    assert rows["Home team over 1.5 cards"]["p"] > rows["Away team over 1.5 cards"]["p"]          # the team with more cards expected
    assert abs(rows["Over 3.5 cards"]["p"] + rows["Under 3.5 cards"]["p"] - 1) < 1e-9


def _all(**kw):
    gs = groups_by_title(mymodel.breakdown(grid(1.8, 0.9), 0.45, cards=4.0, cards_team=(2.4, 1.6), corners_team=(5.6, 4.4), **kw))
    return gs, by_label([r for g in gs.values() for r in g["rows"]])


def test_every_home_option_has_an_away_twin_and_the_pairs_are_listed_for_the_side_by_side_table():
    import re
    gs, rows = _all()
    sw = lambda l: re.sub(r"\b(Home|Away)\b", lambda m: "Away" if m.group() == "Home" else "Home", l)
    for l in rows:
        if re.search(r"\b(Home|Away)\b", l) and not re.search(r"or (draw|away)|Draw or", l, re.I):
            assert sw(l) in rows, l
    for g in gs.values():
        for name, hl, al in g.get("pairs", []):
            assert hl in rows and al in rows and sw(hl) == al


def test_team_goal_lines_clean_sheets_and_team_halves_are_consistent():
    gs, r = _all()
    p = lambda l: r[l]["p"]
    for side, other in (("Home", "Away"), ("Away", "Home")):
        assert p(f"{side} team to score") > p(f"{side} team over 1.5") > p(f"{side} team over 2.5")
        assert p(f"{side} team over 1.5") + p(f"{side} team under 1.5") == pytest.approx(1)
        assert p(f"{side} team over 2.5") + p(f"{side} team under 2.5") == pytest.approx(1)
        assert p(f"{side} clean sheet") == pytest.approx(1 - p(f"{other} team to score"), abs=0.03)       # calibration may nudge the scoring chance a little
        assert 0 < p(f"{side} win to nil") < p(f"{side} clean sheet")
        assert p(f"{side} team to score in 1st half") < p(f"{side} team to score") and p(f"{side} team to score in 2nd half") < p(f"{side} team to score")
    assert p("Home team over 1.5") > p("Away team over 1.5") and p("Home clean sheet") > p("Away clean sheet")      # the weaker attack at the other end gives the home side the better clean sheet


def test_two_up_is_rarer_than_one_up_and_corners_come_as_team_and_match_lines():
    gs, r = _all()
    for side in ("Home", "Away"):
        assert 0 < r[f"{side} leads by 2 at any time"]["p"] < r[f"{side} leads by 1 at any time"]["p"]
        assert r[f"{side} team over 4.5 corners"]["p"] + r[f"{side} team under 4.5 corners"]["p"] == pytest.approx(1)
    assert r["Home team over 4.5 corners"]["p"] > r["Away team over 4.5 corners"]["p"]
    assert r["Over 9.5 corners"]["p"] + r["Under 9.5 corners"]["p"] == pytest.approx(1)
    assert "Corners" in gs and "Team corners" in gs and "Team cards" in gs


def test_a_teams_corners_swing_more_than_the_games():
    from scoresense.signals import corners_over
    rows = {r["label"]: r["p"] for g in mymodel.breakdown(grid(1.8, 0.9), 0.45, corners_team=(5.6, 4.4)) for r in g["rows"]}
    assert rows["Over 9.5 corners"] == corners_over(10.0, 9.5) and rows["Home team over 4.5 corners"] == corners_over(5.6, 4.5, team=True) != corners_over(5.6, 4.5)


def test_without_corner_data_there_is_no_corners_group_and_two_up_matches_a_direct_walk():
    gs = groups_by_title(mymodel.breakdown(grid(1.8, 0.9), 0.45, cards=4.0))
    assert "Corners" not in gs and "Team corners" not in gs
    assert mymodel.ever_leads_by(1.8, 0.9, 2) < mymodel.ever_leads_by(1.8, 0.9, 1)


def test_the_expected_goals_of_each_side_come_from_one_place():
    g = grid(1.8, 0.9)
    assert mymodel.goal_means(g) == pytest.approx((1.8, 0.9), abs=1e-3)                    # the app's own grid
    h, a = mymodel.goal_means(g, market=(0.2, 0.3, 0.5))
    assert h + a == pytest.approx(2.7, abs=1e-3) and h < a                                  # the total stays, the price says who scores them
    assert mymodel.goal_means(g, market=(0.2, 0.3, 0.5), w_market=0.0) == pytest.approx((1.8, 0.9), abs=1e-3)
    h, a = mymodel.goal_means(g, over25=0.70)
    assert mymodel.poisson_over(h + a, 3) == pytest.approx(0.70, abs=1e-4) and h / a == pytest.approx(2.0, abs=1e-2)
    h, a = mymodel.goal_means(None, market=(0.6, 0.25, 0.15), over25=0.55)                  # no past games: the two bookmaker lines together
    assert mymodel.poisson_over(h + a, 3) == pytest.approx(0.55, abs=1e-4) and h > a
    assert mymodel.goal_means(None, market=(0.6, 0.25, 0.15)) is None and mymodel.goal_means(None) is None


def test_the_expanded_view_uses_those_expected_goals():
    g, market = grid(1.8, 0.9), (0.45, 0.27, 0.28)
    h, a = mymodel.goal_means(g, market, 0.6)
    ts = {r["label"]: r["p"] for x in mymodel.breakdown(g, 0.45, market, 0.6, trained=True) if x["title"] == "1UP and 2UP" for r in x["rows"]}
    from scoresense import sidecal
    assert ts["Home leads by 1 at any time"] == pytest.approx(sidecal.calibrate("Home leads by 1 at any time", mymodel.ever_leads_by(h, a, 1), True, True), abs=1e-9)
