import json
import os

import pytest

from scoresense import widgetfeed
from scoresense.db import connect, init_schema

NOW = "2026-12-19T08:00:00+00:00"


def fb(home, away, oh, oa, ph, pa, date="2026-12-19", time="18:00"):
    return {"date": date, "time": time, "home": home, "away": away, "odds": {"h": oh, "d": 3.4, "a": oa},
            "blend": (ph, 1 - ph - pa, pa)}


@pytest.fixture
def conn(tmp_path):
    c = connect(str(tmp_path / "t.db"))
    init_schema(c)
    return c


def test_top_five_football_teams_priced_1_80_or_more_ranked_by_my_models_chance(conn):
    rows = [fb("A", "B", 1.50, 2.80, 0.62, 0.20),        # A is too short (1.50); B pays 2.80 but only 20%
            fb("C", "D", 1.85, 4.00, 0.54, 0.20),
            fb("E", "F", 2.20, 1.90, 0.30, 0.50),
            fb("G", "H", 1.80, 3.90, 0.52, 0.22),        # exactly 1.80 counts
            fb("I", "J", 1.79, 4.10, 0.55, 0.20),        # 1.79 does not
            fb("K", "L", 2.40, 2.60, 0.40, 0.33), fb("M", "N", 2.30, 2.70, 0.42, 0.31), fb("O", "P", 2.10, 3.00, 0.45, 0.27)]
    out = widgetfeed.build(rows, {}, conn, "2026-12-19", now=NOW)
    names = [x["team"] for x in out["football"]]
    assert names[:3] == ["C", "G", "F"] and len(names) == 5                      # strongest first, only prices of 1.80 and up
    assert all(x["odds"] >= 1.80 for x in out["football"]) and "A" not in names and "I" not in names
    assert out["football"][0] == {"team": "C", "odds": 1.85}                    # just the team and its price


def test_games_without_a_market_price_or_already_started_are_left_out(conn):
    no_price = fb("Q", "R", 2.0, 2.0, 0.5, 0.5)
    no_price["odds"] = None
    past = fb("S", "T", 2.0, 2.0, 0.5, 0.5, date="2026-12-18")
    later = fb("U", "V", 2.0, 2.0, 0.5, 0.4, date="2026-12-25")                  # beyond the next 24 hours
    out = widgetfeed.build([no_price, past, later, fb("W", "X", 2.0, 2.1, 0.5, 0.4)], {}, conn, "2026-12-19", now=NOW)
    assert [x["team"] for x in out["football"]] == ["W", "X"]


def test_basketball_uses_saved_prices_and_the_model_chance(conn):
    conn.execute("INSERT INTO bb_odds (date, league, home, away, odds_h, odds_a, saved_at) VALUES ('2026-12-19','NBA','Celtics','Heat',1.82,2.05,'x')")
    conn.execute("INSERT INTO bb_odds (date, league, home, away, odds_h, odds_a, saved_at) VALUES ('2026-12-19','NBA','Nuggets','Jazz',1.40,3.00,'x')")
    bb = {("2026-12-19", "Celtics", "Heat"): {"p_home": 0.55, "p_away": 0.45}, ("2026-12-19", "Nuggets", "Jazz"): {"p_home": 0.70, "p_away": 0.30}}
    out = widgetfeed.build([], bb, conn, "2026-12-19", now=NOW)
    assert out["basketball"] == [{"team": "Celtics", "odds": 1.82}, {"team": "Heat", "odds": 2.05}, {"team": "Jazz", "odds": 3.0}]
    assert out["football"] == [] and out["updated"].startswith("2026-12-19T08:00")


def test_the_feed_is_saved_atomically_as_json_for_the_phone_widget(tmp_path, conn):
    path = str(tmp_path / "widget.json")
    widgetfeed.save(path, {"updated": NOW, "football": [{"team": "C", "odds": 1.85}], "basketball": []})
    assert json.load(open(path))["football"][0]["team"] == "C" and not os.path.exists(path + ".tmp")


def test_the_android_widget_is_wired_resizable_and_refreshes_when_you_leave_the_app():
    base = os.path.join(os.path.dirname(__file__), "..", "android", "app", "src", "main")
    manifest = open(os.path.join(base, "AndroidManifest.xml")).read()
    assert ".ProofPickWidget" in manifest and "android.appwidget.action.APPWIDGET_UPDATE" in manifest and "@xml/proofpick_widget_info" in manifest
    info = open(os.path.join(base, "res", "xml", "proofpick_widget_info.xml")).read()
    assert 'resizeMode="horizontal|vertical"' in info and "updatePeriodMillis" in info
    kt = open(os.path.join(base, "java", "com", "scoresense", "app", "ProofPickWidget.kt")).read()
    assert "widget.json" in kt and "onAppWidgetOptionsChanged" in kt and kt.count("{") == kt.count("}")
    assert "ProofPickWidget.refreshAll" in open(os.path.join(base, "java", "com", "scoresense", "app", "MainActivity.kt")).read()
    for name in ("widget_wide.xml", "widget_narrow.xml", "widget_row.xml"):
        assert os.path.exists(os.path.join(base, "res", "layout", name))


def test_the_app_writes_the_widget_file_next_to_its_database_after_it_calculates(tmp_path):
    from tests.test_web import _basket_app
    app, server, port, d1 = _basket_app(tmp_path)
    try:
        app._compute()
        path = os.path.join(os.path.dirname(app.db_path), "widget.json")
        feed = json.load(open(path))
        assert set(feed) == {"updated", "football", "basketball"}
    finally:
        server.shutdown()
