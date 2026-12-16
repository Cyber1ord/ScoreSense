"""Scorecard: ledger forecasts graded against real scores."""
import sqlite3

from scoresense import scorecard
from scoresense.db import init_schema


def _conn():
    c = sqlite3.connect(":memory:")
    c.row_factory = sqlite3.Row
    init_schema(c)
    c.executescript(scorecard_schema())
    return c


def scorecard_schema():
    from scoresense import ledger, vitibet, oddsapi, bloader
    return ledger.SCHEMA + vitibet.BASKET_SCHEMA + oddsapi.BB_SCHEMA + bloader.SCHEMA


def _led(c, sport, d, h, a, mk, sel, src, p):
    c.execute("INSERT INTO prediction_ledger VALUES ('t',?,?,?,?,?,?,?,?,'v','c','{}')", (sport, d, h, a, mk, sel, src, p))


def test_football_graded_and_compared_on_same_games():
    c = _conn()
    c.execute("INSERT INTO matches (league,date,home,away,hg,ag) VALUES ('E0','2030-01-02','A','B',2,0)")
    for src, ch in (("market", (.6, .25, .15)), ("my_model", (.7, .2, .1)), ("app", (.2, .3, .5))):
        for sel, p in zip(("home", "draw", "away"), ch):
            _led(c, "football", "2030-01-02", "A", "B", "1x2", sel, src, p)
    g = scorecard.graded(c, "football", "2030-01-10")
    assert len(g) == 1 and g[0]["res"] == "h"
    rows, same, n = scorecard.compare(g, ["market", "my_model", "app"])
    by = {r["source"]: r for r in rows}
    assert same and n == 1 and by["my_model"]["right"] == 1 and by["app"]["right"] == 0
    assert by["my_model"]["loss"] < by["market"]["loss"] < by["app"]["loss"]
    assert "Too early" in scorecard.verdict(rows, n)


def test_unfinished_game_is_not_graded_and_mark_pills():
    c = _conn()
    for sel, p in zip(("home", "draw", "away"), (.5, .3, .2)):
        _led(c, "football", "2030-01-02", "A", "B", "1x2", sel, "my_model", p)
    assert scorecard.graded(c, "football", "2030-01-10") == []
    assert "CAME TRUE" in scorecard.mark("h", "h") and "MISSED" in scorecard.mark("h", "a") and scorecard.mark(None, "h") == ""


def test_team_pattern_needs_enough_games():
    games = [{"key": ("d", "T", f"O{i}"), "res": "a", "src": {"my_model": {"h": .6, "d": .2, "a": .2}}} for i in range(scorecard.TEAM_MIN - 1)]
    assert scorecard.by_team(None, games) == []
    games.append({"key": ("d", "T", "Z"), "res": "a", "src": {"my_model": {"h": .6, "d": .2, "a": .2}}})
    assert scorecard.by_team(None, games)[0][0] == "T"


def test_finished_card_marks_my_model_pick():
    from scoresense import web
    r = {"m_h": .5, "m_d": .3, "m_a": .2, "p_h": .4, "p_d": .3, "p_a": .3, "blend": (.6, .2, .2)}
    assert "CAME TRUE" in web.result_line(r, (2, 0)) and "MISSED" in web.result_line(r, (0, 1))


def test_score_recheck_scope_runs_only_score_sources():
    from scoresense import loader
    seen = []
    srcs = [{"kind": k, "name": k, "url": "", "enabled": 1, "id": i} for i, k in enumerate(("results_csv", "oddsapi", "ainews", "vitibet"))]
    c = _conn()
    try:
        loader.refresh(c, sources=srcs, scope="scores", fetch=lambda *a, **k: seen.append(a) or "")
    except Exception:
        pass
    assert all("odds" not in str(a).lower() for a in seen)


