import pytest

from scoresense.db import connect, init_schema
from scoresense.fixtures import fixture_rows, team_form
from tests.sim import simulate

TODAY = "2025-05-15"  # the simulated league ends around 30 April 2025


@pytest.fixture
def conn():
    c = connect(":memory:")
    init_schema(c)
    for r in simulate(rounds=10).itertuples():
        c.execute("INSERT INTO matches (date, league, season, home, away, hg, ag, odds_h, odds_d, odds_a, odds_src) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                  (str(r.date.date()), "E0", "2425", r.home, r.away, r.hg, r.ag,
                   r.odds_h, r.odds_d, r.odds_a, "PSC"))
    c.executemany("INSERT INTO fixtures VALUES (?,?,?,?,?,?,?,?)", [
        ("2025-06-02", "15:00", "E0", "Mid1", "Mid2", None, None, None),       # no odds, later date
        ("2025-06-01", "17:30", "E0", "Strong", "Weak", 1.5, 4.2, 7.0),
        ("2025-06-01", "15:00", "E0", "Newly Promoted", "Mid1", 3.0, 3.3, 2.4),  # team never seen
        ("2025-06-01", "20:00", "SP1", "Madrid", "Sevilla", 1.8, 3.6, 4.5),      # league with no history
        ("2025-05-01", "15:00", "E0", "Strong", "Mid1", 1.9, 3.5, 4.0),          # already played: excluded
    ])
    c.commit()
    return c


def test_rows_are_upcoming_ordered_and_probabilities_sum_to_one(conn):
    rows = fixture_rows(conn, TODAY)
    assert [(r["date"], r["time"]) for r in rows] == sorted((r["date"], r["time"]) for r in rows)
    assert all(r["date"] >= TODAY for r in rows) and len(rows) == 4
    for r in rows:
        if r["p_h"] is not None:
            assert r["p_h"] + r["p_d"] + r["p_a"] == pytest.approx(1.0)


def test_unseen_team_still_gets_a_prediction(conn):
    row = next(r for r in fixture_rows(conn, TODAY) if r["home"] == "Newly Promoted")
    assert row["p_h"] is not None


def test_league_without_history_has_no_prediction_but_is_listed(conn):
    row = next(r for r in fixture_rows(conn, TODAY) if r["league"] == "SP1")
    assert row["p_h"] is None and row["gap_h"] is None


def test_missing_odds_gives_none_market(conn):
    row = next(r for r in fixture_rows(conn, TODAY) if r["home"] == "Mid1" and r["away"] == "Mid2")
    assert row["m_h"] is None and row["gap_h"] is None and row["p_h"] is not None


def test_gap_is_model_minus_market_in_points(conn):
    row = next(r for r in fixture_rows(conn, TODAY) if r["home"] == "Strong")
    assert row["gap_h"] == pytest.approx((row["p_h"] - row["m_h"]) * 100)
    assert row["m_h"] + row["m_d"] + row["m_a"] == pytest.approx(1.0)


def test_predictions_are_saved_once(conn):
    fixture_rows(conn, TODAY)
    fixture_rows(conn, TODAY)
    # Only fixtures where both teams have history are saved: Strong v Weak and Mid1 v Mid2.
    # The league with no history has no model; "Newly Promoted" is an unseen team (see next test).
    assert conn.execute("SELECT COUNT(*) FROM predictions").fetchone()[0] == 2


def test_unseen_team_is_flagged_and_its_prediction_is_not_saved(conn):
    # A misspelt name looks exactly like a newly promoted team, so we must never save it as a real prediction.
    conn.execute("INSERT INTO fixtures VALUES ('2025-06-03','15:00','E0','Strongg','Weak',1.5,4.2,7.0)")
    rows = fixture_rows(conn, TODAY)
    typo = next(r for r in rows if r["home"] == "Strongg")
    assert typo["unseen"] == ["Strongg"] and typo["p_h"] is not None  # still shown, with a flag
    known = next(r for r in rows if r["home"] == "Strong")
    assert known["unseen"] == []
    saved = conn.execute("SELECT home FROM predictions").fetchall()
    assert "Strongg" not in {r["home"] for r in saved}


def test_team_form_is_last_five_most_recent_first(conn):
    form = team_form(conn, "Strong", TODAY)
    assert len(form) == 5 and set(form) <= {"W", "D", "L"}
    last = conn.execute("SELECT home, hg, ag FROM matches WHERE home='Strong' OR away='Strong' "
                        "ORDER BY date DESC LIMIT 1").fetchone()
    mine, theirs = (last["hg"], last["ag"]) if last["home"] == "Strong" else (last["ag"], last["hg"])
    assert form[0] == ("W" if mine > theirs else "D" if mine == theirs else "L")


