"""One game a day at 2.00 or higher: the best-rated one, locked before kick-off, graded by itself, and a record the app itself listens to."""
import datetime as dt

import pytest

from scoresense import onepick
from scoresense.db import connect, init_schema

DAY = "2026-12-26"
EARLY = dt.datetime(2026, 12, 26, 7, 0, tzinfo=dt.timezone.utc)


@pytest.fixture
def conn():
    c = connect(":memory:")
    init_schema(c)
    return c


def row(home, away, chances, best, odds=None, time="15:00", date=DAY, league="E2", **kw):
    odds = odds or tuple(round(b * 0.97, 2) for b in best)
    r = {"date": date, "time": time, "league": league, "home": home, "away": away, "m_h": chances[0], "m_d": chances[1], "m_a": chances[2], "unseen": [], "markets": {"h": 1},
         "odds": dict(zip("hda", odds)), "best": {k: (p, "Bet365") for k, p in zip("hda", best)}}
    r.update(kw)
    return r


GOOD = row("Lincoln", "Bolton", (0.47, 0.28, 0.25), (2.20, 3.4, 3.9))
BETTER = row("Barnsley", "Exeter", (0.49, 0.27, 0.24), (2.08, 3.5, 4.0))


def result(c, home, away, hg, ag, date=DAY):
    c.execute("INSERT INTO matches (date, league, season, home, away, hg, ag) VALUES (?,?,?,?,?,?,?)", (date, "E2", "2627", home, away, hg, ag))


def test_the_pick_is_the_likeliest_win_among_games_that_pay_2_and_beat_their_fair_price(conn):
    rows = [GOOD, BETTER,
            row("Short", "Priced", (0.62, 0.2, 0.18), (1.75, 4, 5)),                # likelier, but pays under 2.00
            row("Poor", "Value", (0.495, 0.26, 0.245), (2.00, 3.5, 4)),            # pays 2.00 but its fair price is 2.02
            row("Long", "Shot", (0.30, 0.30, 0.40), (3.2, 3.3, 2.3))]             # 2.30 is under its fair 2.50
    p = onepick.choose(conn, rows, DAY, EARLY)
    assert (p["home"], p["sel"], p["price"], p["bk"]) == ("Barnsley", "Home win", 2.08, "Bet365")
    assert p["chance"] == pytest.approx(0.49) and onepick.fair(p["chance"]) == 2.05     # rounded up, so taking it never means a loss on paper


def test_games_the_app_could_not_grade_or_cannot_trust_are_left_out(conn):
    bad = [row("New", "Bolton", (0.48, 0.28, 0.24), (2.2, 3.4, 3.9), unseen=["New"]),
           row("Cup", "Side", (0.48, 0.28, 0.24), (2.2, 3.4, 3.9), markets=None),
           row("Typo", "Price", (0.48, 0.28, 0.24), (3.2, 3.4, 3.9), odds=(2.05, 3.3, 3.8)),        # 56% over the usual price: a mistake, not an offer
           row("Started", "Already", (0.48, 0.28, 0.24), (2.2, 3.4, 3.9), time="06:30"),
           row("Tomorrow", "Game", (0.48, 0.28, 0.24), (2.2, 3.4, 3.9), date="2026-12-27"),
           row("No", "Clock", (0.48, 0.28, 0.24), (2.2, 3.4, 3.9), time="")]
    assert onepick.choose(conn, bad, DAY, EARLY) is None
    assert onepick.choose(conn, bad + [GOOD], DAY, EARLY)["home"] == "Lincoln"


def test_the_pick_is_locked_for_the_day_and_a_new_day_gets_a_new_one(conn):
    assert onepick.choose(conn, [], DAY, EARLY) is None                             # nothing qualifies yet: the day stays open
    assert onepick.choose(conn, [GOOD], DAY, EARLY)["home"] == "Lincoln"
    assert onepick.choose(conn, [GOOD, BETTER], DAY, EARLY)["home"] == "Lincoln"    # a better one later never replaces it
    assert onepick.choose(conn, [], DAY, EARLY + dt.timedelta(hours=14))["home"] == "Lincoln"
    nxt = dict(BETTER, date="2026-12-27")
    assert onepick.choose(conn, [nxt], "2026-12-27", EARLY + dt.timedelta(days=1))["home"] == "Barnsley"
    assert conn.execute("SELECT COUNT(*) FROM single_pick").fetchone()[0] == 2


