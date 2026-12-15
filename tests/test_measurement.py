"""Odds history, prediction ledger, data-quality check, Match Intelligence score, and the blended My model chances."""
import sqlite3

from scoresense import dataquality, ledger, matchintel, mymodel, oddshist
from scoresense.db import init_schema


def _conn():
    c = sqlite3.connect(":memory:")
    c.row_factory = sqlite3.Row
    init_schema(c)
    return c


def _row(**kw):
    r = {"date": "2030-01-02", "home": "A", "away": "B", "league": "E0", "odds": {"h": 2.0, "d": 3.4, "a": 3.8},
         "m_h": .48, "m_d": .27, "m_a": .25, "p_h": .45, "p_d": .28, "p_a": .27, "blend": (.48, .27, .25), "unseen": [],
         "rest_h": 5, "rest_a": 6, "markets": {"h": .45, "d": .28, "a": .27}}
    r.update(kw)
    return r


def test_blend_uses_market_weight():
    import numpy as np
    grid = np.zeros((3, 3)); grid[1, 0], grid[0, 0], grid[0, 1] = .5, .3, .2          # home .5, draw .3, away .2
    (h, d, a), w = mymodel.blend_hda(grid, (.4, .3, .3), 0.5)
    assert w == 0.5 and abs(h - .45) < 1e-9 and abs(h + d + a - 1) < 1e-9
    assert mymodel.blend_hda(None, (.4, .3, .3), .2) == ((.4, .3, .3), 1.0)
    assert mymodel.blend_hda(grid, None, .2)[1] == 0.0
    assert mymodel.blend_hda(None, None, .2) == (None, None)


def test_odds_history_adds_only_changes():
    c = _conn()
    c.execute("INSERT INTO fixtures (league,date,time,home,away,odds_h,odds_d,odds_a) VALUES ('E0','2999-01-01','15:00','A','B',2.0,3.4,3.8)")
    assert oddshist.record_all(c, now="2999-01-01T09:00:00") == 3
    assert oddshist.record_all(c, now="2999-01-01T10:00:00") == 0          # nothing moved
    c.execute("UPDATE fixtures SET odds_h=1.9")
    assert oddshist.record_all(c, now="2999-01-01T11:00:00") == 1
    rows = c.execute("SELECT odds, observed_at FROM odds_snapshots WHERE selection='home' ORDER BY rowid").fetchall()
    assert [r[0] for r in rows] == [2.0, 1.9] and rows[0][1] < rows[1][1]


def test_ledger_keeps_history_and_skips_tiny_moves():
    c = _conn()
    r = _row()
    assert ledger.record_football(c, [r], now="t1") == 9                       # market, app and my model x 3 outcomes (no Elo in this row)
    assert ledger.record_football(c, [r], now="t2") == 0
    r2 = _row(m_h=.55, m_d=.22, m_a=.23)
    assert ledger.record_football(c, [r2], now="t3") == 3
    n = c.execute("SELECT COUNT(*) FROM prediction_ledger WHERE source='market' AND selection='home'").fetchone()[0]
    assert n == 2


def test_dataquality_flags_and_passes():
    assert dataquality.status(dataquality.check_row(_row(), "2030-01-01")) == "pass"
    bad = dataquality.check_row(_row(odds={"h": 0.9, "d": 3.4, "a": 3.8}), "2030-01-01")
    assert dataquality.status(bad) == "block"
    assert dataquality.status(dataquality.check_row(_row(m_h=.7), "2030-01-01")) == "block"       # sums to 1.22
    assert dataquality.status(dataquality.check_row(_row(odds={}), "2030-01-01")) == "warn"
    assert dataquality.status(dataquality.check_row(_row(date="2029-12-01"), "2030-01-01")) == "block"
    assert dataquality.status(dataquality.check_row(_row(unseen=["B"]), "2030-01-01")) == "warn"


def test_match_intel_penalties_and_label():
    clean = matchintel.score(_row(dq=[]), {"E0": 100}, {"feed_age_h": 1})
    assert clean["score"] == 100 and clean["label"] == "Clear" and clean["parts"] == []
    messy = matchintel.score(_row(dq=[("block", "x")], gap_top=12, split=True, move={"from": .4, "to": .5}), {"E0": 3}, {"feed_age_h": 50})
    assert messy["score"] < 40 and messy["label"] == "Careful"
    assert all(p > 0 and w for _, p, w in messy["parts"])
    assert 0 <= messy["score"] <= 100


def test_basketball_ai_news_moves_points_and_ledger_keeps_both_lines():
    from scoresense import ainews
    sh, sa = ainews.point_shifts(2, 0)
    assert sh < 0 < sa and ainews.point_shifts(9, 0) == ainews.point_shifts(3, 0)      # capped at 3 players
    assert ainews.point_shifts(0, 0) == (0.0, 0.0)
    c = _conn()
    m = {("2999-01-01", "A", "B"): {"p_home": .6, "p_home_base": .55, "pts_h": 110, "pts_a": 105, "total": 215, "margin": 5, "news": {"home_n": 0, "away_n": 2}}}
    assert ledger.record_basketball(c, m, now="t1") == 3                               # app home, app away, app_base home
    srcs = {r[0] for r in c.execute("SELECT source FROM prediction_ledger WHERE sport='basketball'")}
    assert srcs == {"app", "app_base"}