def test_rows_carry_rest_days_and_table_position(conn):
    rows = fixture_rows(conn, TODAY)
    strong = next(r for r in rows if r["home"] == "Strong")
    assert isinstance(strong["rest_h"], int) and strong["rest_h"] >= 1 and strong["rest_a"] >= 1
    assert 1 <= strong["pos_h"] <= 20 and 1 <= strong["pos_a"] <= 20
    spain = next(r for r in rows if r["league"] == "SP1")  # no history: values are empty, not errors
    assert spain["rest_h"] is None and spain["pos_h"] is None


def test_rows_know_their_top_pick_and_its_gap(conn):
    row = next(r for r in fixture_rows(conn, TODAY) if r["home"] == "Strong")
    assert row["top"] == "h"
    assert row["gap_top"] == pytest.approx((row["p_h"] - row["m_h"]) * 100)
    nomodel = next(r for r in fixture_rows(conn, TODAY) if r["league"] == "SP1")
    assert nomodel["top"] is None and nomodel["gap_top"] is None


def test_headline_pick_follows_the_market_when_there_are_odds(conn):
    conn.execute("UPDATE fixtures SET odds_h=8.0, odds_d=5.0, odds_a=1.2 WHERE home='Strong'")   # market and app now disagree
    conn.commit()
    rows = [r for r in fixture_rows(conn, TODAY) if r["markets"] and r["odds"]]
    assert rows
    for r in rows:
        assert r["top"] == max("hda", key=lambda k: r[f"m_{k}"])
        assert r["gap_top"] == pytest.approx((r["markets"][r["top"]] - r[f"m_{r['top']}"]) * 100)
    assert next(r for r in rows if r["home"] == "Strong")["top"] == "a"


def test_rows_use_the_over_under_line_for_goal_picks(conn):
    base = next(r for r in fixture_rows(conn, TODAY) if r["home"] == "Strong")
    conn.execute("INSERT INTO fixture_ou VALUES (?,?,?,?,?)", (base["date"], "Strong", "Weak", 1.30, 3.40))
    conn.execute("INSERT OR REPLACE INTO settings (key, value) VALUES ('my_mode', 'market')")
    conn.commit()
    row = next(r for r in fixture_rows(conn, TODAY) if r["home"] == "Strong")
    o15 = {o["label"]: o for o in row["mine"]}["Over 1.5 goals"]
    assert o15["src"] == "App + O/U line"


def test_default_is_the_learned_blend_and_the_market_stays_beside_it(conn):
    """Learned blend (default): mostly the market until the app's own record says otherwise, and a share for its own model only once its record earns one."""
    from scoresense import stack
    row = next(r for r in fixture_rows(conn, TODAY) if r["home"] == "Strong")
    lrn = {o["label"]: o for o in row["mine"]}["Home win"]
    w = stack.model_weight(conn)[0]
    assert lrn["src"] in ("App + Market", "Market") and lrn["p"] == pytest.approx((1 - w) * row["m_h"] + w * row["markets"]["h"], abs=1e-9)
    assert 0.0 <= w < 0.5                                   # starts at 0: the larger offline test found no gain from mixing the app model in


def test_my_model_own_mode_is_its_own_prediction_and_the_market_stays_beside_it(conn):
    """Own mode: result chances come from the app's score grid, not the bookmaker's price; the market is still shown in m_h/m_d/m_a."""
    conn.execute("INSERT OR REPLACE INTO settings (key, value) VALUES ('my_mode', 'own')"); conn.commit()
    row = next(r for r in fixture_rows(conn, TODAY) if r["home"] == "Strong")
    res = {o["label"]: o for o in row["mine"]}["Home win"]
    assert res["src"] == "App" and res["p"] == pytest.approx(row["markets"]["h"], abs=1e-9)
    assert row["m_h"] is not None and abs(res["p"] - row["m_h"]) > 1e-6          # a different number from the market's
    conn.execute("INSERT OR REPLACE INTO settings (key, value) VALUES ('my_mode', 'balanced')"); conn.commit()
    bal = {o["label"]: o for o in next(r for r in fixture_rows(conn, TODAY) if r["home"] == "Strong")["mine"]}["Home win"]
    assert bal["src"] == "App + Market" and min(res["p"], row["m_h"]) - 1e-9 <= bal["p"] <= max(res["p"], row["m_h"]) + 1e-9
    conn.execute("INSERT OR REPLACE INTO settings (key, value) VALUES ('my_mode', 'market')"); conn.commit()
    mk = {o["label"]: o for o in next(r for r in fixture_rows(conn, TODAY) if r["home"] == "Strong")["mine"]}["Home win"]
    assert mk["src"] == "Market" and mk["p"] == pytest.approx(row["m_h"], abs=1e-9)


