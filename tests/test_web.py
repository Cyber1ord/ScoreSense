import http.client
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
            c.execute("INSERT INTO matches VALUES (?,?,?,?,?,?,?,?,?,?,?)",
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


def test_dashboard_has_menu_stats_and_no_streamlit(served):
    _, port, _ = served
    status, body, _ = get(port, "/")
    assert status == 200 and "Dashboard" in body and "Build a slip" in body and "Fixtures today" in body
    assert "viewport" in body and "streamlit" not in body.lower() and "Predictions are statistical estimates" in body
    assert "England · Premier League" in body and "past matches" in body


def test_fixtures_page_is_a_dense_list_with_day_tabs_and_predictions(served):
    _, port, _ = served
    body = get(port, "/fixtures")[1]
    assert "Strong" in body and "%" in body and "Over 2.5" in body or "Under 2.5" in body
    assert "England · Premier League" in body and "01 Jun" in body and "class='mr'" in body
    assert "no prediction yet" in body                        # Madrid v Sevilla has no history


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


def test_slip_page_builds_a_ticket_from_real_odds(served):
    _, port, _ = served
    form = get(port, "/slip")[1]
    assert "Build a" in form and "Your picks" not in form
    body = get(port, "/slip?run=1&when=all&risk=safe&target=2")[1]
    assert "Your picks" in body and "Combined odds" in body and "Strong" in body
    assert get(port, "/slip?run=1&target=abc&max=x&risk=weird&when=never")[0] == 200   # junk input never crashes


def test_live_and_results_pages_say_coming_later_and_unknown_is_404(served):
    _, port, _ = served
    assert "Coming later" in get(port, "/live")[1] and "Coming later" in get(port, "/results")[1]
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
        assert "Calculating" in body and 'http-equiv="refresh"' in body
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
        assert "Refresh data" in get(port, "/")[1] and ">Quit<" not in get(port, "/")[1]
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


def test_european_cup_games_show_api_predictions_and_key_card(tmp_path):
    path = str(tmp_path / "t.db")
    seed(path)
    c = connect(path)
    c.execute("INSERT INTO fixtures (date,time,league,home,away) VALUES ('2025-06-01','21:00','AF:UEFA Champions League','Barca','City')")
    c.execute("INSERT INTO api_pred VALUES (1,'2025-06-01','Barca','City',0.45,0.35,0.20,'Barca or draw',1)")
    c.commit(); c.close()
    app, server, port = start(path)
    try:
        app.start_compute(); wait_ready(app)
        body = get(port, "/fixtures?d=2025-06-01")[1]
        assert "UEFA Champions League" in body and "Barca or draw" in body and "45%" in body and "Over 2.5" in body
        assert body.index("UEFA Champions League") < body.index("England · Premier League")   # cups first
        assert "No key saved yet" in get(port, "/settings")[1]
        post_form(port, "/setting", {"apifootball_key": "abcd1234"})
        assert "ends …1234" in get(port, "/settings")[1] and "abcd1234" not in get(port, "/settings")[1]
    finally:
        server.shutdown()
