"""Nothing learned after kick-off may count as pre-match information."""
import datetime as dt
import sqlite3
import time

import pytest

from scoresense import kickoff, ledger, scorecard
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


@pytest.fixture
def lagos(monkeypatch):
    """The user's phone: an hour ahead of the UK in winter, level with it in summer."""
    monkeypatch.setenv("TZ", "Africa/Lagos")
    time.tzset()
    yield
    monkeypatch.undo()
    time.tzset()


def test_a_stored_kick_off_is_on_the_phones_own_clock(lagos):
    c = _conn()
    _game(c, "2026-07-10", "20:00", home="S1", away="S2")
    _game(c, "2026-12-16", "20:00", home="W1", away="W2")
    assert kickoff.kickoff_utc(c, "2026-07-10", "S1", "S2") == _utc(2026, 7, 10, 19, 0)
    assert kickoff.kickoff_utc(c, "2026-12-16", "W1", "W2") == _utc(2026, 12, 16, 19, 0)


def test_times_on_a_uk_or_central_european_clock_are_turned_into_the_phones(lagos):
    assert kickoff.to_phone("2026-12-19", "15:00", "uk") == "16:00" and kickoff.to_phone("2026-07-10", "15:00", "uk") == "15:00"
    assert kickoff.to_phone("2026-12-19", "16:00", "cet") == "16:00" and kickoff.to_phone("2026-07-10", "16:00", "cet") == "15:00"
    assert kickoff.to_phone("2026-12-19", "23:30", "uk") == "23:59"          # past midnight on the phone: the game keeps its listed date
    assert kickoff.to_phone("2026-07-10", "00:30", "cet") == "00:00"
    assert kickoff.to_phone("2026-12-19", "", "uk") == "" and kickoff.to_phone("2026-12-19", None, "uk") == "" and kickoff.to_phone("2026-12-19", "TBC", "uk") == ""


def test_every_source_ends_up_on_the_same_clock(lagos):
    """The same Saturday 15:00 (UK) game from four sources. Before, ESPN's and The Odds API's copies counted as starting an hour late."""
    from scoresense import espnleagues, loader, oddsapi, vitibet
    fd = loader.parse_fixtures_csv("Div,Date,Time,HomeTeam,AwayTeam\nE0,19/12/2099,15:00,A,B\n")[0]
    of = loader.parse_openfootball('{"matches": [{"date": "2099-12-19", "time": "15:00", "team1": "A", "team2": "B"}]}', "E0")[0]
    es = loader.parse_openfootball('{"matches": [{"date": "2099-12-19", "time": "16:00", "team1": "A", "team2": "B"}]}', "SP1")[0]
    oa = oddsapi.parse_events('[{"commence_time": "2099-12-19T15:00:00Z", "home_team": "A", "away_team": "B", "bookmakers": []}]', "E0")[0]
    ev = {"date": "2099-12-19T15:00Z", "status": {"type": {"completed": False}}, "competitions": [{"competitors": [
        {"homeAway": "home", "team": {"displayName": "A"}}, {"homeAway": "away", "team": {"displayName": "B"}}]}]}
    en = espnleagues.parse_events([ev], "EX:x")[1][0]
    vi = vitibet.parse_tips("<x class='league-title'>England: PL<<a class='livescore-match-row' data-status='scheduled' data-time='2099-12-19T16:00' data-fid='1'>"
                            "<i class='livescore-team-name'>A<</i><i class='livescore-team-name'>B<</i><i class='idx-val'>1.0<</i>"
                            "<div class='prob-val'>50%</div><div class='prob-val'>30%</div><div class='prob-val'>20%</div></a>")[0]
    assert [x["time"] for x in (fd, of, es, oa, en, vi)] == ["16:00"] * 6


def test_a_new_listing_corrects_the_time_of_a_game_already_stored(lagos):
    from scoresense.loader import refresh
    c = _conn()
    _game(c, "2099-12-19", "15:00", "E0", "A", "B")
    refresh(c, leagues=("E0",), fetch=lambda url, headers=None: "Div,Date,Time,HomeTeam,AwayTeam\nE0,19/12/2099,15:00,A,B\n", sources=[{"name": "f", "kind": "fixtures_csv", "url": "u"}])
    assert c.execute("SELECT time FROM fixtures").fetchall()[0][0] == "16:00"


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


def test_the_ledger_ignores_games_that_have_kicked_off():
    c = _conn()
    _game(c, day="2020-01-01", time="15:00")        # long gone
    soon = (dt.date.today() + dt.timedelta(days=2)).isoformat()
    _game(c, day=soon, time="15:00", home="C", away="D")
    rows = [{"date": "2020-01-01", "home": "A", "away": "B", "m_h": .5, "m_d": .3, "m_a": .2},
            {"date": "2999-01-01", "home": "E", "away": "F", "m_h": .5, "m_d": .3, "m_a": .2},      # too far off to go on the record yet
            {"date": soon, "home": "C", "away": "D", "m_h": .5, "m_d": .3, "m_a": .2}]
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
