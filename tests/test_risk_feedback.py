import numpy as np
import pandas as pd

from scoresense import feedback, risk
from scoresense.db import connect, init_schema


def row(**kw):
    base = {"markets": {"h": 0.6, "d": 0.25, "a": 0.15}, "m_h": 0.58, "m_d": 0.26, "m_a": 0.16, "gap_top": 2.0, "unseen": [], "recent_h": 40, "recent_a": 40,
            "rest_h": 6, "rest_a": 5, "odds": {"h": 1.7, "d": 3.9, "a": 6.0}, "best": {}, "viti": None, "elo": None}
    base.update(kw)
    return base


def test_clean_game_is_low_risk_and_warnings_add_up():
    assert risk.assess(row())["level"] == "Low"
    r = risk.assess(row(split=True, rest_h=1, odds=None, markets={"h": 0.38, "d": 0.32, "a": 0.30}, m_h=0.38, m_d=0.32, m_a=0.30))
    assert r["level"] == "High" and any("toss-up" in t for t in r["reasons"]) and any("split" in t for t in r["reasons"])
    thin = risk.assess(row(recent_h=5, unseen=["X"]))                    # little history is a label, never points: the chance shown is the market's
    assert thin["score"] == risk.assess(row())["score"] and any("thin history" in t for t in thin["reasons"])
    assert risk.assess(row(gap_top=12.0))["score"] == risk.assess(row())["score"]
    assert "thin history" in " ".join(risk.assess(row(markets=None, elo={"h": .4, "d": .3, "a": .3}, m_h=None, odds=None))["reasons"])
    assert risk.assess(row(), news_n=3)["score"] == risk.assess(row())["score"] + 1


def _db(tmp_path):
    c = connect(str(tmp_path / "f.db")); init_schema(c)
    return c


def test_graded_predictions_and_weekly_log(tmp_path):
    c = _db(tmp_path)
    c.execute("INSERT INTO matches(date,league,season,home,away,hg,ag) VALUES ('2026-12-01','E0','s','A','B',2,0)")
    c.execute("INSERT INTO matches(date,league,season,home,away,hg,ag) VALUES ('2026-12-02','E0','s','C','D',0,1)")
    c.execute("INSERT INTO predictions VALUES ('t','2026-12-01','E0','A','B',0.6,0.25,0.15,'dc-v2')")
    c.execute("INSERT INTO predictions VALUES ('t','2026-12-02','E0','C','D',0.5,0.3,0.2,'dc-v2')")
    c.execute("INSERT INTO pred_market VALUES ('2026-12-01','A','B',0.55,0.27,0.18,'Low',1)")
    c.commit()
    ev = feedback.evaluate(c)
    assert ev["n"] == 2 and ev["n_market"] == 1 and ev["app_hit"] == 0.5 and ev["by_risk"]["Low"] == (1, 1)
    assert [t["res"] for t in feedback.graded_predictions(c)] == [2, 0]
    note = feedback.self_check(c, "2026-12-10")
    assert note and len(feedback.history(c)) == 1
    assert feedback.self_check(c, "2026-12-12") is None             # weekly: not again so soon


def test_self_check_never_changes_the_fade_speed(tmp_path):
    c = _db(tmp_path)
    before = feedback.half_life(c)
    feedback.self_check(c, "2026-12-10")
    assert feedback.half_life(c) == before and not hasattr(feedback, "tune_half_life")
    c.execute("INSERT OR REPLACE INTO settings VALUES ('dc_half_life','333')")
    assert feedback.half_life(c) == 333.0