def test_ai_news_scales_expected_goals_and_shows_on_the_row(conn):
    from scoresense import ainews
    conn.execute("INSERT OR REPLACE INTO settings (key, value) VALUES ('my_mode', 'learned_ai')"); conn.commit()      # the news only moves the chances in the news modes
    base = next(r for r in fixture_rows(conn, TODAY) if r["home"] == "Strong")
    ainews.ensure(conn)
    conn.execute("INSERT INTO ai_news VALUES (?,?,?,?,?,?,?,?,?)", (base["date"], "Strong", "Weak", '["A","B","C"]', "[]", 3, 0, "three out", TODAY))
    conn.commit()
    row = next(r for r in fixture_rows(conn, TODAY) if r["home"] == "Strong")
    assert row["ai_scale"] is not None and row["ai_scale"][0] < 1.0 <= row["ai_scale"][1]
    assert row["markets"]["h"] < base["markets"]["h"]                       # home missing three starters: its own chance drops


def test_a_game_with_only_a_rating_still_gets_a_weak_result_line():
    from scoresense import fixtures as fx
    row = {"elo": {"h": 0.5, "d": 0.3, "a": 0.2}, "breakdown": []}
    fx._rating_only_breakdown(row, 0.45)
    res = row["breakdown"][0]["rows"]
    assert row["breakdown"][0]["title"] == "Result" and res[0]["src"] == "Rating only (weak)"
    assert {r["label"]: round(r["p"], 2) for r in res}["Home win"] == 0.5


def test_thin_leagues_get_a_stronger_pull_towards_average_than_deep_ones():
    from scoresense.fixtures import ridge_for
    assert ridge_for(300) == 3.0 and ridge_for(999) == 3.0      # tuned on 2,382 real games from the extra leagues: log loss 1.0409 -> 1.0330
    assert ridge_for(1000) == 1e-3 and ridge_for(5000) == 1e-3  # leagues with years of results keep the setting tuned on them


def test_ai_news_keeps_a_no_ai_line_beside_the_ai_line_only_for_games_it_changed(conn):
    from scoresense import ainews
    conn.execute("INSERT OR REPLACE INTO settings (key, value) VALUES ('my_mode', 'learned_ai')"); conn.commit()
    ainews.ensure(conn)
    conn.execute("INSERT INTO ai_news VALUES (?,?,?,?,?,?,?,?,?)", ("2025-06-01", "Strong", "Weak", '["A","B"]', "[]", 2, 0, "two out", TODAY))
    conn.commit()
    rows = fixture_rows(conn, TODAY)
    strong = next(r for r in rows if r["home"] == "Strong")
    saved = conn.execute("SELECT * FROM pred_noai").fetchall()
    assert len(saved) == 1 and saved[0]["home"] == "Strong"                    # the Madrid game, untouched by news, keeps nothing
    s = saved[0]
    assert s["ai_h"] == pytest.approx(strong["p_h"]) and s["no_h"] > s["ai_h"]     # without the news the home chance was higher
    assert s["ai_h"] + s["ai_d"] + s["ai_a"] == pytest.approx(1.0) and s["no_h"] + s["no_d"] + s["no_a"] == pytest.approx(1.0)
    fixture_rows(conn, TODAY)                                                  # a second look must not overwrite the first record
    assert conn.execute("SELECT COUNT(*) FROM pred_noai").fetchone()[0] == 1


def _noai_games(conn, n, ai_better):
    """n finished games where the news changed the numbers: the app's line with AI is closer to (ai_better) or further from the real result."""
    from scoresense import feedback
    good, bad = (0.6, 0.25, 0.15), (0.4, 0.3, 0.3)
    for i in range(n):
        day = f"2024-01-{1 + i % 28:02d}"; home, away = f"H{i}", f"A{i}"
        ai, no = (good, bad) if ai_better else (bad, good)
        conn.execute("INSERT INTO pred_noai VALUES (?,?,?,?,?,?,?,?,?,?,?)", (day, home, away, *ai, *no, 0.95, 1.01))
        conn.execute("INSERT INTO pred_market VALUES (?,?,?,?,?,?,?,?)", (day, home, away, 0.5, 0.27, 0.23, "low", 0))
        conn.execute("INSERT INTO matches (date, league, season, home, away, hg, ag) VALUES (?,?,?,?,?,?,?)", (day, "E0", "2324", home, away, 2, 0))
    conn.commit()


