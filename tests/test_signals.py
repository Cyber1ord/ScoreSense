import numpy as np
import pandas as pd
import pytest

from scoresense import signals as S
from scoresense.espnleagues import match_facts


def games():
    rows = []
    d0 = pd.Timestamp("2026-01-01")
    for i in range(12):   # A scores a lot, B scores little, they meet every other game
        rows.append(dict(date=d0 + pd.Timedelta(days=7 * i), home="A", away="B" if i % 2 == 0 else "C", hg=3, ag=0, sot_h=8, sot_a=1, shots_h=15, shots_a=4,
                         c_h=6, c_a=2, yc_h=3, yc_a=2, rc_h=0, rc_a=0, hthg=1, htag=0))
        rows.append(dict(date=d0 + pd.Timedelta(days=7 * i + 1), home="D", away="C", hg=1, ag=1, sot_h=3, sot_a=3, shots_h=9, shots_a=9,
                         c_h=4, c_a=4, yc_h=1, yc_a=1, rc_h=0, rc_a=0, hthg=0, htag=1))
    return pd.DataFrame(rows)


def test_a_lookup_returns_only_games_before_the_date():
    assert len(S.Logs(games()).before("A", pd.Timestamp("2026-01-20"))) == 3


def test_missing_numbers_are_none_not_nan_and_cards_need_enough_games():
    df = games().drop(columns=["yc_h", "yc_a"])
    df["yc_h"] = np.nan
    df["yc_a"] = np.nan
    logs = S.Logs(df)
    assert S.cards_mean(logs, "A", "D", pd.Timestamp("2026-06-01")) is None
    assert S.cards_mean(S.Logs(games()), "A", "D", pd.Timestamp("2026-06-01")) is not None


def test_card_chances_fall_as_the_line_rises_and_rise_with_the_rate():
    assert S.cards_over(4.0, 2.5) > S.cards_over(4.0, 3.5) > S.cards_over(4.0, 4.5)
    assert S.cards_over(5.0, 3.5) > S.cards_over(3.0, 3.5)


def test_espn_match_facts_read_shots_cards_and_goals_by_half():
    def side(ha, tid, shots, sot, corners, fouls):
        return {"homeAway": ha, "team": {"id": tid}, "statistics": [{"name": "totalShots", "displayValue": str(shots)}, {"name": "shotsOnTarget", "displayValue": str(sot)},
                                                                     {"name": "wonCorners", "displayValue": str(corners)}, {"name": "foulsCommitted", "displayValue": str(fouls)}]}
    sides = {"home": side("home", "1", 17, 4, 5, 14), "away": side("away", "2", 6, 2, 1, 9)}
    det = [{"team": {"id": "1"}, "scoringPlay": True, "clock": {"displayValue": "18'"}}, {"team": {"id": "1"}, "yellowCard": True, "clock": {"displayValue": "30'"}},
           {"team": {"id": "2"}, "scoringPlay": True, "clock": {"displayValue": "45'+2'"}}, {"team": {"id": "2"}, "scoringPlay": True, "clock": {"displayValue": "70'"}},
           {"team": {"id": "2"}, "redCard": True, "clock": {"displayValue": "80'"}}]
    f = match_facts({"details": det}, sides, 1, 2)
    assert (f["shots_h"], f["sot_h"], f["c_h"], f["f_a"]) == (17, 4, 5, 9)
    assert (f["hthg"], f["htag"], f["yc_h"], f["rc_a"]) == (1, 1, 1, 1)          # 45'+2' is still the first half
    bad = match_facts({"details": det}, sides, 2, 2)                                 # goals do not add up to the score: half goals dropped
    assert bad["hthg"] is None and bad["yc_h"] == 1
    assert match_facts({}, sides, 1, 2)["yc_h"] is None                              # no event list: no card numbers, never zeros


def test_each_team_gets_its_own_expected_cards_and_the_two_add_up_to_the_game_total():
    logs = S.Logs(games())
    day = pd.Timestamp("2026-06-01")
    mh, ma = S.cards_team_means(logs, "A", "D", day)
    assert mh > 0 and ma > 0 and abs(mh + ma - S.cards_mean(logs, "A", "D", day)) < 1e-9
    assert S.cards_team_means(S.Logs(games().assign(yc_h=np.nan, yc_a=np.nan)), "A", "D", day) is None


def test_blank_zero_counts_are_treated_as_missing_not_as_zero_corners_or_cards():
    df = games().copy()
    df.loc[df.index[:6], ["c_h", "c_a", "yc_h", "yc_a", "rc_h", "rc_a"]] = 0       # a source that stores "no data" as 0-0 and 0 cards
    logs = S.Logs(df)
    rec = logs.before("A", pd.Timestamp("2026-04-01"))[0]
    assert rec["cf"] is None and rec["cards"] is None


def test_corners_and_cards_are_the_league_average_plus_a_hard_shrunk_team_difference():
    logs = S.Logs(games())
    day = pd.Timestamp("2026-06-01")
    base_h, base_a = logs.avg["c_h"], logs.avg["c_a"]
    mh, ma = S.corners_team_means(logs, "A", "D", day)
    assert abs(mh - base_h) < 1.0 and abs(ma - base_a) < 1.0                      # a big corner team moves it only a little: shrunk toward the average
    assert S.corners_team_means(S.Logs(games().iloc[:4]), "A", "D", day) is None   # too few games
    assert abs(sum(S.cards_team_means(logs, "A", "D", day)) - S.cards_mean(logs, "A", "D", day)) < 1e-9
    assert S.corners_over(5.0, 4.5) < S.corners_over(5.0, 3.5) and S.corners_over(6.0, 4.5) > S.corners_over(5.0, 4.5)


