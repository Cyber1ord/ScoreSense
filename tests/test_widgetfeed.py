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
        assert set(feed) == {"updated", "football", "basketball", "pool"}
    finally:
        server.shutdown()


def test_the_random_picker_pool_has_one_win_leg_per_game_graded_a_to_c(conn):
    strong = fb("Strong", "Weak", 1.30, 8.0, 0.90, 0.08)          # grade A: 90%
    shaky = fb("Aaa", "Bbb", 2.5, 2.6, 0.38, 0.33)                 # 38%: grade D, left out
    away_fav = fb("Home2", "Away2", 3.5, 1.60, 0.20, 0.62)         # the away team is the favourite
    no_price = fb("N1", "N2", 2.0, 2.0, 0.5, 0.3)
    no_price["odds"] = None
    past = fb("P1", "P2", 1.4, 5.0, 0.7, 0.1, date="2026-12-18")
    pool = widgetfeed.build([strong, shaky, away_fav, no_price, past], {}, conn, "2026-12-19", now=NOW)["pool"]
    assert [(x["team"], x["odds"], x["label"], x["sport"]) for x in pool] == [("Strong", 1.30, "Home win", "football"), ("Away2", 1.60, "Away win", "football")]
    assert pool[0]["letter"] == "A" and pool[0]["d"] == "2026-12-19" and pool[0]["h"] == "Strong" and pool[0]["a"] == "Weak"


def test_the_pool_only_has_games_dated_today(conn):
    from scoresense import vitibet
    vitibet.ensure_bb(conn) if hasattr(vitibet, "ensure_bb") else None
    conn.execute("INSERT INTO bb_odds (date, league, home, away, odds_h, odds_a, saved_at) VALUES ('2026-12-19','NBA','Celtics','Heat',1.40,3.00,'x')")
    conn.execute("INSERT INTO bb_odds (date, league, home, away, odds_h, odds_a, saved_at) VALUES ('2026-12-21','NBA','Lakers','Suns',1.50,2.60,'x')")
    try:
        conn.execute("INSERT INTO viti_bb (date, time, league, home, away) VALUES ('2026-12-19','20:00','NBA','Celtics','Heat')")
    except Exception:
        pass
    bb = {("2026-12-19", "Celtics", "Heat"): {"p_home": 0.80, "p_away": 0.20}, ("2026-12-21", "Lakers", "Suns"): {"p_home": 0.70, "p_away": 0.30}}
    rows = [fb("Strong", "Weak", 1.30, 7.0, 0.8, 0.1), fb("Later", "Other", 1.40, 6.0, 0.8, 0.1, date="2026-12-20")]
    pool = widgetfeed.build(rows, bb, conn, "2026-12-19", now=NOW)["pool"]
    assert {x["d"] for x in pool} == {"2026-12-19"}
    assert sorted(x["team"] for x in pool) == ["Celtics", "Strong"]


def test_the_picker_only_picks_games_dated_on_the_phones_today():
    base = os.path.join(os.path.dirname(__file__), "..", "android", "app", "src", "main", "java", "com", "scoresense", "app")
    pk = open(os.path.join(base, "Picker.kt")).read()
    assert "it.d == today" in pk and "today: String" in pk
    assert "Picker.pick(" in open(os.path.join(base, "PickerWidget.kt")).read()
    assert pk.count("{") == pk.count("}")


def test_opening_the_widget_slip_adds_the_picked_games_to_the_slip(tmp_path):
    from tests.test_web import _basket_app, get
    app, server, port, d1 = _basket_app(tmp_path)
    try:
        rows, _ = app.state()
        r = rows[0]
        path = os.path.join(os.path.dirname(app.db_path), "widget_slip.json")
        json.dump([{"sport": "football", "d": r["date"], "h": r["home"], "a": r["away"], "label": "Home win"}], open(path, "w"))
        st = get(port, "/widgetslip")
        c = app.conn()
        n = c.execute("SELECT COUNT(*) FROM my_basket WHERE home=? AND label='Home win'", (r["home"],)).fetchone()[0]
        c.close()
        assert n == 1 and not os.path.exists(path)
    finally:
        server.shutdown()


