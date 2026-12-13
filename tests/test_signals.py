import numpy as np
import pandas as pd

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


def test_signals_use_only_games_before_the_date():
    df = games()
    logs = S.Logs(df)
    base = S.league_base(df)
    early = pd.Timestamp("2026-01-20")
    assert len(logs.before("A", early)) == 3
    f = S.team_signals(logs, "A", "B", early, base)
    f_late = S.team_signals(logs, "A", "B", pd.Timestamp("2026-04-01"), base)
    assert f["form_att"] > 0 and f_late["form_att"] > f["form_att"] * 0.5          # a scoring team looks above the league average
    assert S.team_signals(logs, "A", "B", pd.Timestamp("2025-12-01"), base)["form_att"] == 0.0   # no games yet: no opinion


def test_a_team_with_few_games_is_pulled_towards_the_league_average():
    df = games()
    logs = S.Logs(df)
    base = S.league_base(df)
    one = S.team_signals(logs, "A", "B", pd.Timestamp("2026-01-09"), base)["form_att"]      # one game so far
    five = S.team_signals(logs, "A", "B", pd.Timestamp("2026-02-20"), base)["form_att"]
    assert 0 < one < five


def test_goal_scales_follow_form_and_stay_small():
    df = games()
    logs = S.Logs(df)
    kh, ka, _, _ = S.goal_scales(logs, "A", "D", pd.Timestamp("2026-04-01"), S.league_base(df))
    assert kh > 1 > ka * 0.9999 or kh > ka
    assert 0.8 < kh < 1.25 and 0.8 < ka < 1.25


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


def test_first_half_share_is_shrunk_to_the_league_share():
    df = games()
    logs = S.Logs(df)
    base = S.league_base(df)
    share = S.first_half_share(logs, "D", pd.Timestamp("2026-03-01"), base)
    assert 0.3 < share < 0.7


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
