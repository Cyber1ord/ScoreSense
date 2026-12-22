"""How strong a team is according to the closing prices of its past games."""
import math

import numpy as np
import pandas as pd
import pytest

from scoresense import mymodel, pastprice
from scoresense.pastprice import Strengths, implied

D0 = pd.Timestamp("2026-08-01")
TEAMS = ["Top", "Good", "Mid", "Low", "Weak", "Last"]
POWER = dict(zip(TEAMS, (0.45, 0.25, 0.05, -0.1, -0.25, -0.4)))


def chances(lh, la, n=14):
    ph, pa = ([math.exp(-m) * m ** k / math.factorial(k) for k in range(n)] for m in (lh, la))
    h = sum(ph[i] * pa[j] for i in range(n) for j in range(i))
    d = sum(x * y for x, y in zip(ph, pa))
    return h, d, 1 - h - d


def true_goals(home, away):
    return math.exp(0.25 + 0.2 + POWER[home] - POWER[away] * 0.8), math.exp(0.25 + POWER[away] - POWER[home] * 0.8)


def league(rounds=3, margin=1.05, results=(1, 1)):
    rows, i = [], 0
    for _ in range(rounds):
        for h in TEAMS:
            for a in TEAMS:
                if h != a:
                    p = chances(*true_goals(h, a))
                    rows.append(dict(date=D0 + pd.Timedelta(days=i // 3), home=h, away=a, hg=results[0], ag=results[1], odds_h=1 / (p[0] * margin), odds_d=1 / (p[1] * margin), odds_a=1 / (p[2] * margin)))
                    i += 1
    return pd.DataFrame(rows)


LATER = D0 + pd.Timedelta(days=60)


def test_a_set_of_chances_turns_back_into_the_goals_it_came_from():
    goals = np.array([[1.6, 1.1], [0.7, 2.4], [3.1, 0.4], [1.2, 1.2]])
    out = np.exp(implied(np.array([chances(*g) for g in goals])))
    assert out == pytest.approx(goals, abs=0.01)


def test_past_prices_give_back_each_teams_real_strength():
    s = Strengths(league(margin=1.002))
    for h, a in (("Top", "Last"), ("Weak", "Good"), ("Mid", "Low")):
        lh, la = (math.exp(x) for x in s.goals(LATER, h, a))
        assert (lh, la) == pytest.approx(true_goals(h, a), rel=0.08)


def test_only_games_before_the_day_count():
    g = league()
    day = D0 + pd.Timedelta(days=20)
    changed = g.copy()
    late = changed["date"] >= day                                     # prices from that very day on, turned upside down
    changed.loc[late, ["odds_h", "odds_a"]] = changed.loc[late, ["odds_a", "odds_h"]].to_numpy()
    assert Strengths(g).goals(day, "Top", "Last") == Strengths(changed).goals(day, "Top", "Last") == Strengths(g[~late]).goals(day, "Top", "Last")
    assert Strengths(g).goals(LATER, "Top", "Last") != pytest.approx(Strengths(changed).goals(LATER, "Top", "Last"), abs=1e-3)


def test_it_reads_prices_not_results():
    assert Strengths(league(results=(5, 0))).goals(LATER, "Mid", "Low") == Strengths(league(results=(0, 5))).goals(LATER, "Mid", "Low")


def test_newer_prices_count_more():
    g = league(rounds=4)
    half = len(g) // 2
    fresh = g.copy()
    swap = fresh.index[half:]                                         # Weak becomes as strong as Top in the second half of the season
    for i in swap:
        h, a = ("Top" if t == "Weak" else t for t in (fresh.at[i, "home"], fresh.at[i, "away"]))
        if h != a:
            p = chances(*true_goals(h, a))
            fresh.loc[i, ["odds_h", "odds_d", "odds_a"]] = [1 / (x * 1.05) for x in p]
    before, after = (Strengths(x).goals(LATER, "Weak", "Mid")[0] for x in (g, fresh))
    assert after > before + 0.3


def test_leagues_without_enough_priced_games_get_no_answer():
    g = league()
    assert Strengths(g.iloc[:20]).goals(LATER, "Top", "Last") is None                      # too few
    patchy = g.copy()
    patchy.loc[patchy.index % 3 > 0, ["odds_h", "odds_d", "odds_a"]] = np.nan              # two games in three have no price
    assert Strengths(patchy).goals(LATER, "Top", "Last") is None
    assert Strengths(g.drop(columns=["odds_h", "odds_d", "odds_a"])).goals(LATER, "Top", "Last") is None
    assert Strengths(g.iloc[:0]).goals(LATER, "Top", "Last") is None


def test_a_small_league_switches_over_once_its_saved_prices_cover_most_of_its_recent_games():
    """The app only began saving prices for the small leagues in December 2026: results go back further than prices do."""
    g = league(rounds=16)                                                                     # 160 days, 3 games a day
    began = g["date"].min() + pd.Timedelta(days=60)
    g.loc[g["date"] < began, ["odds_h", "odds_d", "odds_a"]] = np.nan
    s = Strengths(g)
    assert s.goals(began + pd.Timedelta(days=30), "Top", "Last") is None                       # half of what counts still has no price
    lh, la = s.goals(began + pd.Timedelta(days=80), "Top", "Last")
    assert lh > la + 0.5


def test_a_cup_where_clubs_have_hardly_played_gets_no_answer():
    rows = []
    for i in range(40):                                                                       # 40 priced games, 80 clubs, one game each
        rows.append(dict(date=D0 + pd.Timedelta(days=i // 8), home=f"H{i}", away=f"A{i}", hg=1, ag=0, odds_h=1.8, odds_d=3.6, odds_a=4.4))
    assert Strengths(pd.DataFrame(rows)).goals(LATER, "H1", "A2") is None


def test_a_club_new_to_the_league_starts_a_little_below_average_and_then_speaks_for_itself():
    g = league()
    new, average = Strengths(g).goals(LATER, "Promoted", "Mid"), Strengths(g).goals(LATER, "Mid", "Mid")
    assert Strengths(g).goals(LATER, "Last", "Mid")[0] < new[0] < Strengths(g).goals(LATER, "Good", "Mid")[0] and new[0] < average[0] and new[1] > average[1] - 0.1
    first = pd.DataFrame([dict(date=LATER, home="Promoted", away="Mid", hg=0, ag=0, odds_h=1.2, odds_d=7.5, odds_a=15.0)])
    s = Strengths(pd.concat([g, first]))
    assert s.goals(LATER, "Promoted", "Mid") == pytest.approx(new)                          # its own price is not used for that game
    assert s.goals(LATER + pd.Timedelta(days=7), "Promoted", "Mid")[0] > new[0] + 0.1       # but it is for the next one


def test_bad_prices_are_skipped_not_believed():
    g = league()
    g.loc[g.index[:4], ["odds_h", "odds_d", "odds_a"]] = [[0, 0, 0], [1.0, 1.0, 1.0], [50, 50, 50], [np.nan, 3, 3]]
    lh, la = (math.exp(x) for x in Strengths(g).goals(LATER, "Top", "Last"))
    assert (lh, la) == pytest.approx(true_goals("Top", "Last"), rel=0.1)


def test_all_coming_games_share_one_calculation(monkeypatch):
    calls = []
    real = pastprice._solve
    monkeypatch.setattr(pastprice, "_solve", lambda *a: calls.append(1) or real(*a))
    s = Strengths(league())
    for d in range(30):
        s.goals(LATER + pd.Timedelta(days=d), "Top", "Mid")
    assert len(calls) == 1


# ---------------------------------------------------------------- goals picks follow the win price
def test_the_goals_are_shared_out_the_way_the_win_price_says():
    for lh, la in ((1.8, 0.9), (0.6, 2.1), (1.3, 1.3)):
        got = mymodel.split_by_price(lh + la, chances(lh, la))
        assert got == pytest.approx((lh, la), abs=0.01) and sum(got) == pytest.approx(lh + la)


def test_a_price_too_lopsided_to_solve_still_gives_a_sane_split():
    h, a = mymodel.split_by_price(1.2, (0.97, 0.02, 0.01))
    assert h + a == pytest.approx(1.2) and h > 1.1 and a > 0


def test_team_to_score_picks_follow_the_win_price_and_the_total_stays_the_models():
    from tests.test_mymodel import grid
    g = grid(1.4, 1.4)                                                 # the app thinks the teams are level, the bookmaker does not
    at = lambda market: {r["label"]: r["p"] for s in mymodel.breakdown(g, 0.45, market=market, trained=True) for r in s["rows"]}
    level, home = at(None), at((0.70, 0.19, 0.11))
    assert home["Home team to score"] > level["Home team to score"] + 0.05 and home["Away team to score"] < level["Away team to score"] - 0.05
    assert home["Over 2.5 goals"] == pytest.approx(level["Over 2.5 goals"], abs=1e-6)
    mine = {o["label"]: o["p"] for o in mymodel.options(g, 0.45, market=(0.70, 0.19, 0.11))}
    assert mine["Home team to score"] > mine["Away team to score"] + 0.1
