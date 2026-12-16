import json
import random

import pytest

from scoresense import switches, learn
from scoresense.db import connect, init_schema


def db():
    c = connect(":memory:")
    init_schema(c)
    c.execute("DELETE FROM my_picks")
    return c


def leg(c, i, p, won, market="Over 1.5", pick="Over 1.5", home=None):
    c.execute("INSERT INTO my_picks (ticket,placed,kick,home,away,market,pick,odds,score,result,partial,model_p) VALUES (?,?,?,?,?,?,?,?,?,?,0,?)",
              ("t", "d", "d", home or f"H{i}", "A", market, pick, 1.3, "", "Won" if won else "Lost", p))


def filled(n, truth, seed=1):
    """n goal legs whose saved chance is spread 0.6..0.95 and which really win at truth(p)."""
    rnd = random.Random(seed)
    c = db()
    for i in range(n):
        p = 0.6 + 0.35 * rnd.random()
        leg(c, i, p, rnd.random() < truth(p))
    c.commit()
    return c


def test_too_few_legs_means_no_retrain():
    c = filled(30, lambda p: p)
    r = learn.retrain(c)
    assert r["enabled"] is False and r["n"] == 30 and "at least" in r["why"]
    assert learn.adjuster(c)(0.8, "Over 1.5 goals") == pytest.approx(0.8, abs=0.051)        # the per-kind nudge only (5 points at most)


def test_when_the_user_wins_more_than_the_chance_says_the_retrained_chances_rise_and_pass_the_held_back_check():
    c = filled(400, lambda p: min(0.99, p + 0.08), seed=3)
    switches.set_(c, "retrain", True)      # real hit rate runs 8 points above what My model says
    r = learn.retrain(c)
    assert r["enabled"] is True and r["ll_model"] < r["ll_plain"] - 0.005 and r["holdout"] >= 150
    up = learn.adjuster(c)(0.80, "Over 1.5 goals")
    assert 0.82 < up <= 0.88                                    # moved up, never by more than 8 points


def test_when_the_chances_were_already_right_the_retrain_stays_off():
    c = filled(400, lambda p: p, seed=5)
    r = learn.retrain(c)
    assert r["enabled"] is False
    assert learn.adjuster(c)(0.8, "Over 1.5 goals") == pytest.approx(0.8, abs=0.051)    # falls back to the per-kind nudge (5 points at most)


def test_it_learns_a_difference_between_kinds():
    rnd = random.Random(9)
    c = db()
    for i in range(300):
        p = 0.6 + 0.35 * rnd.random()
        leg(c, i, p, rnd.random() < min(0.99, p + 0.10), market="Over 1.5", pick="Over 1.5")              # goals: wins more than said
        leg(c, 1000 + i, p, rnd.random() < max(0.01, p - 0.10), market="Win/Draw/Win", pick="Home", home=f"R{i}")   # results: wins less than said
    c.commit()
    switches.set_(c, "retrain", True)
    switches.set_(c, "nudge", True)
    assert learn.retrain(c)["enabled"] is True
    f = learn.adjuster(c)
    assert f(0.80, "Over 1.5 goals") > 0.80 and f(0.80, "Home win") < 0.80


def test_the_result_is_stored_and_only_refitted_when_slips_change():
    c = filled(400, lambda p: min(0.99, p + 0.08), seed=3)
    a = learn.retrain(c)
    assert json.loads(c.execute("SELECT value FROM settings WHERE key='retrain'").fetchone()[0])["n"] == 400
    assert learn.retrain_status(c)["trained_at"] == a["trained_at"]      # reading does not refit
    leg(c, 9999, 0.8, True); c.commit()
    assert learn.retrain_status(c)["n"] == 400 and learn.ensure_retrained(c)["n"] == 401