def test_ai_effect_scores_with_ai_without_ai_and_market_on_the_same_games(conn):
    from scoresense import feedback
    assert feedback.ai_effect(conn)["n"] == 0
    _noai_games(conn, 5, True)
    e = feedback.ai_effect(conn)
    assert e["n"] == 5 and e["n_mkt"] == 5
    assert e["ai"] < e["no"] and e["d_ai_no"][0] < 0                             # home win happened: the higher home chance scored better
    assert e["ai_hit"] == e["no_hit"] == 1.0 and e["mkt"] == pytest.approx(-__import__("math").log(0.5))


def test_ai_card_waits_for_enough_games_and_then_says_helping_or_hurting(conn):
    from scoresense import modelreport
    assert "No finished game yet" in modelreport._ai_card(conn)
    _noai_games(conn, 5, True)
    assert "Too early" in modelreport._ai_card(conn)
    conn.execute("DELETE FROM pred_noai"); conn.execute("DELETE FROM pred_market"); conn.execute("DELETE FROM matches WHERE season='2324'"); conn.commit()
    _noai_games(conn, 140, True)
    assert "HELPING" in modelreport._ai_card(conn)
    conn.execute("DELETE FROM pred_noai"); conn.execute("DELETE FROM pred_market"); conn.execute("DELETE FROM matches WHERE season='2324'"); conn.commit()
    _noai_games(conn, 140, False)
    assert "HURTING" in modelreport._ai_card(conn)


def _res(row):
    from scoresense import lock
    return lock.result_of(row["breakdown"])


def test_prediction_is_locked_and_a_refresh_wobble_does_not_change_what_is_shown(conn):
    first = next(r for r in fixture_rows(conn, TODAY) if r["home"] == "Strong")
    assert first["rev"]["n"] == 1 and first["rev"]["reason"] == "First prediction"
    # a refresh that nudges the bookmaker price by a point or two: the shown prediction must not move
    conn.execute("UPDATE fixtures SET odds_h=1.52, odds_d=4.15 WHERE home='Strong' AND date='2025-06-01'"); conn.commit()
    again = next(r for r in fixture_rows(conn, TODAY) if r["home"] == "Strong")
    assert again["rev"]["n"] == 1 and _res(again) == pytest.approx(_res(first))
    assert conn.execute("SELECT COUNT(*) FROM pred_rev WHERE home='Strong'").fetchone()[0] == 1


def test_a_real_change_adds_a_revision_keeps_the_original_and_says_why(conn):
    first = next(r for r in fixture_rows(conn, TODAY) if r["home"] == "Strong")
    conn.execute("UPDATE fixtures SET odds_h=2.6, odds_d=3.4, odds_a=2.9 WHERE home='Strong' AND date='2025-06-01'"); conn.commit()   # the market turns against the favourite
    new = next(r for r in fixture_rows(conn, TODAY) if r["home"] == "Strong")
    rv = new["rev"]
    assert rv["n"] == 2 and rv["first"] == pytest.approx(_res(first)) and rv["latest"] == pytest.approx(_res(new))
    assert _res(new) != pytest.approx(_res(first)) and "bookmaker prices moved" in rv["reason"]
    assert [h["rev"] for h in rv["history"]] == [1, 2] and rv["history"][0]["res"] == pytest.approx(_res(first))
    again = next(r for r in fixture_rows(conn, TODAY) if r["home"] == "Strong")     # and it stays on the revision afterwards
    assert again["rev"]["n"] == 2 and _res(again) == pytest.approx(_res(new))


def test_revision_reason_names_the_ai_news_and_injury_news():
    from scoresense import lock
    row = {"home": "Strong", "away": "Weak", "ai": {"home_n": 3, "away_n": 0}, "m_h": 0.5, "m_d": 0.3, "m_a": 0.2, "news_n": 2}
    why = lock.reason({"m": [0.5, 0.3, 0.2], "ai": None, "news": 0}, row, (0.5, 0.3, 0.2), (0.4, 0.3, 0.3))
    assert why.startswith("AI news: key players out (Strong 3)") and "injury news" in why
    assert lock.reason({"m": [0.5, 0.3, 0.2], "ai": [3, 0], "news": 2}, row, (0.5, 0.3, 0.2), (0.4, 0.3, 0.3)) == "model update after new results"


def test_changed_rule_needs_a_flipped_favourite_or_five_points():
    from scoresense import lock
    assert not lock.changed((0.50, 0.27, 0.23), (0.53, 0.26, 0.21))            # 3 points: a wobble
    assert lock.changed((0.50, 0.27, 0.23), (0.45, 0.30, 0.25))                # 5 points
    assert lock.changed((0.36, 0.35, 0.29), (0.34, 0.35, 0.31))                # the favourite flips on a small move