def test_the_picker_widget_has_its_settings_on_the_widget_and_adapts():
    base = os.path.join(os.path.dirname(__file__), "..", "android", "app", "src", "main")
    read = lambda *p: open(os.path.join(base, *p)).read()
    manifest = read("AndroidManifest.xml")
    assert ".PickerWidget" in manifest and "@xml/proofpick_picker_info" in manifest and "PickerSettingsActivity" not in manifest and ".PickerMenuActivity" in manifest
    assert 'resizeMode="horizontal|vertical"' in read("res", "xml", "proofpick_picker_info.xml")
    for name in ("Picker.kt", "PickerWidget.kt", "PickerMenuActivity.kt"):
        kt = read("java", "com", "scoresense", "app", name)
        assert kt.count("{") == kt.count("}") and kt.count("(") == kt.count(")")
    pw = read("java", "com", "scoresense", "app", "PickerWidget.kt")
    assert "widget_slip.json" in pw and "ACTION_SHUFFLE" in pw and "\"pool\"" in pw and "ACTION_TOGGLE" in pw and "ACTION_ODDS_UP" in pw
    assert "legs.size <= perPage" in pw and "k <= System.currentTimeMillis()" in pw and "shuffleCount" in pw                       # slides only when the games do not fit
    assert "widget_slip.json" in read("java", "com", "scoresense", "app", "MainActivity.kt") and "PickerWidget.refreshAll" in read("java", "com", "scoresense", "app", "MainActivity.kt")
    layout = read("res", "layout", "widget_picker.xml")
    assert all(i in layout for i in ("btn_shuffle", "btn_slip", "btn_toggle", "odds_minus", "odds_plus", "games_minus", "games_plus", "btn_menu", "@+id/settings", "ViewFlipper", "autoStart"))
    for a in ("slide_in_up.xml", "slide_out_up.xml"):
        assert "translate" in read("res", "anim", a), a            # an empty animation file breaks the Android build
    light, dark = read("res", "values", "colors.xml"), read("res", "values-night", "colors.xml")
    assert "wc_bg" in light and "wc_bg" in dark and light != dark
    assert "@color/wc_bg" in read("res", "drawable", "widget_bg.xml")
    for name in ("widget_picker.xml", "widget_row.xml", "widget_narrow.xml", "widget_wide.xml"):
        assert "#" not in read("res", "layout", name), name             # colours come from the light/dark theme, none fixed


def test_pool_legs_carry_the_chance_and_the_kickoff_time_so_the_phone_can_skip_started_games(conn):
    import datetime as dt
    out = widgetfeed.build([fb("Strong", "Weak", 1.30, 8.0, 0.90, 0.08)], {}, conn, "2026-12-19", now=NOW)["pool"][0]
    assert out["p"] == 0.9
    assert out["k"] == int(dt.datetime(2026, 12, 19, 18, 0, tzinfo=dt.timezone.utc).timestamp() * 1000)


def test_every_division_is_in_the_pool_but_only_picks_the_model_thinks_more_likely_than_not(conn):
    weak_data = fb("Lower", "League", 1.9, 3.5, 0.52, 0.25)
    weak_data["risk"] = {"score": 6, "level": "High"}                 # a rough, low-data game: grade D, still listed
    coin = fb("Coin", "Flip", 2.6, 2.7, 0.40, 0.33)                    # nobody above 50%: left out
    pool = widgetfeed.build([weak_data, coin], {}, conn, "2026-12-19", now=NOW)["pool"]
    assert [x["team"] for x in pool] == ["Lower"] and pool[0]["letter"] == "D"


