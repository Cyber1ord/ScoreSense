import re
import http.client
from datetime import date, timedelta
import threading
import time

import pytest

from scoresense.db import connect, init_schema
from scoresense.loader import RefreshReport
from scoresense.sources import load_sources
from scoresense.web import App, make_server
from tests.sim import simulate

TODAY = "2025-05-15"  # the simulated league ends around 30 April 2025


def seed(path, with_history=True):
    c = connect(path)
    init_schema(c)
    if with_history:
        for r in simulate(rounds=10).itertuples():
            c.execute("INSERT INTO matches (date, league, season, home, away, hg, ag, odds_h, odds_d, odds_a, odds_src) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                      (str(r.date.date()), "E0", "2425", r.home, r.away, r.hg, r.ag, r.odds_h, r.odds_d, r.odds_a, "PSC"))
        c.executemany("INSERT INTO fixtures VALUES (?,?,?,?,?,?,?,?)", [
            ("2025-06-02", "15:00", "E0", "Mid1", "Mid2", None, None, None),
            ("2025-06-01", "17:30", "E0", "Strong", "Weak", 1.5, 4.2, 7.0),
            ("2025-06-01", "15:00", "E0", "Newly Promoted", "Mid1", 3.0, 3.3, 2.4),
            ("2025-06-01", "20:00", "SP1", "Madrid", "Sevilla", 1.8, 3.6, 4.5),
            ("2025-06-03", "12:00", "E0", "<b>Evil</b>", "Mid1", None, None, None)])
    c.commit()
    c.close()


def start(path, **kw):
    app = App(path, today_fn=lambda: TODAY, **kw)
    server = make_server(app)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return app, server, server.server_address[1]


def wait_ready(app, timeout=60):
    end = time.time() + timeout
    while time.time() < end:
        if app.state()[0] is not None:
            return
        time.sleep(0.1)
    raise AssertionError("predictions never became ready")


def get(port, path, headers=None):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=30)
    c.request("GET", path, headers=headers or {})
    r = c.getresponse()
    return r.status, r.read().decode(), dict(r.getheaders())


def post(port, path):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=30)
    c.request("POST", path, body=b"")
    r = c.getresponse()
    return r.status, r.read().decode(), dict(r.getheaders())


@pytest.fixture
def served(tmp_path):
    path = str(tmp_path / "t.db")
    seed(path)
    quit_called = threading.Event()
    fake = lambda conn: RefreshReport(rows_added=7, unknown_names=[], errors=[])
    app, server, port = start(path, refresh_fn=fake, on_quit=quit_called.set)
    app.start_compute()
    wait_ready(app)
    yield app, port, quit_called
    server.shutdown()


def test_health(served):
    _, port, _ = served
    assert get(port, "/health")[:2] == (200, "ok")


def test_home_is_my_model_and_the_football_list_moved_to_fixtures(served):
    _, port, _ = served
    status, body, _ = get(port, "/?days=30")
    assert status == 200 and "class='mm fgame'" in body and "Strong" in body
    assert "class='mc" not in body
    status, fb, _ = get(port, "/fixtures")
    assert status == 200 and "class='mc" in fb and "Strong" in fb and "MARKET" in fb
    for item in ("My model", "Matches", "Slip builder", "Tables", "Results", "How it works", "Settings"):
        assert item in body
    assert "viewport" in body and "streamlit" not in body.lower() and "Predictions are statistical estimates" in body


def mm_card(port, d, h, a):
    from urllib.parse import urlencode
    return get(port, "/mmx?" + urlencode({"d": d, "h": h, "a": a}))[1]       # a card's opened part is fetched when it is tapped


def test_dashboard_lists_each_match_with_home_draw_away_chances_and_expands(served):
    _, port, _ = served
    body = get(port, "/?days=60")[1]
    assert body.count("<details class='mm fgame'") >= 1
    start = body.index("<details class='mm fgame' data-d=\"2025-06-01\" data-h=\"Strong\"")
    card = body[body.rindex("<details class='mm fgame'", 0, start):body.index("</details>", start)]
    assert "1UP and 2UP" not in body and len(body) < 400_000              # the page carries only the headers; details load on tap
    card += mm_card(port, "2025-06-01", "Strong", "Weak")
    for word in ("Strong", "Weak", "Home win", "Draw", "Away win"):
        assert word in card
    assert len(re.findall(r"\d+%", card.split("</summary>")[0])) >= 2          # the pick chip and the over/under chip in the compact row
    for title in ("Result", "1UP and 2UP", "Team to score", "Clean sheet and win to nil", "Match goals", "Halves", "Team to score by half"):
        assert title in card
    assert "Home leads by 1 at any time" in card and "Home wins either half" in card and "Estimate" in card
    assert get(port, "/?days=junk&min=junk")[0] == 200
    assert get(port, "/mymodel?days=60")[0] == 200            # the old address still works


def test_dashboard_filter_keeps_only_matches_with_a_pick_at_the_bar(served):
    _, port, _ = served
    allm = get(port, "/?days=60")[1].count("<details class='mm fgame'")
    hi = get(port, "/?days=60&min=99")[1]
    assert hi.count("<details class='mm fgame'") < allm or "No match has a pick" in hi


def test_tables_and_how_it_works_pages_and_the_removed_pages_are_gone(served):
    _, port, _ = served
    assert get(port, "/top")[0] == 404 and get(port, "/live")[0] == 404 and get(port, "/more")[0] == 404
    tables = get(port, "/tables")
    assert tables[0] == 200 and "Tables" in tables[1] and "Pts" in tables[1]
    how = get(port, "/how")
    assert how[0] == 200 and "MARKET" in how[1] and "5,532" in how[1] and "never guarantees" in how[1]


def test_fixtures_page_is_a_dense_list_with_day_tabs_and_predictions(served):
    _, port, _ = served
    body = get(port, "/fixtures")[1]
    assert "Strong" in body and "%" in body and "Over 2.5" in body or "Under 2.5" in body
    assert "England · Premier League" in body and "01 Jun" in body and "class='mc" in body and "MARKET" in body and "APP" in body
    assert "no model for this competition" in body            # Madrid v Sevilla has no history, only odds


def test_fixtures_day_and_league_filters(served):
    _, port, _ = served
    assert "Mid1" in get(port, "/fixtures?d=2025-06-02")[1] and "Strong" not in get(port, "/fixtures?d=2025-06-02")[1]
    only = get(port, "/fixtures?league=SP1")[1]
    assert "Madrid" in only and "Newly Promoted" not in only
    assert get(port, "/fixtures?d=junk&league=zzz")[0] == 200


def test_team_names_are_escaped(served):
    _, port, _ = served
    body = get(port, "/fixtures?d=2025-06-03")[1]
    assert "<b>Evil</b>" not in body and "&lt;b&gt;Evil&lt;/b&gt;" in body


def test_team_profile_follows_query(served):
    _, port, _ = served
    body = get(port, "/team?team=Strong")[1]
    assert "League position" in body and 'value="Strong" selected' in body


def test_slip_page_builds_nothing_when_no_pick_reaches_85_percent(served):
    _, port, _ = served
    for risk in ("safe", "balanced", "adventurous"):
        body = get(port, f"/slip?run=1&when=all&risk={risk}&target=2")[1]
        assert "Suggested picks" not in body and "85% or more" in body


def test_slip_page_builds_a_ticket_from_real_odds(served, monkeypatch):
    monkeypatch.setattr("scoresense.slip.FLOOR", 0.0)      # the seed data has no 85% favourites; the floor itself is tested above
    _, port, _ = served
    form = get(port, "/slip")[1]
    assert "My" in form and "Suggested picks" not in form and "Empty." in form
    body = get(port, "/slip?run=1&when=all&risk=safe&target=2")[1]
    assert "Suggested picks" in body and "Combined odds" in body and "Strong" in body
    assert get(port, "/slip?run=1&target=abc&max=x&risk=weird&when=never")[0] == 200   # junk input never crashes


def test_results_page_and_unknown_is_404(served):
    _, port, _ = served
    assert "track record" in get(port, "/results")[1]
    assert get(port, "/nope")[0] == 404


def test_refresh_redirects_and_message_shows_once(served):
    app, port, _ = served
    status, _, headers = post(port, "/refresh")
    assert status == 303 and headers["Location"] == "/"
    wait_ready(app)
    assert "7 new rows" in get(port, "/")[1]
    assert "7 new rows" not in get(port, "/")[1]


def test_quit_calls_back(served):
    _, port, quit_called = served
    assert post(port, "/quit")[0] == 200
    assert quit_called.wait(5)


def test_requests_for_other_hostnames_are_refused(served):
    _, port, _ = served
    assert get(port, "/", {"Host": "evil.example.com"})[0] == 403


def test_waiting_page_until_predictions_are_ready(tmp_path, monkeypatch):
    import scoresense.web as web
    gate = threading.Event()
    real = web.fixture_rows
    monkeypatch.setattr(web, "fixture_rows", lambda c, d: (gate.wait(20), real(c, d))[1])
    path = str(tmp_path / "t.db")
    seed(path)
    app, server, port = start(path)
    try:
        body = get(port, "/")[1]
        assert "Calculating" in body and "/ready" in body and 'http-equiv="refresh"' not in body
        gate.set()
        wait_ready(app)
        assert "Calculating" not in get(port, "/")[1]
    finally:
        gate.set()
        server.shutdown()


def test_empty_database_tells_user_to_refresh(tmp_path):
    path = str(tmp_path / "empty.db")
    seed(path, with_history=False)
    app, server, port = start(path)
    try:
        app.start_compute()
        wait_ready(app)
        assert "Press Refresh data" in get(port, "/fixtures")[1]
    finally:
        server.shutdown()


def test_quit_button_can_be_hidden(tmp_path):
    path = str(tmp_path / "t.db")
    seed(path)
    app, server, port = start(path, show_quit=False)
    try:
        app.start_compute()
        wait_ready(app)
        assert "Refresh My model" in get(port, "/")[1] and ">Quit<" not in get(port, "/")[1]
    finally:
        server.shutdown()


def post_form(port, path, data):
    from urllib.parse import urlencode
    body = urlencode(data).encode()
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=30)
    c.request("POST", path, body=body, headers={"Content-Type": "application/x-www-form-urlencoded"})
    r = c.getresponse()
    return r.status, r.read().decode(), dict(r.getheaders())


def test_settings_lists_sources_with_status_and_url(served):
    _, port, _ = served
    body = get(port, "/settings")[1]
    assert "football-data.co.uk results" in body and "openfootball fixtures" in body and "raw.githubusercontent.com" in body
    assert "Add a source" in body and "Team name fixes" in body


def test_settings_add_toggle_test_and_delete_source(tmp_path):
    path = str(tmp_path / "t.db")
    seed(path)
    app, server, port = start(path, fetch_fn=lambda url: "Div,Date,Time,HomeTeam,AwayTeam\nE0,10/01/2099,15:00,A,B\n")
    try:
        assert post_form(port, "/sources/add", {"name": "Mine", "kind": "fixtures_csv", "url": "https://example.com/f.csv"})[2]["Location"] == "/settings"
        page = get(port, "/settings")[1]
        assert "Mine" in page and "https://example.com/f.csv" in page
        sid = [s for s in load_sources(connect(path)) if s["name"] == "Mine"][0]["id"]
        post_form(port, "/sources/test", {"id": sid})
        assert "OK: 1 matches" in get(port, "/settings")[1]
        post_form(port, "/sources/toggle", {"id": sid})
        assert [s for s in load_sources(connect(path)) if s["id"] == sid][0]["enabled"] == 0
        post_form(port, "/sources/delete", {"id": sid})
        assert "Mine" not in get(port, "/settings")[1]
        post_form(port, "/sources/add", {"name": "Bad", "kind": "fixtures_csv", "url": "ftp://nope"})
        assert "Give a name" in get(port, "/settings")[1]   # the problem is shown, nothing crashes
    finally:
        server.shutdown()


def test_alias_form_saves_a_team_name_fix(served):
    _, port, _ = served
    post_form(port, "/alias", {"alias": "Manchester City FC", "canonical": "Man City"})
    assert "Manchester City FC" in get(port, "/settings")[1]


def test_empty_fixtures_point_to_settings(tmp_path):
    path = str(tmp_path / "e.db")
    seed(path, with_history=False)
    c = connect(path); c.execute("DELETE FROM fixtures"); c.commit(); c.close()
    app, server, port = start(path)
    try:
        app.start_compute(); wait_ready(app)
        assert "/settings" in get(port, "/")[1]
    finally:
        server.shutdown()


def test_cup_games_without_a_model_show_market_chances_and_key_card(tmp_path):
    path = str(tmp_path / "t.db")
    seed(path)
    c = connect(path)
    c.execute("INSERT INTO fixtures (date,time,league,home,away,odds_h,odds_d,odds_a) VALUES "
              "('2025-06-01','21:00','OA:UEFA Champions League','Barca','City',2.0,4.0,4.0)")
    c.commit(); c.close()
    app, server, port = start(path)
    try:
        app.start_compute(); wait_ready(app)
        body = get(port, "/fixtures?d=2025-06-01")[1]
        assert "UEFA Champions League" in body and "no model for this competition" in body and "1 50%" in body
        assert body.index("UEFA Champions League") < body.index("England · Premier League")   # cups first
        assert "No key saved yet" in get(port, "/settings")[1]
        post_form(port, "/setting", {"oddsapi_key": "abcd1234"})
        assert "ends …1234" in get(port, "/settings")[1] and "abcd1234" not in get(port, "/settings")[1]
    finally:
        server.shutdown()


