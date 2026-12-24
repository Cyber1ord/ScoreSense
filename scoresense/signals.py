"""Cards and corners from past results. Every number is built only from games played BEFORE the game it is for."""
from bisect import bisect_left
from collections import defaultdict

import numpy as np
import pandas as pd


HOME_EDGE = 0.3          # goals: the home side's usual lead over all leagues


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
        lead, goals = (float((d["hg"] + x * d["ag"]).sum()) for x in (-1, 1))
        self.edge, self.total = (lead + 100 * HOME_EDGE) / (len(d) + 100), goals / len(d) if len(d) else 2.7       # goals the home side is ahead by, and goals in a game, as usual here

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


# The corners of one side = the league's level for it x (1 + AHEAD x goals it should be ahead by, beyond the usual home edge + TOTAL x goals beyond the usual in the game)
#                         + OWN x what the club wins above that level + LETS x what its opponent lets others win above it (last 30 games, shrunk by CORNER_K games).
# Learned on 6,024 games before August 2025 and judged on the 13,958 after (24 Dec 2026), against the older way (club averages only, one spread of 1.8 for everything). Log-loss, over 8.5 in the
# game: .6575 -> .6501, over 4.5 for a team: .6665 -> .6511, better in 32 of 35 leagues, and just as good without a bookmaker price. What it calls 77% came in 77% of the time (it had been 80%).
# These are the settings refitted on all 19,982; those learned on the older games alone were .17, .06, .30 and .43.
AHEAD, TOTAL, OWN, LETS, CORNER_K = 0.18, 0.06, 0.32, 0.40, 20.0


def corner_levels(conn, today):
    """{league: (home side's, away side's) corners a game} as things stand today: each league's own average, where a game counts half after 240 days and 60 games pull towards the average of all,
    moved by how far all leagues have lately (half after 45 days) been from theirs. Since July 2026 a delayed goal kick gives the other side a corner, and an average of all years would lag behind that."""
    got = conn.execute("SELECT league, julianday(?) - julianday(date), c_h, c_a FROM matches WHERE c_h + c_a > 0 AND date < ?", (today, today)).fetchall()
    if not got:
        return {}
    at = {name: i for i, name in enumerate(sorted({r[0] for r in got}))}
    lg, (age, *sides) = np.array([at[r[0]] for r in got]), np.array([tuple(r)[1:] for r in got], dtype=float).T
    old, new = 0.5 ** (age / 240), 0.5 ** (age / 45)
    n, out = np.bincount(lg, old), []
    for y in sides:
        usual = (np.bincount(lg, old * y) + 60 * (old * y).sum() / old.sum()) / (n + 60)
        out.append(usual + (new * (y - usual[lg])).sum() / new.sum())
    return {name: (float(out[0][i]), float(out[1][i])) for name, i in at.items()}


def corners_team_means(logs: Logs, home: str, away: str, date, level=None, goals=None):
    """(home's expected corners, away's expected corners), or None without data. level: today's from corner_levels, else the league's average of all years. goals: the (home, away) goals to expect."""
    base = level or (logs.avg.get("c_h"), logs.avg.get("c_a"))
    if None in base:
        return None
    (own_h, lets_h), (own_a, lets_a) = ([[x[k] for x in logs.before(t, date, 30) if x[k] is not None] for k in ("cf", "ca")] for t in (home, away))
    if min(len(own_h), len(own_a)) < MIN_STAT_GAMES:
        return None
    ahead, more = (min(max(goals[0] - goals[1] - logs.edge, -2.5), 2.5), goals[0] + goals[1] - logs.total) if goals else (0.0, 0.0)
    mid = sum(base) / 2
    return tuple(max(0.3, b * (1 + AHEAD * lead + TOTAL * more) + OWN * _delta(own, mid, CORNER_K) + LETS * _delta(lets, mid, CORNER_K))
                 for b, lead, own, lets in ((base[0], ahead, own_h, lets_a), (base[1], -ahead, own_a, lets_h)))


CORNER_DISP, CORNER_TEAM_DISP = 1.2, 1.45       # how much corners swing against plain chance: both sides together less than one side, for what one wins the other does not


def _over(mean, line, disp):
    """P(count > line) for a negative binomial with this mean and variance = disp x mean. The sum is written out: scipy's version took a fifth of every rebuild."""
    r, p = mean / (disp - 1), 1 / disp
    term = p ** r
    total = term
    for k in range(1, int(line) + 1):
        term *= (r + k - 1) / k * (1 - p)
        total += term
    return float(max(0.0, 1.0 - total))


def corners_over(mean: float, line: float, team=False) -> float:
    """Chance of more corners than the line, in the game or (team=True) for one side."""
    return _over(mean, line, CORNER_TEAM_DISP if team else CORNER_DISP)


def cards_over(mean: float, line: float) -> float:
    return _over(mean, line, CARD_DISP)
