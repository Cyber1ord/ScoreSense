import sqlite3

import pytest

from scoresense import style
from scoresense.db import connect, init_schema


def db():
    c = connect(":memory:")
    init_schema(c)
    c.execute("DELETE FROM my_picks")
    return c


def leg(c, odds, result, market="Win with 1UP", pick="Home", n=[0]):
    n[0] += 1
    c.execute("INSERT INTO my_picks (ticket,placed,kick,home,away,market,pick,odds,score,result,partial) VALUES (?,?,?,?,?,?,?,?,?,?,0)",
              ("t", "d", "d", f"H{n[0]}", "A", market, pick, odds, "", result))


def test_style_is_read_from_the_odds_and_kinds_of_the_graded_slips():
    c = db()
    for o in [1.03, 1.05, 1.08, 1.10, 1.14, 1.19, 1.23, 1.28, 1.35, 1.9]:
        leg(c, o, "Won")
    for _ in range(4):
        leg(c, 1.25, "Won", market="Over 1.5", pick="Over 1.5")
    p = style.profile(c)
    assert p["n"] == 14 and "Result" in p["kinds"] and "Match goals" in p["kinds"]
    assert p["floor"] == 0.85 and 1 / p["odds_hi"] / 1.05 < 0.85      # his own odds would allow less; the 85% rule wins
    assert style.profile(db())["floor"] == 0.85 and style.profile(db())["n"] == 0      # no slips yet: a sensible default


def _row(home, away, picks):
    return {"home": home, "away": away, "date": "2026-12-11", "time": "20:00", "league": "E0"}, \
           [{"title": "Result", "note": "", "rows": [{"label": l, "p": p, "src": "Market"} for l, p in picks]}]


def test_shortlist_keeps_picks_above_the_floor_in_his_kinds_best_two_a_game_best_first():
    prof = {"floor": 0.75, "kinds": {"Result", "Match goals"}, "n": 50, "odds_lo": 1.03, "odds_hi": 1.3}
    items = [_row("A", "B", [("Home or draw", 0.95), ("Home win", 0.90), ("Home or away", 0.93), ("Away win", 0.02), ("Over 0.5 goals", 0.99)]),
             _row("C", "D", [("Home win", 0.70)]),
             _row("E", "F", [("Home win", 0.80)])]
    out = style.shortlist(items, prof)
    assert [(o["home"], o["label"]) for o in out] == [("A", "Home or draw"), ("A", "Home or away"), ("E", "Home win")]   # the 99% pick has fair odds of 1.01: not one a bookmaker pays
    assert out[0]["fair_odds"] == pytest.approx(1 / 0.95)
    assert style.shortlist(items, dict(prof, kinds={"Halves"})) == []
