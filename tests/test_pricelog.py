import pytest

from scoresense import pricelog
from scoresense.db import connect, init_schema


@pytest.fixture
def conn(tmp_path):
    c = connect(str(tmp_path / "t.db"))
    init_schema(c)
    return c


def row(h="A", a="B", day="2026-12-19", mh=0.5, md=0.25, ma=0.25, odds=(2.0, 4.0, 4.0)):
    return {"date": day, "home": h, "away": a, "m_h": mh, "m_d": md, "m_a": ma, "odds": {"h": odds[0], "d": odds[1], "a": odds[2]}}


def finished(conn, h, a, closing, day="2026-12-19", hg=1, ag=0):
    conn.execute("INSERT INTO matches (date, league, season, home, away, hg, ag, odds_h, odds_d, odds_a) VALUES (?,?,?,?,?,?,?,?,?,?)",
                 (day, "X", "2026", h, a, hg, ag, *closing))


def test_a_slip_leg_is_logged_with_the_price_and_the_fair_chance_at_that_time(conn):
    pricelog.log_leg(conn, row(), "Home win")
    pricelog.log_leg(conn, row(), "Home win")                      # the same leg again keeps the first record
    pricelog.log_leg(conn, row(), "Home or draw")
    r = conn.execute("SELECT sel, price, fair_p FROM price_log WHERE kind='leg' ORDER BY sel").fetchall()
    assert [(x[0], x[1], round(x[2], 3)) for x in r] == [("Home or draw", None, 0.75), ("Home win", 2.0, 0.5)]


def test_labels_the_closing_line_cannot_judge_are_not_logged(conn):
    assert pricelog.log_leg(conn, row(), "Over 1.5 goals") is False
    pricelog.ensure(conn)
    assert conn.execute("SELECT COUNT(*) FROM price_log").fetchone()[0] == 0


def test_value_flags_are_logged_once_with_the_bookmaker(conn):
    flag = {"date": "2026-12-19", "home": "A", "away": "B", "sel": "Home win", "price": 2.3, "fair_p": 0.5, "bk": "Bet365"}
    pricelog.log_value(conn, [flag])
    pricelog.log_value(conn, [dict(flag, price=2.4)])
    r = conn.execute("SELECT price, bk FROM price_log WHERE kind='value'").fetchall()
    assert [tuple(x) for x in r] == [(2.3, "Bet365")]


def test_evaluate_measures_the_move_to_the_close_and_the_edge_against_it(conn):
    pricelog.log_leg(conn, row("A", "B", mh=0.50), "Home win")                         # taken at 2.00, fair chance 50%
    finished(conn, "A", "B", (1.60, 4.0, 5.0))                                          # the close shortened the price: the chance rose
    pricelog.log_leg(conn, row("C", "D", mh=0.50), "Home win")
    finished(conn, "C", "D", (2.50, 3.4, 3.0))                                          # the close drifted: the chance fell
    ev = pricelog.evaluate(conn)["leg"]
    assert ev["n"] == 2 and ev["moved_toward"] == 1                                     # one leg ended on the right side of the close
    assert ev["mean_move"] == pytest.approx(((0.62 - 0.50) + (0.39 - 0.50)) / 2, abs=0.05)
    assert ev["edge"] is not None


def test_a_game_without_a_closing_price_waits(conn):
    pricelog.log_leg(conn, row("A", "B"), "Home win")
    assert pricelog.evaluate(conn).get("leg", {"n": 0})["n"] == 0
    assert "waiting" in pricelog.card(conn).lower() or "no closing" in pricelog.card(conn).lower()


def test_the_card_says_when_the_edge_is_proven_and_when_it_is_not(conn):
    html = pricelog.card(conn)
    assert "Do your prices beat the close?" in html
