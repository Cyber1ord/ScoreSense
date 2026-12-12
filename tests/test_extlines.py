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
