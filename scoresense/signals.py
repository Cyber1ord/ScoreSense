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


def corners_over(mean: float, line: float) -> float:
    from scipy.stats import nbinom
    return float(nbinom.sf(int(line), mean / (CORNER_DISP - 1), 1 / CORNER_DISP))


def cards_over(mean: float, line: float) -> float:
    from scipy.stats import nbinom
    return float(nbinom.sf(int(line), mean / (CARD_DISP - 1), 1 / CARD_DISP))