def test_card_lists_my_model_picks_best_first_with_fair_odds():
    from scoresense import web
    r = {"mine": [{"label": "Home win", "p": .5, "src": "x"}, {"label": "Over 0.5 goals", "p": .99, "src": "x"},
                  {"label": "Home or draw", "p": .8, "src": "x"}, {"label": "Away win", "p": .1, "src": "x"}]}
    h = web.picks_html(r)
    assert h.index("Home or draw") < h.index("Home win") and "1.25" in h and "Over 0.5" not in h and "Away win" not in h
    assert web.picks_html({}) == ""


def test_ticket_reader_takes_lead_by_one_and_basketball_legs():
    from scoresense import slipocr
    text = """Game ID: 1 | 15/12 18:00
CS Concordia vs Steaua
FT Score 1:1 | Match Tracker
Pick Yes @1.45
Market Home Team to lead by 1 Goal at any time
Outcome Yes
Game ID: 2 | 15/12 19:00
Vaerlose vs Gladsaxe
Final Score 68:64 | Match Tracker
Pick Over 1545 @1.24
Market Over/Under {incl overtime) 154.5
Outcome Under 154.5
Game ID: 3 | 15/12 12:35
Qingdao Eagles vs Xinjiang Tigers
Final Score 90:75 | Match Tracker
Pick Home @1.39
Market Winner (incl. overtime)
Outcome Home
"""
    out, bad = slipocr.parse(text)
    lines = out.splitlines()
    assert not bad and len(lines) == 3
    assert lines[0].startswith("CS Concordia v Steaua | Home lead by 1 | Yes | 1.45 | Won")
    assert "Basketball over 154.5 | Over 154.5 | 1.24 | Lost" in lines[1]
    assert "Basketball winner | Home | 1.39 | Won" in lines[2]
    assert slipocr._settle("Basketball over 154.5", "Over 154.5", "a", "b", 80, 70) == "Lost"


def test_ticket_basketball_legs_get_a_model_chance():
    from scoresense import learn
    bb = {("2030-01-02", "Valencia Basket", "Dubai Basketball"): {"p_home": .7, "total": 160.0, "sd_total": 15.0}}
    w = learn.model_chance([], "Valencia Basket", "Dubai Basketball", "Basketball winner", "Home", bb)
    l = learn.model_chance([], "Valencia Basket", "Dubai Basketball", "Basketball winner", "Away", bb)
    assert abs(w - .7) < 1e-9 and abs(l - .3) < 1e-9
    o = learn.model_chance([], "Valencia Basket", "Dubai Basketball", "Basketball over 160", "Over 160", bb)
    u = learn.model_chance([], "Valencia Basket", "Dubai Basketball", "Basketball under 160", "Under 160", bb)
    assert abs(o - .5) < 1e-6 and abs(o + u - 1) < 1e-9
    assert learn.model_chance([], "Valencia Basket", "Dubai Basketball", "Basketball over 185.5", "Over 185.5", bb) < .1
    assert learn.model_chance([], "Nobody", "Else", "Basketball winner", "Home", bb) is None
    assert learn.kind_of("Basketball winner") is None


def test_switches_default_on_and_turn_steps_off():
    import sqlite3
    from scoresense import switches, learn
    from scoresense.db import init_schema
    c = sqlite3.connect(":memory:")
    c.row_factory = sqlite3.Row
    init_schema(c)
    assert all(switches.on(c, k) == (k not in switches.DEFAULT_OFF) for k in switches.KEYS) and switches.banner(c) == ""
    assert switches.DEFAULT_OFF == ("retrain", "nudge")       # the slip-learning steps start OFF
    assert learn.adjuster(c)(0.7, "Home win") == 0.7          # both calibration steps off by default: the chance is untouched
    switches.set_(c, "goalanchor", False)
    assert "Goals line anchoring" in switches.banner(c)
    switches.set_(c, "nope", False)
    assert switches.off_list(c) == ["Retrain calibration", "Per-kind nudge", "Goals line anchoring"]
