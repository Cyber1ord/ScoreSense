"""The trained goal model: Dixon-Coles expected goals corrected by past prices, recent form, ratings and rest, with weights learned from finished games."""
import math

import pandas as pd
import pytest

from scoresense import fixtures as fx, modeltest, mymodel, sidecal, trained
from scoresense.db import connect, init_schema
from scoresense.form import NAMES, PRICES, SHOTS, Form
from scoresense.model import DixonColes, explain, markets
from tests.sim import simulate

D0 = pd.Timestamp("2026-01-01")


def games(shots=True, n=10):
    """HOT wins 3-0 every week, COLD loses 0-3, both against ever-changing opponents."""
    rows = []
    for i in range(n):
        for team, gf, ga in (("HOT", 3, 0), ("COLD", 0, 3)):
            home = i % 2 == 0
            r = dict(date=D0 + pd.Timedelta(days=7 * i), home=team if home else f"X{i}{team}", away=f"X{i}{team}" if home else team, hg=gf if home else ga, ag=ga if home else gf)
            s = (8, 2) if team == "HOT" else (2, 8)
            r.update(dict(sot_h=s[0] if home else s[1], sot_a=s[1] if home else s[0], c_h=5, c_a=4) if shots else dict(sot_h=None, sot_a=None, c_h=None, c_a=None))
            rows.append(r)
    return pd.DataFrame(rows)


def col(row, name):
    return row[NAMES.index(name)]


def test_form_never_sees_the_game_itself_or_anything_later():
    g = games()
    day = D0 + pd.Timedelta(days=35)                       # game 6 is played on this very day
    full, cut = Form(g), Form(g[g["date"] < day])
    assert full.rows(day, "HOT", "COLD", 1.4, 1.1) == cut.rows(day, "HOT", "COLD", 1.4, 1.1)
    later = Form(g).rows(D0 + pd.Timedelta(days=200), "HOT", "COLD", 1.4, 1.1)
    assert later != cut.rows(day, "HOT", "COLD", 1.4, 1.1)


def test_form_numbers_are_the_teams_own_averages_seen_from_each_side():
    h, a = Form(games()).rows(D0 + pd.Timedelta(days=80), "HOT", "COLD", 1.4, 1.1)
    assert col(h, "o_gf") == 3 and col(h, "p_gf") == 0 and col(a, "o_gf") == 0 and col(a, "p_gf") == 3
    assert col(h, "o_sf") == 8 and col(h, "home") == 1 and col(a, "home") == 0
    assert col(h, "elo") == pytest.approx(-col(a, "elo")) and col(h, "elo") > 0
    assert col(h, "own") == pytest.approx(math.log(1.4)) and col(a, "own") == pytest.approx(math.log(1.1))


def test_a_blank_filled_with_zeros_is_not_a_real_shot_count():
    g = games()
    g[["sot_h", "sot_a", "c_h", "c_a"]] = 0
    h, _ = Form(g).rows(D0 + pd.Timedelta(days=80), "HOT", "COLD", 1.4, 1.1)
    assert all(math.isnan(h[i]) for i in SHOTS)


def test_the_hot_team_is_expected_to_score_more_than_dixon_coles_said_and_the_cold_one_less():
    day = D0 + pd.Timedelta(days=80)
    for shots in (True, False):
        f = Form(games(shots))
        h, a = f.rows(day, "HOT", "COLD", 1.3, 1.3)
        kh, ka = trained.expected(h) / 1.3, trained.expected(a) / 1.3
        assert kh > 1.05 and ka < 0.95
        assert 0.4 < ka and kh < 2.5


def test_a_team_with_no_past_games_still_gets_a_sane_answer():
    h, a = Form(games().iloc[:0]).rows(D0, "New A", "New B", 1.4, 1.1)
    kh, ka = trained.expected(h) / 1.4, trained.expected(a) / 1.1
    assert all(math.isfinite(k) and 0.6 < k < 1.6 for k in (kh, ka))


def test_the_weights_match_the_numbers_they_are_for():
    assert set(trained.WEIGHTS) == {"prices", "shots", "goals"}
    for w in trained.WEIGHTS.values():
        assert len(w["weight"]) == len(w["mean"]) == len(NAMES) and len(w["result"]) == 2 and all(len(r) == 3 for r in w["result"])
    assert all(trained.WEIGHTS["goals"]["weight"][i] == 0 for i in SHOTS + PRICES) and all(trained.WEIGHTS["shots"]["weight"][i] == 0 for i in PRICES)
    assert trained.WEIGHTS["prices"]["weight"][NAMES.index("price_own")] > 0.3          # past prices carry most of the load where they exist


def test_which_weights_are_used_depends_only_on_what_is_known():
    row = [0.2] * len(NAMES)
    blank = lambda *idx: [float("nan") if i in idx else x for i, x in enumerate(row)]
    assert trained.weights(row) is trained.WEIGHTS["prices"] and trained.weights(blank(*SHOTS)) is trained.WEIGHTS["prices"]
    assert trained.weights(blank(*PRICES)) is trained.WEIGHTS["shots"] and trained.weights(blank(*PRICES, *SHOTS)) is trained.WEIGHTS["goals"]