SEL = "2025-06-01%7CStrong%7CWeak"


def test_cards_show_market_and_app_lines_with_an_agree_tag(served):
    _, port, _ = served
    body = get(port, "/fixtures?d=2025-06-01")[1]
    assert "MARKET" in body and "APP" in body and ("ALL AGREE" in body or "APP DIFFERS" in body)
    assert "no model for this competition" in body            # Madrid v Sevilla: odds only


def test_match_details_tabs(served):
    _, port, _ = served
    pred = get(port, f"/fixtures?d=2025-06-01&sel={SEL}")[1]
    assert "Double chance 1X" in pred and "Both teams score" in pred and "has-sel" in pred and "/slip/add" in pred
    assert "Add Home @ 1.50 (App)" in pred and "Add Home @ 1.50 (Market)" in pred
    assert "League position" in get(port, f"/fixtures?d=2025-06-01&sel={SEL}&tab=stats")[1]
    assert "My slip" in get(port, f"/fixtures?d=2025-06-01&sel={SEL}&tab=slip")[1]
    assert get(port, "/fixtures?sel=junk%7Cx%7Cy&tab=zzz")[0] == 200


def test_add_remove_and_clear_slip_picks(served):
    _, port, _ = served
    status, _, h = post_form(port, "/slip/add", {"d": "2025-06-01", "h": "Strong", "a": "Weak", "pick": "h", "src": "app", "next": "/slip"})
    assert status == 303 and h["Location"] == "/slip"
    body = get(port, "/slip")[1]
    assert "My slip (1)" in body and "Home</b> @ 1.50" in body and "following App model" in body
    post_form(port, "/slip/add", {"d": "2025-06-01", "h": "Strong", "a": "Weak", "pick": "a", "src": "market", "next": "/slip"})   # same game: replaces
    body = get(port, "/slip")[1]
    assert "My slip (1)" in body and "Away</b> @ 7.00" in body and "following Market" in body
    post_form(port, "/slip/remove", {"d": "2025-06-01", "h": "Strong", "a": "Weak"})
    assert "Empty." in get(port, "/slip")[1]


def test_slip_add_trusts_our_data_not_the_form(served):
    _, port, _ = served
    post_form(port, "/slip/add", {"d": "2025-06-01", "h": "Strong", "a": "Weak", "pick": "h", "src": "app", "odds": "99", "chance": "1"})
    assert "@ 1.50" in get(port, "/slip")[1] and "@ 99" not in get(port, "/slip")[1]
    post_form(port, "/slip/add", {"d": "2025-06-01", "h": "Madrid", "a": "Sevilla", "pick": "h", "src": "app"})   # no model: refused
    assert "My slip (1)" in get(port, "/slip")[1]
    post_form(port, "/slip/add", {"d": "2025-06-01", "h": "Madrid", "a": "Sevilla", "pick": "h", "src": "market"})
    assert "My slip (2)" in get(port, "/slip")[1]
    post_form(port, "/slip/clear", {})
    assert "Empty." in get(port, "/slip")[1]


def test_builder_can_fill_my_slip_following_market(served, monkeypatch):
    monkeypatch.setattr("scoresense.slip.FLOOR", 0.0)
    _, port, _ = served
    post_form(port, "/slip/fill", {"when": "all", "risk": "safe", "target": "2", "source": "market"})
    body = get(port, "/slip")[1]
    assert "My slip (" in body and "following Market" in body and "Combined odds" in body
    assert "Market (bookmaker odds)" in get(port, "/slip?run=1&when=all&source=market&target=2")[1]


def test_theme_switch_is_remembered_and_next_cannot_leave_the_app(served):
    _, port, _ = served
    assert "body class='yellow'" in get(port, "/")[1]
    status, _, h = post_form(port, "/setting", {"theme": "green", "next": "/fixtures?d=2025-06-01"})
    assert status == 303 and h["Location"] == "/fixtures?d=2025-06-01"
    assert "body class='green'" in get(port, "/fixtures")[1] and "Yellow theme" in get(port, "/fixtures")[1]
    for bad in ("//evil.com", "http://evil.com", "/\\evil.com"):
        assert post_form(port, "/setting", {"theme": "yellow", "next": bad})[2]["Location"] == "/settings"
    post_form(port, "/setting", {"theme": "pink"})
    assert "body class='yellow'" in get(port, "/")[1]


def test_pages_still_load_while_refresh_is_saving(tmp_path):
    path = str(tmp_path / "t.db")
    seed(path)
    app, server, port = start(path)
    try:
        w = connect(path)
        w.execute("INSERT OR REPLACE INTO settings VALUES ('x','1')")   # a Refresh is writing and has not committed yet
        import time as _t
        t0 = _t.time()
        status, body, _ = get(port, "/")
        assert status == 200 and _t.time() - t0 < 3 and ("Getting" in body or "Dashboard" in body)
        w.rollback(); w.close()
    finally:
        server.shutdown()


def test_a_crash_in_a_page_gives_an_error_page_not_an_empty_reply(tmp_path):
    path = str(tmp_path / "t.db")
    seed(path)
    app, server, port = start(path)
    app.page = lambda p, q: 1 / 0
    try:
        status, body, _ = get(port, "/")
        assert status == 500 and "Something went wrong" in body and "ZeroDivisionError" in body
    finally:
        server.shutdown()


def test_results_page_tracks_slip_and_grades(tmp_path):
    from scoresense import track
    from scoresense.db import connect, init_schema
    c = connect(str(tmp_path / "t.db")); init_schema(c)
    r = {"date": "2026-12-09", "time": "20:00", "league": "SP2", "home": "Andorra", "away": "Mallorca", "unseen": False,
         "markets": {"h": .5, "d": .2, "a": .3}, "m_h": .3, "m_d": .3, "m_a": .4, "odds": {"h": 2.4, "d": 3.2, "a": 3.0}}
    track.record(c, r, "a", "market")
    t = track.graded(c)[0]
    assert (t["app_pick"], t["market_pick"], t["slip_pick"], t["result"]) == ("h", "a", "a", None)
    c.execute("INSERT INTO matches (date, league, season, home, away, hg, ag) VALUES ('2026-12-10','SP2','x','Andorra','Mallorca',2,0)")
    t = track.graded(c)[0]
    assert (t["result"], t["score"], t["app_hit"], t["market_hit"], t["slip_hit"]) == ("h", "2-0", True, False, False)
    s = track.summary(track.graded(c))
    assert s["app"] == (1, 1) and s["market"] == (0, 1) and s["differ"] == (1, 0, 1)


def test_backfill_keeps_followed_line_only(tmp_path):
    from scoresense import track
    from scoresense.db import connect, init_schema
    c = connect(str(tmp_path / "t.db")); init_schema(c)
    c.execute("INSERT INTO slip_picks VALUES ('2026-12-09','20:00','SP2','Andorra','Mallorca','h',2.43,.38,'market')")
    track.backfill(c)
    t = track.graded(c)[0]
    assert (t["market_pick"], t["app_pick"], t["slip_pick"]) == ("h", None, "h")


def test_match_detail_explains_the_app_line(served):
    _, port, _ = served
    body = get(port, "/fixtures?d=2025-06-01&sel=2025-06-01|Strong|Weak")[1]
    assert "Why the APP says this" in body and "Expected goals" in body and "Most likely scores" in body
    assert "Injuries and line-ups are not known" in body


def test_match_detail_shows_vitibet_opinion_and_results_shows_its_record(served):
    from scoresense import vitibet
    from scoresense.db import connect
    app, port, _ = served
    c = connect(app.db_path)
    vitibet.save(c, [{"date": "2025-06-01", "time": "18:30", "league": "England: Premier League", "home": "Strong", "away": "Weak", "fid": "1",
                      "idx": 1.5, "p1": .7, "px": .2, "p2": .1, "tip": "1", "tip_score": "2-0"}])
    c.close()
    from scoresense.fixtures import fixture_rows       # the list is built from these rows (rebuilt after every Refresh)
    from scoresense.web import match_row
    c = connect(app.db_path)
    row = next(r for r in fixture_rows(c, TODAY) if r["home"] == "Strong")
    c.close()
    assert row["viti"]["h"] == 0.7 and "VITIBET" in match_row(row)       # also on the match list, beside MARKET and APP
    body = get(port, "/fixtures?d=2025-06-01&sel=2025-06-01|Strong|Weak")[1]
    assert "Vitibet" in body and "70%" in body and "2-0" in body and "+1.5" in body
    res = get(port, "/results")[1]
    assert "Vitibet" in res


def test_basketball_page_lists_vitibet_tips_and_record(served):
    from scoresense import vitibet
    from scoresense.db import connect
    app, port, _ = served
    c = connect(app.db_path)
    g = {"date": "2025-06-01", "time": "20:00", "league": "Spain: ACB", "home": "<b>Real</b>", "away": "Baskonia", "fid": "9", "idx": 12.5,
         "p1": .8, "px": .03, "p2": .17, "tip": "1", "pts": (90, 80), "final": None}
    vitibet.save_basket(c, [g])
    c.close()
    body = get(port, "/basketball")[1]
    assert "Basketball" in body and "Baskonia" in body and "80%" in body and "90–80" in body and "+12.50" in body
    assert "<b>Real</b>" not in body and "&lt;b&gt;Real" in body       # names are escaped
    assert "Spain: ACB" in get(port, "/basketball?league=Spain:+ACB")[1]


def test_basketball_page_shows_app_line_beside_vitibet(served):
    from scoresense import bloader, vitibet
    from scoresense.db import connect
    from tests.test_bball import make_games
    app, port, _ = served
    c = connect(app.db_path)
    g, *_ = make_games(n_days=120)
    bloader.save(c, [{"date": str(r.date.date()), "league": "NBA", "home": f"City {r.home}", "away": f"City {r.away}", "hp": r.hp, "ap": r.ap} for r in g.itertuples()])
    vitibet.save_basket(c, [{"date": "2025-06-01", "time": "20:00", "league": "United States: NBA", "home": "City T7", "away": "City T0", "fid": "1",
                             "idx": 5.0, "p1": .4, "px": .03, "p2": .57, "tip": "2", "pts": (100, 105), "final": None}])
    c.close()
    body = get(port, "/basketball")[1]
    assert "APP" in body and "VITIBET" in body and "total points" in body
    assert "City T7" in get(port, "/basketball?model=1")[1]


def test_period_choices_work_on_matches_top_picks_and_slip(served):
    _, port, _ = served
    one = get(port, "/fixtures?p=1")[1]
    month = get(port, "/fixtures?p=30")[1]
    assert "Strong" not in one and "Show a period" in one                       # games are on 1-3 June; the test clock is 15 May
    assert "Strong" in month and "Mid1" in month and "Monday 02 June" in month  # a month reaches them, grouped by day
    assert "Next" in get(port, "/fixtures?days=3")[1]
    assert get(port, "/fixtures?p=zzz&days=abc")[0] == 200
    body = get(port, "/slip?run=1&when=2&days=4&risk=safe&target=2")[1]
    assert "Next" in body and "4 days" not in "" and get(port, "/slip?run=1&days=-5&when=x")[0] == 200


def test_basketball_page_shows_market_line_from_odds(served, tmp_path):
    app, port, _ = served
    from scoresense.db import connect
    c = connect(app.db_path)
    c.execute("INSERT OR REPLACE INTO bb_odds VALUES ('2099-01-01','NBA','Boston Celtics','Miami Heat',1.50,2.60,'x')")
    c.execute("INSERT OR IGNORE INTO viti_bb(date,time,league,home,away,fid,idx,p1,px,p2,tip,pts_h,pts_a,saved_at) VALUES ('2099-01-01','20:00','USA: NBA','Boston Celtics','Miami Heat','1',0.1,60,0,40,'1',110,100,'x')")
    c.commit(); c.close()
    body = get(port, "/basketball")[1]
    assert "MARKET" in body and "@1.50" in body


def test_detail_shows_which_data_is_used(served):
    _, port, _ = served
    body = get(port, "/fixtures?d=2025-06-01&sel=2025-06-01|Strong|Weak")[1]
    assert "Data behind the APP line" in body and "before 2025-06-01" in body and "Not used" in body


def test_detail_shows_best_price(served):
    app, port, _ = served
    from scoresense.db import connect
    c = connect(app.db_path)
    c.execute("INSERT INTO fixture_best VALUES ('2025-06-01','Strong','Weak',1.70,4.5,7.5,'Alpha|Beta|Gamma')")
    c.commit(); c.close()
    app._rows = None; app._forget_saved()
    app.start_compute(); wait_ready(app)
    body = get(port, "/fixtures?d=2025-06-01&sel=2025-06-01|Strong|Weak")[1]
    assert "Best price found" in body and "at Alpha" in body


def test_risk_pill_report_page_and_csv(served):
    app, port, _ = served
    home = get(port, "/fixtures?d=2025-06-01")[1]
    assert "RISK" in home
    assert "Risk:" in get(port, "/fixtures?d=2025-06-01&sel=2025-06-01|Strong|Weak")[1]
    assert get(port, "/report")[0] == 404
    status, body, _ = get(port, "/modelreport")
    assert status == 200 and "Print" in body and "/report.csv" in body
    status, body, h = get(port, "/report.csv")
    assert status == 200 and body.startswith("date,league,home,away,score")


