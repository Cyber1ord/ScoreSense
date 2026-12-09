import numpy as np
import pandas as pd
import pytest

from scoresense.backtest import calibration_table, main, metrics, remove_margin, walk_forward
from scoresense.db import connect, init_schema
from scoresense.model import DixonColes, markets
from tests.sim import simulate


def test_remove_margin_sums_to_one():
    h, d, a = remove_margin(2.0, 3.5, 4.0)
    assert h + d + a == pytest.approx(1.0)
    assert h > d > a  # shortest odds stay the most likely


def test_walk_forward_never_uses_future_matches():
    df = simulate(rounds=10)
    start = df["date"].iloc[60]  # leave 60 earlier matches to learn from
    out = walk_forward(df, start=str(start.date()), step_days=7, min_train=40)
    first = out.iloc[0]
    # redo the very first prediction by hand using only matches before `start`
    window_start = pd.Timestamp(start.date())
    model = DixonColes().fit(df, as_of=window_start)
    expected = markets(model.score_grid(first["home"], first["away"]))["h"]
    assert first["p_h"] == pytest.approx(expected)
    assert (out["date"] >= window_start).all()


def test_walk_forward_returns_empty_when_train_too_small():
    df = simulate(rounds=3)
    out = walk_forward(df, start="2025-01-01", step_days=7, min_train=10_000)
    assert out.empty
    assert {"p_h", "m_h", "outcome"} <= set(out.columns)


def test_walk_forward_missing_odds_gives_nan_market():
    df = simulate(rounds=6)
    df.loc[:, ["odds_h", "odds_d", "odds_a"]] = np.nan
    out = walk_forward(df, start=str(df["date"].iloc[30].date()), min_train=20)
    assert out["m_h"].isna().all() and not out["p_h"].isna().any()


def test_metrics_empty_returns_message():
    assert metrics(pd.DataFrame())["n"] == 0
    assert "not enough" in metrics(pd.DataFrame())["message"]


def test_metrics_perfect_prediction_has_near_zero_logloss():
    df = pd.DataFrame([dict(p_h=1.0, p_d=0.0, p_a=0.0, m_h=1.0, m_d=0.0, m_a=0.0, outcome="H"),
                       dict(p_h=0.0, p_d=0.0, p_a=1.0, m_h=0.0, m_d=0.0, m_a=1.0, outcome="A")])
    m = metrics(df)
    assert m["logloss_model"] < 1e-6 and m["brier_model"] == 0 and m["accuracy_model"] == 1.0


def test_metrics_market_uses_only_rows_with_odds():
    df = pd.DataFrame([dict(p_h=0.5, p_d=0.3, p_a=0.2, m_h=0.6, m_d=0.2, m_a=0.2, outcome="H"),
                       dict(p_h=0.5, p_d=0.3, p_a=0.2, m_h=np.nan, m_d=np.nan, m_a=np.nan, outcome="D")])
    m = metrics(df)
    assert m["n"] == 2 and m["n_market"] == 1
    assert m["logloss_market"] == pytest.approx(-np.log(0.6))


def test_calibration_table_counts_every_probability():
    df = pd.DataFrame([dict(p_h=0.7, p_d=0.2, p_a=0.1, outcome="H"),
                       dict(p_h=0.1, p_d=0.2, p_a=0.7, outcome="A")])
    table = calibration_table(df, bins=10)
    assert table["n"].sum() == 6  # 2 matches x 3 outcomes


def test_cli_runs_end_to_end_on_a_database(tmp_path, capsys):
    path = str(tmp_path / "t.db")
    conn = connect(path)
    init_schema(conn)
    df = simulate(rounds=10)
    for r in df.itertuples():
        conn.execute("INSERT INTO matches (date, league, season, home, away, hg, ag, odds_h, odds_d, odds_a, odds_src) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                     (str(r.date.date()), "E0", "2526", r.home, r.away, r.hg, r.ag,
                      r.odds_h, r.odds_d, r.odds_a, "PSC"))
    conn.commit()
    conn.close()
    main(["--db", path, "--league", "E0", "--start", str(df["date"].iloc[60].date()), "--min-train", "40"])
    printed = capsys.readouterr().out
    assert "logloss_model" in printed and "said" in printed


def test_rest_signal_groups_by_rest_gap_and_averages_model_miss():
    from scoresense.backtest import rest_signal
    d = pd.Timestamp
    matches = pd.DataFrame({"date": [d("2025-01-01"), d("2025-01-03"), d("2025-01-08"), d("2025-01-09")],
                            "home": ["A", "C", "A", "D"], "away": ["B", "D", "C", "B"]})
    result = pd.DataFrame({"date": [d("2025-01-08"), d("2025-01-09")], "home": ["A", "D"], "away": ["C", "B"],
                           "p_h": [0.5, 0.4], "outcome": ["H", "A"]})
    out = rest_signal(result, matches).set_index("group")
    rested, tired, even = out.loc["home more rested"], out.loc["home more tired"], out.loc["about even"]
    assert (rested["n"], tired["n"], even["n"]) == (1, 1, 0)
    assert rested["miss"] == pytest.approx(0.5)   # home won, model said 0.5
    assert tired["miss"] == pytest.approx(-0.4)   # home lost, model said 0.4


def test_shin_sums_to_one_and_trims_longshots_more_than_proportional():
    from scoresense.backtest import shin
    odds = (1.5, 4.2, 7.5)
    s, p = shin(*odds), remove_margin(*odds)
    assert abs(sum(s) - 1) < 1e-9
    assert s[2] < p[2] and s[0] > p[0]          # the long shot loses more, the favourite keeps more


def test_rps_costs_a_near_miss_half_of_a_far_miss():
    import numpy as np
    from scoresense.backtest import rps
    p = np.array([[1.0, 0, 0], [1.0, 0, 0], [0, 1.0, 0]])
    assert list(rps(p, np.array([0, 2, 0]))) == [0.0, 1.0, 0.5]


def test_paired_bootstrap_excludes_zero_for_a_clear_gap_and_covers_it_for_noise():
    import numpy as np
    from scoresense.backtest import paired_bootstrap
    assert paired_bootstrap(np.full(200, -0.01) + np.random.default_rng(1).normal(0, 0.001, 200))[2] < 0
    noise = paired_bootstrap(np.random.default_rng(2).normal(0, 0.3, 200))
    assert noise[1] < 0 < noise[2]
