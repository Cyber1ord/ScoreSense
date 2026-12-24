"""Cup ties: clubs that share no league, put on one scale by the closing prices of their past games."""
import math

import numpy as np
import pandas as pd
import pytest

from scoresense import cupline, divisions
from scoresense.db import connect, init_schema
from scoresense.fixtures import fixture_rows

DAY = pd.Timestamp("2026-08-01")
A, B = [f"Alpha {i}" for i in range(8)], [f"Beta {i}" for i in range(8)]


def price(lh, la, margin=1.05):
    """The bookmaker's (home, draw, away) prices when it expects these goals."""
    p = lambda m: [math.exp(-m) * m ** k / math.factorial(k) for k in range(12)]
    g = np.outer(p(lh), p(la))
    return tuple(1 / (margin * x / g.sum()) for x in (np.tril(g, -1).sum(), np.trace(g), np.triu(g, 1).sum()))


def world(gap=.4, cup_games=24, seed=5, goals=1.0):
    """Two leagues of eight clubs with true strengths; Alpha's league is `gap` (log goals) stronger. League games every week, a cup game between them now and then."""
    rng = np.random.default_rng(seed)
    s = {**dict(zip(A, np.linspace(-.35, .35, 8))), **dict(zip(B, np.linspace(-.35, .35, 8)))}
    lift = {**{c: gap / 2 for c in A}, **{c: -gap / 2 for c in B}}
    rows = []

    def play(day, lg, h, a, level, more=1.0):
        d = s[h] - s[a] + (lift[h] - lift[a] if level else 0)
        lh, la = 1.45 * math.exp(d), 1.15 * math.exp(-d)
        rows.append((day, lg, h, a, int(rng.poisson(lh * more)), int(rng.poisson(la * more)), *price(lh, la)))
    for w in range(20):
        for lg, clubs in (("EX:ned.1", A), ("EX:ned.2", B)):
            c = rng.permutation(clubs)
            for h, a in zip(c[::2], c[1::2]):
                play(DAY + pd.Timedelta(days=7 * w), lg, h, a, False)
    for k in range(cup_games):
        h, a = rng.choice(A), rng.choice(B)
        h, a = (h, a) if rng.random() < .5 else (a, h)
        play(DAY + pd.Timedelta(days=30 + 4 * k), "EX:ned.cup", h, a, True, goals)
    g = pd.DataFrame(rows, columns=["date", "league", "home", "away", "hg", "ag", "odds_h", "odds_d", "odds_a"])
    return g.drop_duplicates(["date", "home", "away"]).sort_values("date", kind="stable").reset_index(drop=True), s


def model(g, day=None):
    return cupline.Cups(g, {}, day or g["date"].max() + pd.Timedelta(days=1))


def truth(s, h, a, gap):
    d = s[h] - s[a] + (gap if h in A else -gap) * (0 if (h in A) == (a in A) else 1)
    o = price(1.45 * math.exp(d), 1.15 * math.exp(-d), 1.0)
    return tuple(1 / x for x in o)


@pytest.mark.parametrize("gap", [0.0, .3, .7])
def test_the_distance_between_two_leagues_is_read_from_priced_cup_games(gap):
    g, s = world(gap)
    m = model(g)
    for h, a in (("Alpha 6", "Beta 6"), ("Beta 2", "Alpha 4"), ("Alpha 1", "Beta 7")):
        p, t = m.predict("EX:ned.cup", h, a), truth(s, h, a, gap)
        assert (p["h"], p["d"], p["a"]) == pytest.approx(t, abs=.05) and p["new"] == [] and p["leagues"] == tuple("EX:ned.1" if c in A else "EX:ned.2" for c in (h, a))


def test_two_clubs_of_one_league_need_no_distance():
    g, s = world(.7)
    p = model(g).predict("EX:ned.cup", "Alpha 7", "Alpha 0")
    assert (p["h"], p["d"], p["a"]) == pytest.approx(truth(s, "Alpha 7", "Alpha 0", .7), abs=.04)


def test_the_day_itself_and_later_are_never_read():
    g, _ = world()
    day = pd.Timestamp("2026-10-20")
    twisted = g.copy()
    twisted.loc[twisted["date"] >= day, ["odds_h", "odds_a", "hg"]] = [1.01, 40.0, 9]
    a, b = (model(x, day).predict("EX:ned.cup", "Alpha 3", "Beta 3") for x in (g, twisted))
    assert a == b


