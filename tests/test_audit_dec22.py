"""The faults found in the 22 Dec 2026 audit of his exported data, each pinned so it cannot come back."""
import datetime as dt
import json

import pytest

from scoresense import bball, extlines, housekeeping, modeltest, names, propline, scorecard, shufflelog, stack, value, widgetfeed
from scoresense.db import connect, init_schema
from scoresense.fixtures import fixture_rows
from tests.sim import simulate

TODAY = "2025-05-15"


@pytest.fixture
def conn():
    c = connect(":memory:")
    init_schema(c)
    for r in simulate(rounds=10).itertuples():
        c.execute("INSERT INTO matches (date, league, season, home, away, hg, ag, odds_h, odds_d, odds_a, odds_src) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                  (str(r.date.date()), "E0", "2425", r.home, r.away, r.hg, r.ag, r.odds_h, r.odds_d, r.odds_a, "PSC"))
    c.commit()
    return c


def fx(c, day, home, away, odds=(None, None, None), league="E0", time="15:00"):
    c.execute("INSERT INTO fixtures VALUES (?,?,?,?,?,?,?,?)", (day, time, league, home, away, *odds))
    c.commit()


def count(c, table):
    return c.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]


# ---- the record
def test_a_forecast_goes_on_the_record_only_in_the_last_week(conn):
    fx(conn, "2025-06-05", "Strong", "Weak", (1.5, 4.2, 7.0))           # three weeks away: shown, not recorded
    assert len(fixture_rows(conn, TODAY)) == 1
    assert [count(conn, t) for t in ("predictions", "pred_market", "pred_rev", "pred_goals")] == [0, 0, 0, 0]
    fixture_rows(conn, "2025-05-30")
    assert [count(conn, t) for t in ("predictions", "pred_market", "pred_rev", "pred_goals")] == [1, 1, 1, 1]


def test_a_game_recorded_before_it_had_a_price_gets_its_market_line_when_the_price_appears(conn):
    fx(conn, "2025-05-20", "Strong", "Weak")
    fixture_rows(conn, TODAY)
    assert conn.execute("SELECT m_h FROM pred_market").fetchone()[0] is None
    conn.execute("UPDATE predictions SET made_at='old'")
    conn.execute("UPDATE fixtures SET odds_h=1.5, odds_d=4.2, odds_a=7.0")
    fixture_rows(conn, TODAY)
    m = conn.execute("SELECT m_h FROM pred_market").fetchall()
    assert len(m) == 1 and 0.55 < m[0][0] < 0.75
    assert [r[0] != "old" for r in conn.execute("SELECT made_at FROM predictions")] == [True]          # both lines are from the same moment
    conn.execute("UPDATE predictions SET made_at='kept'"); conn.execute("UPDATE fixtures SET odds_h=1.9")
    fixture_rows(conn, TODAY)
    assert conn.execute("SELECT made_at FROM predictions").fetchone()[0] == "kept"                       # after that the record never changes


def test_games_more_than_a_month_away_are_not_worked_out(conn):
    fx(conn, "2025-06-10", "Strong", "Weak"); fx(conn, "2025-09-10", "Mid1", "Mid2")
    assert [r["home"] for r in fixture_rows(conn, TODAY)] == ["Strong"]


def test_housekeeping_clears_far_forecasts_and_keeps_only_the_newest_full_card(conn):
    for day in ("2025-05-17", "2025-12-01"):
        for rev in (1, 2, 3):
            conn.execute("INSERT INTO pred_rev VALUES (?,?,?,?,?,?,?,?,?)", (day, "A", "B", rev, "t", "[0.5,0.3,0.2]", "x" * 1000, "{}", "why"))
        conn.execute("INSERT INTO predictions VALUES ('t',?,'E0','A','B',.5,.3,.2,'v')", (day,))
    conn.execute("INSERT INTO pred_rev VALUES ('2025-04-01','C','D',1,'t','[0.5,0.3,0.2]','big','{}','why')")
    housekeeping.run(conn, TODAY)
    left = [tuple(r) for r in conn.execute("SELECT date, rev, snap IS NOT NULL FROM pred_rev ORDER BY date, rev")]
    assert left == [("2025-04-01", 1, 0), ("2025-05-17", 1, 0), ("2025-05-17", 2, 0), ("2025-05-17", 3, 1)]
    assert [r[0] for r in conn.execute("SELECT fixture_date FROM predictions")] == ["2025-05-17"]
    assert housekeeping.run(conn, TODAY) == 0


