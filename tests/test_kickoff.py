"""Nothing learned after kick-off may count as pre-match information."""
import datetime as dt
import sqlite3

from scoresense import ainews, kickoff, ledger, scorecard
from scoresense.db import init_schema
from scoresense.sources import set_setting


def _conn():
    c = sqlite3.connect(":memory:")
    c.row_factory = sqlite3.Row
    init_schema(c)
    c.executescript(ledger.SCHEMA)
    return c


def _game(c, day="2026-12-16", time="20:00", league="E0", home="A", away="B"):
    c.execute("INSERT INTO fixtures (date,time,league,home,away) VALUES (?,?,?,?,?)", (day, time, league, home, away))
    c.commit()


def _utc(*a):
    return dt.datetime(*a, tzinfo=dt.timezone.utc)


def test_uk_summer_time_moves_kickoff_one_hour_earlier_in_utc():
    c = _conn()
    _game(c, "2026-07-10", "20:00", home="S1", away="S2")
    _game(c, "2026-12-16", "20:00", home="W1", away="W2")
    assert kickoff.kickoff_utc(c, "2026-07-10", "S1", "S2") == _utc(2026, 7, 10, 19, 0)
    assert kickoff.kickoff_utc(c, "2026-12-16", "W1", "W2") == _utc(2026, 12, 16, 20, 0)


def test_started_compares_with_the_clock_and_an_unlisted_game_has_not_started():
    c = _conn()
    _game(c)
    assert not kickoff.started(c, "2026-12-16", "A", "B", _utc(2026, 12, 16, 19, 59))
    assert kickoff.started(c, "2026-12-16", "A", "B", _utc(2026, 12, 16, 20, 0))
    assert not kickoff.started(c, "2026-12-16", "X", "Y", _utc(2030, 1, 1))


def test_a_game_without_a_time_counts_as_starting_at_midday():
    c = _conn()
    _game(c, time="")
    assert not kickoff.started(c, "2026-12-16", "A", "B", _utc(2026, 12, 16, 11, 0))
    assert kickoff.started(c, "2026-12-16", "A", "B", _utc(2026, 12, 16, 12, 30))


def test_the_clock_is_the_start_of_the_day_when_working_as_of_another_day():
    assert kickoff.clock("2020-01-05") == _utc(2020, 1, 5, 0, 0)


def test_the_ai_news_check_skips_games_that_have_kicked_off():
    c = _conn()
    ainews.ensure(c)
    _game(c, home="Arsenal", away="Chelsea")
    asked = []

    def post(*a, **k):
        asked.append(a)
        raise RuntimeError("no network in tests")

    ainews.run(c, post, "2026-12-16", "KEY", now=_utc(2026, 12, 16, 21, 0))        # 21:00: the 20:00 game is under way
    assert not asked
    ainews.run(c, post, "2026-12-16", "KEY", now=_utc(2026, 12, 16, 9, 0))         # morning: it may be read
    assert asked


def test_the_ledger_ignores_games_that_have_kicked_off():
    c = _conn()
    _game(c, day="2020-01-01", time="15:00")        # long gone
    _game(c, day="2999-01-01", time="15:00", home="C", away="D")
    rows = [{"date": "2020-01-01", "home": "A", "away": "B", "m_h": .5, "m_d": .3, "m_a": .2},
            {"date": "2999-01-01", "home": "C", "away": "D", "m_h": .5, "m_d": .3, "m_a": .2}]
    assert ledger.record_football(c, rows) == 3
    assert {r[0] for r in c.execute("SELECT DISTINCT home FROM prediction_ledger")} == {"C"}


def test_the_scorecard_grades_the_last_forecast_made_before_kickoff():
    c = _conn()
    c.executescript(scorecard_extra())
    c.execute("INSERT INTO matches (league,date,home,away,hg,ag) VALUES ('E0','2026-12-16','A','B',2,0)")
    _game(c)
    for made, p in (("2026-12-16T09:00:00", .50), ("2026-12-16T18:00:00", .60), ("2026-12-16T21:30:00", .99)):       # the last one was made mid-game
        for sel, v in (("home", p), ("draw", (1 - p) / 2), ("away", (1 - p) / 2)):
            c.execute("INSERT INTO prediction_ledger VALUES (?,?,?,?,?,?,?,?,?,'v','c','{}')", (made, "football", "2026-12-16", "A", "B", "1x2", sel, "market", v))
    lat = scorecard._latest(c, "football", "2026-12-01")[("2026-12-16", "A", "B")]["market"]
    assert abs(lat["home"] - .60) < 1e-9


def scorecard_extra():
    from scoresense import vitibet, oddsapi, bloader
    return vitibet.BASKET_SCHEMA + oddsapi.BB_SCHEMA + bloader.SCHEMA
