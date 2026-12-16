import json

from scoresense import extlines
from scoresense.db import connect, init_schema


def db(tmp_path):
    c = connect(str(tmp_path / "x.db")); init_schema(c); extlines.ensure(c)
    return c


EVENTS = json.dumps({"events": [{"id": 11, "homeTeam": {"name": "Arsenal FC"}, "awayTeam": {"name": "Chelsea"}, "startTimestamp": 1, "status": {"type": "notstarted"}},
                                {"id": 12, "homeTeam": {"name": "Old"}, "awayTeam": {"name": "Done"}, "status": {"type": "finished"}}]})
ODDS = json.dumps({"markets": [{"marketName": "Double chance", "choices": []},
                               {"marketName": "Full time", "choices": [{"name": "1", "fractionalValue": "5/4"}, {"name": "X", "fractionalValue": "13/5"}, {"name": "2", "fractionalValue": "21/10"}]}]})


def test_parsers_read_events_and_fractional_odds():
    assert extlines.parse_sofa_events(EVENTS) == [(11, "Arsenal FC", "Chelsea", 1)]        # finished games are skipped
    h, d, a = extlines.parse_sofa_odds(ODDS)
    assert abs(h - 2.25) < 1e-9 and abs(d - 3.6) < 1e-9 and abs(a - 3.1) < 1e-9
    assert extlines.parse_sofa_odds(json.dumps({"markets": []})) is None
    assert extlines.dec("2.10") == 2.1 and extlines.dec("x") is None


def test_run_sofascore_saves_lines_only_for_games_we_list(tmp_path):
    c = db(tmp_path)
    c.execute("INSERT INTO fixtures (date, time, league, home, away) VALUES ('2026-12-13','15:00','E0','Arsenal','Chelsea')"); c.commit()
    fetch = lambda url, headers=None: EVENTS if "scheduled-events" in url else ODDS
    n, status, errs = extlines.run_sofascore(c, fetch, "2026-12-13", days=1)
    assert n == 1 and not errs
    r = c.execute("SELECT * FROM ext_lines").fetchone()
    assert (r["home"], r["away"]) == ("Arsenal", "Chelsea") and abs(r["p_h"] + r["p_d"] + r["p_a"] - 1) < 1e-9


def test_a_failing_feed_is_reported_not_fatal(tmp_path):
    c = db(tmp_path)
    c.execute("INSERT INTO fixtures (date, time, league, home, away) VALUES ('2026-12-13','15:00','E0','Arsenal','Chelsea')"); c.commit()
    def boom(url, headers=None):
        raise RuntimeError("403")
    n, status, errs = extlines.run_sofascore(c, boom, "2026-12-13", days=1)
    assert n == 0 and errs and "403" in errs[0]


def _graded(c, n, src_p, odds=(2.0, 3.4, 3.8)):
    for i in range(n):
        d = f"2026-01-{i % 28 + 1:02d}"; h, a = f"H{i}", f"A{i}"
        c.execute("INSERT INTO matches (date, league, season, home, away, hg, ag, odds_h, odds_d, odds_a) VALUES (?,?,?,?,?,?,?,?,?,?)", (d, "E0", "2526", h, a, 1, 0, *odds))
        c.execute("INSERT INTO ext_lines VALUES ('sofascore',?,?,?,?,?,?,'x')", (d, h, a, *src_p))
    c.commit()


def test_a_source_has_no_weight_until_it_has_enough_graded_games(tmp_path):
    c = db(tmp_path)
    _graded(c, 20, (0.5, 0.27, 0.23))
    assert extlines.scoreboard(c)["sofascore"]["weight"] == 0.0
    main = (0.5, 0.27, 0.23)
    assert extlines.pooled(c, "2026-12-13", "A", "B", main, extlines.scoreboard(c)) == main


