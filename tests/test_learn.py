import sqlite3

import pytest

from scoresense import learn, mypicks


def db():
    c = sqlite3.connect(":memory:")
    c.row_factory = sqlite3.Row
    c.execute("CREATE TABLE settings (key TEXT PRIMARY KEY, value TEXT)")
    c.executescript(mypicks.SCHEMA)
    mypicks.migrate(c)
    return c


ROWS = [{"date": "2026-12-11", "home": "Benfica", "away": "Famalicao", "breakdown": [
    {"title": "Result", "rows": [{"label": "Home win", "p": 0.80, "src": "Market"}, {"label": "Home or away", "p": 0.85, "src": "Market"}]},
    {"title": "Leads by 1 goal at any time (1UP)", "rows": [{"label": "Home leads by 1 at any time", "p": 0.84, "src": "Estimate"}]},
    {"title": "Team to score", "rows": [{"label": "Away team to score", "p": 0.62, "src": "App"}, {"label": "Home team over 1.5", "p": 0.7, "src": "App"}]},
    {"title": "Match goals", "rows": [{"label": "Over 1.5 goals", "p": 0.88, "src": "App"}]}]}]


@pytest.mark.parametrize("market,pick,label", [
    ("Win/Draw/Win", "Home", "Home win"), ("Win with 1UP", "Home", "Home win"), ("Win with 2UP", "Away", "Away win"),
    ("Double chance", "Home or Away", "Home or away"), ("Double chance 1UP", "Draw or Away", "Draw or away"),
    ("Home lead by 1", "Yes", "Home leads by 1 at any time"), ("Away lead by 1", "Yes", "Away leads by 1 at any time"),
    ("Team over 0.5", "Famalicao O0.5", "Away team to score"), ("Team over 0.5", "Benfica O0.5", "Home team to score"),
    ("Team over 1.5", "Benfica Over 1.5", "Home team over 1.5"),
    ("Over 1.5", "Over 1.5", "Over 1.5 goals"), ("Over 1.5 early goals", "Over 1.5 early goals", "Over 1.5 goals"),
    ("Match over 0.5", "Over 0.5", "Over 0.5 goals"), ("Over 3.5", "Over 3.5", "Over 3.5 goals"),
    ("Both halves under 1.5", "No", "Both halves under 1.5: No"), ("Home win either half", "Yes", "Home wins either half"),
])
def test_a_slip_leg_maps_to_the_model_option_it_is(market, pick, label):
    assert learn.leg_label(market, pick, "Benfica", "Famalicao") == label


def test_unknown_legs_have_no_label():
    assert learn.leg_label("Corners over 9.5", "Over", "A", "B") is None
    assert learn.leg_label("Win/Draw/Win", "Draw", "A", "B") is None


def test_model_chance_finds_the_match_by_team_names_and_the_option_by_label():
    assert learn.model_chance(ROWS, "Benfica", "Famalicao", "Win with 1UP", "Home") == pytest.approx(0.80)
    assert learn.model_chance(ROWS, "benfica", "FAMALICAO", "Over 1.5", "Over 1.5") == pytest.approx(0.88)
    assert learn.model_chance(ROWS, "Benfica", "Famalicao", "Home lead by 1", "Yes") == pytest.approx(0.84)
    assert learn.model_chance(ROWS, "Porto", "Braga", "Over 1.5", "Over 1.5") is None
    assert learn.model_chance(ROWS, "Benfica", "Famalicao", "Corners", "Over") is None
    assert learn.model_chance([], "A", "B", "Over 1.5", "Over 1.5") is None


def test_adding_a_slip_stores_the_model_chance_of_each_leg():
    c = db()
    chance = lambda h, a, m, p: learn.model_chance(ROWS, h, a, m, p)
    n, bad = mypicks.add_slip(c, "T1", "11/12", "Benfica v Famalicao | Win with 1UP | Home | 1.20\nPorto v Braga | Over 1.5 | Over 1.5 | 1.2", chance_fn=chance)
    assert (n, bad) == (2, [])
    got = {r["home"]: r["model_p"] for r in c.execute("SELECT home, model_p FROM my_picks")}
    assert got["Benfica"] == pytest.approx(0.80) and got["Porto"] is None


def test_migrate_adds_the_column_to_an_old_table_once():
    c = sqlite3.connect(":memory:")
    c.execute("CREATE TABLE my_picks (ticket TEXT, placed TEXT, kick TEXT, home TEXT, away TEXT, market TEXT, pick TEXT, odds REAL, score TEXT, result TEXT, partial INTEGER)")
    mypicks.migrate(c)
    mypicks.migrate(c)
    assert "model_p" in [r[1] for r in c.execute("PRAGMA table_info(my_picks)")]


