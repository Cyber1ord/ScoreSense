"""Closing-line value, slip overlap check and model auditor."""
import sqlite3

from scoresense import edgecheck, oddshist
from scoresense.db import init_schema


def _conn():
    c = sqlite3.connect(":memory:")
    c.row_factory = sqlite3.Row
    init_schema(c)
    return c


def _track(c, pick, odds, day="2999-01-01", added="2998-12-30"):
    c.execute("INSERT INTO tracked (date,time,league,home,away,slip_pick,slip_src,odds_h,odds_d,odds_a,added_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
              (day, "15:00", "E0", "A", "B", pick, "market", odds[0], odds[1], odds[2], added))


def test_clv_compares_the_price_taken_with_the_last_price_seen():
    c = _conn()
    assert edgecheck.clv(c)["n"] == 0
    _track(c, "h", (2.10, 3.4, 3.8))
    c.execute("INSERT INTO fixtures (league,date,time,home,away,odds_h,odds_d,odds_a) VALUES ('E0','2999-01-01','15:00','A','B',2.10,3.4,3.8)")
    oddshist.record_all(c, now="2998-12-31T10:00:00")
    c.execute("UPDATE fixtures SET odds_h=1.90")
    oddshist.record_all(c, now="2999-01-01T09:00:00")        # the price shortened: the price taken was better than the close
    r = edgecheck.clv(c)
    assert r["n"] == 1 and abs(r["mean"] - (2.10 / 1.90 - 1)) < 1e-9 and r["beat"] == 1.0


def test_slip_overlap_flags_same_game_legs_and_caps_the_chance():
    c = _conn()
    mk = lambda t, h, a, m, p, odds, mp: c.execute("INSERT INTO my_picks (ticket,home,away,market,pick,odds,result,partial,model_p) VALUES (?,?,?,?,?,?,?,0,?)", (t, h, a, m, p, odds, "Pending", mp))
    mk("T1", "A", "B", "Over 1.5", "Yes", 1.3, .75); mk("T1", "A", "B", "Team over 0.5", "A", 1.2, .85); mk("T1", "C", "D", "Win/Draw/Win", "Home", 1.5, .6)
    mk("T2", "E", "F", "Win/Draw/Win", "Home", 1.5, .6); mk("T2", "G", "H", "Win/Draw/Win", "Away", 1.5, .6)
    r = edgecheck.slip_overlap(c)
    t1 = next(x for x in r if x["ticket"] == "T1")
    assert not any(x["ticket"] == "T2" for x in r)                  # different games, only 2 draw-exposed legs
    assert t1["same_game"] == ["A v B"] and abs(t1["ceiling"] - 0.75 * 0.6) < 1e-9 and abs(t1["naive"] - 0.75 * 0.85 * 0.6) < 1e-9


def test_auditor_waits_for_games_and_reports_the_lab():
    c = _conn()
    rows = edgecheck.audit(c)
    assert rows[0]["name"] == "App model" and rows[0]["state"] == "collecting"
    assert "Model auditor" in edgecheck.audit_card(c) and "Closing-line value" in edgecheck.clv_card(c)


def test_price_movement_is_logged_as_a_pre_kickoff_signal_away_minus_home():
    c = _conn()
    c.execute("INSERT INTO fixtures (league,date,time,home,away,odds_h,odds_d,odds_a) VALUES ('E0','2999-01-01','15:00','A','B',2.10,3.4,3.8)")
    oddshist.record_all(c, now="2998-12-31T10:00:00")
    assert c.execute("SELECT COUNT(*) FROM sig_log WHERE feat='move_diff'").fetchone()[0] == 0        # one price only: nothing has moved yet
    c.execute("UPDATE fixtures SET odds_h=1.90")
    oddshist.record_all(c, now="2999-01-01T09:00:00")

    def dv(h, d, a):
        t = 1 / h + 1 / d + 1 / a
        return (1 / h) / t, (1 / a) / t
    h0, a0 = dv(2.10, 3.4, 3.8)
    h1, a1 = dv(1.90, 3.4, 3.8)
    v = c.execute("SELECT value FROM sig_log WHERE feat='move_diff' AND home='A' AND away='B' AND day='2999-01-01'").fetchone()[0]
    assert abs(v - ((a1 - a0) - (h1 - h0))) < 1e-9 and v < 0           # the home side shortened, so away minus home fell