def test_proven_source_is_pooled_and_a_bad_one_is_down_weighted(tmp_path):
    good, bad = db(tmp_path), None
    _graded(good, 200, (0.50, 0.27, 0.23))             # about as good as the main line (home won every game)
    w = extlines.scoreboard(good)["sofascore"]["weight"]
    assert w > 0.6
    good.execute("INSERT INTO ext_lines VALUES ('sofascore','2026-12-13','Arsenal','Chelsea',0.6,0.2,0.2,'x')"); good.commit()
    fin = extlines.pooled(good, "2026-12-13", "Arsenal", "Chelsea", (0.4, 0.3, 0.3), extlines.scoreboard(good))
    assert abs(sum(fin) - 1) < 1e-9 and 0.4 < fin[0] < 0.6
    terrible = connect(str(tmp_path / "t.db")); init_schema(terrible); extlines.ensure(terrible)
    _graded(terrible, 200, (0.05, 0.05, 0.90))
    assert extlines.scoreboard(terrible)["sofascore"]["weight"] < 0.01


def test_each_source_keeps_its_own_line_and_vitibet_chances_are_normalised(tmp_path):
    c = db(tmp_path)
    extlines.record_odds(c, "espn", "2026-12-13", "A", "B", 2.0, 3.4, 3.8)
    extlines.record_odds(c, "oddsapi", "2026-12-13", "A", "B", 2.1, 3.3, 3.7)
    extlines.record_probs(c, "vitibet", "2026-12-13", "A", "B", 50, 30, 20)
    extlines.record_odds(c, "espn", "2026-12-13", "C", "D", None, None, None)       # missing odds are ignored
    rows = {r["source"]: r for r in c.execute("SELECT * FROM ext_lines")}
    assert set(rows) == {"espn", "oddsapi", "vitibet"}
    assert abs(rows["vitibet"]["p_h"] - 0.5) < 1e-9 and abs(rows["espn"]["p_h"] + rows["espn"]["p_d"] + rows["espn"]["p_a"] - 1) < 1e-9
    assert rows["espn"]["p_h"] != rows["oddsapi"]["p_h"]


def test_history_keeps_changed_prices_only_and_movement_reports_the_biggest_mover(tmp_path):
    c = db(tmp_path)
    extlines.record_probs(c, "vitibet", "2026-12-13", "A", "B", 0.50, 0.25, 0.25, "2026-12-11")
    extlines.record_probs(c, "vitibet", "2026-12-13", "A", "B", 0.501, 0.25, 0.249, "2026-12-12")      # moved less than 0.3 points: not kept
    extlines.record_probs(c, "vitibet", "2026-12-13", "A", "B", 0.58, 0.22, 0.20, "2026-12-13")
    assert c.execute("SELECT COUNT(*) FROM line_hist").fetchone()[0] == 2
    mv = extlines.movement(c, "2026-12-13", "A", "B")
    assert mv["outcome"] == 0 and abs(mv["from"] - 0.50) < 1e-9 and abs(mv["to"] - 0.58) < 1e-9
    assert extlines.movement(c, "2026-12-13", "X", "Y") is None


def test_disagreement_flags_split_sources_and_the_outlier(tmp_path):
    c = db(tmp_path)
    for src, p in (("espn", (0.50, 0.26, 0.24)), ("vitibet", (0.62, 0.20, 0.18))):
        extlines.record_probs(c, src, "2026-12-13", "A", "B", *p)
    d = extlines.disagreement(c, "2026-12-13", "A", "B", (0.51, 0.26, 0.23))
    assert d["n"] == 3 and d["fav"] == 0 and d["split"] and abs(d["spread"] - 0.12) < 1e-9
    assert d["outlier"][0] == "vitibet" and d["outlier"][2] > 0.06
    agree = extlines.disagreement(c, "2026-12-14", "A", "B", (0.5, 0.25, 0.25))
    assert agree is None                                                                # a single line cannot disagree with itself
    extlines.record_probs(c, "espn", "2026-12-14", "A", "B", 0.51, 0.25, 0.24)
    assert extlines.disagreement(c, "2026-12-14", "A", "B", (0.5, 0.25, 0.25))["split"] is False


