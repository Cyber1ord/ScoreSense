import http.client
import threading
import time

import pytest

from scoresense.db import connect, init_schema
from scoresense.loader import RefreshReport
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


def test_home_has_leagues_teams_percentages_and_no_streamlit(served):
    _, port, _ = served
    status, body, _ = get(port, "/")
    assert status == 200 and "England · Premier League" in body and "Spain · La Liga" in body
    assert "Strong" in body and "%" in body and "viewport" in body and "streamlit" not in body.lower()
    assert "Predictions are statistical estimates" in body


def test_sort_changes_order_and_group_off_makes_one_list(served):
    _, port, _ = served
    by_time = get(port, "/?sort=time&group=0")[1]
    by_top = get(port, "/?sort=top&group=0")[1]
    assert by_time.index("Newly Promoted") < by_time.index("Strong")   # earlier kick-off first
    assert by_top.index("Strong") < by_top.index("Newly Promoted")     # bigger top-pick chance first
    assert "All leagues" in by_top and "Spain · La Liga" not in by_top
    assert get(port, "/?sort=nonsense")[0] == 200                      # bad value falls back, never crashes


def test_team_names_are_escaped(served):
    _, port, _ = served
    body = get(port, "/")[1]
    assert "<b>Evil</b>" not in body and "&lt;b&gt;Evil&lt;/b&gt;" in body


def test_team_profile_follows_query(served):
    _, port, _ = served
    body = get(port, "/?team=Strong")[1]
    assert "Team profile" in body and "League position" in body and 'value="Strong" selected' in body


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
        assert "Press Refresh data" in get(port, "/")[1]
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