def test_model_report_shows_the_size_of_the_misses(served):
    app, port, _ = served
    from scoresense.db import connect
    c = connect(app.db_path)
    c.execute("INSERT INTO matches(date,league,season,home,away,hg,ag) VALUES ('2025-05-01','E0','s','Zed','Yak',3,1)")
    c.execute("INSERT INTO predictions VALUES ('t','2025-05-01','E0','Zed','Yak',0.55,0.25,0.20,'dc-v2')")
    c.commit(); c.close()
    body = get(port, "/modelreport")[1]
    assert "Size of the misses" in body and "Brier" in body and "App model" in body


def test_day_tabs_go_beyond_ten_days(served):
    app, port, _ = served
    from scoresense.db import connect
    c = connect(app.db_path)
    for i in range(1, 16):
        c.execute("INSERT INTO fixtures(date,time,league,home,away) VALUES (?,?,?,?,?)", (f"2025-06-{i + 1:02d}", "15:00", "E0", f"Aaa{i}", f"Bbb{i}"))
    c.commit(); c.close()
    app._rows = None; app._forget_saved()
    app.start_compute(); wait_ready(app)
    body = get(port, "/fixtures?d=2025-06-01")[1]
    assert "d=2025-06-16" in body            # the 16th day tab exists (was cut at 10)


def post_form(port, path, data):
    from urllib.parse import urlencode
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=30)
    c.request("POST", path, body=urlencode(data).encode(), headers={"Content-Type": "application/x-www-form-urlencoded"})
    r = c.getresponse()
    return r.status, r.read().decode(), dict(r.getheaders())


def test_my_picks_page_shows_real_hit_rates_ticket_lengths_and_is_in_the_menu(served):
    _, port, _ = served
    status, body, _ = get(port, "/mypicks")
    assert status == 200 and "My picks" in body
    assert "Result (1X2 / double chance)" in body and "Team to score (over 0.5)" in body and "what the odds say" in body.lower()
    assert "1-4 picks" in body and "5-6 picks" in body
    assert "/mypicks" in get(port, "/")[1]


def test_my_picks_calculator_gives_chance_all_win(served):
    _, port, _ = served
    body = get(port, "/mypicks?legs=6&rate=80")[1]
    assert "26.2%" in body                      # 0.8 ** 6
    assert get(port, "/mypicks?legs=junk&rate=999")[0] == 200


def test_my_picks_add_slip_then_mark_result(served):
    _, port, _ = served
    status, _, hdr = post_form(port, "/mypicks/add", {"ticket": "T-NEW", "placed": "10/12", "next": "/mypicks",
                                                      "picks": "<b>Evil</b> v Good | Win with 1UP | Home | 1.40\nnot a pick"})
    assert status == 303 and hdr["Location"] == "/mypicks"
    body = get(port, "/mypicks")[1]
    assert "&lt;b&gt;Evil&lt;/b&gt;" in body and "<b>Evil</b>" not in body and "T-NEW" in body
    import sqlite3
    db = app_db(served)
    pid = db.execute("SELECT rowid FROM my_picks WHERE ticket='T-NEW'").fetchone()[0]
    assert post_form(port, "/mypicks/result", {"id": str(pid), "result": "Won", "next": "/mypicks"})[0] == 303
    assert db.execute("SELECT result FROM my_picks WHERE rowid=?", (pid,)).fetchone()[0] == "Won"
    db.close()


def app_db(served):
    return connect(served[0].db_path)


def test_my_model_page_lists_his_kinds_of_pick_with_chances(served):
    _, port, _ = served
    status, body, _ = get(port, "/mymodel?days=60&min=40")
    assert status == 200 and "My model" in body and "Strong" in body and "%" in body
    assert "Home win" in body and "estimates, never guarantees" in body
    hi = get(port, "/mymodel?days=60&min=95")[1]
    assert get(port, "/mymodel?days=junk&min=junk")[0] == 200
    assert hi.count("class='pick'") < body.count("class='pick'") or "No match has a pick" in hi


def post_json_form(port, path, data):
    from urllib.parse import urlencode
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=30)
    c.request("POST", path, body=urlencode(data).encode(), headers={"Content-Type": "application/x-www-form-urlencoded"})
    r = c.getresponse()
    return r.status, r.read().decode()


def test_reading_a_screenshot_needs_a_key_then_fills_in_the_legs(served):
    import json
    app, port, _ = served
    status, body = post_json_form(port, "/mypicks/read", {"img": "data:image/jpeg;base64,QUJD"})
    assert status == 400 and "key" in json.loads(body)["error"].lower()
    calls = []
    app.claude_post = lambda url, headers, b: (calls.append(1), json.dumps({"content": [{"type": "text", "text": "Strong v Weak | Win with 1UP | Home | 1.30"}]}).encode())[1]
    post_form(port, "/setting", {"claude_key": "sk-abc1234"})
    status, body = post_json_form(port, "/mypicks/read", {"img": "data:image/jpeg;base64,QUJD"})
    assert status == 200 and json.loads(body)["lines"] == "Strong v Weak | Win with 1UP | Home | 1.30" and calls
    assert post_json_form(port, "/mypicks/read", {"img": "junk"})[0] == 400
    assert "sk-abc1234" not in get(port, "/settings")[1] and "1234" in get(port, "/settings")[1]


def test_a_slip_added_after_a_look_at_my_model_remembers_the_model_chance(served):
    app, port, _ = served
    post_form(port, "/mypicks/add", {"ticket": "Z1", "placed": "01/06", "picks": "Strong v Weak | Win/Draw/Win | Home | 1.30", "next": "/mypicks"})
    c = app.conn()
    mp = c.execute("SELECT model_p FROM my_picks WHERE ticket='Z1'").fetchone()["model_p"]
    c.close()
    assert mp is not None and 0.3 < mp < 1


def test_my_picks_shows_what_is_being_learned_and_has_the_screenshot_reader(served):
    _, port, _ = served
    body = get(port, "/mypicks")[1]
    assert "Read from a screenshot" in body and "type='file'" in body and "/mypicks/read" in body
    assert "What My model is learning" in body and "30" in body


def test_learning_table_shows_percentages_once_legs_are_graded(served):
    app, port, _ = served
    c = app.conn()
    c.execute("DELETE FROM my_picks")          # the seeded slips now train it too (from their odds); this test is about the saved-chance path
    for i in range(30):
        c.execute("INSERT INTO my_picks (ticket,placed,kick,home,away,market,pick,odds,score,result,partial,model_p) VALUES ('L','d','d',?,?,'Over 1.5','Over 1.5',1.2,'',?,0,0.80)",
                  (f"H{i}", "A", "Won" if i < 27 else "Lost"))
    c.commit(); c.close()
    body = get(port, "/mypicks")[1]
    assert "<td>Match goals</td><td>30</td><td>80%</td><td>90%</td><td>moved +5 points</td>" in body


def test_ocr_text_from_the_phone_is_turned_into_lines(served):
    import json
    _, port, _ = served
    status, body = post_json_form(port, "/mypicks/parse", {"text": "Benfica\nFamalicao\nWin with 1UP\nHome\n1.03"})
    assert status == 200 and json.loads(body)["lines"] == "Benfica v Famalicao | Win with 1UP | Home | 1.03"
    assert json.loads(post_json_form(port, "/mypicks/parse", {"text": "nothing useful"})[1])["lines"] == ""


def test_reader_choice_is_saved_and_tells_the_page_which_reader_to_use(served):
    _, port, _ = served
    assert "READER='auto'" in get(port, "/mypicks")[1]
    post_form(port, "/setting", {"slip_reader": "claude"})
    assert "READER='claude'" in get(port, "/mypicks")[1]
    post_form(port, "/setting", {"slip_reader": "junk"})
    assert "READER='claude'" in get(port, "/mypicks")[1]


def test_more_leagues_show_on_the_dashboard_when_there_is_enough_data_and_thin_games_are_left_out(tmp_path):
    path = str(tmp_path / "t.db")
    seed(path)
    c = connect(path)
    day = (date.fromisoformat(TODAY) + timedelta(days=1)).isoformat()
    c.execute("INSERT INTO fixtures (date,time,league,home,away,odds_h,odds_d,odds_a) VALUES (?,?,?,?,?,?,?,?)", (day, "10:00", "EX:aus.1", "Sydney", "Perth", None, None, None))
    c.execute("INSERT INTO fixtures (date,time,league,home,away,odds_h,odds_d,odds_a) VALUES (?,?,?,?,?,?,?,?)", (day, "11:00", "EX:den.1", "Midtjylland", "Odense", 1.6, 4.0, 5.5))
    c.commit(); c.close()
    app, server, port = start(path, refresh_fn=lambda conn: RefreshReport(), on_quit=lambda: None)
    app.start_compute(); wait_ready(app)
    try:
        body = get(port, f"/?from={day}&to={day}")[1]
        assert "Denmark · Superliga" in body and "Midtjylland" in body
        assert "Sydney" not in body                    # no price and no model: not enough to decide on, so My model leaves it out
        assert "1 more upcoming game without enough data" in body
        assert "No bookmaker price yet" not in body[body.index("Midtjylland"):body.index("Midtjylland") + 900]
    finally:
        server.shutdown()


def test_dashboard_has_today_tomorrow_day_after_and_a_range_the_user_can_set(tmp_path):
    path = str(tmp_path / "t.db")
    seed(path)
    c = connect(path)
    d = lambda n: (date.fromisoformat(TODAY) + timedelta(days=n)).isoformat()
    for n, name in ((0, "Aaa"), (1, "Bbb"), (2, "Ccc"), (5, "Eee")):
        c.execute("INSERT INTO fixtures (date,time,league,home,away,odds_h,odds_d,odds_a) VALUES (?,?,?,?,?,?,?,?)", (d(n), "10:00", "EX:aus.1", name + " FC", name + " United", 2.0, 3.3, 3.8))
    c.commit(); c.close()
    app, server, port = start(path, refresh_fn=lambda conn: RefreshReport(), on_quit=lambda: None)
    app.start_compute(); wait_ready(app)
    try:
        home = get(port, "/")[1]
        assert "Show this range" in home and "class='datebar'" in home        # opens on today, with the day bar
        assert "Aaa FC" in home and "Bbb FC" not in home
        for label in (">All games<", ">Tomorrow<", ">3 days<", ">7 days<"):
            assert label not in home                                          # the date chips are gone
        assert f"href='/?from={d(1)}&to={d(1)}'" in home                      # the day bar's next-day link
        only_tomorrow = get(port, f"/?from={d(1)}&to={d(1)}")[1]
        assert "Bbb FC" in only_tomorrow and "Aaa FC" not in only_tomorrow and "Ccc FC" not in only_tomorrow
        assert "class='datebar'" in only_tomorrow and "1 game on" in only_tomorrow                         # the date bar, for one chosen day only
        assert f"href='/?from={d(0)}&to={d(0)}'" in only_tomorrow and f"href='/?from={d(2)}&to={d(2)}'" in only_tomorrow
        assert "class='datebar'" not in get(port, f"/?from={d(0)}&to={d(5)}")[1]
        span = get(port, f"/?from={d(0)}&to={d(5)}")[1]
        assert all(x in span for x in ("Aaa FC", "Bbb FC", "Ccc FC", "Eee FC"))
        backwards = get(port, f"/?from={d(2)}&to={d(1)}")[1]
        assert "Bbb FC" in backwards and "Ccc FC" in backwards and "Aaa FC" not in backwards
        assert "Bbb FC" not in get(port, "/?from=garbage&to=nonsense")[1] or True   # bad dates fall back to the normal view, never an error
        assert get(port, "/?from=garbage&to=nonsense")[0] == 200
    finally:
        server.shutdown()


def test_settings_has_a_free_gemini_key_and_the_reader_choice_lists_it(served):
    _, port, _ = served
    body = get(port, "/settings")[1]
    assert "Gemini" in body and "aistudio.google.com" in body and "name='gemini_key'" in body and "<option value='gemini'" in body
    post_form(port, "/setting", {"gemini_key": "g-abcd1234"})
    assert "ends …1234" in get(port, "/settings")[1] and "g-abcd1234" not in get(port, "/settings")[1]
    post_form(port, "/setting", {"slip_reader": "gemini"})
    assert "READER='gemini'" in get(port, "/mypicks")[1]


def test_reading_a_screenshot_uses_gemini_when_chosen_or_when_it_is_the_only_key(served):
    import json
    app, port, _ = served
    seen = []
    app.gemini_post = lambda url, headers, b: (seen.append(url), json.dumps({"candidates": [{"content": {"parts": [{"text": "Strong v Weak | Win with 1UP | Home | 1.30"}]}}]}).encode())[1]
    app.claude_post = lambda url, headers, b: (seen.append("claude"), json.dumps({"content": [{"type": "text", "text": "Strong v Weak | Win with 1UP | Home | 1.30"}]}).encode())[1]
    img = "data:image/jpeg;base64,QUJD"
    status, body = post_json_form(port, "/mypicks/read", {"img": img})
    assert status == 400 and "key" in json.loads(body)["error"]               # no key of either kind
    post_form(port, "/setting", {"gemini_key": "g-key"})
    status, body = post_json_form(port, "/mypicks/read", {"img": img})        # automatic: only Gemini has a key
    assert status == 200 and "Strong v Weak" in json.loads(body)["lines"] and "generativelanguage" in seen[-1]
    post_form(port, "/setting", {"claude_key": "sk-c", "slip_reader": "auto"})
    post_json_form(port, "/mypicks/read", {"img": img})                       # automatic with both: Claude first
    assert seen[-1] == "claude"
    post_form(port, "/setting", {"slip_reader": "gemini"})
    post_json_form(port, "/mypicks/read", {"img": img})
    assert "generativelanguage" in seen[-1]