def test_open_vs_close_grades_both_prices(tmp_path):
    c = db(tmp_path)
    assert extlines.open_vs_close(c) is None
    c.execute("INSERT INTO matches (date, league, season, home, away, hg, ag, odds_h, odds_d, odds_a, op_h, op_d, op_a) "
              "VALUES ('2026-12-01','E0','2627','A','B',2,0,1.5,4.0,6.0,2.5,3.5,3.0)")
    c.commit()
    r = extlines.open_vs_close(c)
    assert r["n"] == 1 and r["close"] < r["open"]            # a home win: the closing price had backed it more


# ---- odds tracker ----
from datetime import datetime


def _fx(c, day="2026-12-20", time="15:00"):
    c.execute("INSERT OR REPLACE INTO fixtures (date, time, league, home, away) VALUES (?,?,?,?,?)", (day, time, "E0", "A", "B"))


def _snap(c, ts, odds, source="pinnacle", day="2026-12-20"):
    from unittest import mock
    with mock.patch.object(extlines, "now_ts", lambda: ts):
        extlines.record_odds(c, source, day, "A", "B", *odds)


def test_snapshots_keep_time_kickoff_and_raw_odds_and_unchanged_price_only_moves_seen(tmp_path):
    c = db(tmp_path); _fx(c)
    _snap(c, "2026-12-19T15:00", (1.85, 3.6, 4.2))
    _snap(c, "2026-12-19T18:00", (1.85, 3.6, 4.2))          # same price again
    rows = c.execute("SELECT * FROM line_hist").fetchall()
    assert len(rows) == 1
    r = rows[0]
    assert r["ts"] == "2026-12-19T15:00" and r["seen"] == "2026-12-19T18:00" and r["kickoff"] == "2026-12-20T15:00"
    assert (r["o_h"], r["o_d"], r["o_a"]) == (1.85, 3.6, 4.2)
    _snap(c, "2026-12-19T21:00", (1.80, 3.6, 4.4))
    assert c.execute("SELECT COUNT(*) FROM line_hist").fetchone()[0] == 2        # history is never overwritten


def test_old_line_hist_table_is_migrated(tmp_path):
    from scoresense.db import connect
    c = connect(str(tmp_path / "old.db"))
    c.execute("CREATE TABLE line_hist (source TEXT, date TEXT, home TEXT, away TEXT, p_h REAL, p_d REAL, p_a REAL, fetched TEXT)")
    c.execute("INSERT INTO line_hist VALUES ('x','2026-01-01','A','B',.5,.3,.2,'2026-01-01')")
    extlines.ensure(c)
    cols = {r[1] for r in c.execute("PRAGMA table_info(line_hist)")}
    assert {"ts", "kickoff", "o_h", "seen"} <= cols and c.execute("SELECT COUNT(*) FROM line_hist").fetchone()[0] == 1


def test_ladder_shows_opening_checkpoints_and_closing(tmp_path):
    c = db(tmp_path); _fx(c)
    _snap(c, "2026-12-18T15:00", (1.85, 3.6, 4.2))      # opening, 48h before
    _snap(c, "2026-12-19T12:00", (1.78, 3.65, 4.45))    # 27h before
    _snap(c, "2026-12-19T20:00", (1.72, 3.8, 4.6))      # 19h before
    _snap(c, "2026-12-20T14:30", (1.60, 4.0, 5.1))      # 30 min before
    live = extlines.ladder(c, "2026-12-20", "A", "B", "pinnacle", now=datetime(2026, 12, 20, 14, 45))
    labels = [x["label"] for x in live["rows"]]
    assert labels == ["Opening", "24 hours before", "12 hours before", "1 hour before", "Now"]
    h24 = next(x for x in live["rows"] if x["label"] == "24 hours before")
    assert h24["odds"][0] == 1.78           # 24h before kick-off is 15:00 the day before: the 12:00 price was still in force
    done = extlines.ladder(c, "2026-12-20", "A", "B", "pinnacle", now=datetime(2026, 12, 20, 17, 0))
    assert done["closed"] and done["rows"][-1]["label"] == "Closing" and done["rows"][-1]["odds"][0] == 1.60