def put(c, n, p, wins, market="Over 1.5", team="X"):
    pick = "No" if market.startswith("Both") else "Over 1.5"
    for i in range(n):
        c.execute("INSERT INTO my_picks (ticket,placed,kick,home,away,market,pick,odds,score,result,partial,model_p) VALUES (?,?,?,?,?,?,?,?,?,?,0,?)",
                  ("t", "d", "d", f"{team}{i}", "Y", market, pick, 1.2, "", "Won" if i < wins else "Lost", p))
    c.commit()


def test_nothing_changes_until_there_are_20_graded_picks_of_a_kind():
    c = db()
    put(c, 19, 0.70, 19)
    assert learn.adjustments(c) == {}
    rep = {r["kind"]: r for r in learn.report(c)}
    assert rep["Match goals"]["n"] == 19 and rep["Match goals"]["shift"] == 0


def test_with_20_picks_the_shift_is_hit_rate_minus_model_chance_capped_at_5_points():
    c = db()
    put(c, 20, 0.80, 18)          # won 90% where the model said 80%: +10 points, capped at +5
    assert learn.adjustments(c) == {"Match goals": pytest.approx(0.05)}
    d = db()
    put(d, 40, 0.80, 30, market="Both halves under 1.5")   # 75% vs 80%: -5 points
    assert learn.adjustments(d)["Halves"] == pytest.approx(-0.05)
    e = db()
    put(e, 40, 0.80, 33)          # 82.5% vs 80%: +2.5 points, under the cap
    assert learn.adjustments(e)["Match goals"] == pytest.approx(0.025)


def test_void_and_pending_and_unmatched_legs_are_not_counted():
    c = db()
    put(c, 30, 0.8, 24)
    c.execute("UPDATE my_picks SET result='Void' WHERE rowid<=5")
    c.execute("UPDATE my_picks SET model_p=NULL, odds=NULL WHERE rowid>25")      # no chance saved and no odds: nothing to compare with
    c.commit()
    rep = {r["kind"]: r for r in learn.report(c)}
    assert rep["Match goals"]["n"] == 20


def test_apply_moves_a_chance_by_the_shift_for_its_kind_and_keeps_it_a_chance():
    adj = {"Match goals": 0.05, "Halves": -0.05}
    assert learn.apply(0.90, "Match goals", adj) == pytest.approx(0.95)
    assert learn.apply(0.99, "Match goals", adj) == pytest.approx(0.99)      # never above 99%
    assert learn.apply(0.52, "Halves", adj) == pytest.approx(0.47)
    assert learn.apply(0.03, "Halves", adj) == pytest.approx(0.01)           # never below 1%
    assert learn.apply(0.70, "Result", adj) == pytest.approx(0.70)


def test_old_slips_and_slips_added_after_the_game_train_it_through_their_odds():
    c = db()
    for i in range(30):
        c.execute("INSERT INTO my_picks (ticket,placed,kick,home,away,market,pick,odds,score,result,partial,model_p) VALUES (?,?,?,?,?,?,?,?,?,?,0,NULL)",
                  ("t", "d", "d", f"A{i}", "B", "Over 1.5", "Over 1.5", 1.25, "", "Won" if i < 27 else "Lost"))
    c.commit()
    rep = {r["kind"]: r for r in learn.report(c)}["Match goals"]
    assert rep["n"] == 30 and rep["from_odds"] == 30 and rep["model"] == pytest.approx(1 / 1.25 / 1.05)
    assert learn.adjustments(c)["Match goals"] == pytest.approx(0.05)      # won 90% where the odds said 76%


def test_a_saved_chance_is_used_in_place_of_the_odds_when_a_leg_has_one():
    c = db()
    put(c, 20, 0.80, 16)
    rep = {r["kind"]: r for r in learn.report(c)}["Match goals"]
    assert rep["from_odds"] == 0 and rep["model"] == pytest.approx(0.80)


def test_a_slip_line_can_carry_the_my_model_chance_it_was_picked_from():
    from scoresense import mypicks
    c = db()
    added, bad = mypicks.add_slip(c, "626899", "10/12", "Leicester v Sheffield Wednesday | Team over 0.5 | Leicester O0.5 | 1.08 | 82%\n"
                                  "Benfica v OFI Crete | Win with 1UP | Home | 1.03 | 92\nMC Alger v ES Setif | Team over 0.5 | MC Alger O0.5 | 1.37")
    assert added == 3 and not bad
    got = {r["home"]: r["model_p"] for r in c.execute("SELECT home, model_p FROM my_picks")}
    assert got["Leicester"] == pytest.approx(0.82) and got["Benfica"] == pytest.approx(0.92) and got["MC Alger"] is None
    assert mypicks.add_slip(c, "9", "d", "A v B | Over 1.5 | Over 1.5 | 1.2 | 150%")[1] == ["A v B | Over 1.5 | Over 1.5 | 1.2 | 150%"]   # not a chance