# ---- names and leftovers
def test_long_club_names_get_their_results_back_and_leftover_dates_go(conn):
    conn.execute("INSERT OR REPLACE INTO aliases VALUES ('Club Atlético de Madrid','Atletico Madrid')")      # the wrong fix found on his phone
    conn.execute("INSERT INTO matches (date,league,home,away,hg,ag) VALUES ('2026-09-13','SP1','Levante','Barcelona',1,2)")
    fx(conn, "2027-01-03", "Club Atlético de Madrid", "Athletic Club", league="SP1")
    fx(conn, "2027-01-09", "FC Bayern München", "1. FC Cologne", league="D1"); fx(conn, "2027-01-09", "Bayern Munich", "FC Koln", league="D1")
    fx(conn, "2027-01-17", "Levante", "Barcelona", league="SP1")                                              # already played in September
    fx(conn, "2026-12-29", "Everton", "Man City"); fx(conn, "2027-01-12", "Everton", "Man City", (4.0, 3.6, 1.9))      # moved
    fx(conn, "2027-02-01", "Everton", "Arsenal")
    assert names.tidy_fixtures(conn, "2026-12-22") == (1, 3)
    left = {(r[0], r[1], r[2]) for r in conn.execute("SELECT date, home, away FROM fixtures")}
    assert left == {("2027-01-03", "Ath Madrid", "Ath Bilbao"), ("2027-01-09", "Bayern Munich", "FC Koln"), ("2027-01-12", "Everton", "Man City"), ("2027-02-01", "Everton", "Arsenal")}
    assert conn.execute("SELECT canonical FROM aliases WHERE alias='Club Atlético de Madrid'").fetchone()[0] == "Ath Madrid"


# ---- lower-league prices
def test_a_lower_league_result_gets_the_last_price_seen_before_kickoff(conn):
    extlines.ensure(conn)
    conn.execute("INSERT INTO matches (date,league,home,away,hg,ag) VALUES ('2026-12-14','EX:den.1','AGF','OB',1,0)")
    conn.execute("INSERT INTO matches (date,league,home,away,hg,ag) VALUES ('2026-12-14','EX:den.1','FCK','BIF',1,0)")
    for ts, o in (("2026-12-13T10:00", 2.2), ("2026-12-14T17:00", 2.0), ("2026-12-14T19:30", 1.1)):         # the last one was seen during the game
        conn.execute("INSERT INTO line_hist (source,date,home,away,p_h,p_d,p_a,fetched,ts,kickoff,o_h,o_d,o_a,seen) VALUES ('espn','2026-12-14','AGF','OB',.5,.3,.2,'x',?,'2026-12-14T18:00',?,3.4,3.8,?)", (ts, o, ts))
    assert extlines.fill_closing(conn, "2026-12-01") == 1
    r = conn.execute("SELECT odds_h, odds_src FROM matches WHERE home='AGF'").fetchone()
    assert tuple(r) == (2.0, "saved:espn")
    assert conn.execute("SELECT odds_h FROM matches WHERE home='FCK'").fetchone()[0] is None
    assert extlines.fill_closing(conn, "2026-12-01") == 0


# ---- basketball
def bb(c, day="2026-12-11"):
    c.execute("INSERT INTO bb_odds VALUES (?,'NBA','LA Lakers','Suns',1.5,2.7,'x')", (day,))
    c.execute("INSERT INTO bb_pred VALUES (?,'LA Lakers','Suns','NBA','Los Angeles Lakers','Phoenix Suns',.6,110,105,'x')", (day,))
    c.execute("INSERT INTO bb_games VALUES ('2026-12-10','NBA','Los Angeles Lakers','Phoenix Suns',101,99)")


def test_a_late_us_game_is_found_under_the_day_before_and_its_full_name(conn):
    bb(conn)
    assert bball.final_score(conn, "2026-12-11", "LA Lakers", "Suns") == (101, 99)
    assert bball.priced_games(conn) == {("2026-12-10", "Los Angeles Lakers", "Phoenix Suns"): (1.5, 2.7)}
    leg = {"sport": "basketball", "d": "2026-12-11", "h": "LA Lakers", "a": "Suns", "label": "Home win"}
    assert shufflelog._won(conn, leg) is True and scorecard._result_basket(conn, "2026-12-11", "LA Lakers", "Suns") == "h"
    conn.execute("INSERT INTO bb_games VALUES ('2026-12-11','NBA','Los Angeles Lakers','Phoenix Suns',90,99)")
    assert bball.final_score(conn, "2026-12-11", "LA Lakers", "Suns") is None                            # two candidates: no guess


def test_the_basketball_picker_follows_the_price_not_the_models_own_claim(conn):
    now = dt.datetime(2026, 12, 11, 12, tzinfo=dt.timezone.utc)
    conn.execute("INSERT INTO bb_odds VALUES ('2026-12-11','NBA','A','B',2.4,1.6,'x')")
    conn.execute("INSERT INTO viti_bb (date,time,league,home,away) VALUES ('2026-12-11','20:00','NBA','A','B')")
    pool = widgetfeed._pool([], {("2026-12-11", "A", "B"): {"p_home": .54, "p_away": .46}}, conn, "2026-12-11", now)
    assert [(x["team"], x["p"]) for x in pool] == [("B", 0.6)]                                           # the model liked A at 2.40: a claimed +30%


# ---- the proof
def test_a_league_needs_a_bigger_win_when_many_leagues_are_tried():
    assert stack._bar(1) == pytest.approx(1.96, abs=0.01) and 3.0 < stack._bar(20) < 3.05