def test_calibration_scores_bins_and_goals(tmp_path):
    c = _db(tmp_path)
    c.execute("INSERT INTO matches(date,league,season,home,away,hg,ag) VALUES ('2026-12-01','E0','s','A','B',2,1)")
    c.execute("INSERT INTO predictions VALUES ('t','2026-12-01','E0','A','B',0.5,0.3,0.2,'dc-v2')")
    c.execute("INSERT INTO pred_market VALUES ('2026-12-01','A','B',0.6,0.25,0.15,'Low',1)")
    g = np.zeros((6, 6)); g[2, 1] = 0.5; g[0, 0] = 0.3; g[1, 0] = 0.2
    feedback.save_goals(c, {"date": "2026-12-01", "home": "A", "away": "B"}, g)
    c.commit()
    cal = feedback.calibration(c)
    # home win happened: Brier = (0.5-1)^2 + 0.3^2 + 0.2^2 = 0.38; RPS = 0.5*((0.5-1)^2 + (0.8-1)^2) = 0.145
    assert abs(cal["app"]["brier"] - 0.38) < 1e-9 and abs(cal["app"]["rps"] - 0.145) < 1e-9
    assert cal["market"]["n"] == 1 and cal["market"]["brier"] < cal["app_same"]["brier"]
    assert sum(b["n"] for b in cal["bins"]) == 3 and "E0" in cal["leagues"]
    gl = cal["goals"]                                  # 2-1 happened: over 2.5 yes, both scored yes, 2-1 was the top scoreline
    assert gl["top1"] == 1.0 and gl["top3"] == 1.0 and abs(gl["o25_brier"] - 0.25) < 1e-9 and gl["btts_hit"] == 1.0
    assert abs(gl["mae"] - 1.3) < 1e-9                 # expected 1.2 + 0.5 goals, 3 scored
    feedback.save_goals(c, {"date": "2026-12-01", "home": "A", "away": "B"}, g)   # saved once only
    assert c.execute("SELECT COUNT(*) FROM pred_goals").fetchone()[0] == 1
    e = connect(str(tmp_path / "empty.db")); init_schema(e)
    assert feedback.calibration(e)["n"] == 0 and feedback.calibration(e)["goals"] is None


def test_draws_report_groups_by_draw_chance_and_checks_draw_watch(tmp_path):
    from scoresense import modelreport
    c = _db(tmp_path)
    games = [("A", "B", 0.20, 0.21, 1, 0), ("C", "D", 0.25, 0.24, 1, 1), ("E", "F", 0.30, 0.22, 2, 2), ("G", "H", 0.31, 0.30, 0, 2)]
    for i, (h, a, pd, md, hg, ag) in enumerate(games):
        day = f"2026-12-0{i + 1}"
        c.execute("INSERT INTO matches(date,league,season,home,away,hg,ag) VALUES (?,?,?,?,?,?,?)", (day, "E0", "s", h, a, hg, ag))
        c.execute("INSERT INTO predictions VALUES ('t',?,?,?,?,?,?,?,'dc-v2')", (day, "E0", h, a, (1 - pd) / 2, pd, (1 - pd) / 2))
        c.execute("INSERT INTO pred_market VALUES (?,?,?,?,?,?,'Low',1)", (day, h, a, (1 - md) / 2, md, (1 - md) / 2))
    c.commit()
    d = modelreport.draws(c)
    assert [(r["name"], r["n"], r["drew"]) for r in d["app"]] == [("Under 22%", 1, 0.0), ("22 to 27%", 1, 1.0), ("27% and over", 2, 0.5)]
    assert d["watch"]["n"] == 2 and d["watch"]["drew"] == 1                      # the 30% game and the 31% game
    assert "Draws: do the chances come true?" in modelreport._draws_card(c)
    assert "Draw watch games only: 2 games, 1 drew (50%)" in modelreport._draws_card(c)


def test_only_a_named_bookmakers_price_counts_as_bookmakers_disagreeing():
    """football-data's highest price has no bookmaker name and covers every division: it is there to compare prices with, not to raise a game's risk."""
    base = {"odds": {"h": 2.0, "d": 3.4, "a": 3.8}, "rest_h": 6, "rest_a": 6, "recent_h": 30, "recent_a": 30, "unseen": [], "markets": None, "m_h": 0.48, "m_d": 0.28, "m_a": 0.24}
    said = lambda bk: any("disagree" in w for w in risk.assess(dict(base, best={"h": (2.3, bk)}), 0)["reasons"])
    assert said("Bet365") and not said("")