def league_db(rows):
    """rows: (league, days ago, home corners, away corners), each once a day."""
    from scoresense.db import connect, init_schema
    c = connect(":memory:")
    init_schema(c)
    c.executemany("INSERT INTO matches (date, league, season, home, away, hg, ag, c_h, c_a) VALUES (date('2026-12-01', ?), ?, '2627', ?, 'X', 1, 1, ?, ?)", [(f"-{d} days", lg, f"T{i}", h, a) for i, (lg, d, h, a) in enumerate(rows)])
    c.commit()
    return c


def test_the_corner_level_is_the_leagues_own_and_follows_what_all_leagues_do_lately():
    steady = [(lg, d, h, a) for d in range(1, 700) for lg, h, a in (("HI", 7, 5), ("LO", 5, 3), ("MID", 6, 4), ("MID2", 6, 4))]
    lv = S.corner_levels(league_db(steady), "2026-12-01")
    assert lv["MID"] == pytest.approx((6, 4), abs=0.05) and 6.7 < lv["HI"][0] < 7 and 5 < lv["LO"][0] < 5.3             # a league with many games keeps its own numbers, nearly
    more = [(lg, d, h + (2 if d <= 120 else 0), a) for lg, d, h, a in steady]                                             # new rules four months ago: two more for the home side, everywhere
    lv = S.corner_levels(league_db(more), "2026-12-01")
    assert lv["MID"][0] == pytest.approx(7.7, abs=0.35) and lv["MID"][1] == pytest.approx(4, abs=0.05)                    # the average of all days would still say 6.3
    lv = S.corner_levels(league_db(steady + [("NEW", d, 12, 9) for d in (1, 2, 3)]), "2026-12-01")
    assert 6 < lv["NEW"][0] < 6.6                                                                                          # three wild games do not make a wild league
    assert S.corner_levels(league_db(steady), "2026-01-01")["MID"] == pytest.approx((6, 4), abs=0.05) and S.corner_levels(league_db([]), "2026-12-01") == {}
    assert S.corner_levels(league_db(steady + [("MID", 1, 0, 0)] * 1), "2026-12-01")["MID"][0] == pytest.approx(6, abs=0.05)      # 0-0 is a source without the number


def test_a_side_expected_to_be_ahead_wins_more_corners_but_home_advantage_counts_once():
    logs, day = S.Logs(games()), pd.Timestamp("2026-06-01")
    plain = S.corners_team_means(logs, "A", "D", day)
    edge, usual = logs.edge, logs.total
    same = S.corners_team_means(logs, "A", "D", day, goals=((usual + edge) / 2, (usual - edge) / 2))
    assert same == pytest.approx(plain, abs=1e-9)                                                                          # an ordinary home side in an ordinary game: nothing to add
    fav = S.corners_team_means(logs, "A", "D", day, goals=((usual + edge) / 2 + 0.5, (usual - edge) / 2 - 0.5))
    assert fav[0] == pytest.approx(plain[0] + 0.18 * logs.avg["c_h"], abs=1e-9) and fav[1] == pytest.approx(plain[1] - 0.18 * logs.avg["c_a"], abs=1e-9)      # one goal more in it
    open_ = S.corners_team_means(logs, "A", "D", day, goals=((usual + edge) / 2 + 0.5, (usual - edge) / 2 + 0.5))
    assert open_[0] > plain[0] and open_[1] > plain[1] and sum(open_) - sum(plain) == pytest.approx(0.06 * (logs.avg["c_h"] + logs.avg["c_a"]), abs=1e-9)
    crazy = S.corners_team_means(logs, "A", "D", day, goals=(9.0, 0.0))
    assert 0.3 <= crazy[1] < crazy[0] < 2 * logs.avg["c_h"]
    level = S.corners_team_means(logs, "A", "D", day, level=(8.0, 6.0))
    assert level[0] > plain[0] and level[1] > plain[1]
    assert S.corners_team_means(S.Logs(games().iloc[:4]), "A", "D", day, level=(8.0, 6.0), goals=(1.5, 1.2)) is None          # a level alone says nothing about the clubs


def test_corner_chances_have_the_spread_of_real_games():
    """13,958 games since August 2025: the corners of a game swing 1.2 times as much as plain chance, one team's 1.45 times. The app had 1.8 for both."""
    from scipy.stats import nbinom
    for mean, line, team, d in ((9.9, 8.5, False, 1.2), (9.9, 10.5, False, 1.2), (5.4, 4.5, True, 1.45), (4.4, 5.5, True, 1.45)):
        assert S.corners_over(mean, line, team=team) == pytest.approx(1 - nbinom.cdf(int(line), mean / (d - 1), 1 / d), abs=1e-9)
    assert S.corners_over(9.9, 8.5) == pytest.approx(0.639, abs=0.005) and S.corners_over(9.9, 4.5) > 0.95