def test_a_club_from_outside_the_leagues_is_known_by_its_earlier_cup_prices():
    g, s = world()
    extra = [(DAY + pd.Timedelta(days=40 + 9 * k), "EX:ned.cup", *(("Alpha 4 U21", b) if k % 2 else (b, "Alpha 4 U21")), 1, 1,
              *(price(2.6, .6) if k % 2 else price(.7, 2.3))) for k, b in enumerate(B[:5])]          # a U21 side that beats second-tier clubs
    weak = [(DAY + pd.Timedelta(days=41 + 9 * k), "EX:ned.cup", b, f"Village {k}", 5, 0, *price(4.0, .4)) for k, b in enumerate(B[:6])]
    m = model(pd.concat([g, pd.DataFrame(extra + weak, columns=g.columns)], ignore_index=True))
    strong, never = m.predict("EX:ned.cup", "Beta 3", "Alpha 4 U21"), m.predict("EX:ned.cup", "Beta 3", "Hamlet")
    assert strong["a"] > .5 and strong["new"] == [] and strong["leagues"] == ("EX:ned.2", None)
    assert never["h"] > .6 and never["new"] == ["Hamlet"]                    # a stranger is taken for the usual newcomer of that cup, and said to be one


def test_goals_are_counted_cup_by_cup():
    low, high = (model(world(goals=x, cup_games=60)[0]).predict("EX:ned.cup", "Alpha 3", "Beta 3") for x in (.7, 1.6))
    assert low["home"] + low["away"] < 2.6 < 3.3 < high["home"] + high["away"]
    assert (low["h"], low["d"], low["a"]) == pytest.approx((high["h"], high["d"], high["a"]), abs=.03)      # who wins does not depend on it


def test_the_score_grid_keeps_the_win_chances_and_the_goals():
    p = model(world(goals=1.5, cup_games=60)[0]).predict("EX:ned.cup", "Alpha 5", "Beta 2")
    g = cupline.grid(p)
    assert g.sum() == pytest.approx(1) and np.tril(g, -1).sum() == pytest.approx(p["h"]) and np.trace(g) == pytest.approx(p["d"])
    n = np.arange(g.shape[0])
    assert (g.sum(1) @ n) + (g.sum(0) @ n) == pytest.approx(p["home"] + p["away"], abs=.02)


def test_national_teams_carry_their_strength_from_one_competition_to_the_next():
    rows = [(DAY + pd.Timedelta(days=9 * k), "EX:uefa.nations", *(("Strongland", f"Nation {k}") if k % 2 else (f"Nation {k}", "Strongland")), 2, 1,
             *(price(2.4, .6) if k % 2 else price(.7, 2.0))) for k in range(8)]
    rows += [(DAY + pd.Timedelta(days=9 * k + 1), "EX:uefa.nations", f"Nation {k}", f"Nation {(k + 3) % 8}", 1, 1, *price(1.4, 1.1)) for k in range(8)]
    g = pd.DataFrame(rows, columns=["date", "league", "home", "away", "hg", "ag", "odds_h", "odds_d", "odds_a"])
    p = cupline.Cups(g, {}, "2026-12-01").predict("EX:fifa.friendly", "Nation 2", "Strongland")
    assert p["a"] > .5 and p["new"] == []


