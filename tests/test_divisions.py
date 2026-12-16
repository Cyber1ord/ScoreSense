import math
import random
import sqlite3

import pytest

from scoresense import divisions as dv
from scoresense.db import init_schema


def test_tiers_come_from_the_league_code():
    assert dv.tier("E0") == 1 and dv.tier("E3") == 4 and dv.tier("SC1") == 2
    assert dv.tier("EX:ned.2") == 2 and dv.tier("EX:nor.1") == 1 and dv.tier("EX:usa.usl.1") == 2 and dv.tier("EX:usa.usl.l1") == 3
    assert dv.tier("EX:ned.cup") is None and dv.tier("EX:eng.fa") is None and dv.tier("OA:UEFA Champions League") is None
    assert dv.is_cup("EX:ned.cup") and not dv.is_cup("EX:ned.2") and dv.is_domestic("N1")
    assert dv.prior_offset("EX:ned.1") == 0 and dv.prior_offset("EX:ned.2") == -dv.TIER_STEP


def _world(true_gap_goals, n_cross=400, seed=3):
    """League A (tier 1) and league B (tier 2), 6 clubs each, ratings built from round robins; then cup games where A's clubs are really `true_gap_goals` better."""
    rnd = random.Random(seed)
    clubs_a, clubs_b = [f"A{i}" for i in range(6)], [f"B{i}" for i in range(6)]
    games, day = [], 0
    pw = lambda lam: sum(1 for _ in range(60) if rnd.random() < lam / 60)        # a cheap Poisson draw
    skill = {c: rnd.uniform(-.2, .2) for c in clubs_a + clubs_b}

    def play(h, a, boost_h=0.0, boost_a=0.0):
        return pw(max(.2, 1.4 + skill[h] + boost_h - skill[a] * .0)), pw(max(.2, 1.1 + skill[a] + boost_a))
    for rnd_i in range(8):
        for lg, cl in (("EX:ned.1", clubs_a), ("EX:ned.2", clubs_b)):
            for h in cl:
                for a in cl:
                    if h != a:
                        day += 1
                        hg, ag = play(h, a)
                        games.append((f"2024-{1 + day // 400:02d}-{1 + day % 28:02d}", lg, h, a, hg, ag, None))
    base = 2025
    for i in range(n_cross):
        h, a = rnd.choice(clubs_a), rnd.choice(clubs_b)
        if rnd.random() < .5:
            h, a = a, h
        ha = true_gap_goals if h.startswith("A") else 0.0
        aa = true_gap_goals if a.startswith("A") else 0.0
        hg, ag = play(h, a, ha, aa)
        games.append((f"{base}-{1 + i // 28 % 12:02d}-{1 + i % 28:02d}", "EX:ned.cup", h, a, hg, ag, None))
    return sorted(games, key=lambda g: g[0])


def test_the_offsets_are_learned_from_cup_results_not_fixed():
    close = dv.replay(_world(0.0))        # second tier really as good as the first
    wide = dv.replay(_world(1.5))         # first tier really far better
    gap = lambda st: st.offset("EX:ned.1") - st.offset("EX:ned.2")
    assert gap(close) < gap(wide)         # the learner told them apart
    assert gap(close) < dv.TIER_STEP      # lower-division wins closed the gap from its starting value
    assert gap(wide) > dv.TIER_STEP       # heavy losses widened it


def test_a_cross_league_prediction_uses_the_offsets_and_a_same_league_one_does_not():
    st = dv.replay(_world(1.0, n_cross=0))
    p = st.predict("A0", "B0")
    q = st.predict("A0", "A1")
    assert p["cross"] and not q["cross"] and p["tier_h"] == 1 and p["tier_a"] == 2
    assert abs(sum((p["h"], p["d"], p["a"])) - 1) < 1e-9 and p["gap"] != 0
    assert dv.label(p).startswith("Cross-division") and dv.label(q) is None
    assert st.predict("A0", "Nobody FC") is None                 # no league record: no guess


def test_each_prediction_uses_only_games_before_it():
    games = _world(1.0, n_cross=60)
    seen = {}
    dv.replay(games, on_cross=lambda g, p: seen.setdefault((g[0], g[2], g[3]), (p["h"], p["d"], p["a"])))
    cut = [g for g in games if g[1] != "EX:ned.cup"] + [g for g in games if g[1] == "EX:ned.cup"][:30]
    again = {}
    dv.replay(sorted(cut, key=lambda g: g[0]), on_cross=lambda g, p: again.setdefault((g[0], g[2], g[3]), (p["h"], p["d"], p["a"])))
    for k, v in again.items():
        assert v == pytest.approx(seen[k])                       # dropping later games changes nothing about earlier forecasts


