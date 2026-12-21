"""Speed-ups that must not change any number: batched Shin margin removal, indexes, and work done once per run instead of once per game."""
import numpy as np
import pytest

from scoresense import apifootball, residual
from scoresense.backtest import shin, shin_many
from scoresense.db import connect, init_schema
from scoresense.fixtures import fixture_rows
from tests.test_web import TODAY, seed


def test_shin_many_matches_shin():
    rng = np.random.default_rng(7)
    fair = rng.dirichlet([2.0, 1.3, 1.6], 2000)
    odds = [tuple(x) for x in 1 / (fair * rng.uniform(1.0, 1.15, (2000, 1)))]
    odds += [(1.01, 15.0, 40.0), (3.0, 3.0, 3.0), (2.0, 4.0, 4.0), (3.2, 3.2, 3.2)]   # very short favourite, no margin, margin below zero
    got = np.array(shin_many(odds))
    want = np.array([shin(*o) for o in odds])
    assert np.abs(got - want).max() < 1e-10
    assert shin_many([]) == []


def test_lookups_made_per_game_use_an_index(tmp_path):
    c = connect(str(tmp_path / "t.db"))
    init_schema(c)
    plans = {
        "league history": ("SELECT date, home, away FROM matches WHERE league = ? AND date < ?", ("E0", TODAY)),
        "rest days": ("SELECT MAX(date) FROM matches WHERE (home=? OR away=?) AND date < ?", ("A", "A", TODAY)),
        "saved prediction": ("SELECT 1 FROM predictions WHERE fixture_date=? AND home=? AND away=? AND model_version=?", (TODAY, "A", "B", "v")),
    }
    for name, (sql, args) in plans.items():
        plan = " ".join(str(r[-1]) for r in c.execute("EXPLAIN QUERY PLAN " + sql, args))
        assert "INDEX" in plan, (name, plan)
    from scoresense import extlines
    extlines.ensure(c)
    plan = " ".join(str(r[-1]) for r in c.execute("EXPLAIN QUERY PLAN SELECT * FROM line_hist WHERE date=? AND home=? AND away=?", (TODAY, "A", "B")))
    assert "INDEX" in plan


def test_fixture_rows_asks_residual_and_news_once_per_run(tmp_path, monkeypatch):
    path = str(tmp_path / "t.db")
    seed(path)
    c = connect(path)
    init_schema(c)
    calls = {"state": 0, "news": 0}
    real_state, real_news = residual.state, apifootball.news_for

    def counting_state(conn):
        calls["state"] += 1
        return real_state(conn)

    def counting_news(*a):
        calls["news"] += 1
        return real_news(*a)
    monkeypatch.setattr(residual, "state", counting_state)
    monkeypatch.setattr(apifootball, "news_for", counting_news)
    rows = fixture_rows(c, TODAY)
    assert len(rows) >= 4
    assert calls["state"] == 1
    assert calls["news"] == len(rows)


def test_adjust_with_a_given_state_is_the_same_as_without(tmp_path):
    c = connect(str(tmp_path / "t.db"))
    init_schema(c)
    k = (0.5, 0.3, 0.2)
    assert residual.adjust(c, k, 3, 7) == residual.adjust(c, k, 3, 7, st=residual.state(c))
    live = ({"live": True, "features": list(residual.BASE)}, np.full((3, 2), 0.1), None)
    out = residual.adjust(c, k, 3, 7, st=live)
    assert out != k and pytest.approx(sum(out)) == 1.0


def test_logged_signals_reach_my_model_only_and_only_when_admitted(tmp_path, monkeypatch):
    path = str(tmp_path / "t.db")
    seed(path)
    c = connect(path)
    init_schema(c)
    base = [r for r in fixture_rows(c, TODAY) if r["m_h"] is not None]
    assert base
    g = base[0]
    residual.log_signal(c, g["date"], g["home"], g["away"], "af_out_diff", 3.0)
    c.commit()
    seen = []
    real = residual.adjust

    def spy(conn, k, rh, ra, extra=None, st=None):
        seen.append(dict(extra or {}))
        return real(conn, k, rh, ra, extra, st=st)
    monkeypatch.setattr(residual, "adjust", spy)
    fixture_rows(c, TODAY)
    assert any(e.get("af_out_diff") == 3.0 for e in seen)                 # the saved value is handed to the correction
    after = next(r for r in fixture_rows(c, TODAY) if r["home"] == g["home"] and r["away"] == g["away"])
    assert (after["m_h"], after["m_d"], after["m_a"]) == (g["m_h"], g["m_d"], g["m_a"])     # the market line itself is never changed
