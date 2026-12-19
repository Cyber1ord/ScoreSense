import datetime as dt

import pytest

from scoresense import value

NOW = dt.datetime(2026, 12, 19, 8, 0, tzinfo=dt.timezone.utc)


def row(h, a, best, fair=(0.5, 0.25, 0.25), day="2026-12-19", time="18:00", mine=(0.55, 0.25, 0.20)):
    return {"date": day, "time": time, "home": h, "away": a, "league": "L", "m_h": fair[0], "m_d": fair[1], "m_a": fair[2],
            "best": best, "blend": mine, "market_src": "Bookmaker"}


def test_a_game_is_flagged_when_the_best_price_beats_the_fair_price_by_the_margin():
    r = row("A", "B", {"h": (2.10, "Bet365"), "d": (3.9, "X"), "a": (3.8, "Y")})          # 2.10 x 0.50 = +5% on the home win; 3.9 x .25 = -2.5%
    out = value.flags([r], now=NOW)
    assert len(out) == 1
    f = out[0]
    assert (f["sel"], f["team"], f["price"], f["bk"]) == ("Home win", "A", 2.10, "Bet365")
    assert f["edge"] == pytest.approx(0.05) and f["fair_odds"] == pytest.approx(2.0)


def test_small_gaps_started_games_and_games_without_best_prices_are_left_out():
    small = row("S", "T", {"h": (2.02, "Bk"), "d": (3.9, "Bk"), "a": (3.9, "Bk")})
    started = row("P", "Q", {"h": (2.5, "Bk")}, time="07:00")
    nobest = row("N", "O", {})
    assert value.flags([small, started, nobest], now=NOW) == []


def test_flags_are_ranked_by_edge():
    a = row("A", "B", {"h": (2.10, "Bk")})
    b = row("C", "D", {"h": (2.20, "Bk")})
    assert [f["home"] for f in value.flags([a, b], now=NOW)] == ["C", "A"]


def test_the_page_explains_what_a_flag_is_and_is_honest_with_no_prices():
    html = value.render([row("A", "B", {"h": (2.10, "Bet365")})], now=NOW)
    assert "Bet365" in html and "+5.0%" in html and "closing" in html.lower()
    assert "No better-than-fair prices" in value.render([row("N", "O", {})], now=NOW)
