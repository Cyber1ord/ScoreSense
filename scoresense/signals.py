"""Team signals made from past results: recent form, head-to-head, rest, shots, first-half goals and cards.
Every number is built only from games played BEFORE the game it is for, so it can be tested on history without peeking.
Each signal is a small, shrunk number (0 = league-average team) so a team with few games never gets an extreme value."""
from bisect import bisect_left
from collections import defaultdict

import numpy as np
import pandas as pd

FEATURES = ["form_att", "opp_def", "h2h", "rest", "sot_att", "sot_def", "conv"]
SHRINK = 3.0          # a team's own average counts as much as this many league-average games


def _rel(vals, base, k=SHRINK):
    """(sum of vals + k league-average games) / (n + k) / base - 1: the shrunk size of a team's average against the league's."""
    n = len(vals)
    return (sum(vals) + k * base) / (n + k) / base - 1 if base > 0 else 0.0


class Logs:
    """Every team's games in date order, so 'the last 5 before this date' is a fast lookup."""

    def __init__(self, df: pd.DataFrame):
        self.games = defaultdict(list)
        self.dates = defaultdict(list)
        d = df.sort_values("date")
        cols = ["date", "home", "away", "hg", "ag", "sot_h", "sot_a", "shots_h", "shots_a", "c_h", "c_a", "yc_h", "yc_a", "rc_h", "rc_a", "hthg", "htag"]
        for r in d[[c for c in cols if c in d.columns]].itertuples(index=False):
            r = {k: (None if isinstance(v, float) and np.isnan(v) else v) for k, v in r._asdict().items()}   # a missing number is None, never nan
            for side, team, opp in (("h", r["home"], r["away"]), ("a", r["away"], r["home"])):
                o = "a" if side == "h" else "h"
                first_for = r.get("hthg" if side == "h" else "htag")
                first_against = r.get("htag" if side == "h" else "hthg")
                rec = {"date": r["date"], "opp": opp, "home": side == "h",
                       "gf": r["hg" if side == "h" else "ag"], "ga": r["ag" if side == "h" else "hg"],
                       "sotf": r.get(f"sot_{side}"), "sota": r.get(f"sot_{o}"), "shf": r.get(f"shots_{side}"), "sha": r.get(f"shots_{o}"),
                       "cf": r.get(f"c_{side}"), "yc": r.get(f"yc_{side}"), "yca": r.get(f"yc_{o}"), "rc": r.get(f"rc_{side}"), "rca": r.get(f"rc_{o}"),
                       "h1f": first_for, "h1a": first_against}
                self.games[team].append(rec)
                self.dates[team].append(r["date"])

    def before(self, team, date, n=None):
        i = bisect_left(self.dates[team], date)
        g = self.games[team][:i]
        return g[-n:] if n else g


def _clean(vals):
    return [v for v in vals if v is not None and not (isinstance(v, float) and np.isnan(v))]


def league_base(df: pd.DataFrame) -> dict:
    """League averages used as the 'normal' each team is compared with."""
    g = (df["hg"].sum() + df["ag"].sum()) / max(2 * len(df), 1)
    ok = df.dropna(subset=["sot_h", "sot_a"]) if "sot_h" in df else df.iloc[0:0]
    sot = (ok["sot_h"].sum() + ok["sot_a"].sum()) / max(2 * len(ok), 1) if len(ok) else 0.0
    conv = (ok["hg"].sum() + ok["ag"].sum()) / max(ok["sot_h"].sum() + ok["sot_a"].sum(), 1) if len(ok) else 0.0
    h = df.dropna(subset=["hthg", "htag"]) if "hthg" in df else df.iloc[0:0]
    share = (h["hthg"].sum() + h["htag"].sum()) / max(h["hg"].sum() + h["ag"].sum(), 1) if len(h) else 0.44
    return {"g": max(g, 0.2), "sot": sot, "conv": conv, "h1share": share if 0.3 < share < 0.6 else 0.44}