def _seed(c, results, chance=0.47, price=2.2, market=0.47):
    """One pick a day from 1 September with these outcomes (True won, False lost). chance = what the app said, market = before its own correction."""
    onepick.ensure(c)
    d = dt.date(2026, 9, 1)
    for i, w in enumerate(results):
        day = (d + dt.timedelta(days=i)).isoformat()
        c.execute("INSERT INTO single_pick (day, time, league, home, away, sel, chance, market, price, usual, bk, made_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                  (day, "15:00", "E2", f"H{i}", f"A{i}", "Home win", chance, market, price, 2.1, "Bet365", day + "T07:00"))
        result(c, f"H{i}", f"A{i}", int(w), 0, day)


def test_results_come_in_by_themselves_and_the_record_adds_up(conn):
    _seed(conn, [True, False, False, True, False])
    onepick.choose(conn, [GOOD], DAY, EARLY)
    r = onepick.record(conn, DAY)
    assert (r["n"], r["won"], r["waiting"], r["worst"], r["run"]) == (5, 2, 1, 2, -1)
    assert r["said"] == pytest.approx(0.47)
    assert r["back"] == pytest.approx(100 * 2 * 2.2 / 5) and r["back_usual"] == pytest.approx(100 * 2 * 2.1 / 5)
    assert [x["result"] for x in r["picks"]][:3] == ["waiting", "lost", "won"]      # newest first
    result(conn, "Lincoln", "Bolton", 2, 0)
    assert onepick.record(conn, DAY)["picks"][0]["result"] == "won"
    assert onepick.record(conn, DAY)["picks"][0]["score"] == "2-0"


def test_a_result_saved_under_another_spelling_or_a_day_late_still_counts(conn):
    onepick.choose(conn, [row("Brighton", "Wolves", (0.47, 0.28, 0.25), (2.20, 3.4, 3.9))], DAY, EARLY)
    result(conn, "Brighton & Hove Albion FC", "Wolves", 0, 1, "2026-12-27")
    assert onepick.record(conn, "2026-12-28")["picks"][0]["result"] == "lost"


def test_a_game_that_never_got_a_result_is_shown_but_not_counted(conn):
    onepick.choose(conn, [GOOD], DAY, EARLY)
    assert onepick.record(conn, "2026-12-31")["picks"][0]["result"] == "waiting"
    r = onepick.record(conn, "2027-01-04")
    assert r["picks"][0]["result"] == "no result" and r["n"] == 0 and r["waiting"] == 0


def test_the_app_trusts_itself_less_when_its_picks_lose_more_than_it_said(conn):
    assert onepick.correction(onepick.record(conn, DAY)) == 0
    _seed(conn, [False] * 7 + [True] * 3)                                          # 30% against 47% said, but only ten picks
    few = onepick.correction(onepick.record(conn, DAY))
    conn.execute("DELETE FROM single_pick"), conn.execute("DELETE FROM matches")
    _seed(conn, ([False] * 7 + [True] * 3) * 10)
    many = onepick.correction(onepick.record(conn, DAY))
    assert -0.01 < few < 0 and -0.06 < many < -0.03
    p = onepick.choose(conn, [GOOD, dict(BETTER)], DAY, EARLY)
    assert p is None                                                                # 0.49 - 0.04 = 45%: fair price 2.2, neither pays enough any more
    assert onepick.choose(conn, [row("Fat", "Price", (0.47, 0.28, 0.25), (2.45, 3.4, 3.9))], DAY, EARLY)["chance"] == pytest.approx(0.47 + many)


def test_the_correction_is_measured_against_the_market_not_against_already_corrected_chances(conn):
    """If it were measured against its own lowered chances, the miss would look smaller each time and only half of it would ever be corrected."""
    _seed(conn, ([False] * 6 + [True] * 4) * 30, chance=0.42)                      # 300 picks: the market said 47%, the app already said 42%, 40% won
    r = onepick.record(conn, DAY)
    assert r["said"] == pytest.approx(0.42) and onepick.correction(r) == pytest.approx(0.5 * (0.40 - 0.47))


def test_a_final_score_is_looked_up_once_and_kept(conn, monkeypatch):
    _seed(conn, [True, False, True])
    onepick.record(conn, "2026-09-05")
    conn.execute("DELETE FROM matches")                                            # the record no longer needs the results table
    from scoresense import pricecheck
    monkeypatch.setattr(pricecheck, "find_game", lambda *a: pytest.fail("a settled pick must not be looked up again"))
    r = onepick.record(conn, "2026-09-05")
    assert (r["n"], r["won"]) == (3, 2)


def test_a_lucky_run_never_makes_the_app_bolder(conn):
    _seed(conn, [True] * 60 + [False] * 20)
    assert onepick.correction(onepick.record(conn, DAY)) == 0


def test_the_page_shows_the_pick_the_price_to_refuse_and_the_record(conn):
    _seed(conn, [True, False])
    onepick.choose(conn, [GOOD], DAY, EARLY)
    html = onepick.render(conn, [GOOD], DAY)
    for want in ("Lincoln to win", "Wins 47%", "Loses 53%", "Skip it if SportyBet pays under", "2.13", "1 of 2", "Waiting"):
        assert want in html, want


def test_the_page_says_no_pick_today_and_why(conn):
    html = onepick.render(conn, [row("Short", "Priced", (0.62, 0.2, 0.18), (1.75, 4, 5))], DAY)
    assert "No pick today" in html and "1 game" in html


def test_names_are_escaped(conn):
    onepick.choose(conn, [row("<b>Evil</b>", "Bolton", (0.47, 0.28, 0.25), (2.20, 3.4, 3.9))], DAY, EARLY)
    assert "<b>Evil" not in onepick.render(conn, [], DAY)


def test_the_app_locks_the_pick_by_itself_and_the_page_is_in_the_menu(tmp_path):
    """End to end: prices in the database, the app starts, the day's pick is saved without opening its page, and the final score settles it."""
    from tests.test_web import TODAY, get, seed, start, wait_ready
    path = str(tmp_path / "one.db")
    seed(path)
    c = connect(path)
    c.execute("INSERT INTO fixtures VALUES (?,?,?,?,?,?,?,?)", (TODAY, "15:00", "E0", "Mid2", "Mid1", 2.08, 3.4, 3.6))
    c.execute("CREATE TABLE IF NOT EXISTS fixture_best (date TEXT, home TEXT, away TEXT, best_h REAL, best_d REAL, best_a REAL, best_bk TEXT, UNIQUE(date, home, away))")
    c.execute("CREATE TABLE IF NOT EXISTS fixture_best_seen (date TEXT, home TEXT, away TEXT, seen TEXT, UNIQUE(date, home, away))")
    c.execute("INSERT INTO fixture_best VALUES (?,?,?,2.30,3.5,3.7,'BookA|BookB|BookC')", (TODAY, "Mid2", "Mid1"))
    c.execute("INSERT INTO fixture_best_seen VALUES (?,?,?,?)", (TODAY, "Mid2", "Mid1", TODAY))
    c.commit()
    app, server, port = start(path)
    try:
        app.start_compute()
        wait_ready(app)
        import time
        for _ in range(100):
            if c.execute("SELECT 1 FROM sqlite_master WHERE name='single_pick'").fetchone() and c.execute("SELECT 1 FROM single_pick").fetchone():
                break
            time.sleep(0.1)
        assert tuple(c.execute("SELECT home, sel, price, bk FROM single_pick").fetchone()) == ("Mid2", "Home win", 2.30, "BookA")
        status, page, _ = get(port, "/single")
        assert status == 200 and "Mid2 to win" in page and "Waiting" in page and "href='/single'" in page
        result(c, "Mid2", "Mid1", 2, 1, TODAY)
        c.commit()
        assert "1 of 1" in get(port, "/single")[1]
    finally:
        server.shutdown()
        c.close()


def test_an_app_left_open_past_midnight_never_picks_a_game_already_played(tmp_path):
    """The match list is yesterday's until it is rebuilt: nothing may be locked from it, for yesterday or for today."""
    from tests.test_web import TODAY, get, seed, start
    path = str(tmp_path / "late.db")
    seed(path)
    app, server, port = start(path)
    try:
        nxt = (dt.date.fromisoformat(TODAY) + dt.timedelta(days=1)).isoformat()
        app._rows, app._rows_day = [dict(GOOD, date=TODAY), dict(BETTER, date=nxt)], TODAY
        app.today_fn = lambda: nxt
        app.write_widget()
        page = get(port, "/single")[1]
        assert "Press Refresh football" in page and "to win" not in page
        c = connect(path)
        onepick.ensure(c)
        assert c.execute("SELECT COUNT(*) FROM single_pick").fetchone()[0] == 0
        c.close()
    finally:
        server.shutdown()


def test_a_result_that_arrives_after_a_month_away_is_still_counted(conn):
    onepick.choose(conn, [GOOD], DAY, EARLY)
    assert onepick.record(conn, "2027-02-10")["picks"][0]["result"] == "no result"
    result(conn, "Lincoln", "Bolton", 1, 0)
    r = onepick.record(conn, "2027-02-10")
    assert (r["n"], r["won"], r["picks"][0]["result"]) == (1, 1, "won")