def test_revision_effect_compares_first_against_last_on_finished_games(conn):
    import json
    from scoresense import lock
    assert lock.effect(conn)["n"] == 0
    for i, (a, b) in enumerate((((0.3, 0.3, 0.4), (0.6, 0.25, 0.15)), ((0.5, 0.3, 0.2), (0.7, 0.2, 0.1)))):
        day, home, away = "2024-02-0%d" % (i + 1), f"R{i}", f"S{i}"
        for n, res in ((1, a), (2, b)):
            conn.execute("INSERT INTO pred_rev VALUES (?,?,?,?,?,?,?,?,?)", (day, home, away, n, "2024-02-01T10:00", json.dumps(res), None, "{}", "x"))
        conn.execute("INSERT INTO matches (date, league, season, home, away, hg, ag) VALUES (?,?,?,?,?,?,?)", (day, "E0", "2324", home, away, 1, 0))
    conn.commit()
    e = lock.effect(conn)
    assert e["n"] == 2 and e["last"] < e["first"] and e["diff"] < 0               # home won both: the revised line was closer


def test_revision_card_and_card_text_appear_only_when_a_game_was_revised(conn):
    from scoresense import modelreport, web
    assert "No revised game has finished yet" in modelreport._rev_card(conn)
    first = next(r for r in fixture_rows(conn, TODAY) if r["home"] == "Strong")
    assert web.rev_badge(first) == "" and web.rev_line(first) == "" and "locked" in web.rev_box(first)
    conn.execute("UPDATE fixtures SET odds_h=2.6, odds_d=3.4, odds_a=2.9 WHERE home='Strong' AND date='2025-06-01'"); conn.commit()
    new = next(r for r in fixture_rows(conn, TODAY) if r["home"] == "Strong")
    assert "new today" in web.rev_badge(new) and "Changed" in web.rev_line(new) and "bookmaker prices moved" in web.rev_line(new)
    box = web.rev_box(new)
    assert "First prediction" in box and "New" in box and "locked" in box


def test_first_look_of_a_new_day_adds_a_locked_daily_entry_and_later_real_changes_are_marked_new(conn):
    from scoresense import lock
    row = next(r for r in fixture_rows(conn, TODAY) if r["home"] == "Strong")
    conn.execute("UPDATE pred_rev SET made_at='2000-01-01T08:00' WHERE home='Strong'"); conn.commit()      # that first look was on an earlier day
    nxt = next(r for r in fixture_rows(conn, TODAY) if r["home"] == "Strong")                              # nothing moved, but it is a new day
    h = nxt["rev"]["history"]
    assert nxt["rev"]["n"] == 2 and h[1]["kind"] == "daily" and h[1]["reason"].startswith("Daily analysis") and nxt["rev"]["daily"] is not None
    assert nxt["rev"]["daily"]["rev"] == 2 and nxt["rev"]["new_today"] == 0
    conn.execute("UPDATE fixtures SET odds_h=2.6, odds_d=3.4, odds_a=2.9 WHERE home='Strong' AND date='2025-06-01'"); conn.commit()
    later = next(r for r in fixture_rows(conn, TODAY) if r["home"] == "Strong")
    assert later["rev"]["n"] == 3 and later["rev"]["history"][2]["kind"] == "new" and later["rev"]["new_today"] == 1
    assert later["rev"]["daily"]["rev"] == 2                       # the morning one stays the locked one for the day
    assert first_kind(row) == "daily"


def first_kind(row):
    return row["rev"]["history"][0]["kind"]


def _bt_games(conn, n):
    for i in range(n):
        conn.execute("INSERT INTO matches (date,league,season,home,away,hg,ag,odds_h,odds_d,odds_a) VALUES (?,?,?,?,?,?,?,?,?,?)",
                     (f"2025-05-{(i % 28) + 1:02d}", "E0", "2425", f"Bt{i}", f"Bu{i}", 2, 0, 2.0, 3.4, 3.8))
    conn.commit()