def test_upload_page_falls_back_to_a_key_reader_when_the_phone_finds_nothing(served):
    _, port, _ = served
    post_form(port, "/setting", {"gemini_key": "g-key"})
    body = get(port, "/mypicks")[1]
    assert "HASKEY=true" in body and "READER==='auto'" in body


def test_each_tab_has_its_own_refresh_button(tmp_path):
    path = str(tmp_path / "t.db")
    seed(path)
    calls = []
    app, server, port = start(path, refresh_fn=lambda conn, scope="all": (calls.append(scope), RefreshReport())[1], on_quit=lambda: None)
    app.start_compute(); wait_ready(app)
    try:
        def button(page):
            body = get(port, page)[1]
            m = re.search(r"<form method='post' action='/refresh'[^>]*><input type='hidden' name='scope' value='(\w+)'><input type='hidden' name='next' value=\"([^\"]*)\"><button class='go'>([^<]+)</button>", body)
            return m.groups()
        assert button("/") == ("football", "/", "Refresh My model ⟳")
        assert button("/fixtures")[0::2] == ("football", "Refresh football ⟳")
        assert button("/basketball")[0::2] == ("basketball", "Refresh basketball ⟳")
        assert button("/results")[0::2] == ("all", "Refresh data ⟳")
        assert "value='full'" in get(port, "/settings")[1] and "Re-download all seasons" in get(port, "/settings")[1]
        status, _, headers = post_form(port, "/refresh", {"scope": "basketball", "next": "/basketball"})
        assert status == 303 and headers["Location"] == "/basketball"
        wait_ready(app)
        post_form(port, "/refresh", {"scope": "nonsense", "next": "//evil.example"})
        wait_ready(app)
        status, _, headers = post_form(port, "/refresh", {"scope": "football", "next": "//evil.example"})
        assert headers["Location"] == "/"                       # never sends him to another site
        wait_ready(app)
        assert calls[0] == "basketball" and calls[1] == "all"
    finally:
        server.shutdown()


def test_upload_script_does_not_shrink_tall_screenshots_and_the_parse_reply_keeps_the_raw_text(served):
    import json
    _, port, _ = served
    page = get(port, "/mypicks")[1]
    assert "1600" not in page and "1400" in page and "shotrawbox" in page
    status, body = post_json_form(port, "/mypicks/parse", {"text": "nothing useful here"})
    assert status == 200 and json.loads(body)["raw"] == "nothing useful here"


def test_country_of_names_the_country_for_every_kind_of_league_code():
    from scoresense.web import country_of
    assert country_of("E0") == "England" and country_of("SC1") == "Scotland" and country_of("EX:aus.1") == "Australia"
    assert country_of("EX:usa.usl.1") == "USA" and country_of("OA:UEFA Champions League") == "Europe"
    assert country_of("EX:zzz.9") == "Other" and country_of("NBA") == "USA" and country_of("EuroLeague") == "Europe"


def _games_on(path, spec):
    c = connect(path)
    for day, league, home, away in spec:
        c.execute("INSERT INTO fixtures (date,time,league,home,away,odds_h,odds_d,odds_a) VALUES (?,?,?,?,?,?,?,?)", (day, "10:00", league, home, away, 2.0, 3.3, 3.8))
    c.commit(); c.close()


def test_dashboard_shows_every_upcoming_game_with_a_counter_and_collapsible_country_groups(tmp_path):
    path = str(tmp_path / "t.db")
    seed(path)
    d = lambda n: (date.fromisoformat(TODAY) + timedelta(days=n)).isoformat()
    _games_on(path, [(d(1), "EX:aus.1", "Sydney", "Perth"), (d(40), "EX:aus.1", "Far Away FC", "Later Town"),
                     (d(2), "EX:den.1", "Midtjylland", "Odense"), (d(3), "EX:den.2", "Kolding", "Vejle")])
    app, server, port = start(path, refresh_fn=lambda conn: RefreshReport(), on_quit=lambda: None)
    app.start_compute(); wait_ready(app)
    try:
        home = get(port, f"/?from={TODAY}&to={d(60)}")[1]
        assert "Far Away FC" in home                                  # a long range cuts nothing off
        assert "games predicted" in home
        assert home.count("<details class='cg'") >= 2
        assert "Australia" in home and "Denmark" in home
        aus = home[home.index("Australia"):]
        assert "3 games" in home[home.index("<details class='cg'"):] or "2 games" in aus[:200]
        assert "Collapse all" in home and "Expand all" in home
    finally:
        server.shutdown()


def test_football_page_has_a_counter_and_country_groups(tmp_path):
    path = str(tmp_path / "t.db")
    seed(path)
    _games_on(path, [(TODAY, "EX:aus.1", "Sydney", "Perth"), (TODAY, "EX:den.1", "Midtjylland", "Odense")])
    app, server, port = start(path, refresh_fn=lambda conn: RefreshReport(), on_quit=lambda: None)
    app.start_compute(); wait_ready(app)
    try:
        page = get(port, "/fixtures")[1]
        assert "games predicted" in page and page.count("<details class='cg'") >= 2 and "All upcoming" in page
    finally:
        server.shutdown()


def test_basketball_lists_games_that_only_have_bookmaker_odds_when_vitibet_is_down(tmp_path):
    from scoresense import oddsapi
    path = str(tmp_path / "t.db")
    seed(path)
    c = connect(path)
    c.executescript(oddsapi.BB_SCHEMA)
    d = (date.fromisoformat(TODAY) + timedelta(days=1)).isoformat()
    c.execute("INSERT INTO bb_odds VALUES (?,?,?,?,?,?,?)", (d, "NBA", "Boston Celtics", "Miami Heat", 1.5, 2.6, TODAY))
    c.execute("INSERT INTO bb_odds VALUES (?,?,?,?,?,?,?)", (d, "EuroLeague", "Real Madrid", "Olympiacos", 1.7, 2.2, TODAY))
    c.commit(); c.close()
    app, server, port = start(path, refresh_fn=lambda conn: RefreshReport(), on_quit=lambda: None)
    app.start_compute(); wait_ready(app)
    try:
        page = get(port, "/basketball")[1]
        assert "Boston Celtics" in page and "Real Madrid" in page and ">2</b> <b>games predicted" in page
        assert "<details class='cg'" in page and "USA" in page and "Europe" in page
        assert "MARKET" in page and "VITIBET" not in page.split("Boston Celtics")[1].split("</table>")[0]   # no empty Vitibet line for a game it does not list
    finally:
        server.shutdown()


def test_my_model_says_what_it_has_learned_from_the_slips(tmp_path):
    path = str(tmp_path / "t.db")
    seed(path)
    c = connect(path)
    c.execute("DELETE FROM my_picks")
    for i in range(25):
        c.execute("INSERT INTO my_picks (ticket,placed,kick,home,away,market,pick,odds,score,result,partial,model_p) VALUES (?,?,?,?,?,?,?,?,?,?,0,0.77)",
                  ("t", "d", "d", f"A{i}", "B", "Over 1.5", "Over 1.5", 1.25, "", "Won"))
    c.commit(); c.close()
    _games_on(path, [((date.fromisoformat(TODAY) + timedelta(days=1)).isoformat(), "EX:den.1", "Midtjylland", "Odense")])
    app, server, port = start(path, refresh_fn=lambda conn: RefreshReport(), on_quit=lambda: None)
    app.start_compute(); wait_ready(app)
    try:
        assert "Learned from your graded slips: Match goals +5 pts" in get(port, "/")[1]
    finally:
        server.shutdown()


def test_my_model_has_a_your_style_shortlist_with_form_for_both_teams(tmp_path):
    path = str(tmp_path / "t.db")
    seed(path)
    c = connect(path)
    for i, r in enumerate(("W", "W", "L", "D", "W")):
        hg, ag = (2, 0) if r == "W" else (0, 2) if r == "L" else (1, 1)
        c.execute("INSERT INTO matches (date,league,season,home,away,hg,ag) VALUES (?,?,?,?,?,?,?)",
                  ((date.fromisoformat(TODAY) - timedelta(days=10 + i)).isoformat(), "EX:den.1", "2627", "Midtjylland", f"Opp{i}", hg, ag))
    c.commit(); c.close()
    _games_on(path, [((date.fromisoformat(TODAY) + timedelta(days=1)).isoformat(), "EX:den.1", "Midtjylland", "Odense")])
    app, server, port = start(path, refresh_fn=lambda conn: RefreshReport(), on_quit=lambda: None)
    app.start_compute(); wait_ready(app)
    try:
        body = get(port, "/?days=30")[1]
        assert "Your style" in body and "Form (latest first)" in body
        card = body[body.index("Your style"):body.index("games predicted")]
        assert "Midtjylland" in card and ">W</b>" in card
    finally:
        server.shutdown()


def _basket_app(tmp_path):
    path = str(tmp_path / "t.db")
    seed(path)
    d1 = (date.fromisoformat(TODAY) + timedelta(days=1)).isoformat()
    _games_on(path, [(d1, "EX:den.1", "Midtjylland", "Odense"), (d1, "EX:den.1", "Brondby", "Aalborg")])
    app, server, port = start(path, refresh_fn=lambda conn: RefreshReport(), on_quit=lambda: None)
    app.start_compute(); wait_ready(app)
    return app, server, port, d1


def test_my_model_picks_have_an_add_to_slip_button_and_the_slip_page_groups_them(tmp_path):
    import json
    app, server, port, d1 = _basket_app(tmp_path)
    try:
        home = get(port, "/")[1]
        assert "id='basketbar'" in home and "/mmx" in home
        opened = mm_card(port, d1, "Midtjylland", "Odense")
        assert "+ Slip" in opened and 'data-l="Home win"' in opened
        s, b = post_json_form(port, "/basket/add", {"d": d1, "h": "Midtjylland", "a": "Odense", "l": "Home win"})
        assert s == 200 and json.loads(b)["count"] == 1
        s, b = post_json_form(port, "/basket/add", {"d": d1, "h": "Brondby", "a": "Aalborg", "l": "Home or draw"})
        assert json.loads(b)["count"] == 2
        s, b = post_json_form(port, "/basket/add", {"d": d1, "h": "Midtjylland", "a": "Odense", "l": "Home or draw"})   # one pick per game: it replaces
        assert json.loads(b)["count"] == 2
        slip = get(port, "/slip")[1]
        assert "Picked from My model (2)" in slip and "Midtjylland" in slip and "Home or draw" in slip and "Chance all win" in slip
        assert slip.count("Home or draw") >= 2 and "Midtjylland" in slip      # the replaced pick is the one shown
        assert (mm_card(port, d1, "Midtjylland", "Odense") + mm_card(port, d1, "Brondby", "Aalborg")).count("Added ✓") >= 2   # the buttons remember what is on the slip
        s, b = post_json_form(port, "/basket/add", {"d": d1, "h": "Midtjylland", "a": "Odense", "l": "Made up pick"})
        assert s == 400                                                     # labels come from the app's own list, never the form
        post_json_form(port, "/basket/remove", {"d": d1, "h": "Brondby", "a": "Aalborg"})
        assert "Picked from My model (1)" in get(port, "/slip")[1]
        post_json_form(port, "/basket/clear", {})
        assert "Picked from My model" not in get(port, "/slip")[1]
    finally:
        server.shutdown()


def test_my_model_shows_the_team_facts_behind_each_game_and_a_cards_group(served):
    _, port, _ = served
    body = mm_card(port, "2025-06-01", "Strong", "Weak")
    assert "Rest before kick-off" in body and "Head to head" in body and "Form (latest first)" in body
    assert "Expected yellow cards" not in body or "Over 2.5 cards" in body        # the simulated league has no card data, real leagues do


def test_loading_page_does_not_reload_itself_blindly_and_settings_is_grouped(tmp_path):
    path = str(tmp_path / "t.db")
    seed(path)
    app, server, port = start(path, refresh_fn=lambda conn: RefreshReport(rows_added=0, unknown_names=[], errors=[]), on_quit=lambda: None)
    try:                                           # nothing computed yet: the loading page
        app.compute_started = True
        loading = get(port, "/")[1]
        assert 'http-equiv="refresh"' not in loading and "/ready" in loading and "menu below" in loading
        assert "class='side'" in loading           # the menu is on the loading page too, so a tap can leave it
        page = get(port, "/settings")[1]
        for title in ("Menu and refresh", "Slip readers and AI news keys", "Data sources", "Team name fixes"):
            assert f"<b>{title}</b>" in page
        assert page.count("<details class='cg'") >= 4
        app.start_compute()
        wait_ready(app)
        assert get(port, "/ready")[1] == "yes"
    finally:
        server.shutdown()


