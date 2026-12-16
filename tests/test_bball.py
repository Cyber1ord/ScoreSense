import numpy as np
import pandas as pd

from scoresense.bball import BasketModel, backtest


def make_games(n_days=160, seed=1, hca=2.5, base=110.0, noise=11.0):
    """Synthetic league: 8 teams with known offence/defence, everyone plays most days."""
    rng = np.random.default_rng(seed)
    teams = [f"T{i}" for i in range(8)]
    off = dict(zip(teams, np.linspace(-5, 5, 8)))
    dfn = dict(zip(teams, np.linspace(4, -4, 8)))      # positive = leaks points
    rows = []
    day0 = pd.Timestamp("2025-10-20")
    for d in range(n_days):
        order = rng.permutation(teams)
        for i in range(0, 8, 2):
            h, a = order[i], order[i + 1]
            ph = base + hca / 2 + off[h] - dfn[a] / 2 + rng.normal(0, noise / 1.4)
            pa = base - hca / 2 + off[a] - dfn[h] / 2 + rng.normal(0, noise / 1.4)
            rows.append({"date": day0 + pd.Timedelta(days=d), "home": h, "away": a, "hp": round(ph), "ap": round(pa)})
    return pd.DataFrame(rows), off, dfn


def test_fit_recovers_home_edge_and_team_strength_order():
    g, off, dfn = make_games()
    m = BasketModel().fit(g, as_of=g["date"].max() + pd.Timedelta(days=1))
    assert 1.0 < m.home_edge < 4.5                      # true 2.5
    strong, weak = m.predict("T7", "T0"), m.predict("T0", "T7")
    assert strong["p_home"] > 0.7 and weak["p_home"] < 0.45
    assert strong["pts_h"] > strong["pts_a"] and strong["margin"] > 0


def test_probabilities_are_consistent_and_unseen_team_is_flagged():
    g, *_ = make_games()
    m = BasketModel().fit(g, as_of=g["date"].max() + pd.Timedelta(days=1))
    p = m.predict("T3", "T4")
    assert abs(p["p_home"] + p["p_away"] - 1) < 1e-9
    assert 150 < p["total"] < 280
    q = m.predict("T3", "Nobody")
    assert q["unseen"] == ["Nobody"]


def test_back_to_back_costs_points():
    g, *_ = make_games(n_days=200)
    m = BasketModel().fit(g, as_of=g["date"].max() + pd.Timedelta(days=1))
    rested = m.predict("T3", "T4", rest_h=3, rest_a=3)["margin"]
    tired = m.predict("T3", "T4", rest_h=1, rest_a=3)["margin"]
    assert tired <= rested


def test_walk_forward_beats_coin_flip_with_sane_scores():
    g, *_ = make_games(n_days=200)
    res = backtest(g, start="2026-02-01", step_days=14)
    assert res["n"] > 100 and res["logloss"] < 0.66 and res["acc"] > 0.6
    assert res["margin_mae"] < 14


def test_find_team_matches_site_spellings():
    from scoresense.bball import find_team
    teams = {"FC Bayern Munich", "Hapoel IBI Tel Aviv", "LDLC ASVEL Villeurbanne", "Armani Olimpia Milan", "Valencia Basket", "Real Madrid", "Paris Basketball"}
    assert find_team("Bayern", teams) == "FC Bayern Munich"
    assert find_team("Hapoel Tel Aviv", teams) == "Hapoel IBI Tel Aviv"
    assert find_team("Lyon-Villeurbanne", teams) == "LDLC ASVEL Villeurbanne"        # via alias
    assert find_team("Olimpia Milano", teams) == "Armani Olimpia Milan"              # via alias
    assert find_team("Valencia", teams) == "Valencia Basket" and find_team("Paris", teams) == "Paris Basketball"
    assert find_team("Real", teams) == "Real Madrid"
    assert find_team("Nobody FC", teams) is None


def test_old_sponsor_names_are_folded_into_the_current_club_name():
    from scoresense import bloader
    data = [{"played": True, "utcDate": "2025-01-01T19:00:00Z", "local": {"club": {"name": "EA7 Emporio Armani Milan"}, "score": 80},
             "road": {"club": {"name": "Maccabi Playtika Tel Aviv"}, "score": 70}}]
    r = bloader.parse_euro(data, "EuroLeague")[0]
    assert (r["home"], r["away"]) == ("Armani Olimpia Milan", "Maccabi Rapyd Tel Aviv")


def test_predict_upcoming_saves_once_and_grades_model_against_vitibet(tmp_path):
    from scoresense import bball, bloader, vitibet
    from scoresense.db import connect, init_schema
    c = connect(str(tmp_path / "t.db")); init_schema(c)
    g, *_ = make_games(n_days=120)
    bloader.save(c, [{"date": str(r.date.date()), "league": "NBA", "home": f"City {r.home}", "away": f"City {r.away}", "hp": r.hp, "ap": r.ap}
                     for r in g.itertuples()])
    vitibet.save_basket(c, [{"date": "2026-03-01", "time": "20:00", "league": "United States: NBA", "home": "City T7", "away": "City T0", "fid": "1",
                             "idx": 5.0, "p1": .4, "px": .03, "p2": .57, "tip": "2", "pts": (100, 105), "final": None}])
    out = bball.predict_upcoming(c, "2026-02-20")
    p = out[("2026-03-01", "City T7", "City T0")]
    assert p["family"] == "NBA" and p["p_home"] > 0.6          # the strong team is at home, Vitibet picked the other side
    bball.predict_upcoming(c, "2026-02-20")
    assert c.execute("SELECT COUNT(*) FROM bb_pred").fetchone()[0] == 1
    vitibet.save_basket(c, [{"date": "2026-03-01", "time": "20:00", "league": "x", "home": "City T7", "away": "City T0", "fid": "1", "idx": 5.0,
                             "p1": .4, "px": .03, "p2": .57, "tip": "2", "pts": (100, 105), "final": (110, 99)}])
    d = bball.duel(c)
    assert d == {"n": 1, "model": 1, "vitibet": 0}


def test_ncaa_win_chances_are_pulled_towards_even_and_other_competitions_are_not():
    import pandas as pd
    from scoresense import bball
    assert bball.FAMILY_SCALE == {"NCAA": 0.73}
    g = pd.DataFrame({"date": pd.to_datetime(["2026-01-01", "2026-01-03", "2026-01-05", "2026-01-07"] * 5),
                      "home": ["A", "B", "A", "B"] * 5, "away": ["B", "A", "B", "A"] * 5,
                      "hp": [100, 90, 105, 88] * 5, "ap": [80, 85, 82, 90] * 5})
    asof = g["date"].max() + pd.Timedelta(days=1)
    full = bball.BasketModel().fit(g, as_of=asof).predict("A", "B")
    ncaa = bball.BasketModel(p_scale=0.73).fit(g, as_of=asof).predict("A", "B")
    assert full["p_home"] > 0.5 and 0.5 < ncaa["p_home"] < full["p_home"]        # same margin, less sure
    assert ncaa["margin"] == full["margin"] and ncaa["sd_margin"] == full["sd_margin"]   # points and spreads untouched