# ---- prices
def _event(prices):
    when = (dt.datetime.now(dt.timezone.utc) + dt.timedelta(days=1)).isoformat()
    return json.dumps([{"commence_time": when, "home_team": "A", "away_team": "B", "bookmakers": [
        {"title": t, "markets": [{"key": "h2h", "outcomes": [{"name": "A", "price": h}, {"name": "Draw", "price": d}, {"name": "B", "price": a}]}]} for t, h, d, a in prices]}])


def test_propline_best_price_feeds_the_value_page_and_a_higher_one_already_there_stays(conn):
    r = propline.parse_events(_event([("X", 1.60, 4.0, 5.5), ("Y", 1.70, 3.9, 5.0), ("Z", 1.55, 4.2, 5.2)]))[0]
    assert r["best"] == {"h": (1.70, "Y"), "d": (4.2, "Z"), "a": (5.5, "X")}
    assert propline.parse_events(_event([("X", 1.60, 4.0, 5.5)]))[0]["best"] is None                      # one bookmaker has no "best"
    conn.execute("INSERT INTO fixture_best VALUES ('2026-12-23','A','B',1.75,4.1,5.1,'P|Q|R')")
    conn.execute("INSERT INTO fixture_best_seen VALUES ('2026-12-23','A','B',?)", (dt.date.today().isoformat(),))
    propline.save_best(conn, "2026-12-23", "A", "B", r["best"])
    assert tuple(conn.execute("SELECT best_h, best_d, best_a, best_bk FROM fixture_best").fetchone()) == (1.75, 4.2, 5.5, "P|Z|X")


def test_value_lists_favourites_first_and_drops_impossible_prices():
    now = dt.datetime(2026, 12, 22, 10, tzinfo=dt.timezone.utc)
    row = {"date": "2026-12-22", "time": "15:00", "league": "E0", "home": "A", "away": "B", "m_h": .60, "m_d": .25, "m_a": .15,
           "odds": {"h": 1.60, "d": 3.8, "a": 6.0}, "best": {"h": (1.71, "X"), "d": (4.4, "Y"), "a": (12.0, "Z")}, "blend": (.6, .25, .15)}
    assert [f["sel"] for f in value.flags([row], now)] == ["Home win", "Draw"]


# ---- PropLine speaks American odds
def test_american_prices_are_read_as_american_and_decimal_ones_are_left_alone():
    assert propline.decimal_prices([275, 210, 100]) == [3.75, 3.1, 2.0]
    assert propline.decimal_prices([-150, 280, 400]) == pytest.approx([1 + 100 / 150, 3.8, 5.0])
    assert propline.decimal_prices([1.04, 15.0, 101.0]) == [1.04, 15.0, 101.0]
    r = propline.parse_events(_event([("Pinnacle", -150, 280, 400), ("Y", -145, 275, 390), ("Z", -155, 285, 410)]))[0]
    assert r["odds"][0] == pytest.approx(1.667, abs=0.01) and 0.56 < r["all"][0] < 0.60                  # a favourite under 2.00 used to vanish


def test_the_misread_lines_already_saved_are_cleared_once_and_added_games_keep_a_real_price():
    c = connect(":memory:"); init_schema(c)
    c.execute("DELETE FROM settings WHERE key=?", (propline.REPAIRED,))
    extlines.ensure(c)
    for src in ("pinnacle", "propline", "oddsapi"):
        c.execute("INSERT INTO ext_lines VALUES (?,'2026-12-21','A','B',.5,.3,.2,'2026-12-20')", (src,))
    fx(c, "2026-12-26", "Dundee", "St Mirren", (150.0, 250.0, 170.0)); fx(c, "2026-12-26", "X", "Y", (1.5, 4.0, 7.0))
    assert propline.repair(c) is True and propline.repair(c) is False
    assert [r[0] for r in c.execute("SELECT source FROM ext_lines")] == ["oddsapi"]
    assert [tuple(r) for r in c.execute("SELECT odds_h, odds_d, odds_a FROM fixtures ORDER BY home")] == [(2.5, 3.5, 2.7), (1.5, 4.0, 7.0)]


def test_pinnacle_leads_only_when_it_is_fresh_and_near_the_other_bookmakers():
    c = connect(":memory:"); init_schema(c); extlines.ensure(c)
    main = (.50, .25, .25)
    put = lambda p, seen: c.execute("INSERT OR REPLACE INTO ext_lines VALUES ('pinnacle','2026-12-22','A','B',?,?,?,?)", (*p, seen))
    put((.52, .24, .24), "2026-12-21"); assert extlines.sharp(c, "2026-12-22", "A", "B", main, "2026-12-22") == (.52, .24, .24)
    put((.52, .24, .24), "2026-12-19"); assert extlines.sharp(c, "2026-12-22", "A", "B", main, "2026-12-22") is None      # old
    put((.57, .21, .22), "2026-12-22"); assert extlines.sharp(c, "2026-12-22", "A", "B", main, "2026-12-22") is None      # 7 points off: misread