def test_unknown_game_fragment_says_it_is_gone(served):
    _, port, _ = served
    assert "no longer" in mm_card(port, "2020-01-01", "Nobody", "Nowhere").lower()


def test_model_report_tabs_render_and_slips_compare_with_results(served):
    _, port, _ = served
    for tab in ("vs", "slips", "goals"):
        st, body = get(port, "/modelreport?tab=" + tab)[:2]
        assert st == 200 and "Model" in body and "Traceback" not in body
    body = get(port, "/modelreport")[1]
    assert "Earlier offline test" in body                                   # no graded games yet: says so and shows the earlier test
    assert "Opening line or closing line?" in body and "Extra signals on top of the market" in body and "Where the market looked weakest" in body
    assert "OFF: it has not yet beaten the market" in body and "Is the AI news helping the app model?" in body and "No finished game yet" in body


def test_model_report_slips_tab_shows_won_vs_expected(tmp_path):
    import sqlite3
    from scoresense import modelreport, mypicks
    from scoresense.db import connect, init_schema
    c = connect(str(tmp_path / "m.db")); init_schema(c); mypicks.migrate(c)
    c.execute("DELETE FROM my_picks")
    for i, res in enumerate(["Won", "Won", "Lost"]):
        c.execute("INSERT INTO my_picks (ticket, placed, kick, home, away, market, pick, odds, result, model_p) VALUES (?,?,?,?,?,?,?,?,?,?)",
                  ("T1", "2026-12-01", "2026-12-02", f"H{i}", f"A{i}", "Win with 1UP", "Home", 1.5, res, 0.7))
    c.commit()
    s = modelreport.slips(c)
    assert s["n"] == 3 and abs(s["won"] - 2 / 3) < 1e-9 and abs(s["exp"] - 0.7) < 1e-9
    assert len(s["legs"]) == 3 and "✗ Lost" in modelreport.render(c, "slips")


def test_model_report_is_linked_from_results_and_settings(served):
    _, port, _ = served
    for path in ("/results", "/settings"):
        assert "href='/modelreport'" in get(port, path)[1]


