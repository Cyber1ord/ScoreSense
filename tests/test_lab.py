"""The Lab: boosted corrections on the market price, tested only on games they had not seen."""
import random
from datetime import datetime, timedelta

import numpy as np

from scoresense import lab


def _games(n, seed=1):
    rnd = random.Random(seed)
    teams = [f"T{i}" for i in range(12)]
    d0 = datetime(2022, 8, 1)
    rows = []
    for i in range(n):
        h, a = rnd.sample(teams, 2)
        ph, pd_, pa = 0.45, 0.27, 0.28
        u = rnd.random()
        hg, ag = (2, 0) if u < ph else (1, 1) if u < ph + pd_ else (0, 2)
        o = lambda p: round(1 / (p * 1.06), 2)
        rows.append(dict(date=d0 + timedelta(days=i // 6), league="E0", home=h, away=a, hg=hg, ag=ag, odds_h=o(ph), odds_d=o(pd_), odds_a=o(pa),
                         op_h=o(ph), op_d=o(pd_), op_a=o(pa), sot_h=5, sot_a=4))
    return rows


def test_features_use_only_earlier_games_and_skip_first_meetings():
    rows = _games(300)
    X, keep = lab.features(rows)
    assert X.shape[1] == len(lab.FEATURES) and len(keep) < len(rows)
    assert np.allclose(X[:, :3].sum(1), 1.0, atol=1e-6)                     # market chances add to 100%
    # changing a result must not change that game's own features (they come only from the past)
    i = keep[len(keep) // 2]
    X2, keep2 = lab.features([dict(r, hg=(r["hg"] + 3) if j == i else r["hg"]) for j, r in enumerate(rows)])
    pos = keep.index(i)
    assert np.allclose(X[pos], X2[pos])


def test_booster_starts_from_the_market_and_stays_a_probability():
    rows = _games(1200)
    X, keep = lab.features(rows)
    y = np.array([0 if rows[i]["hg"] > rows[i]["ag"] else 1 if rows[i]["hg"] == rows[i]["ag"] else 2 for i in keep])
    P = lab.Booster().fit(X, y, rounds=5).predict(X)
    assert np.allclose(P.sum(1), 1.0) and (P > 0).all()
    assert np.abs(P - X[:, :3]).max() < 0.15                                 # small corrections only


def test_too_few_games_gives_no_verdict_and_never_ready():
    r = lab.evaluate(_games(200))
    assert r["n"] == 0 and r["ready"] is False
    assert lab.evaluate_calibration(_games(200))["ready"] is False


def test_segments_flag_only_a_steady_gap_and_basketball_waits_for_data():
    rows = _games(2500)
    seg = lab.segments(rows)
    assert seg and all({"league", "outcome", "band", "n", "said", "happened", "z", "roi", "flag"} <= set(r) for r in seg)
    assert not any(r["flag"] for r in seg)            # prices here are fair by construction, so nothing should pass the strict test
    import sqlite3
    from scoresense.db import init_schema
    c = sqlite3.connect(":memory:"); c.row_factory = sqlite3.Row; init_schema(c)
    bb = lab.basketball_test(c)
    assert bb["n"] == 0 and bb["ready"] is False and bb["needed"] == lab.BB_NEEDED
