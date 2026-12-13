import random

import pandas as pd
import pytest

from scoresense import tuner
from scoresense.db import connect, init_schema


@pytest.fixture
def conn(tmp_path):
    c = connect(str(tmp_path / "t.db"))
    init_schema(c)
    rng = random.Random(3)
    teams = [f"T{i}" for i in range(12)]
    day = pd.Timestamp("2025-01-04")
    n = 0
    while n < 330:
        for k in range(0, 12, 2):
            h, a = teams[(k + n) % 12], teams[(k + 1 + n * 3) % 12]
            if h != a:
                c.execute("INSERT INTO matches (date, league, season, home, away, hg, ag) VALUES (?,?,?,?,?,?,?)",
                          (day.strftime("%Y-%m-%d"), "E0", "2425", h, a, rng.choice([0, 1, 1, 2, 3]), rng.choice([0, 0, 1, 2])))
                n += 1
        day += pd.Timedelta(days=2)
    c.commit()
    return c


def test_every_version_changes_exactly_one_setting():
    cfgs = tuner.configs(240.0)
    assert cfgs[0][0] == "now" and cfgs[0][2] == {"half_life_days": 240.0, "ridge_mult": 1.0, "sot_weight": 0.6}
    for param, value, cfg in cfgs[1:]:
        diff = [k for k in cfgs[0][2] if cfg[k] != cfgs[0][2][k]]
        assert len(diff) == 1
    assert [c[0] for c in cfgs].count("half_life_days") == 2            # 150 and 400 (240 is today's)


def test_a_change_is_worth_a_look_only_with_enough_gain_in_most_leagues():
    assert tuner.worth(0.003, 2, 3)
    assert not tuner.worth(0.001, 3, 3)          # too small
    assert not tuner.worth(0.01, 1, 3)           # wins in a minority of leagues


def test_run_saves_one_row_per_version_and_changes_nothing(conn):
    before = conn.execute("SELECT COUNT(*) FROM settings").fetchone()[0]
    seen = []
    run = tuner.run(conn, "2025-04-20", days=40, min_train=60, step_days=14, top=1, progress=lambda d, n: seen.append((d, n)))
    assert run and seen[-1][0] == seen[-1][1]
    t = tuner.latest(conn)
    assert len(t["rows"]) == len(tuner.configs(240.0)) and t["rows"][0]["is_base"] == 1
    assert all(r["ll"] > 0 and r["leagues"] == 1 for r in t["rows"])
    assert conn.execute("SELECT COUNT(*) FROM settings").fetchone()[0] == before      # report only


def test_no_recent_games_gives_no_run(conn):
    assert tuner.run(conn, "2030-01-01", days=30, min_train=60, top=1) is None
    assert tuner.latest(conn) is None