def test_news_backtest_drops_answers_that_leak_the_result_and_grades_the_rest_against_the_price(conn):
    import json as _json
    from scoresense import modelreport
    from scoresense import ainews
    conn.execute("DELETE FROM matches"); conn.commit()          # only the four games below
    _bt_games(conn, 4)
    calls = []
    answers = iter([
        {"home_out": [], "away_out": ["Star (injured)"], "home_key": 0, "away_key": 1, "note": "Away miss their striker.", "found": True},      # fine, home side better off
        {"home_out": ["X (ill)"], "away_out": [], "home_key": 1, "away_key": 0, "note": "Home won 2-0 in the end.", "found": True},          # leaks the score
        {"home_out": [], "away_out": [], "home_key": 0, "away_key": 0, "note": "Nothing found.", "found": False},                          # nothing before the game
        {"home_out": ["Y (banned)"], "away_out": [], "home_key": 1, "away_key": 0, "note": "Home lose a defender.", "found": True},         # fine, away side better off
    ])

    def post(url, headers, body):
        calls.append(body)
        return _json.dumps({"candidates": [{"content": {"parts": [{"text": _json.dumps(next(answers))}]}}]})
    asked, usable, errs = ainews.backfill(conn, post, "key", "2025-06-30")
    assert (asked, usable, errs) == (4, 2, []) and b"BEFORE" in calls[0] and b"MORNING" in calls[0]
    t = ainews.backtest(conn)
    assert t["asked"] == 4 and t["usable"] == 2 and t["n"] == 2
    # home side better off won 2-0 (not lost: +), away side better off lost (not-lose missed: -); the price expected roughly half and half
    assert -1 < t["edge"] < 1
    assert ainews.backfill(conn, post, "key", "2025-06-30")[0] == 0          # nothing is asked twice
    assert ainews.backfill(conn, post, "", "2025-06-30")[2]                 # no key: says so, asks nothing
    assert "News test on finished games" in modelreport._bt_card(conn) and "Too early" in modelreport._bt_card(conn)


def test_news_test_slows_down_retries_once_and_stops_cleanly_when_the_free_limit_is_used_up(conn):
    import json as _json
    from scoresense import ainews
    conn.execute("DELETE FROM matches"); conn.commit()
    _bt_games(conn, 3)
    ok = _json.dumps({"candidates": [{"content": {"parts": [{"text": _json.dumps({"home_out": [], "away_out": [], "home_key": 0, "away_key": 1, "note": "One out.", "found": True})}]}}]})
    state = {"n": 0}
    pauses = []

    def post(url, headers, body):
        state["n"] += 1
        if state["n"] <= 3 or state["n"] > 4:      # calls 1-3: every model says 429 on the first game, then it works; later (calls 5+): limit again
            raise RuntimeError("HTTP Error 429: Too Many Requests")
        return ok
    asked, usable, errs = ainews.backfill(conn, post, "key", "2025-06-30", sleep=pauses.append)
    assert asked == 1 and usable == 1                          # first game got through after the patient retry
    assert any("free limit" in e for e in errs) and "429" not in " ".join(errs)
    assert ainews.WAIT_AFTER_LIMIT in pauses and pauses.count(ainews.PACE) >= 1
    assert conn.execute("SELECT COUNT(*) FROM ai_bt").fetchone()[0] == 1          # what was done is kept


def test_history_shows_today_first_and_a_same_data_daily_entry_does_not_look_like_a_revision(conn):
    from scoresense import web
    next(r for r in fixture_rows(conn, TODAY) if r["home"] == "Strong")
    conn.execute("UPDATE pred_rev SET made_at='2000-01-01T08:00' WHERE home='Strong'"); conn.commit()
    row = next(r for r in fixture_rows(conn, TODAY) if r["home"] == "Strong")     # a new day, same numbers
    assert row["rev"]["n"] == 2
    assert web.rev_badge(row) == "" and web.rev_line(row) == ""                    # nothing was revised
    box = web.rev_box(row)
    assert "Prediction history · today" in box and "Daily analysis" in box and "locked" in box
    assert "Earlier days (1)" in box and box.index("Daily analysis") < box.index("Earlier days (1)")
    again = next(r for r in fixture_rows(conn, TODAY) if r["home"] == "Strong")    # a refresh with the same data
    assert again["rev"]["n"] == 2 and conn.execute("SELECT COUNT(*) FROM pred_rev WHERE home='Strong'").fetchone()[0] == 2


def test_news_429_is_not_hidden_by_a_later_404():
    from scoresense import ainews
    def post(url, headers, body):
        if "2.5-flash" in url:
            raise Exception("HTTP Error 404: Not Found")
        raise Exception("HTTP Error 429: Too Many Requests")
    try:
        ainews.ask({"home": "A", "away": "B", "league": "E0", "day": "2026-12-20"}, "k", post)
        assert False
    except ainews.RateLimited:
        pass


def test_news_test_card_shows_last_failed_try(conn):
    from scoresense import modelreport
    conn.execute("INSERT OR REPLACE INTO settings (key, value) VALUES ('bt_last', '04:10 News test: 0 finished games asked, 0 usable. X v Y: limit')")
    assert "Last try at 04:10" in modelreport._bt_card(conn)


def _fx():
    return {"home": "A", "away": "B", "league": "E0", "day": "2026-12-20"}


