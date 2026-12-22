"""Cards and corners from past results. Every number is built only from games played BEFORE the game it is for."""
from bisect import bisect_left
from collections import defaultdict

import numpy as np
import pandas as pd


class Logs:
    """Every team's games in date order, so 'the last 5 before this date' is a fast lookup."""

    def __init__(self, df: pd.DataFrame):
        self.games = defaultdict(list)
        self.dates = defaultdict(list)
        d = df.sort_values("date")
        cols = ["date", "home", "away", "hg", "ag", "sot_h", "sot_a", "shots_h", "shots_a", "c_h", "c_a", "yc_h", "yc_a", "rc_h", "rc_a", "hthg", "htag"]
        tot = defaultdict(lambda: [0.0, 0])
        for r in d[[c for c in cols if c in d.columns]].itertuples(index=False):
            r = {k: (None if isinstance(v, float) and np.isnan(v) else v) for k, v in r._asdict().items()}   # a missing number is None, never nan
            if r.get("c_h") == 0 and r.get("c_a") == 0:                        # some sources store "no data" as 0-0 corners / 0 cards / 0 shots on target
                r["c_h"] = r["c_a"] = None
            if all(r.get(k) == 0 for k in ("yc_h", "yc_a", "rc_h", "rc_a")):
                r["yc_h"] = r["yc_a"] = r["rc_h"] = r["rc_a"] = None
            for k, a, b in (("c", "c_h", "c_a"),):
                if r.get(a) is not None and r.get(b) is not None:
                    tot["c_h"][0] += r[a]; tot["c_h"][1] += 1; tot["c_a"][0] += r[b]; tot["c_a"][1] += 1
            if r.get("yc_h") is not None and r.get("yc_a") is not None:
                for side in ("h", "a"):
                    tot["k_" + side][0] += r[f"yc_{side}"] + 2 * (r.get(f"rc_{side}") or 0); tot["k_" + side][1] += 1
            for side, team, opp in (("h", r["home"], r["away"]), ("a", r["away"], r["home"])):
                o = "a" if side == "h" else "h"
                first_for = r.get("hthg" if side == "h" else "htag")
                first_against = r.get("htag" if side == "h" else "hthg")
                rec = {"date": r["date"], "opp": opp, "home": side == "h",
                       "gf": r["hg" if side == "h" else "ag"], "ga": r["ag" if side == "h" else "hg"],
                       "sotf": r.get(f"sot_{side}"), "sota": r.get(f"sot_{o}"), "shf": r.get(f"shots_{side}"), "sha": r.get(f"shots_{o}"),
                       "cf": r.get(f"c_{side}"), "ca": r.get(f"c_{o}"), "cards": (r[f"yc_{side}"] + 2 * (r.get(f"rc_{side}") or 0)) if r.get(f"yc_{side}") is not None else None,
                       "cardsa": (r[f"yc_{o}"] + 2 * (r.get(f"rc_{o}") or 0)) if r.get(f"yc_{o}") is not None else None, "yc": r.get(f"yc_{side}"), "yca": r.get(f"yc_{o}"), "rc": r.get(f"rc_{side}"), "rca": r.get(f"rc_{o}"),
                       "h1f": first_for, "h1a": first_against}
                self.games[team].append(rec)
                self.dates[team].append(r["date"])
        # league averages for the home side and the away side (None when the data has none)
        self.avg = {k: (v[0] / v[1] if v[1] else None) for k, v in tot.items()}

    def before(self, team, date, n=None):
        i = bisect_left(self.dates[team], date)
        g = self.games[team][:i]
        return g[-n:] if n else g


CARD_A, CARD_B, CARD_DISP = 1.19, 0.608, 1.25   # yellow cards in a game = A + B * (home rate + away rate); a little more spread than Poisson


TEAM_STAT_K = 45.0      # a team's own average counts as much as this many league-average games: cards and corners are mostly league-wide (walk-forward test, Dec 2026)
MIN_STAT_GAMES = 5


def _delta(vals, base, k=TEAM_STAT_K):
    n = len(vals)
    return (sum(vals) / n - base) * n / (n + k) if n else 0.0


def _team_stat_means(logs, home, away, date, f, a, base_h, base_a, n=30):
    """(home's, away's) expected count: the league average for that side plus each team's own difference, shrunk hard, plus the opponent's. None with too little data."""
    if base_h is None or base_a is None:
        return None
    hf = [x[f] for x in logs.before(home, date, n) if x[f] is not None]
    ha = [x[a] for x in logs.before(home, date, n) if x[a] is not None]
    af = [x[f] for x in logs.before(away, date, n) if x[f] is not None]
    aa = [x[a] for x in logs.before(away, date, n) if x[a] is not None]
    if len(hf) < MIN_STAT_GAMES or len(af) < MIN_STAT_GAMES:
        return None
    tb = (base_h + base_a) / 2
    return max(0.3, base_h + _delta(hf, tb) + _delta(aa, tb)), max(0.3, base_a + _delta(af, tb) + _delta(ha, tb))


def cards_team_means(logs: Logs, home: str, away: str, date):
    """(home's expected cards, away's expected cards), reds counting double, or None without data."""
    return _team_stat_means(logs, home, away, date, "cards", "cardsa", logs.avg.get("k_h"), logs.avg.get("k_a"))


def cards_mean(logs: Logs, home: str, away: str, date):
    t = cards_team_means(logs, home, away, date)
    return None if t is None else t[0] + t[1]


def corners_team_means(logs: Logs, home: str, away: str, date):
    """(home's expected corners, away's expected corners), or None without data."""
    return _team_stat_means(logs, home, away, date, "cf", "ca", logs.avg.get("c_h"), logs.avg.get("c_a"))


CORNER_DISP = 1.8       # corners vary more than cards or Poisson


def _over(mean, line, disp):
    """P(count > line) for a negative binomial with this mean and variance = disp x mean. The sum is written out: scipy's version took a fifth of every rebuild."""
    r, p = mean / (disp - 1), 1 / disp
    term = p ** r
    total = term
    for k in range(1, int(line) + 1):
        term *= (r + k - 1) / k * (1 - p)
        total += term
    return float(max(0.0, 1.0 - total))


def corners_over(mean: float, line: float) -> float:
    return _over(mean, line, CORNER_DISP)


def cards_over(mean: float, line: float) -> float:
    return _over(mean, line, CARD_DISP)