def team_signals(logs: Logs, team: str, opp: str, date, base: dict, rest_opp=None) -> dict:
    """What recent games, past meetings, rest and shots say about `team` scoring against `opp` (0 = no information either way)."""
    mine, theirs = logs.before(team, date), logs.before(opp, date)
    f = {k: 0.0 for k in FEATURES}
    f["form_att"] = _rel([g["gf"] for g in mine[-5:]], base["g"])
    f["opp_def"] = _rel([g["ga"] for g in theirs[-5:]], base["g"])
    meet = [g for g in mine if g["opp"] == opp][-4:]
    f["h2h"] = _rel([g["gf"] for g in meet], base["g"], k=4.0)
    rest = (pd.Timestamp(date) - pd.Timestamp(mine[-1]["date"])).days if mine else None
    rest_o = (pd.Timestamp(date) - pd.Timestamp(theirs[-1]["date"])).days if theirs else None
    f["rest"] = float(np.clip(((rest or 7) - (rest_o or 7)) / 5.0, -1, 1)) if rest is not None and rest_o is not None else 0.0
    sot_f, sot_a = _clean([g["sotf"] for g in mine[-8:]]), _clean([g["sota"] for g in theirs[-8:]])
    f["sot_att"] = _rel(sot_f, base["sot"]) if base["sot"] and sot_f else 0.0
    f["sot_def"] = _rel(sot_a, base["sot"]) if base["sot"] and sot_a else 0.0
    long_f = [g for g in mine[-15:] if g["sotf"] is not None]
    if base["conv"] and long_f:
        goals, shots = sum(g["gf"] for g in long_f), sum(g["sotf"] for g in long_f)
        f["conv"] = (goals + 6 * base["conv"]) / (shots + 6) / base["conv"] - 1      # goals per shot on target, shrunk to the league rate
    return f


def first_half_share(logs: Logs, team: str, date, base: dict, n=20, k=12.0) -> float:
    """Share of the goals in this team's games (scored and let in) that came before half-time, shrunk to the league share."""
    g = [x for x in logs.before(team, date, n) if x["h1f"] is not None and x["h1a"] is not None]
    tot = sum(x["gf"] + x["ga"] for x in g)
    first = sum(x["h1f"] + x["h1a"] for x in g)
    return (first + k * base["h1share"]) / (tot + k) if tot or k else base["h1share"]


def card_rate(logs: Logs, team: str, date, n=10):
    """Yellow cards (+2 per red) per game for this team lately, or None."""
    g = [x for x in logs.before(team, date, n) if x["yc"] is not None]
    return (sum(x["yc"] + 2 * (x["rc"] or 0) for x in g) / len(g)) if len(g) >= 3 else None


# ---- What the past-game tests kept (walk-forward on ~3,400 games from 34 ESPN leagues; see tests/test_signals.py) -----------------
# Recent form and the opponent's recent defence improved the result and team-to-score log loss in most folds (small: about 0.1%).
# Head-to-head, rest days, shots on target and conversion did NOT beat the plain model, and a team's own first-half share was no
# better than the league's, so those are shown as facts but never change a chance.
FORM_B, OPP_B = 0.10, 0.056      # fitted: log(expected goals) moves by FORM_B * form + OPP_B * opponent's leakiness
THIN_LEAGUE = 1000               # the test sample was leagues with fewer games than this; long-history leagues are left to the base model
CARD_A, CARD_B, CARD_DISP = 1.19, 0.608, 1.25   # yellow cards in a game = A + B * (home rate + away rate); a little more spread than Poisson


def goal_scales(logs: Logs, home: str, away: str, date, base: dict):
    """(scale for home goals, scale for away goals, home signals, away signals)."""
    fh, fa = team_signals(logs, home, away, date, base), team_signals(logs, away, home, date, base)
    kh = float(np.exp(FORM_B * fh["form_att"] + OPP_B * fh["opp_def"]))
    ka = float(np.exp(FORM_B * fa["form_att"] + OPP_B * fa["opp_def"]))
    return kh, ka, fh, fa


def cards_mean(logs: Logs, home: str, away: str, date):
    """Expected yellow cards (reds count double) in this game from both teams' recent rates, or None without data."""
    a, b = card_rate(logs, home, date), card_rate(logs, away, date)
    return None if a is None or b is None else CARD_A + CARD_B * (a + b)


def cards_team_means(logs: Logs, home: str, away: str, date):
    """(home's expected cards, away's expected cards): the game total split with the same fitted formula, half the base each plus that team's own rate."""
    a, b = card_rate(logs, home, date), card_rate(logs, away, date)
    return None if a is None or b is None else (CARD_A / 2 + CARD_B * a, CARD_A / 2 + CARD_B * b)


def cards_over(mean: float, line: float) -> float:
    from scipy.stats import nbinom
    return float(nbinom.sf(int(line), mean / (CARD_DISP - 1), 1 / CARD_DISP))