def _search_post(groq_status=None, tavily_status=None, seen=None):
    import json as _j
    def post(url, headers, body):
        if seen is not None:
            seen.append(url)
        if "tavily" in url:
            if tavily_status:
                raise Exception(tavily_status)
            return _j.dumps({"results": [{"title": "Team news", "content": "A will miss Smith (knee)."}]}).encode()
        if "groq" in url:
            if groq_status:
                raise Exception(groq_status)
            txt = '{"home_out": ["Smith (knee)"], "away_out": [], "home_key": 1, "away_key": 0, "note": "n", "found": true}'
            return _j.dumps({"choices": [{"message": {"content": txt}}]}).encode()
        return _j.dumps({"candidates": [{"content": {"parts": [{"text": '{"home_out": [], "away_out": [], "home_key": 0, "away_key": 0, "note": "g", "found": true}'}]}}]}).encode()
    return post


def test_news_uses_tavily_and_groq_first():
    from scoresense import ainews
    seen = []
    r = ainews.ask(_fx(), {"tavily": "t", "groq": "g", "gemini": "k"}, _search_post(seen=seen))
    assert r["home_key"] == 1 and all("generativelanguage" not in u for u in seen)


def test_news_falls_back_to_gemini_when_groq_is_limited():
    from scoresense import ainews
    r = ainews.ask(_fx(), {"tavily": "t", "groq": "g", "gemini": "k"}, _search_post(groq_status="HTTP Error 429: Too Many Requests"))
    assert r["note"] == "g"


def test_news_limit_reported_only_when_every_provider_is_limited():
    from scoresense import ainews
    import pytest
    with pytest.raises(ainews.RateLimited):
        ainews.ask(_fx(), {"tavily": "t", "groq": "g"}, _search_post(tavily_status="HTTP Error 432: credits"))
    with pytest.raises(ValueError):
        ainews.ask(_fx(), {}, _search_post())


def test_news_keys_saved_in_settings_are_read(conn):
    from scoresense import ainews
    for k, v in (("tavily_key", " t "), ("groq_key", "g")):
        conn.execute("INSERT OR REPLACE INTO settings (key, value) VALUES (?,?)", (k, v))
    assert ainews.keys_from(conn) == {"tavily": "t", "groq": "g"}


def test_news_is_read_only_for_the_priority_competitions(conn):
    from scoresense import ainews
    asked = []
    def post(url, headers, body):
        import json as _j
        asked.append(_j.loads(body)["query"] if "tavily" in url else None)
        if "tavily" in url:
            return _j.dumps({"results": [{"title": "t", "content": "c"}]}).encode()
        return _j.dumps({"choices": [{"message": {"content": '{"home_out": [], "away_out": [], "home_key": 0, "away_key": 0, "note": "n", "found": true}'}}]}).encode()
    conn.execute("DELETE FROM fixtures")
    for lg, h in (("E0", "Arsenal"), ("E1", "Leeds"), ("OA:UEFA Champions League", "Benfica"), ("OA:Brazil Serie A", "Santos")):
        conn.execute("INSERT INTO fixtures (date,time,league,home,away) VALUES ('2025-05-15','20:00',?,?,'Z')", (lg, h))
    saved, _, _ = ainews.run(conn, post, "2025-05-15", {"tavily": "t", "groq": "g"})
    assert saved == 2 and not any("Leeds" in (q or "") or "Santos" in (q or "") for q in asked)


def test_ai_news_moves_only_the_learned_blend_plus_ai_mode_and_not_when_switched_off(conn):
    from scoresense import ainews, switches
    from scoresense.sources import set_setting
    ainews.ensure(conn)
    base = next(r for r in fixture_rows(conn, TODAY) if r["home"] == "Strong")
    assert base["blend"] is not None and base["m_h"] is not None
    conn.execute("INSERT INTO ai_news VALUES (?,?,?,?,?,?,?,?,?)", (base["date"], "Strong", "Weak", '["A","B","C"]', "[]", 3, 0, "three out", TODAY))
    conn.commit()
    plain = next(r for r in fixture_rows(conn, TODAY) if r["home"] == "Strong")
    assert plain["news_shift"] is None                                              # plain Learned blend is unchanged by the news
    set_setting(conn, "my_mode", "learned_ai"); conn.commit()
    row = next(r for r in fixture_rows(conn, TODAY) if r["home"] == "Strong")
    assert row["news_shift"] is not None and row["blend"][0] < base["blend"][0]      # three home starters out: home win chance drops
    assert abs(sum(row["blend"]) - 1.0) < 1e-6
    set_setting(conn, "my_mode", "market"); conn.commit()
    assert next(r for r in fixture_rows(conn, TODAY) if r["home"] == "Strong")["news_shift"] is None
    set_setting(conn, "my_mode", "learned_ai"); switches.set_(conn, "ainews", False); conn.commit()
    off = next(r for r in fixture_rows(conn, TODAY) if r["home"] == "Strong")
    assert off["news_shift"] is None and abs(off["blend"][0] - base["blend"][0]) < 1e-9


