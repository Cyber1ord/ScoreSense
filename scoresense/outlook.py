"""Ranked outcomes for one match: in every market the most likely, second and third, each with a strength label
that comes from how often picks of that size really came true on past matches (measured, not guessed)."""
import json
import math
from datetime import date, timedelta

import numpy as np
import pandas as pd

from scoresense.model import DixonColes

DEFAULT_SHARE = 0.45     # about 45% of football goals come before half-time (replaced by the data once HT scores are loaded)
SKIP_ABOVE = 0.93        # a market this near-certain is not worth a line
BANDS = [(0.85, "Very strong"), (0.70, "Strong"), (0.55, "Good"), (0.40, "Lean"), (0.0, "Long shot")]
TITLES = {"result": "Result (1X2)", "dc": "Double chance", "score": "Correct score", "total": "Total goals",
          "o15": "Goals 1.5", "o25": "Goals 2.5", "o35": "Goals 3.5", "hs": "Home team to score", "as": "Away team to score",
          "btts": "Both teams to score", "fh": "A goal in the 1st half", "sh": "A goal in the 2nd half"}


def band(p: float) -> str:
    return next(name for floor, name in BANDS if p >= floor)


def half_share(conn) -> float:
    """Share of goals scored in the first half, from the played matches that carry half-time scores."""
    r = conn.execute("SELECT SUM(hthg + htag), SUM(hg + ag), COUNT(*) FROM matches WHERE hthg IS NOT NULL AND htag IS NOT NULL").fetchone()
    return r[0] / r[1] if r and r[2] and r[2] >= 200 and r[1] else DEFAULT_SHARE


def option_probs(grid: np.ndarray, share: float = DEFAULT_SHARE) -> dict:
    """{market: {option: chance}} from one score grid (rows = home goals)."""
    n = grid.shape[0]
    g = np.arange(n)
    total = np.add.outer(g, g)
    h = float(np.tril(grid, -1).sum())
    d = float(np.trace(grid))
    a = float(np.triu(grid, 1).sum())
    eh, ea = float((grid.sum(axis=1) * g).sum()), float((grid.sum(axis=0) * g).sum())
    flat = sorted(((float(grid[i, j]), f"{i}-{j}") for i in range(n) for j in range(n)), reverse=True)[:3]
    out = {
        "result": {"Home win": h, "Draw": d, "Away win": a},
        "dc": {"Home or draw": h + d, "Draw or away": d + a, "Home or away": h + a},
        "score": {label: p for p, label in flat},
        "total": {"0-1 goals": float(grid[total <= 1].sum()), "2-3 goals": float(grid[(total >= 2) & (total <= 3)].sum()),
                  "4+ goals": float(grid[total >= 4].sum())},
        "hs": {"Yes": 1 - float(grid[0, :].sum()), "No": float(grid[0, :].sum())},
        "as": {"Yes": 1 - float(grid[:, 0].sum()), "No": float(grid[:, 0].sum())},
        "btts": {"Yes": float(grid[1:, 1:].sum()), "No": 1 - float(grid[1:, 1:].sum())},
        "fh": {"Yes": 1 - math.exp(-share * (eh + ea)), "No": math.exp(-share * (eh + ea))},
        "sh": {"Yes": 1 - math.exp(-(1 - share) * (eh + ea)), "No": math.exp(-(1 - share) * (eh + ea))},
    }
    for key, line in (("o15", 2), ("o25", 3), ("o35", 4)):
        over = float(grid[total >= line].sum())
        out[key] = {f"Over {line - 0.5}": over, f"Under {line - 0.5}": 1 - over}
    return out


def ranked(grid: np.ndarray, share: float = DEFAULT_SHARE) -> list:
    """[(market, title, [(option, chance), ...up to 3, best first])], near-certain markets left out, most decisive first."""
    items = []
    for m, opts in option_probs(grid, share).items():
        best = sorted(opts.items(), key=lambda kv: -kv[1])[:3]
        if best[0][1] < SKIP_ABOVE:
            items.append((m, TITLES[m], best))
    return sorted(items, key=lambda it: -it[2][0][1])