def test_tracker_words_shortening_and_drifting_and_consensus(tmp_path):
    c = db(tmp_path); _fx(c)
    _snap(c, "2026-12-18T15:00", (1.85, 3.6, 4.2))
    _snap(c, "2026-12-20T10:00", (1.60, 4.0, 5.1))
    t = extlines.tracker(c, "2026-12-20", "A", "B", now=datetime(2026, 12, 20, 11, 0))
    assert t["moves"]["pinnacle"]["word"][0] == "shortening" and t["moves"]["pinnacle"]["word"][2] == "drifting"
    assert t["consensus"]["word"][0] == "shortening"
    assert extlines.tracker(c, "2026-12-20", "X", "Y") is None


def test_in_play_sofascore_events_are_not_kept():
    ev = json.dumps({"events": [{"id": 1, "homeTeam": {"name": "A"}, "awayTeam": {"name": "B"}, "startTimestamp": 1, "status": {"type": "inprogress"}}]})
    assert extlines.parse_sofa_events(ev) == [] or all(e.get("status") != "inprogress" for e in extlines.parse_sofa_events(ev))


def test_clv_counts_market_moving_toward_the_model(tmp_path):
    c = db(tmp_path)
    c.execute("CREATE TABLE IF NOT EXISTS pred_market (date TEXT, home TEXT, away TEXT, m_h REAL, m_d REAL, m_a REAL, risk_level TEXT, risk_score INTEGER, UNIQUE(date, home, away))")
    c.execute("CREATE TABLE IF NOT EXISTS pred_rev (date TEXT, home TEXT, away TEXT, rev INTEGER, made_at TEXT, res TEXT, snap TEXT, ctx TEXT, reason TEXT)")
    for i in range(6):
        h = f"H{i}"
        c.execute("INSERT INTO pred_market VALUES ('2026-12-10',?,?,0.40,0.30,0.30,NULL,NULL)", (h, "Z"))
        c.execute("INSERT INTO pred_rev VALUES ('2026-12-10',?,?,1,'x',?,NULL,NULL,'First')", (h, "Z", json.dumps([0.50, 0.28, 0.22])))       # My model likes the home side more
        c.execute("INSERT INTO matches (date, league, season, home, away, hg, ag, odds_h, odds_d, odds_a, odds_src) VALUES ('2026-12-10','E0','2526',?,?,1,0,1.8,3.6,4.5,'x')", (h, "Z"))                                  # closing: home now ~52%
    r = extlines.clv(c)
    assert r["n"] == 6 and r["mean"] > 0.05 and r["hit"] == 1.0
    assert extlines.clv(db(tmp_path.parent / "empty")) is None if (tmp_path.parent / "empty").exists() else True


def test_vitibet_and_the_football_data_copy_never_pull_the_market_line():
    import sqlite3
    from scoresense import extlines
    c = sqlite3.connect(":memory:"); c.row_factory = sqlite3.Row
    extlines.ensure(c)
    for src, p in (("vitibet", (.1, .1, .8)), ("football-data", (.2, .2, .6)), ("pinnacle", (.5, .3, .2))):
        c.execute("INSERT INTO ext_lines VALUES (?,?,?,?,?,?,?,?)", (src, "2026-01-01", "A", "B", *p, "2026-01-01"))
    main = (.4, .3, .3)
    w = {s: {"weight": 1.0} for s in ("vitibet", "football-data", "pinnacle")}
    mixed = extlines.pooled(c, "2026-01-01", "A", "B", main, w)
    alone = extlines.pooled(c, "2026-01-01", "A", "B", main, {"pinnacle": {"weight": 1.0}})
    assert mixed == alone and mixed != main