def test_clubs_are_never_mixed_up_because_their_names_share_a_word():
    g, _ = world()
    home = lambda name, x, cup="EX:eng.fa", other="E1": x.predict(cup, name, other)["leagues"][0]
    lg = lambda code, *clubs: pd.DataFrame([(DAY + pd.Timedelta(days=7 * k + j), code, clubs[(k + 2 * j) % 8], clubs[(k + 2 * j + 1) % 8], 1, 1, *price(1.4, 1.1)) for k in range(12) for j in range(4)], columns=g.columns)
    g = pd.concat([g, lg("E3", "Oxford", "Brighton", *(f"E{i}" for i in range(6))), lg("EX:uru.1", "Nacional", "Liverpool", *(f"U{i}" for i in range(6))),
                   lg("E0", "Liverpool", *(f"F{i}" for i in range(7))), lg("P1", "Nacional", *(f"P{i}" for i in range(7))), lg("SP2", "Andorra", *(f"S{i}" for i in range(7)))], ignore_index=True)
    m = cupline.Cups(g, {"Oxford United": "Oxford", "Brighton & Hove Albion": "Brighton", "C.D. Nacional": "Nacional", "Liverpool": "Liverpool"}, "2026-12-30")
    assert home("Oxford United", m) == home("Brighton & Hove Albion", m) == "E3" and home("Oxford City", m) is None and home("AFC Brighton", m) is None        # taken by the club it belongs to
    assert home("FC E2", m) == "E3"                                                          # a promoted club nobody has paired yet: only "FC" and the like may differ
    assert home("Nacional", m, "EX:conmebol.libertadores", "U1") == "EX:uru.1" and home("C.D. Nacional", m, "EX:por.taca.portugal", "P2") == "P1"
    assert home("Liverpool", m, "EX:conmebol.libertadores", "U1") == "EX:uru.1" and home("Liverpool", m) == home("Liverpool", m, "EX:club.friendly") == "E0"
    assert home("Andorra", m, "EX:uefa.europa", "S1") == "SP2" and m.predict("EX:uefa.nations", "Andorra", "S1") is None                                      # there it is the country, not the club


def test_a_cup_nobody_has_priced_between_strangers_gets_no_forecast():
    g, _ = world()
    assert model(g).predict("EX:sco.cis", "Someone", "Somebody") is None
    assert cupline.Cups(g.iloc[:0], {}, DAY).predict("EX:ned.cup", "Alpha 1", "Beta 1") is None


# ---- in the app
@pytest.fixture
def c():
    conn = connect(":memory:")
    init_schema(conn)
    g, _ = world(.5)
    for r in g.itertuples():
        conn.execute("INSERT OR IGNORE INTO matches (date, league, season, home, away, hg, ag, odds_h, odds_d, odds_a, odds_src) VALUES (?,?,?,?,?,?,?,?,?,?,'T')",
                     (str(r.date.date()), r.league, "2026" if divisions.is_domestic(r.league) else f"2026 round of {r.date.date()}", r.home, r.away, r.hg, r.ag, r.odds_h, r.odds_d, r.odds_a))
    conn.commit()
    return conn


def test_the_app_uses_it_for_every_cup_tie_it_knows_both_sides_of(c):
    for t, h, a in (("15:00", "Alpha 6", "Beta 1"), ("16:00", "Alpha 1", "Alpha 6"), ("17:00", "Beta 5", "Total Strangers")):
        c.execute("INSERT INTO fixtures (date, time, league, home, away, odds_h, odds_d, odds_a) VALUES ('2027-01-09',?,'EX:ned.cup',?,?,2.0,3.4,3.8)", (t, h, a))
    c.commit()
    rows = {r["home"]: r for r in fixture_rows(c, "2027-01-08")}
    m = cupline.build(c, "2027-01-08")
    cross, same, odd = rows["Alpha 6"], rows["Alpha 1"], rows["Beta 5"]
    assert cross["markets"]["h"] == pytest.approx(m.predict("EX:ned.cup", "Alpha 6", "Beta 1")["h"]) and cross["markets"]["h"] > .7
    assert cross["xdiv"]["label"] == "Cross-division · tier 1 v tier 2" and cross["unseen"] == []          # it has never played in this cup, but its league is known
    assert same["markets"]["a"] > .5 and same["unseen"] == [] and "Cross" not in same["xdiv"]["label"]
    assert cross["pos_h"] is None and cross["recent_h"] > 15                                                # a knockout round has no table; its league games count as history
    assert odd["unseen"] == ["Total Strangers"]                                                            # shown with a warning, never picked
    from scoresense.web import App
    app = App.__new__(App)
    why, data = app._explain_card(cross), app._data_card(c, cross)
    assert "tier 1" in why and "tier 2" in why and "closing prices" in why and "Expected goals" in why and "shots on target" not in data and "earlier games of this cup" in data
    assert "from earlier cup games alone" in app._explain_card(odd)


def test_the_model_test_judges_cups_the_way_the_app_forecasts_them(c):
    from scoresense import modeltest
    r = modeltest.football(c, 200, ["market", "app", "learned"])
    row = {x["league"]: x for x in r["leagues"]}
    assert row[divisions.CUPS]["n"] >= 15 and "EX:ned.cup" not in row and abs(row[divisions.CUPS]["gap"]) < .1