def actual_hits(hg: int, ag: int, hthg=None, htag=None) -> set:
    """The option names that came true, as (market, option) pairs."""
    t = hg + ag
    hits = {("result", "Home win" if hg > ag else "Away win" if ag > hg else "Draw"), ("score", f"{hg}-{ag}"),
            ("total", "0-1 goals" if t <= 1 else "2-3 goals" if t <= 3 else "4+ goals"),
            ("hs", "Yes" if hg else "No"), ("as", "Yes" if ag else "No"), ("btts", "Yes" if hg and ag else "No")}
    if hg >= ag:
        hits.add(("dc", "Home or draw"))
    if ag >= hg:
        hits.add(("dc", "Draw or away"))
    if hg != ag:
        hits.add(("dc", "Home or away"))
    for key, line in (("o15", 2), ("o25", 3), ("o35", 4)):
        hits.add((key, f"Over {line - 0.5}" if t >= line else f"Under {line - 0.5}"))
    if hthg is not None and htag is not None and not (pd.isna(hthg) or pd.isna(htag)):
        first = hthg + htag
        hits.add(("fh", "Yes" if first else "No"))
        hits.add(("sh", "Yes" if t - first else "No"))
    return hits


def measure(conn, today: str, days: int = 150, cap: int = 600) -> dict:
    """Fit on everything older than `days`, then check what really happened in the newer matches.
    Result: {band name: [times it came true, times it was offered]}."""
    cut = (date.fromisoformat(today) - timedelta(days=days)).isoformat()
    share = half_share(conn)
    counts = {name: [0, 0] for _, name in BANDS}
    used = 0
    for (league,) in conn.execute("SELECT DISTINCT league FROM matches WHERE date < ?", (today,)).fetchall():
        df = pd.read_sql_query("SELECT date, home, away, hg, ag, sot_h, sot_a, hthg, htag FROM matches WHERE league=? AND date < ?",
                               conn, params=(league, today), parse_dates=["date"])
        train, test = df[df["date"] < cut], df[df["date"] >= cut].tail(cap)
        if len(train) < 100 or test.empty:
            continue
        model = DixonColes().fit(train, as_of=pd.Timestamp(cut))
        for r in test.itertuples():
            if r.home not in model.index or r.away not in model.index:
                continue
            hits = actual_hits(int(r.hg), int(r.ag), r.hthg, r.htag)
            for m, _, opts in ranked(model.score_grid(r.home, r.away), share):
                if m in ("fh", "sh") and not any(k[0] == m for k in hits):
                    continue
                for name, p in opts:
                    c = counts[band(p)]
                    c[1] += 1
                    c[0] += (m, name) in hits
            used += 1
    return {"bands": counts, "matches": used, "made": today}


def load_measure(conn):
    r = conn.execute("SELECT value FROM settings WHERE key='outlook_bands'").fetchone()
    try:
        return json.loads(r[0]) if r else None
    except ValueError:
        return None


def refresh_measure(conn, today: str, max_age_days: int = 14):
    """Re-measure when the saved numbers are older than two weeks (or missing). Returns the numbers."""
    old = load_measure(conn)
    if old and (date.fromisoformat(today) - date.fromisoformat(old["made"])).days < max_age_days:
        return old
    new = measure(conn, today)
    conn.execute("INSERT OR REPLACE INTO settings(key, value) VALUES ('outlook_bands', ?)", (json.dumps(new),))
    conn.commit()
    return new


def hit_rate(measured, name: str):
    """'62% of 340' for a strength band, or None when too few cases were seen."""
    if not measured:
        return None
    won, n = measured["bands"].get(name, [0, 0])
    return f"{round(100 * won / n)}% of {n}" if n >= 30 else None