def test_basketball_games_use_their_listed_time_and_a_game_with_no_time_is_left_out(conn):
    import datetime as dt
    for d, h, a in (("2026-12-19", "Early", "Away1"), ("2026-12-19", "Late", "Away2"), ("2026-12-19", "NoTime", "Away3"), ("2026-12-20", "Tomorrow", "Away4")):
        conn.execute("INSERT INTO bb_odds (date, league, home, away, odds_h, odds_a, saved_at) VALUES (?,?,?,?,1.5,2.5,'x')", (d, "NBA", h, a))
    conn.execute("INSERT INTO viti_bb (date, time, league, home, away) VALUES ('2026-12-19','07:30','NBA','Early','Away1')")      # before NOW (08:00): started
    conn.execute("INSERT INTO viti_bb (date, time, league, home, away) VALUES ('2026-12-19','19:30','NBA','Late','Away2')")
    bb = {(d, h, a): {"p_home": 0.7, "p_away": 0.3} for d, h, a in (("2026-12-19", "Early", "Away1"), ("2026-12-19", "Late", "Away2"), ("2026-12-19", "NoTime", "Away3"), ("2026-12-20", "Tomorrow", "Away4"))}
    pool = {x["team"]: x for x in widgetfeed.build([], bb, conn, "2026-12-19", now=NOW)["pool"]}
    assert set(pool) == {"Late"}
    assert pool["Late"]["k"] == int(dt.datetime(2026, 12, 19, 19, 30, tzinfo=dt.timezone.utc).timestamp() * 1000)


def test_the_phone_saves_every_set_for_the_app_to_log():
    base = os.path.join(os.path.dirname(__file__), "..", "android", "app", "src", "main", "java", "com", "scoresense", "app")
    pw = open(os.path.join(base, "PickerWidget.kt")).read()
    assert "widget_shuffles.jsonl" in pw and "appendText" in pw and "saveForApp(context, h.optString(\"day\"), entry)" in pw
    assert pw.count("{") == pw.count("}")


def test_pool_legs_carry_their_league_so_a_set_never_has_two_from_one_league(conn):
    rows = [fb("A", "B", 1.3, 7.0, 0.8, 0.1), fb("C", "D", 1.4, 6.0, 0.75, 0.1)]
    rows[0]["league"], rows[1]["league"] = "Premier League", "Segunda"
    conn.execute("INSERT INTO bb_odds (date, league, home, away, odds_h, odds_a, saved_at) VALUES ('2026-12-19','NBA','Celtics','Heat',1.40,3.00,'x')")
    conn.execute("INSERT INTO viti_bb (date, time, league, home, away) VALUES ('2026-12-19','20:00','NBA','Celtics','Heat')")
    pool = widgetfeed.build(rows, {("2026-12-19", "Celtics", "Heat"): {"p_home": 0.8, "p_away": 0.2}}, conn, "2026-12-19", now=NOW)["pool"]
    assert {x["team"]: x["lg"] for x in pool} == {"A": "Premier League", "C": "Segunda", "Celtics": "NBA"}


def test_the_picker_allows_one_game_per_league():
    base = os.path.join(os.path.dirname(__file__), "..", "android", "app", "src", "main", "java", "com", "scoresense", "app")
    pk = open(os.path.join(base, "Picker.kt")).read()
    assert "val lg: String" in pk and "usedLeagues" in pk and "different leagues" in open(os.path.join(base, "PickerWidget.kt")).read()
    assert pk.count("{") == pk.count("}")


def test_the_picker_ranks_sets_by_average_return_and_shows_it():
    base = os.path.join(os.path.dirname(__file__), "..", "android", "app", "src", "main", "java", "com", "scoresense", "app")
    pk = open(os.path.join(base, "Picker.kt")).read()
    assert "fun ev(legs" in pk and "good.sortByDescending { ev(it) }" in pk
    assert "of stake" in open(os.path.join(base, "PickerWidget.kt")).read()
    assert "of stake" in open(os.path.join(base, "PickerMenuActivity.kt")).read()


def test_a_leg_with_an_impossible_price_is_left_out_of_the_pool(conn):
    good = fb("Strong", "Weak", 1.30, 8.0, 0.90, 0.08)
    typo = fb("Typo", "Other", 3.0, 100.0, 0.20, 0.54)        # away price 100 against a 54% chance: bad data
    pool = widgetfeed.build([good, typo], {}, conn, "2026-12-19", now=NOW)["pool"]
    assert [x["team"] for x in pool] == ["Strong"]