def test_the_result_calibration_moves_the_three_results_and_leaves_the_scores_inside_them_alone():
    g = DixonColes().fit(simulate(rounds=4), as_of=pd.Timestamp("2030-01-01")).score_grid("Strong", "Weak")
    same = trained.calibrated(g, ((0.0, 1.0, 0.0), (0.0, 0.0, 1.0)))
    assert same == pytest.approx(g)
    more_draws = trained.calibrated(g, ((-0.1, 1.0, 0.0), (-0.1, 0.0, 1.0)))
    a, b = markets(g), markets(more_draws)
    assert more_draws.sum() == pytest.approx(1) and b["d"] > a["d"] and b["h"] / b["a"] == pytest.approx(a["h"] / a["a"])
    assert more_draws[2, 0] / more_draws[1, 0] == pytest.approx(g[2, 0] / g[1, 0]) and more_draws[1, 1] / more_draws[0, 0] == pytest.approx(g[1, 1] / g[0, 0])


def _db(rounds=10):
    c = connect(":memory:")
    init_schema(c)
    for r in simulate(rounds=rounds).itertuples():
        c.execute("INSERT INTO matches (date, league, season, home, away, hg, ag, odds_h, odds_d, odds_a, odds_src) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                  (str(r.date.date()), "E0", "2425", r.home, r.away, r.hg, r.ag, r.odds_h, r.odds_d, r.odds_a, "PSC"))
    c.commit()
    return c


def test_the_app_line_is_the_trained_model_and_everything_shown_comes_from_it():
    c = _db()
    c.execute("INSERT INTO fixtures VALUES ('2025-06-01','17:30','E0','Strong','Weak',NULL,NULL,NULL)")
    today = "2025-05-28"
    row = fx.fixture_rows(c, today)[0]
    hist = pd.read_sql_query("SELECT * FROM matches", c, parse_dates=["date"])
    m = DixonColes().fit(hist, as_of=pd.Timestamp(today), ridge=fx.ridge_for(len(hist)))
    grid, kh, ka = trained.forecast(m, Form(hist), pd.Timestamp("2025-06-01"), "Strong", "Weak")
    want = markets(grid)
    assert (row["p_h"], row["p_d"], row["p_a"]) == pytest.approx((want["h"], want["d"], want["a"]))
    assert row["p_h"] != pytest.approx(markets(m.score_grid("Strong", "Weak"))["h"], abs=1e-4)
    ex = explain(m, "Strong", "Weak", kh, ka, grid)
    assert row["explain"] == ex and ex["xg_h"] == pytest.approx(m.means("Strong", "Weak")[0] * kh)
    assert ex["scores"][0][1] == pytest.approx(grid.max())                  # the likeliest scores come from the same line as the chances


def test_the_app_line_uses_past_prices_but_never_the_price_of_the_game_itself():
    line = lambda c: [(r["p_h"], r["p_d"], r["p_a"]) for r in fx.fixture_rows(c, "2025-05-28")][0]
    c = _db()
    c.execute("INSERT INTO fixtures VALUES ('2025-06-01','17:30','E0','Strong','Weak',NULL,NULL,NULL)")
    alone = line(c)
    c.execute("UPDATE fixtures SET odds_h=9.0, odds_d=5.0, odds_a=1.30")    # today's price says the opposite
    assert line(c) == pytest.approx(alone)
    d = _db()
    d.execute("INSERT INTO fixtures VALUES ('2025-06-01','17:30','E0','Strong','Weak',NULL,NULL,NULL)")
    d.execute("UPDATE matches SET odds_h=odds_a, odds_a=odds_h WHERE home='Strong' OR away='Strong'")          # every past price for Strong upside down
    assert line(d)[0] < alone[0] - 0.05


def test_a_game_already_on_record_keeps_its_first_forecast_after_the_model_changes():
    c = _db()
    c.execute("INSERT INTO fixtures VALUES ('2025-06-01','17:30','E0','Strong','Weak',NULL,NULL,NULL)")
    c.execute("INSERT INTO predictions VALUES ('t','2025-06-01','E0','Strong','Weak',0.6,0.25,0.15,'dc-v2')")
    fx.fixture_rows(c, "2025-05-28")
    assert [r["p_h"] for r in c.execute("SELECT p_h FROM predictions")] == [0.6]


def test_trained_goal_chances_need_no_correction_except_both_teams_to_score():
    g = DixonColes().fit(simulate(rounds=4), as_of=pd.Timestamp("2030-01-01")).score_grid("Strong", "Weak")
    pick = lambda label, **kw: next(x["p"] for s in mymodel.breakdown(g, 0.45, **kw) for x in s["rows"] if x["label"] == label)
    n = range(g.shape[0])
    eh, ea = sum(i * g[i, j] for i in n for j in n), sum(j * g[i, j] for i in n for j in n)
    over15, both = mymodel.poisson_over(eh + ea, 2), mymodel.poisson_over(eh, 1) * mymodel.poisson_over(ea, 1)
    assert pick("Over 1.5 goals", trained=True) == pytest.approx(over15) and pick("Over 1.5 goals", trained=True, over25=0.6) != pytest.approx(over15)
    assert pick("Over 1.5 goals") == pytest.approx(sidecal.calibrate("Over 1.5 goals", over15, False))
    assert pick("Both teams to score: Yes", trained=True) == pytest.approx(sidecal.calibrate("Both teams to score: Yes", both, trained=True)) != pytest.approx(both, abs=1e-4)
    assert pick("Both teams to score: Yes", trained=True) + pick("Both teams to score: No", trained=True) == pytest.approx(1)


def test_the_model_test_scores_the_trained_model_beside_the_old_one():
    res = modeltest.football(_db(), 400, ["market", "app", "plain", "learned"])
    by = {r["key"]: r for r in res["rows"]}
    assert by["app"]["n"] == by["plain"]["n"] > 50 and by["app"]["ll"] != by["plain"]["ll"]
    assert by["app"]["label"] == "App model" and "before training" in by["plain"]["label"]