def test_plain_learned_blend_ignores_the_news_but_the_news_modes_use_it(conn):
    from scoresense import ainews
    ainews.ensure(conn)
    conn.execute("INSERT INTO ai_news VALUES (?,?,?,?,?,?,?,?,?)", ("2025-06-01", "Strong", "Weak", '["A","B","C"]', "[]", 3, 0, "three out", TODAY)); conn.commit()
    got = {}
    for mode in ("learned", "learned_ai", "own"):
        conn.execute("INSERT OR REPLACE INTO settings (key, value) VALUES ('my_mode', ?)", (mode,)); conn.commit()
        got[mode] = next(r for r in fixture_rows(conn, TODAY) if r["home"] == "Strong")
    assert got["learned"]["ai_scale"] is None and got["learned"]["ai"] is not None      # news still shown, never used in plain Learned blend
    assert got["learned_ai"]["ai_scale"] is not None and got["own"]["ai_scale"] is not None


def test_after_kickoff_nothing_new_is_saved_for_the_game(conn, monkeypatch):
    from scoresense import kickoff
    conn.execute("UPDATE fixtures SET time='15:00'"); conn.commit()
    fixture_rows(conn, TODAY)                                         # before kick-off (the clock is the start of TODAY): forecasts are kept
    kept = conn.execute("SELECT COUNT(*) FROM predictions").fetchone()[0]
    revs = conn.execute("SELECT COUNT(*) FROM pred_rev").fetchone()[0]
    assert kept > 0 and revs > 0
    conn.execute("DELETE FROM predictions"); conn.execute("DELETE FROM pred_rev"); conn.commit()
    monkeypatch.setattr(kickoff, "clock", lambda today, now=None: kickoff.aware("2099-01-01T00:00:00+00:00"))
    rows = fixture_rows(conn, TODAY)                                  # every game has "kicked off": nothing new is saved
    assert rows and conn.execute("SELECT COUNT(*) FROM predictions").fetchone()[0] == 0
    assert conn.execute("SELECT COUNT(*) FROM pred_rev").fetchone()[0] == 0


def test_the_saved_market_benchmark_is_the_plain_bookmaker_line_even_when_pinnacle_leads_the_screen(conn):
    from scoresense import extlines
    base = next(r for r in fixture_rows(conn, TODAY) if r["home"] == "Strong")
    assert base["m_pure"] is not None
    extlines.ensure(conn)
    conn.execute("INSERT OR REPLACE INTO ext_lines VALUES ('pinnacle',?,?,?,?,?,?,?)", (base["date"], "Strong", "Weak", .30, .30, .40, TODAY)); conn.commit()
    row = next(r for r in fixture_rows(conn, TODAY) if r["home"] == "Strong")
    if row["market_src"] == "Pinnacle":
        assert (row["m_h"], row["m_d"], row["m_a"]) != row["m_pure"]
    saved = conn.execute("SELECT m_h, m_d, m_a FROM pred_market WHERE home='Strong'").fetchone()
    assert tuple(saved) == pytest.approx(base["m_pure"])


def test_news_test_without_a_limit_asks_every_game_saves_each_answer_and_can_be_stopped(conn):
    import json as _json
    from scoresense import ainews
    conn.execute("DELETE FROM matches"); conn.commit()
    _bt_games(conn, 20)
    ans = _json.dumps({"candidates": [{"content": {"parts": [{"text": _json.dumps({"home_out": [], "away_out": [], "home_key": 0, "away_key": 1, "note": "One out.", "found": True})}]}}]})
    seen = []
    asked, usable, errs = ainews.backfill(conn, lambda u, h, b: ans, "key", "2025-06-30", limit=None, days=400, sleep=lambda s: None, progress=lambda a, u, t: seen.append((a, t)))
    assert asked == 20 and seen[-1] == (20, 20) and conn.execute("SELECT COUNT(*) FROM ai_bt").fetchone()[0] == 20
    conn.execute("DELETE FROM ai_bt"); conn.commit()
    n = {"k": 0}

    def stop():
        n["k"] += 1
        return n["k"] > 5
    asked, usable, errs = ainews.backfill(conn, lambda u, h, b: ans, "key", "2025-06-30", limit=None, days=400, sleep=lambda s: None, stop=stop)
    assert asked == 5 and conn.execute("SELECT COUNT(*) FROM ai_bt").fetchone()[0] == 5       # stopped: what was done is kept
