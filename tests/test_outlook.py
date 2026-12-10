import numpy as np
import pandas as pd

from scoresense import outlook
from scoresense.db import connect, init_schema
from scoresense.model import DixonColes


def grid(lam=1.6, mu=1.1):
    m = DixonColes()
    m.teams = ["A", "B"]; m.index = {"A": 0, "B": 1}
    m.att = np.array([0.0, 0.0]); m.dfn = np.array([0.0, 0.0])
    m.base, m.home_adv, m.rho = np.log(1.2), 0.0, 0.0
    return m.score_grid("A", "B")


def test_ranked_orders_every_market_best_first_and_gives_up_to_three():
    items = outlook.ranked(grid())
    assert items
    for _, _, opts in items:
        ps = [p for _, p in opts]
        assert ps == sorted(ps, reverse=True) and 2 <= len(ps) <= 3
    assert [it[2][0][1] for it in items] == sorted((it[2][0][1] for it in items), reverse=True)
    res = next(o for m, _, o in items if m == "result")
    assert abs(sum(p for _, p in res) - 1) < 1e-9 and len(res) == 3


def test_near_certain_markets_are_left_out():
    g = np.zeros((9, 9)); g[1, 0] = 1.0   # always 1-0
    markets = [m for m, _, _ in outlook.ranked(g)]
    assert "o35" not in markets and "hs" not in markets


def test_half_goals_are_consistent():
    p = outlook.option_probs(grid(), share=0.45)
    assert p["fh"]["Yes"] < p["sh"]["Yes"] < 1 and abs(p["fh"]["Yes"] + p["fh"]["No"] - 1) < 1e-9
    assert p["hs"]["Yes"] > p["as"]["Yes"] or abs(p["hs"]["Yes"] - p["as"]["Yes"]) < 0.2


def test_actual_hits_cover_the_markets():
    h = outlook.actual_hits(2, 1, 1, 0)
    assert ("result", "Home win") in h and ("btts", "Yes") in h and ("o25", "Over 2.5") in h
    assert ("fh", "Yes") in h and ("sh", "Yes") in h and ("dc", "Home or draw") in h and ("score", "2-1") in h
    assert not any(k[0] == "fh" for k in outlook.actual_hits(0, 0))   # no half-time score: half markets are not judged


def test_band_and_measure_and_cache(tmp_path):
    c = connect(str(tmp_path / "o.db")); init_schema(c)
    rng = np.random.default_rng(1)
    teams = [f"T{i}" for i in range(8)]
    d0 = pd.Timestamp("2025-01-01")
    k = 0
    for day in range(400):
        for i in range(0, 8, 2):
            h, a = teams[(i + day) % 8], teams[(i + 1 + day * 3) % 8]
            if h == a:
                continue
            hg, ag = int(rng.poisson(1.5)), int(rng.poisson(1.1))
            c.execute("INSERT OR IGNORE INTO matches(date,league,season,home,away,hg,ag,hthg,htag) VALUES (?,?,?,?,?,?,?,?,?)",
                      ((d0 + pd.Timedelta(days=day)).strftime("%Y-%m-%d"), "E0", "s", h, a, hg, ag, min(hg, 1), 0))
    c.commit()
    assert outlook.band(0.9) == "Very strong" and outlook.band(0.1) == "Long shot"
    m = outlook.refresh_measure(c, "2026-02-15")
    assert m["matches"] > 50 and sum(n for _, n in m["bands"].values()) > 200
    assert outlook.load_measure(c)["made"] == "2026-02-15"
    assert outlook.refresh_measure(c, "2026-02-20") == m            # kept: not re-measured within two weeks
    assert outlook.hit_rate(m, "Lean") is None or "%" in outlook.hit_rate(m, "Lean")
    assert 0.2 < outlook.half_share(c) < 0.4        # the made-up data has at most one first-half goal a game


def test_model_never_sees_games_on_or_after_the_prediction_date():
    rng = np.random.default_rng(3)
    teams = ["A", "B", "C", "D"]
    rows = [(pd.Timestamp("2025-01-01") + pd.Timedelta(days=i), teams[i % 4], teams[(i + 1) % 4], int(rng.poisson(1.4)), int(rng.poisson(1.1)), np.nan, np.nan) for i in range(120)]
    df = pd.DataFrame(rows, columns=["date", "home", "away", "hg", "ag", "sot_h", "sot_a"])
    cut = pd.Timestamp("2025-03-01")
    future = df[df["date"] >= cut].copy(); future["hg"] = 9; future["ag"] = 0     # wild results after the cut
    poisoned = pd.concat([df[df["date"] < cut], future])
    g1 = DixonColes().fit(df, as_of=cut).score_grid("A", "B")
    g2 = DixonColes().fit(poisoned, as_of=cut).score_grid("A", "B")
    assert np.allclose(g1, g2)
