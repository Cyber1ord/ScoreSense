import numpy as np
import pandas as pd

from scoresense import outlook
from scoresense.db import connect, init_schema


def test_half_share_is_learned_from_half_time_scores(tmp_path):
    c = connect(str(tmp_path / "o.db")); init_schema(c)
    assert outlook.half_share(c) == outlook.DEFAULT_SHARE        # too few half-time scores: the default
    rng = np.random.default_rng(1)
    teams = [f"T{i}" for i in range(8)]
    d0 = pd.Timestamp("2025-01-01")
    for day in range(400):
        for i in range(0, 8, 2):
            h, a = teams[(i + day) % 8], teams[(i + 1 + day * 3) % 8]
            if h == a:
                continue
            hg, ag = int(rng.poisson(1.5)), int(rng.poisson(1.1))
            c.execute("INSERT OR IGNORE INTO matches(date,league,season,home,away,hg,ag,hthg,htag) VALUES (?,?,?,?,?,?,?,?,?)",
                      ((d0 + pd.Timedelta(days=day)).strftime("%Y-%m-%d"), "E0", "s", h, a, hg, ag, min(hg, 1), 0))
    c.commit()
    assert 0.2 < outlook.half_share(c) < 0.4        # the made-up data has at most one first-half goal a game