def test_the_score_grid_follows_the_chances():
    st = dv.replay(_world(1.0, n_cross=0))
    p = st.predict("A0", "B1")
    g = dv.grid(p)
    assert g.shape == (9, 9) and g.sum() == pytest.approx(1)
    h = float(sum(g[i, j] for i in range(9) for j in range(9) if i > j))
    a = float(sum(g[i, j] for i in range(9) for j in range(9) if i < j))
    assert h - a == pytest.approx(p["h"] - p["a"], abs=0.01)


def test_evaluate_scores_cross_games_with_and_without_the_offsets_and_the_market():
    c = sqlite3.connect(":memory:"); c.row_factory = sqlite3.Row
    init_schema(c)
    for i, g in enumerate(_world(1.2, n_cross=150)):
        odds = (2.0, 3.4, 3.6) if g[1] == "EX:ned.cup" else (None, None, None)
        c.execute("INSERT OR IGNORE INTO matches (date, league, season, home, away, hg, ag, odds_h, odds_d, odds_a, odds_src) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                  (g[0], g[1], "x", g[2], g[3], g[4], g[5], *odds, "T" if odds[0] else None))
    c.commit()
    r = dv.evaluate(c)
    keys = {x["key"]: x for x in r["rows"]}
    assert r["n"] > 100 and r["n_market"] == r["n"] and {"xdiv", "plain", "market"} <= set(keys)
    assert keys["xdiv"]["ll"] < 1.2 and r["offsets"] and "weight" in r


def test_comparison_bar_shows_my_model_as_the_blend_and_the_app_model_apart():
    from scoresense import agree
    r = {"m_h": .90, "m_d": .07, "m_a": .03, "markets": {"h": .2, "d": .24, "a": .56}, "blend": (.90, .07, .03), "viti": None}
    j = agree.football(r)
    assert j["favs"]["My model"][0] == "h" and j["favs"]["App model"][0] == "a" and j["favs"]["Market"][0] == "h"
    same = agree.football({**r, "markets": {"h": .9, "d": .07, "a": .03}})
    assert "App model" not in same["favs"]


def test_weight_defaults_to_zero_and_round_trips():
    c = sqlite3.connect(":memory:"); c.row_factory = sqlite3.Row
    init_schema(c)
    assert dv.weight(c) == 0.0
    dv.save_weight(c, 0.4, {"n": 150})
    assert dv.weight(c) == pytest.approx(0.4)


def test_a_cup_tie_between_leagues_gets_the_division_model_and_a_tag():
    from scoresense.db import connect
    from scoresense.fixtures import fixture_rows
    c = connect(":memory:")
    init_schema(c)
    for g in _world(1.0, n_cross=40):
        c.execute("INSERT OR IGNORE INTO matches (date, league, season, home, away, hg, ag) VALUES (?,?,?,?,?,?,?)", (g[0], g[1], "x", g[2], g[3], g[4], g[5]))
    c.execute("INSERT INTO fixtures VALUES (?,?,?,?,?,?,?,?)", ("2026-06-01", "15:00", "EX:ned.cup", "A0", "B0", 1.3, 5.0, 9.0))
    c.execute("INSERT INTO fixtures VALUES (?,?,?,?,?,?,?,?)", ("2026-06-01", "17:00", "EX:ned.cup", "A1", "A2", 2.0, 3.4, 3.8))
    c.commit()
    rows = {r["home"]: r for r in fixture_rows(c, "2026-05-01")}
    x = rows["A0"]["xdiv"]
    assert x and x["tier_h"] == 1 and x["tier_a"] == 2 and x["label"].startswith("Cross-division")
    assert rows["A0"]["markets"]["h"] > rows["A0"]["markets"]["a"]          # the top-flight side is the favourite
    assert rows["A1"]["xdiv"] is None                                        # same league: no tag
    assert rows["A0"]["blend"][0] == pytest.approx(rows["A0"]["m_h"], abs=0.02)      # no proven share yet: Learned blend sits on the market line
    dv.save_weight(c, 0.5)
    again = {r["home"]: r for r in fixture_rows(c, "2026-05-01")}["A0"]
    assert again["blend"][0] != pytest.approx(rows["A0"]["blend"][0], abs=1e-6)          # a proven share moves it towards the division model