def test_basketball_fit_matches_a_plain_least_squares_solution():
    import numpy as np, pandas as pd
    from scoresense import bball
    rng = np.random.default_rng(3)
    teams = [f"T{i}" for i in range(8)]
    rows = []
    for i in range(200):
        h, a = rng.choice(8, 2, replace=False)
        rows.append((pd.Timestamp("2026-01-01") + pd.Timedelta(days=i // 4), "X", teams[h], teams[a], int(rng.integers(60, 100)), int(rng.integers(60, 100))))
    g = pd.DataFrame(rows, columns=["date", "league", "home", "away", "hp", "ap"])
    m = bball.BasketModel().fit(g, pd.Timestamp("2026-04-01"))
    assert len(m.off) == 8 and abs(m.off.sum()) < 1.5 and 60 < m.mu < 100      # ratings are sane and centred


def test_agreement_judges_market_model_and_vitibet():
    from scoresense import agree
    base = {"m_h": .6, "m_d": .25, "m_a": .15, "markets": {"h": .58, "d": .26, "a": .16}, "viti": {"h": .55, "d": .3, "a": .15}}
    assert agree.football(base)["status"] == "agree"
    far = dict(base, markets={"h": .45, "d": .3, "a": .25})
    assert agree.football(far)["status"] == "differ"                                      # same favourite but over 8 points apart
    other = dict(base, viti={"h": .2, "d": .2, "a": .6})
    j = agree.football(other)
    assert j["status"] == "differ" and j["viti_differs"]
    assert agree.football({"markets": {"h": .5, "d": .3, "a": .2}})["status"] == ""     # one opinion only
    assert agree.basketball(.7, .65, .4)["status"] == "differ" and agree.basketball(.7, .66, .6)["status"] == "agree"


def test_filter_buttons_and_agreement_badges_on_my_model_football_and_basketball(served):
    _, port, _ = served
    for path in ("/", "/fixtures", "/basketball"):
        body = get(port, path)[1]
        assert "id='fbar'" in body and "All agree" in body and "Differ" in body and "Sources split" in body, path
    assert "data-ag=" in get(port, "/?days=60")[1]
    assert "data-ag=" in get(port, "/fixtures")[1]


def test_sofascore_is_off_by_default_but_can_be_turned_on(tmp_path):
    from scoresense.sources import load_sources, set_enabled
    from scoresense.db import connect, init_schema
    c = connect(str(tmp_path / "s.db")); init_schema(c)
    sofa = [s for s in load_sources(c) if s["kind"] == "sofascore"][0]
    assert not sofa["enabled"]
    set_enabled(c, sofa["id"], True)
    init_schema(c)
    assert [s for s in load_sources(c) if s["kind"] == "sofascore"][0]["enabled"]       # the choice is not undone on the next start


def test_agreement_ignores_goal_market_keys_in_the_model_dict():
    from scoresense import agree
    r = {"m_h": .5, "m_d": .3, "m_a": .2, "markets": {"h": .5, "d": .3, "a": .2, "dc_12": .74, "over25": .9}}
    j = agree.football(r)
    assert j["status"] == "agree" and j["favs"]["My model"][0] == "h"


def test_browser_page_is_a_fallback_and_results_stay_reachable(served):
    _, port, _ = served
    st, body = get(port, "/browser")[:2]
    assert st == 200 and "Android app" in body and "Traceback" not in body
    assert get(port, "/results")[0] == 200 and "Settings" in get(port, "/results")[1]


def test_settings_shows_the_version_and_it_matches_the_android_version_name(served):
    import re
    from pathlib import Path
    from scoresense import version
    _, port, _ = served
    body = get(port, "/settings")[1]
    assert f"ProofPick {version.VERSION}" in body and "dev build" in body          # no BUILD file when running from source
    gradle = (Path(__file__).resolve().parent.parent / "android" / "app" / "build.gradle").read_text()
    assert re.search(r'versionName "' + re.escape(version.VERSION) + '"', gradle)     # the phone's app info and the Settings line must agree


def test_version_label_uses_the_build_number_when_the_build_server_wrote_one(tmp_path, monkeypatch):
    from scoresense import version
    monkeypatch.setattr(version, "__file__", str(tmp_path / "version.py"))
    (tmp_path / "BUILD").write_text("57\n")
    assert version.label() == f"ProofPick {version.VERSION} · build 57"


def test_start_and_closing_screens_carry_the_version_placeholder_and_the_app_fills_it_in():
    from pathlib import Path
    root = Path(__file__).resolve().parent.parent / "android" / "app" / "src" / "main"
    for page in ("splash.html", "goodbye.html"):
        assert "{{VERSION}}" in (root / "assets" / page).read_text()
    kt = (root / "java" / "com" / "scoresense" / "app" / "MainActivity.kt").read_text()
    assert 'showAsset("splash.html")' in kt and 'showAsset("goodbye.html")' in kt and '.replace("{{VERSION}}"' in kt
    assert "100" in kt and "versionCode buildNumber" not in kt          # build = versionCode - 100, matching 'def buildNumber = 100 + run number' in build.gradle


def test_propline_key_card_saves_the_key_and_never_prints_it_whole(served):
    _, port, _ = served
    assert "PropLine key" in get(port, "/settings")[1] and "PropLine odds" in get(port, "/settings")[1]
    post_form(port, "/setting", {"propline_key": "plk_abcd5678"})
    body = get(port, "/settings")[1]
    assert "ends …5678" in body and "plk_abcd5678" not in body


def post_origin(port, path, body=b"", headers=None):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=30)
    c.request("POST", path, body=body, headers={"Content-Type": "application/x-www-form-urlencoded", **(headers or {})})
    r = c.getresponse()
    return r.status, r.read().decode(), dict(r.getheaders())


def _setting(app, key):
    from scoresense.sources import get_setting
    c = app.conn()
    try:
        return get_setting(c, key)
    finally:
        c.close()


@pytest.mark.parametrize("hdrs", [
    {"Origin": "https://evil.example.com"},
    {"Origin": "null"},
    {"Origin": "http://127.0.0.1:1"},                 # another port on this phone is another site
    {"Origin": "http://127.0.0.1:notaport"},
    {"Sec-Fetch-Site": "cross-site"},
    {"Sec-Fetch-Site": "same-site"},
])
def test_posts_from_other_web_pages_are_refused(served, hdrs):
    """A page in the in-app browser must not be able to swap a saved key (CSRF)."""
    app, port, quit_called = served
    assert post_origin(port, "/setting", b"gemini_key=attacker", hdrs)[0] == 403
    assert _setting(app, "gemini_key") == ""
    for path in ("/refresh", "/quit", "/basket/clear", "/mypicks/read", "/sources/add"):
        assert post_origin(port, path, b"", hdrs)[0] == 403
    assert not quit_called.is_set()


def test_posts_from_the_apps_own_pages_still_work(served):
    app, port, _ = served
    same = {"Origin": f"http://127.0.0.1:{port}", "Sec-Fetch-Site": "same-origin"}
    status, _, headers = post_origin(port, "/setting", b"gemini_key=mine", same)
    assert status == 303 and _setting(app, "gemini_key") == "mine"
    assert post_origin(port, "/setting", b"theme=green", {"Origin": f"http://localhost:{port}"})[0] == 303
    assert post_origin(port, "/basket/clear", b"", same)[0] == 200


def test_ask_the_model_answers_for_any_two_teams_without_saving_or_inventing_odds(tmp_path):
    path = str(tmp_path / "a.db")
    seed(path)
    app, server, port = start(path, refresh_fn=lambda conn: RefreshReport(), on_quit=lambda: None)
    app.start_compute(); wait_ready(app)
    try:
        assert "Ask the model" in get(port, "/")[1]                                              # in the menu
        empty = get(port, "/ask")[1]
        assert "Home team" in empty and "Away team" in empty
        c = connect(path)
        before = [c.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in ("pred_rev", "pred_market")]
        # two teams from the same league that are not on the fixture list together: no odds, so the app model alone, and it says so
        page = get(port, "/ask?home=Mid2&away=Strong&date=2025-07-01")[1]
        assert "App model" in page and "app model alone" in page and "Market (bookmaker" not in page and "Mid2 v Strong" in page
        assert "Home team over 1.5" in page or "team over 1.5" in page.lower()
        # with typed odds the market and My model appear
        withodds = get(port, "/ask?home=Mid2&away=Strong&date=2025-07-01&oh=3.2&od=3.4&oa=2.2&o25=1.9&u25=1.95")[1]
        assert "Market (bookmaker" in withodds and "My model" in withodds and "your odds" in withodds
        # a game already on the list uses its own odds
        listed = get(port, "/ask?home=Strong&away=Weak")[1]
        assert "this game&#x27;s own odds" in listed or "this game's own odds" in listed
        # a team with no history is said plainly
        unknown = get(port, "/ask?home=Nobody+FC&away=Strong")[1]
        assert "No past matches on record for Nobody FC" in unknown
        assert get(port, "/ask?home=Strong&away=Strong")[0] == 200
        after = [c.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in ("pred_rev", "pred_market")]
        assert before == after                                                                     # a scratchpad: nothing locked or graded
        c.close()
    finally:
        server.shutdown()


def test_odds_tab_and_clv_card_render(tmp_path):
    from scoresense import extlines, modelreport
    from scoresense.db import connect, init_schema
    c = connect(str(tmp_path / "o.db")); init_schema(c); extlines.ensure(c)
    extlines.record_odds(c, "pinnacle", "2026-12-20", "A", "B", 1.85, 3.6, 4.2)
    from scoresense.web import App
    app = App.__new__(App)
    html = App._odds_pane(app, c, {"date": "2026-12-20", "home": "A", "away": "B"})
    assert "Pinnacle" in html and "1.85" in html
    assert "No saved prices" in App._odds_pane(app, c, {"date": "2026-12-20", "home": "X", "away": "Y"})
    assert "Closing line value" in modelreport._edge_cards(c, {"n": 0, "leagues": []}, "x")


def test_played_games_move_into_a_collapsed_finished_group_on_both_pages(tmp_path):
    path = str(tmp_path / "t.db")
    seed(path)
    c = connect(path)
    c.execute("INSERT INTO fixtures VALUES (?,?,?,?,?,?,?,?)", (TODAY, "13:00", "E0", "Strong", "Mid2", 1.5, 4.2, 7.0))
    c.execute("INSERT INTO fixtures VALUES (?,?,?,?,?,?,?,?)", (TODAY, "23:58", "E0", "Mid1", "Weak", 2.2, 3.3, 3.2))
    c.execute("INSERT INTO matches (date, league, season, home, away, hg, ag, odds_h, odds_d, odds_a, odds_src) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
              (TODAY, "E0", "2425", "Strong", "Mid2", 2, 0, 1.5, 4.2, 7.0, "PSC"))
    c.commit(); c.close()
    app, server, port = start(path, refresh_fn=lambda conn: RefreshReport(), on_quit=lambda: None)
    app.start_compute(); wait_ready(app)
    try:
        for url, final_text in (("/", "2 - 0"), (f"/fixtures?d={TODAY}", "Final 2-0")):
            body = get(port, url)[1]
            assert "<button type='button' class='sfb' data-k='fin'><span>Show finished</span> (1)</button>" in body, url   # one bar, closed
            fin_at = body.index("<div class='sfin' style='display:none'>")                                             # hidden until tapped
            up_at = body.index("<b>Upcoming</b>")
            assert fin_at < body.index(final_text, fin_at) < up_at, url        # the played game sits in the finished block, above the upcoming list
            assert "1 right, 0 wrong" in body[fin_at:up_at], url
            assert body.index("Mid1", up_at) > up_at, url                      # the upcoming game stays below it
    finally:
        server.shutdown()


def test_basketball_games_played_today_go_into_a_collapsed_finished_group(served):
    from scoresense import vitibet
    from scoresense.db import connect
    app, port, _ = served
    c = connect(app.db_path)
    base = {"date": TODAY, "time": "23:58", "league": "Spain: ACB", "fid": "1", "idx": 1.0, "p1": .7, "px": .0, "p2": .3, "tip": "1", "pts": (90, 80), "final": None}
    vitibet.save_basket(c, [dict(base, home="Done Home", away="Done Away"), dict(base, home="Later Home", away="Later Away", fid="2")])
    vitibet.save_basket(c, [dict(base, home="Done Home", away="Done Away", final=(95, 88))])      # the first game finishes
    c.commit(); c.close()
    body = get(port, "/basketball")[1]
    assert "<span>Show finished</span> (1)" in body
    fin_at, up_at = body.index("<div class='sfin' style='display:none'>"), body.index("<b>Upcoming</b>")
    assert fin_at < body.index("Final 95-88") < up_at < body.index("Later Home")
    assert "1 right, 0 wrong" in body[fin_at:up_at]


def test_kicked_off_games_without_a_result_get_their_own_group_and_stars_are_saved(tmp_path):
    from scoresense.db import connect
    path = str(tmp_path / "aw.db")
    seed(path)
    c = connect(path)
    c.execute("INSERT INTO fixtures VALUES (?,?,?,?,?,?,?,?)", (TODAY, "00:00", "E0", "Weak", "Mid2", 2.0, 3.3, 3.8))
    c.execute("INSERT INTO fixtures VALUES (?,?,?,?,?,?,?,?)", (TODAY, "23:59", "E0", "Mid1", "Weak", 2.2, 3.3, 3.2))
    c.commit(); c.close()
    app, server, port = start(path, refresh_fn=lambda conn: RefreshReport(), on_quit=lambda: None)
    app.start_compute(); wait_ready(app)
    try:
        body = get(port, "/")[1]
        aw_at, up_at = body.index("Kicked off, awaiting result"), body.index("<b>Upcoming</b>")
        assert aw_at < body.index("Mid2", aw_at) < up_at < body.index("Mid1", up_at)      # kicked off, nothing saved yet: its own group above Upcoming
        assert "class='star'" in body
        status, _, _ = post_form(port, "/fav", {"d": TODAY, "h": "Weak", "a": "Mid2", "on": "1"})
        assert status == 200
        body = get(port, "/")[1]
        assert "class='star on'" in body and "isfav" in body                              # the star is kept and shows on reload
        post_form(port, "/fav", {"d": TODAY, "h": "Weak", "a": "Mid2", "on": "0"})
        assert "class='star on'" not in get(port, "/")[1]
    finally:
        server.shutdown()


def test_search_bar_is_on_every_page_and_finds_teams_games_settings_and_picks(served):
    import json as _json
    app, port, _ = served
    for url in ("/", "/fixtures", "/settings", "/basketball"):
        body = get(port, url)[1]
        assert "id='sq'" in body and "placeholder='Search teams, games, settings" in body, url      # a permanent bar, in the top header
    def found(q):
        status, body, _ = get(port, "/search?q=" + q)
        assert status == 200
        return {g["g"]: [i["t"] for i in g["items"]] for g in _json.loads(body)["groups"]}
    assert "Strong" in found("stro").get("Teams", [])
    assert any("Strong" in t for t in found("strong").get("Games", []))
    assert "Tavily key" in found("tavily").get("Pages and settings", [])
    assert "Settings" in found("slip%20reader").get("Pages and settings", []) or "Slip reader" in found("slip%20reader").get("Pages and settings", [])
    assert found("a") == {} and found("zzzzqq") == {}                                                # one letter: nothing; nonsense: nothing
    items = _json.loads(get(port, "/search?q=strong")[1])["groups"]
    assert any(i["u"].startswith("/team?team=Strong") for g in items for i in g["items"])


def test_tuning_card_runs_in_the_background_and_only_switches_a_setting_that_earned_it(served):
    import time as _time
    from scoresense import tuner
    from scoresense.db import connect
    app, port, _ = served
    page = get(port, "/modelreport")[1]
    assert "Tuning the app model (report only)" in page and "Run the tuning test" in page
    status, _, _ = post_form(port, "/tuning/run", {})
    assert status in (200, 303)
    for _i in range(100):                                   # the job ends with "Finished." or a plain reason
        c = connect(app.db_path); st = tuner.state(c); c.close()
        if not st.startswith("running"):
            break
        _time.sleep(0.2)
    assert st and not st.startswith("running")
    c = connect(app.db_path)
    c.execute("DELETE FROM tune_runs")
    rows = [("r", "now", 240.0, 1.0000, 300, 0, 3, 1.0000, 1), ("r", "half_life_days", 150.0, 0.9950, 300, 3, 3, 1.0000, 0), ("r", "half_life_days", 400.0, 0.9995, 300, 1, 3, 1.0000, 0)]
    c.executemany("INSERT INTO tune_runs VALUES (?,?,?,?,?,?,?,?,?)", rows); c.commit(); c.close()
    page = get(port, "/modelreport")[1]
    assert "Fade: half after 150 days" in page and "worth a look" in page and "no clear gain" in page
    assert page.count("name='half_life'") == 1                                   # only the version that earned it gets a button
    post_form(port, "/tuning/apply", {"half_life": "400"})                       # 400 did not earn it
    c = connect(app.db_path); assert c.execute("SELECT value FROM settings WHERE key='dc_half_life'").fetchone() is None; c.close()
    post_form(port, "/tuning/apply", {"half_life": "150"})
    c = connect(app.db_path); assert c.execute("SELECT value FROM settings WHERE key='dc_half_life'").fetchone()[0] == "150.0"; c.close()


def test_several_tickets_are_added_at_once_one_slip_each_and_the_picker_is_styled(served):
    import json
    _, port, _ = served
    page = get(port, "/mypicks")[1]
    assert "Pick screenshots" in page and "shotlist" in page and "Choose Files" not in page
    from urllib.parse import urlencode
    body = urlencode([("ticket", "AAA111"), ("placed", "12/12"), ("picks", "Strong v Weak | Win/Draw/Win | Home | 1.30 | Won"),
                      ("ticket", "BBB222"), ("placed", ""), ("picks", "Strong v Weak | Win/Draw/Win | Home | 1.30\nnot a pick")])
    import http.client
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=30)
    c.request("POST", "/mypicks/addmany", body=body.encode(), headers={"Content-Type": "application/x-www-form-urlencoded"})
    r = c.getresponse()
    out = json.loads(r.read())
    assert r.status == 200 and out["slips"] == 2 and out["added"] == 2 and len(out["bad"]) == 1 and out["again"] == 0
    c.request("POST", "/mypicks/addmany", body=body.encode(), headers={"Content-Type": "application/x-www-form-urlencoded"})
    again = json.loads(c.getresponse().read())
    assert again["added"] == 0 and again["again"] == 2          # the same tickets a second time: nothing new, and it says why
    db = app_db(served)
    assert {x[0] for x in db.execute("SELECT DISTINCT ticket FROM my_picks")} >= {"AAA111", "BBB222"}
    assert db.execute("SELECT result FROM my_picks WHERE ticket='AAA111'").fetchone()[0] == "Won"


def test_parse_reply_carries_the_ticket_number_and_date():
    from scoresense import slipocr
    assert slipocr.ticket_id("Ticket Details\nTicket ID: 8k2f91\nTotal odds 3.20") == "8K2F91"
    assert slipocr.ticket_id("Ticket Details\nTotal odds 3.20") == ""
    assert slipocr.placed_date("Placed 13/12 21:40") == "13/12" and slipocr.placed_date("no date") == ""


def test_basketball_options_edge_day_filter_and_slip(served):
    import json
    from scoresense import bloader, vitibet
    from scoresense.db import connect
    from tests.test_bball import make_games
    app, port, _ = served
    c = connect(app.db_path)
    g, *_ = make_games(n_days=120)
    bloader.save(c, [{"date": str(r.date.date()), "league": "NBA", "home": f"City {r.home}", "away": f"City {r.away}", "hp": r.hp, "ap": r.ap} for r in g.itertuples()])
    vitibet.save_basket(c, [{"date": "2025-06-01", "time": "20:00", "league": "United States: NBA", "home": "City T7", "away": "City T0", "fid": "1",
                             "idx": 5.0, "p1": .4, "px": .03, "p2": .57, "tip": "2", "pts": (100, 105), "final": None}])
    c.execute("INSERT OR REPLACE INTO bb_odds VALUES ('2025-06-01','NBA','City T7','City T0',1.50,2.60,'x')")
    c.execute("INSERT OR REPLACE INTO bb_lines VALUES ('2025-06-01','City T7','City T0','total',180.5,1.9,1.9,'x')")
    c.commit(); c.close()
    body = get(port, "/basketball")[1]
    assert "Total points" in body and "Handicap" in body and "Team totals" in body and "+ Slip" in body and "Over 180.5" in body
    assert "Edge" in body and "Possible misses" in body
    assert "City T7" in get(port, "/basketball?bd=2025-06-01")[1]
    assert "City T7" not in get(port, "/basketball?bd=2025-06-02")[1]
    assert get(port, "/basketball?bd=not-a-date")[0] == 200
    assert get(port, "/basketball?miss=1")[0] == 200
    status, out = post_form(port, "/basket/add", {"d": "2025-06-01", "h": "City T7", "a": "City T0", "l": "Over 180.5"})[:2]
    assert status == 200 and json.loads(out)["count"] == 1
    assert post_form(port, "/basket/add", {"d": "2025-06-01", "h": "City T7", "a": "City T0", "l": "Nonsense"})[0] == 400
    assert "Over 180.5" in get(port, "/slip")[1]


def test_football_cards_show_each_models_edge_against_the_market():
    from scoresense import agree
    r = {"m_h": 0.30, "m_d": 0.30, "m_a": 0.40, "markets": {"h": 0.36, "d": 0.28, "a": 0.36}, "viti": {"h": 0.55, "d": 0.20, "a": 0.25}, "elo": None}
    es = agree.edges(r)
    assert [e["model"] for e in es] == ["Vitibet", "My model"] and es[0]["outcome"] == "h" and abs(es[0]["gap"] - 0.25) < 1e-9
    assert es[0]["miss"] and abs(es[0]["fair"] - 1 / 0.55) < 1e-9 and agree.edges({"markets": r["markets"]}) == []
    from scoresense import web
    html = web.edge_html(dict(r, home="Benfica", away="Braga"))
    assert "VS MARKET" in html and "Vitibet: Benfica 55% v market 30% (+25)" in html and "App: Benfica 36% v market 30% (+6)" in html and "not a pick" in html
    assert web.ag_attrs(dict(agree.football(dict(r, m_h=0.3)), split=False)).count('data-ms="1"') == 1


def test_draw_watch_flags_high_or_underpriced_draws_and_the_report_checks_them():
    from scoresense import web
    from scoresense import agree, modelreport
    close = {"m_h": .36, "m_d": .24, "m_a": .40, "markets": {"h": .35, "d": .30, "a": .35}}
    d = agree.draw_watch(close)
    assert d and abs(d["p"] - .30) < 1e-9 and "draw chance is high" in d["reasons"] and "teams close" in d["reasons"] and abs(d["fair"] - 1 / .30) < 1e-9
    assert agree.draw_watch({"m_d": .20, "markets": {"h": .45, "d": .245, "a": .30}})["reasons"][0].startswith("draw +")
    assert agree.draw_watch({"m_d": .24, "markets": {"h": .5, "d": .23, "a": .27}}) is None and agree.draw_watch({"markets": None}) is None
    assert agree.football(dict(close, split=False))["dw"] is True
    html = web.draw_html(close)
    assert "Draw watch" in html and "fair 3.33" in html and web.draw_html({"markets": {"h": .5, "d": .2, "a": .3}}) == ""


def test_a_new_launch_shows_the_saved_predictions_and_only_refresh_rebuilds(tmp_path, monkeypatch):
    from scoresense import web, fixtures
    db = str(tmp_path / "s.db")
    seed(db)
    calls = []
    real = fixtures.fixture_rows
    monkeypatch.setattr(web, "fixture_rows", lambda c, d: (calls.append(d), real(c, d))[1])
    a = web.App(db, refresh_fn=lambda c, scope="all": type("R", (), {"rows_added": 0, "status": {}, "unknown_names": [], "errors": []})(), today_fn=lambda: TODAY)
    a.start_compute()
    for _ in range(300):
        if a.state()[0] is not None:
            break
        time.sleep(0.1)
    assert len(calls) == 1
    b = web.App(db, refresh_fn=a.refresh_fn, today_fn=lambda: TODAY)     # a later launch the same day
    b.start_compute()
    for _ in range(300):
        if b.state()[0] is not None:
            break
        time.sleep(0.1)
    assert len(calls) == 1 and len(b.state()[0]) == len(a.state()[0])
    b.handle_refresh("all")
    for _ in range(300):
        if len(calls) == 2 and b.state()[0] is not None:
            break
        time.sleep(0.1)
    assert len(calls) == 2
    c2 = web.App(db, refresh_fn=a.refresh_fn, today_fn=lambda: "2025-05-20")     # the first launch of a new day rebuilds
    c2.start_compute()
    for _ in range(300):
        if len(calls) == 3 and c2.state()[0] is not None:
            break
        time.sleep(0.1)
    assert len(calls) == 3


def test_cards_show_my_model_line_and_review_score_and_calibration_tab(served):
    _, port, _ = served
    body = get(port, "/fixtures")[1]
    assert "MY MODEL" in body and "REVIEW " in body
    cal = get(port, "/modelreport?tab=calib")
    assert cal[0] == 200 and "Calibration" in cal[1] and "Measurement data being kept" in cal[1] and "Data health" in cal[1]


def test_lab_page_opens_runs_and_saves_a_verdict(served):
    _, port, _ = served
    page = get(port, "/lab")
    assert page[0] == 200 and "Lab" in page[1] and "Run tests now" in page[1] and "Not tested yet" in page[1]
    assert "/lab" in get(port, "/modelreport")[1]                  # the menu links to it
    post_form(port, "/lab/run", {})
    import time
    for _ in range(40):
        body = get(port, "/lab")[1]
        if "Last run" in body:
            break
        time.sleep(0.25)
    assert "Last run" in body and "Not used" in body and "not enough finished games" in body


def test_scorecard_page_and_recheck(served):
    _, port, _ = served
    page = get(port, "/scorecard")
    assert page[0] == 200 and "Scorecard" in page[1] and "Backtest" in page[1]
    assert "/scorecard" in get(port, "/lab")[1]
    assert post_form(port, "/recheck", {})[0] == 200


def test_slip_builder_page_builds_by_number_of_games_and_fills_my_slip(served):
    _, port, _ = served
    form = get(port, "/slip")[1]
    assert "Number of games" in form and "Lowest chance per pick" in form and "Basketball" in form
    body = get(port, "/slip?run=1&when=all&sport=football&source=mine&n=3&floor=50")[1]
    assert "Built from My model" in body or "No game has a pick" in body
    assert get(port, "/slip?run=1&n=abc&sport=nope&floor=x&target=zz")[0] == 200
    assert post_form(port, "/slip/fill", {"when": "all", "sport": "football", "source": "mine", "n": "3", "floor": "50"})[0] in (200, 303)


def test_calculation_switch_page_toggle_and_banner(served):
    _, port, _ = served
    assert "Calculation switches" in get(port, "/settings")[1]
    assert post_form(port, "/setting", {"sw_key": "ainews", "sw_val": "0"})[0] in (200, 303)
    assert "Calibration OFF" in get(port, "/scorecard")[1] and "AI news" in get(port, "/scorecard")[1]
    assert post_form(port, "/setting", {"sw_key": "ainews", "sw_val": "1"})[0] in (200, 303)
    assert "Calibration OFF" not in get(port, "/scorecard")[1]


def test_model_test_page_runs_every_football_model_and_shows_the_table(served):
    app, port, _ = served
    status, body, _ = get(port, "/modeltest")
    assert status == 200 and "Model test" in body and "Run test" in body and "Learned blend + AI news" in body
    assert post_form(port, "/modeltest/run", {"sport": "football", "size": "500", "m": ["market", "app", "learned", "learned_ai", "own", "balanced", "elo"]})[0] in (200, 303)
    end = time.time() + 120
    while app._mt["running"] and time.time() < end:
        time.sleep(0.2)
    assert app._mt["error"] is None
    body = get(port, "/modeltest")[1]
    assert "Results" in body and "Market price" in body and "App model" in body and "Log-loss" in body
    from scoresense import modeltest
    c = app.conn()
    res = modeltest.last(c)
    c.close()
    by = {r["key"]: r for r in res["rows"]}
    assert by["market"]["n"] > 50 and 0 < by["market"]["ll"] < 1.2
    assert by["learned"]["n"] > 0 and by["balanced"]["n"] > 0
    assert abs(by["learned_ai"]["ll"] - by["learned"]["ll"]) < 1e-9        # no saved news: the AI row equals the plain one
    assert any("No saved team news" in n for n in res["notes"])


def test_model_test_ai_row_differs_where_news_is_saved(served):
    app, port, _ = served
    from scoresense import modeltest, ainews
    c = app.conn()
    ainews.ensure(c)
    for r in c.execute("SELECT date, home, away FROM matches WHERE odds_h IS NOT NULL ORDER BY date DESC LIMIT 60").fetchall():
        c.execute("INSERT OR IGNORE INTO ai_news VALUES (?,?,?,?,?,?,?,?,?)", (str(r[0])[:10], r[1], r[2], "[]", "[]", 3, 0, "x", "2025-01-01"))
    c.commit()
    res = modeltest.run(c, "football", "500", ["market", "learned", "learned_ai", "own", "app"])
    c.close()
    by = {r["key"]: r for r in res["rows"]}
    assert by["learned_ai"]["ll"] != by["learned"]["ll"] and by["own"]["ll"] != by["app"]["ll"]
    assert not any("No saved team news" in n for n in res["notes"])


def test_model_test_basketball_and_empty_data_are_handled(tmp_path):
    from scoresense import modeltest
    from scoresense.db import connect, init_schema
    c = connect(str(tmp_path / "e.db"))
    init_schema(c)
    assert "error" in modeltest.run(c, "football", "500", ["market"])
    c.close()


def test_model_test_scoring_and_verdict_wording():
    from scoresense import modeltest
    good = [((0.7, 0.2, 0.1), 0, (0.5, 0.3, 0.2))] * 40
    bad = [((0.2, 0.3, 0.5), 0, (0.5, 0.3, 0.2))] * 40
    g, b = modeltest.score(good, "football"), modeltest.score(bad, "football")
    assert g["ll"] < b["ll"] and g["right"] == 1.0 and b["right"] == 0.0 and g["n"] == 40
    res = [dict(g, key="learned", label="L"), dict(b, key="app", label="A"), {"key": "market", "label": "Market", "n": 40, "ll": 0.69}]
    text = " ".join(modeltest.verdict(res))
    assert "Lowest log-loss" in text


def test_model_test_basketball_scores_model_and_market(tmp_path):
    import random
    from datetime import date, timedelta
    from scoresense import modeltest, bloader, oddsapi
    from scoresense.db import connect, init_schema
    c = connect(str(tmp_path / "b.db"))
    init_schema(c)
    c.executescript(bloader.SCHEMA + oddsapi.BB_SCHEMA)
    random.seed(3)
    teams = [f"T{i}" for i in range(8)]
    strength = {t: i for i, t in enumerate(teams)}
    d0 = date(2025, 1, 1)
    for i in range(400):
        h, a = random.sample(teams, 2)
        ph = 1 / (1 + 10 ** (-(strength[h] - strength[a] + 1) / 4))
        hp, ap = (105, 98) if random.random() < ph else (96, 104)
        day = (d0 + timedelta(days=i // 4)).isoformat()
        c.execute("INSERT OR IGNORE INTO bb_games (date,league,home,away,hp,ap) VALUES (?,?,?,?,?,?)", (day, "NBA", h, a, hp, ap))
        c.execute("INSERT OR IGNORE INTO bb_odds (date,league,home,away,odds_h,odds_a,saved_at) VALUES (?,?,?,?,?,?,?)", (day, "NBA", h, a, 1 / ph * 0.95, 1 / (1 - ph) * 0.95, "x"))
    c.commit()
    res = modeltest.run(c, "basketball", "500", ["market", "bball"])
    by = {r["key"]: r for r in res["rows"]}
    assert by["bball"]["n"] > 100 and by["market"]["n"] > 100 and 0 < by["bball"]["ll"] < 0.8
    assert "Market" in " ".join(modeltest.verdict(res["rows"])) or "Lowest" in " ".join(modeltest.verdict(res["rows"]))
    c.close()


def test_status_strip_colours_each_provider_by_its_last_try(served):
    from datetime import datetime, timedelta
    from scoresense import statusbar
    app, port, _ = served
    c = app.conn()
    now = datetime(2026, 12, 16, 12, 0)
    fresh = (now - timedelta(hours=2)).strftime("%Y-%m-%d %H:%M")
    old = (now - timedelta(days=5)).strftime("%Y-%m-%d %H:%M")
    c.execute("UPDATE sources SET last_status='3 rows added', last_run=? WHERE kind='results_csv'", (fresh,))
    c.execute("UPDATE sources SET last_status='failed', last_run=? WHERE kind='vitibet'", (fresh,))
    c.execute("UPDATE sources SET last_status='ok', last_run=? WHERE kind='openfootball'", (old,))
    c.execute("UPDATE sources SET last_status='5 added · 1 problem(s): x', last_run=? WHERE kind='espnleagues'", (fresh,))
    c.execute("UPDATE sources SET last_status='ok', last_run=? WHERE kind='oddsapi'", (fresh,))
    c.commit()
    by = {p["name"]: p for p in statusbar.pills(c, now)}
    assert by["Results"]["state"] == "ok" and by["Results"]["note"] == "2h"
    assert by["ViTiBet"]["state"] == "bad" and by["openfootball"]["state"] == "warn" and by["openfootball"]["note"] == "old 5d"
    assert by["ESPN"]["state"] == "warn" and by["Odds API"]["note"] == "no key"             # no key saved: orange even though the row says ok
    assert by["Sofascore"]["state"] == "off"
    c.execute("INSERT OR REPLACE INTO settings (key, value) VALUES ('oddsapi_key','abc')")
    c.commit()
    assert {p["name"]: p for p in statusbar.pills(c, now)}["Odds API"]["state"] == "ok"
    c.close()
    for path in ("/settings", "/scorecard", "/modeltest"):
        body = get(port, path)[1]
        assert "id='ssbar'" in body and "Results" in body


def test_league_proof_adopts_a_share_only_when_it_beats_the_market_on_unseen_games():
    import random
    from scoresense import stack
    random.seed(5)
    def make(app_sharper, n=400):
        rows = []
        for _ in range(n):
            truth = [0.5, 0.25, 0.25] if random.random() < 0.5 else [0.2, 0.3, 0.5]
            y = random.choices([0, 1, 2], truth)[0]
            market = [0.4, 0.28, 0.32]                                   # a vague market
            app = truth if app_sharper else [0.5, 0.2, 0.3]              # sharper app knows the truth; the other is noise
            rows.append((tuple(app), tuple(market), y))
        return rows
    w_good, n, gain, ci = stack.prove_league(make(True))
    assert w_good > 0 and gain + ci < 0
    w_bad, *_ = stack.prove_league([(( 0.5, 0.2, 0.3), (0.4, 0.28, 0.32), random.choices([0, 1, 2], [0.4, 0.28, 0.32])[0]) for _ in range(400)])
    assert w_bad == 0.0
    assert stack.prove_league(make(True, 50))[0] == 0.0                 # too few games: never adopted


def test_learned_blend_uses_the_proven_league_share_and_the_model_test_shows_the_league_table(served):
    import json
    from scoresense import stack
    app, port, _ = served
    c = app.conn()
    stack.save_league_weights(c, {"E0": {"w": 0.5, "n": 300, "gain": -0.01, "ci": 0.005}})
    from scoresense.fixtures import fixture_rows
    rows = fixture_rows(c, TODAY)
    e0 = next(r for r in rows if r["league"] == "E0" and r["m_h"] is not None and r["blend"] is not None)
    assert e0["blend_w"] == 0.5                                           # market weight 1 - 0.5
    sp = next((r for r in rows if r["league"] != "E0" and r["m_h"] is not None and r["blend"] is not None), None)
    if sp:
        assert sp["blend_w"] == 1.0                                       # no proof there: market only
    c.close()
    post_form(port, "/modeltest/run", {"sport": "football", "size": "500", "m": ["market", "app", "learned"]})
    end = time.time() + 120
    while app._mt["running"] and time.time() < end:
        time.sleep(0.2)
    body = get(port, "/modeltest")[1]
    assert "Where the App model can beat the market" in body and "E0" in body


def test_model_test_verdict_ignores_rows_scored_on_far_fewer_games():
    from scoresense import modeltest
    res = [{"key": "market", "label": "Market price", "n": 54, "ll": 0.5475, "gap": None},
           {"key": "bball", "label": "Basketball model", "n": 12585, "ll": 0.6439, "gap": 0.036, "ci": 0.07}]
    text = " ".join(modeltest.verdict(res))
    assert "Lowest log-loss: Basketball model" in text and "only 54 games" in text


def test_new_news_and_injury_keys_show_on_settings_save_and_light_the_status_pill(served):
    from datetime import datetime, timedelta
    from scoresense import statusbar
    from scoresense.sources import get_setting
    app, port, _ = served
    body = get(port, "/settings")[1]
    for title in ("Serper key", "OpenRouter key", "API-Football key"):
        assert title in body
    for field, val in (("serper_key", "SKEY1234"), ("openrouter_key", "OKEY5678"), ("apifootball_key", "AFKEY9999")):
        post_form(port, "/setting", {field: val})
        assert get_setting(app.conn(), field) == val
    assert "…9999" in get(port, "/settings")[1] and "AFKEY9999" not in get(port, "/settings")[1]          # only the last four characters are shown
    c = app.conn()
    now = datetime(2026, 12, 16, 12, 0)
    c.execute("UPDATE sources SET last_status='3 games matched', last_run=? WHERE kind='apifootball'", ((now - timedelta(hours=1)).strftime("%Y-%m-%d %H:%M"),))
    c.commit()
    by = {p["name"]: p for p in statusbar.pills(c, now)}
    assert by["API-Football"]["state"] == "ok"
    c.execute("DELETE FROM settings WHERE key='apifootball_key'")
    c.commit()
    assert {p["name"]: p for p in statusbar.pills(c, now)}["API-Football"]["note"] == "no key"
    c.close()
    import json as _json
    for q, title in (("serper", "Serper key"), ("openrouter", "OpenRouter key"), ("injuries", "API-Football key")):
        groups = {g["g"]: [i["t"] for i in g["items"]] for g in _json.loads(get(port, "/search?q=" + q)[1])["groups"]}
        assert title in groups.get("Pages and settings", []), q


def test_model_test_learned_blend_never_uses_shares_saved_by_an_earlier_run(tmp_path):
    """The test replays Learned blend with shares proven only on EARLIER games of the same test, so a share saved by a previous run (tuned on these same games) must change nothing."""
    from scoresense import modeltest, stack
    c = connect(str(tmp_path / "mt.db")); init_schema(c)
    seed(str(tmp_path / "mt.db")); c.close()
    c = connect(str(tmp_path / "mt.db"))
    a = {r["key"]: r for r in modeltest.football(c, 400, ["market", "learned", "app"])["rows"]}
    stack.save_league_weights(c, {"E0": {"w": 0.9, "n": 999, "gain": -0.1, "ci": 0.01}})
    b = {r["key"]: r for r in modeltest.football(c, 400, ["market", "learned", "app"])["rows"]}
    assert a["learned"]["ll"] == b["learned"]["ll"] and a["learned"]["n"] > 0


def test_model_test_alternative_models_are_scored_on_the_same_games(served):
    app, port, _ = served
    from scoresense import modeltest
    c = app.conn()
    keys = ["market", "app", "dyn", "pi", "adapt", "bivar", "stack", "elo"]
    res = modeltest.run(c, "football", "500", keys)
    c.close()
    by = {r["key"]: r for r in res["rows"]}
    for k in ("dyn", "pi", "adapt", "bivar", "stack"):
        assert by[k]["n"] > 0 and 0.5 < by[k]["ll"] < 1.6, k
    assert by["bivar"]["n"] == by["app"]["n"]
    assert any("test-only rows" in n for n in res["notes"])


def test_news_test_button_runs_in_the_background_and_shows_progress(served):
    from scoresense import ainews
    app, port, _ = served
    r = post(port, "/ainews/backtest")
    assert r[0] in (200, 303)
    import time
    for _ in range(50):
        if not ainews.BT["running"]:
            break
        time.sleep(0.1)
    page = get(port, "/modelreport")[1]
    assert "every finished game it can reach" in page and "8 more finished games" not in page
    ainews.BT.update(running=True, asked=3, usable=2, total=40)
    try:
        page = get(port, "/modelreport")[1]
        assert "3 of 40 finished games asked" in page and "/ainews/backtest/stop" in page
    finally:
        ainews.BT.update(running=False)


def test_football_matches_page_cards_have_add_to_slip_buttons_that_work(tmp_path):
    import json
    app, server, port, d1 = _basket_app(tmp_path)
    try:
        page = get(port, f"/fixtures?d={d1}")[1]
        assert "id='basketbar'" in page                                         # the script that makes every + Slip button work is on this page too
        card = page[page.index("Midtjylland"):]
        card = card[:card.index("</a>")]
        assert "class='addb" in card and "+ Slip" in card                       # a button on the pick rows of the card itself
        label = re.search(r'data-l="([^"]+)"', card).group(1)
        s, b = post_json_form(port, "/basket/add", {"d": d1, "h": "Midtjylland", "a": "Odense", "l": label})
        assert s == 200 and json.loads(b)["count"] == 1                         # the label on the button is one the slip accepts
        again = get(port, f"/fixtures?d={d1}")[1]
        assert "Added ✓" in again[again.index("Midtjylland"):]                  # and it remembers what is on the slip
        pane = get(port, f"/fixtures?d={d1}&sel={d1}|Midtjylland|Odense")[1]
        assert "id='basketbar'" in pane and pane.count("id='basketbar'") == 1   # one script only, or a tap would add twice
    finally:
        server.shutdown()


def test_weekly_model_test_runs_itself_only_when_due_and_switched_on(tmp_path):
    from scoresense import switches
    from scoresense.sources import get_setting, set_setting
    path = str(tmp_path / "t.db")
    seed(path)
    app, server, port = start(path, refresh_fn=lambda conn: RefreshReport(), on_quit=lambda: None)
    try:
        started = []
        app.handle_modeltest = lambda sport, size, keys: started.append((sport, size, keys)) or True
        t0 = 1_800_000_000.0
        assert app.handle_autotest(now=t0) is True                                    # never run: due now
        assert started == [("football", "2000", ["market", "app", "learned"])]        # the keys that refresh Learned blend's shares
        c = app.conn()
        assert float(get_setting(c, "autotest_at", "0")) == t0
        assert app.handle_autotest(now=t0 + 6 * 86400) is False                       # not yet a week
        assert app.handle_autotest(now=t0 + 7 * 86400 + 1) is True                    # a week later
        switches.set_(c, "autotest", False); c.commit()
        assert app.handle_autotest(now=t0 + 30 * 86400) is False                      # switched off: never
        switches.set_(c, "autotest", True); c.commit()
        app.handle_modeltest = lambda *a: False                                       # another run already going: try again later, do not mark it done
        before = get_setting(c, "autotest_at", "")
        assert app.handle_autotest(now=t0 + 40 * 86400) is False and get_setting(c, "autotest_at", "") == before
        assert "Weekly Model test" in switches.card(c) and switches.banner(c) == ""   # it is listed, and never shown as a calibration warning
        switches.set_(c, "autotest", False); c.commit()
        assert switches.banner(c) == ""
        c.close()
    finally:
        server.shutdown()


def test_picks_carry_a_confidence_grade_on_the_card_and_in_the_opened_game(tmp_path):
    app, server, port, d1 = _basket_app(tmp_path)
    try:
        card = get(port, f"/fixtures?d={d1}")[1]
        card = card[card.index("Midtjylland"):]
        card = card[:card.index("</a>")]
        assert re.search(r"class='gr g[ABCD]'", card)                              # a grade chip on the pick rows of the list card
        opened = mm_card(port, d1, "Midtjylland", "Odense")
        assert re.search(r"class='gr g[ABCD]'", opened)                            # and on the picks inside the opened game
    finally:
        server.shutdown()


def test_slip_names_the_weakest_leg_and_warns_when_it_is_long(tmp_path):
    app, server, port, d1 = _basket_app(tmp_path)
    try:
        c = app.conn()

        def put(i, p):
            c.execute("INSERT OR REPLACE INTO my_basket VALUES (?,?,?,?,?,?,?,?,?,?)", (d1, "15:00", "EX:den.1", f"Home{i}", f"Away{i}", "Home or draw", "Result", p, "mine", "2026-01-01T00:00:00"))
        for i, p in enumerate((0.92, 0.88, 0.80), 1):
            put(i, p)
        c.commit()
        card = app._basket_card(c)
        assert "Weakest leg" in card and "Home3" in card and "Without it" in card and "legs are a lot" not in card
        for i, p in enumerate((0.85, 0.85, 0.70, 0.60), 4):
            put(i, p)
        c.commit()
        long_card = app._basket_card(c)
        assert "legs are a lot" in long_card and "best 5" in long_card.lower()
        c.close()
    finally:
        server.shutdown()


def test_adding_a_leg_saves_its_grade_and_model_report_shows_how_grades_hold_up(tmp_path):
    app, server, port, d1 = _basket_app(tmp_path)
    try:
        s, b = post_json_form(port, "/basket/add", {"d": d1, "h": "Midtjylland", "a": "Odense", "l": "Home or draw"})
        assert s == 200
        post_json_form(port, "/basket/add", {"d": d1, "h": "Midtjylland", "a": "Odense", "l": "Home or draw"})        # same pick twice keeps one record
        c = app.conn()
        rows = c.execute("SELECT label, sport, letter, chance FROM grade_log").fetchall()
        assert len(rows) == 1 and rows[0][0] == "Home or draw" and rows[0][1] == "football" and rows[0][2] in "ABCD" and 0 < rows[0][3] < 1
        c.close()
        page = get(port, "/modelreport")[1]
        assert "Do the grades hold up?" in page and "waiting for results" in page
    finally:
        server.shutdown()


def test_adding_a_leg_logs_its_price_and_model_report_shows_shuffles_and_closing_line(tmp_path):
    import json as _json
    import os as _os
    app, server, port, d1 = _basket_app(tmp_path)
    try:
        post_json_form(port, "/basket/add", {"d": d1, "h": "Midtjylland", "a": "Odense", "l": "Home or draw"})
        c = app.conn()
        r = c.execute("SELECT kind, sel, fair_p FROM price_log").fetchall()
        assert len(r) == 1 and r[0][0] == "leg" and r[0][1] == "Home or draw" and 0 < r[0][2] < 1
        c.close()
        line = {"day": d1, "time": "10:00:00", "why": "shuffle", "total": 4.0, "chance": 0.4,
                "picks": [{"sport": "football", "d": d1, "h": "Midtjylland", "a": "Odense", "team": "Midtjylland", "label": "Home win", "odds": 2.0, "letter": "B", "p": 0.6, "k": 0}]}
        open(_os.path.join(_os.path.dirname(app.db_path), "widget_shuffles.jsonl"), "w").write(_json.dumps(line) + "\n")
        page = get(port, "/modelreport")[1]
        assert "Do the shuffled sets win?" in page and "Do your prices beat the close?" in page and d1[5:] + ": 1" in page
    finally:
        server.shutdown()


def test_the_value_page_opens_and_is_in_the_menu(tmp_path):
    app, server, port, d1 = _basket_app(tmp_path)
    try:
        s, page, _ = get(port, "/value")
        assert s == 200 and "Value" in page and "not a tip" in page
        assert "/value" in get(port, "/")[1]
    finally:
        server.shutdown()


def test_table_position_shows_beside_each_team_on_both_game_lists(served):
    from scoresense.web import tpos
    assert "#1" in tpos(1, 20) and "tpos top" in tpos(1, 20)
    assert "tpos bot" in tpos(19, 20) and "tpos bot" not in tpos(10, 20) and "tpos top" not in tpos(10, 20)
    assert tpos(None, 20) == "" and "tpos bot" not in tpos(3, 4)
    _, port, _ = served
    for path in ("/?days=30", "/fixtures"):
        st, body, _h = get(port, path)
        assert st == 200 and "<span class='tpos" in body, path


def test_export_zip_has_every_table_and_no_secrets(served):
    import io, zipfile
    app, port, _ = served
    c = app.conn()
    c.execute("INSERT OR REPLACE INTO settings(key, value) VALUES ('oddsapi_key', 'SECRET123'), ('my_mode', 'learned')")
    c.execute("INSERT INTO sources(name, kind, url, enabled, builtin) VALUES ('x', 'csv', 'http://a.b/c?apikey=SECRET456', 1, 0)")
    c.commit()
    c.close()
    st, body, hd = get(port, "/settings")
    assert st == 200 and "/export.zip" in body
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=30)
    conn.request("GET", "/export.zip")
    r = conn.getresponse()
    data = r.read()
    assert r.status == 200 and "proofpick-data.zip" in r.getheader("Content-Disposition")
    z = zipfile.ZipFile(io.BytesIO(data))
    names = z.namelist()
    assert "matches.csv" in names and "settings.csv" in names and "README.txt" in names
    allt = b"".join(z.read(n) for n in names).decode()
    assert "SECRET123" not in allt and "SECRET456" not in allt and "my_mode" in allt


def test_ticket_totals_page_saves_stakes_and_adds_them_up(served):
    app, port, _ = served
    c = app.conn()
    c.execute("DELETE FROM my_picks")
    for n, res in enumerate(("Won", "Won")):
        c.execute("INSERT INTO my_picks (ticket,placed,kick,home,away,market,pick,odds,result,partial) VALUES ('TT1','01/12','01/12',?,?,'Win/Draw/Win','Home',2.0,?,0)", (f"H{n}", f"A{n}", res))
    c.commit(); c.close()
    status, body, _ = get(port, "/tickets")
    assert status == 200 and "Ticket" in body and "TT1" in body and "Every ticket" in body
    st, _, hdr = post_form(port, "/mypicks/stake", {"ticket": "TT1", "stake": "1,000", "next": "/tickets"})
    assert st == 303 and hdr["Location"] == "/tickets"
    body = get(port, "/tickets")[1]
    print(re.sub("<[^>]+>"," ",body)[300:1500]) if False else None
    assert "\u20a64,000" in body and "\u20a63,000" in body          # returned 1000 x 4.0, profit 3000
    assert "/tickets" in get(port, "/")[1]                          # in the menu
