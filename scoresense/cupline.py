"""Cup ties, European nights and friendlies: clubs that share no league, put on one scale by the closing prices of their PAST games.

A model fitted on one cup's few results knows next to nothing about most of its clubs. But bookmakers price those clubs week after week in their own leagues, and they price
every cup game between clubs of different leagues. Together that says how strong a club is inside its league (pastprice.py) and how far apart the leagues are:
  * every league has a level. It starts from its tier, and every priced game against clubs of another league moves it;
  * a club from outside the priced leagues (a U21 side, an amateur, a national team) has a strength of its own from its earlier priced games, held near the usual newcomer of that cup;
  * goals are counted cup by cup: EFL Trophy games have 3.9 on average, Libertadores games 1.7.
The price of the game being forecast is never used: the APP line stays a second opinion on it.

Tested on 1,583 priced cup games of August to December 2026, each forecast on the Monday before; the settings below came from January to July alone. Log-loss 1.027 (one model per
cup, and club ratings with a learned step per tier, as the app did before) -> 0.936, the closing price 0.873. Picks given 65% or more: 175, of which 66% won -> 361, of which 79% won.
On 633 more cup games that never had a price: 1.068 -> 1.006. Clubs are matched by pairs learned from shared games (shipped.py): guessing by shared words cost 0.02."""
import math

import numpy as np
import pandas as pd
from scipy.optimize import brentq

from scoresense import divisions, elo, smallleagues
from scoresense.backtest import shin_many
from scoresense.names import which_team
from scoresense.pastprice import WINDOW, Strengths, _wins, implied

HALF, BACK = 60.0, 365                               # days: a priced cup game counts half as much after HALF, and is dropped after BACK
TIER, LEAGUE = 0.15, 0.5                             # a league starts this much lower (log goals) for every tier down, and is held there this firmly
NEWCOMER, CUP, CLUB = -0.2, 0.5, 0.3                 # the usual newcomer of a cup; how firmly that is held; how firmly a club is held to it
GOALS_HALF, GOALS_PULL, GOALS = 240.0, 20, 1.12      # real goals for every goal the win prices imply, per cup; held near GOALS by so many games
KNOWN = 10                                           # two strangers get a forecast only in a cup with this many priced games
NATIONS = {"EX:uefa.nations", "EX:fifa.friendly"}    # one group: the same teams play both
FRIENDLY = "EX:club.friendly"
AMERICAS = {"arg", "bol", "bra", "chi", "col", "ecu", "par", "per", "uru", "ven"}
ASIA, AFRICA, NORTH = {"aus", "chn", "idn", "ind", "jpn", "ksa", "mys", "tha"}, {"gha", "nga", "rsa"}, {"crc", "gua", "hon", "mex", "slv", "usa"}
ODDS = ["odds_h", "odds_d", "odds_a"]
_N = np.arange(9)
_LOGFACT = np.array([math.lgamma(k + 1) for k in _N])
_SIDE = np.sign(np.subtract.outer(_N, _N))           # 1 home win, 0 draw, -1 away win


def _group(cup):
    return "nations" if cup in NATIONS else cup


def country(code):
    """"E2" -> "eng", "EX:uru.1" -> "uru"."""
    if code.startswith("EX:"):
        return code[3:].split(".")[0]
    return {"SC": "sco", "SP": "esp"}.get(code[:2]) or {"E": "eng", "D": "ger", "I": "ita", "F": "fra", "N": "ned", "B": "bel", "P": "por", "T": "tur", "G": "gre"}.get(code[:1], code)


def _enters(league, cup):
    """Can a club of this league play in this cup? One name can stand for a club here and another one across the sea (Liverpool, Nacional, Santos)."""
    if cup in NATIONS:
        return False
    where, own = country(cup), country(league)
    area = {"conmebol": AMERICAS, "afc": ASIA, "caf": AFRICA, "club": {own}, "uefa": set() if own in AMERICAS | ASIA | AFRICA | NORTH else {own}}.get(where, {where})
    return own in area


def _goals(p):
    """(log home goals, log away goals) behind each row of (home, draw, away) chances. No two plain goal counts give a huge favourite so few draws: its opponent is then put at half a goal."""
    u, low = implied(p), math.log(0.5)
    for i in np.flatnonzero(np.isnan(u).any(1)):
        side = int(p[i, 2] > p[i, 0])
        u[i, side], u[i, 1 - side] = brentq(lambda m: _wins(np.array([[m, low]]))[0, 0] - p[i, 2 * side], -3, 2.5), low
    return u


class Cups:
    """Every club's strength as it stood on the morning of `day`. games: finished games (date, league, home, away, hg, ag and prices where known);
    names: {ESPN's spelling, which the cups use: the spelling of the club's own league}."""

    def __init__(self, games, names, day):
        day = pd.Timestamp(day)
        g = games[(games["date"] < day) & (games["date"] >= day - pd.Timedelta(days=WINDOW))]
        self.names, self.club, self.plain, common, taken = names, {}, {}, [], set(names.values())
        cup = g["league"].map(divisions.is_cup).astype(bool)
        for lg, x in g[~cup].groupby("league"):
            fit = Strengths(x).latest() if divisions.is_domestic(lg) else None
            if not fit:
                continue
            teams, base, edge = fit
            common.append((base, edge))
            last = pd.concat([x.groupby("home")["date"].max(), x.groupby("away")["date"].max()]).groupby(level=0).max()
            other = not lg.startswith("EX:") or lg[3:] in smallleagues.WHOLE      # a league football-data names: ESPN may spell its clubs differently
            for t, (att, dfn) in teams.items():
                self.club.setdefault(t, []).append((t in taken and other, last[t], (lg, att, dfn, base, edge)))
                if other and t not in taken:
                    self.plain[tuple(elo._tokens(t)), which_team(t)] = t
        self.common = tuple(np.mean(common, 0)) if common else (0.15, 0.25)
        self._solve(g[cup], day)

    def _side(self, cup, name):
        """(where its level is kept, attack, defence, league average, home edge) of a side in this cup: a club of one of the leagues, or somebody known from cups alone."""
        t = self.names.get(name) or (name if name in self.club else self.plain.get((tuple(elo._tokens(name)), which_team(name))))
        mine = [x for x in self.club.get(t, ()) if _enters(x[2][0], cup)]
        return max(mine, key=lambda x: x[:2])[2] if mine else (("club", name), 0.0, 0.0, *self.common)      # moved up or down: the league it played in last

    def _solve(self, c, day):
        """The levels that fit the prices of the earlier cup games best (weighted least squares)."""
        odds = c[ODDS].to_numpy(float)
        fine = (np.nan_to_num(odds) > 1).all(1) & ((day - c["date"]).dt.days <= BACK).to_numpy(bool)
        c, odds = c[fine], odds[fine]
        u = _goals(np.asarray(shin_many(odds), float)) if len(c) else np.zeros((0, 2))
        age, group = (day - c["date"]).dt.days.to_numpy(float), [_group(x) for x in c["league"]]
        sides = [(self._side(k, h), self._side(k, a)) for k, h, a in zip(c["league"], c["home"], c["away"])]
        self.goals = {}
        real_goals, w = (c["hg"] + c["ag"]).to_numpy(float), 0.5 ** (age / GOALS_HALF)
        for k in set(group):
            i = np.array([x == k for x in group])
            self.goals[k] = float((w[i] @ real_goals[i] + GOALS_PULL * GOALS * 2.7) / (w[i] @ np.exp(u[i]).sum(1) + GOALS_PULL * 2.7))
        self.priced = {k: group.count(k) for k in set(group)}
        votes = {}
        for pair, k in zip(sides, group):                        # a stranger belongs to the cup it plays in most
            for (key, *_) in pair:
                if isinstance(key, tuple):
                    v = votes.setdefault(key, {})
                    v[k] = v.get(k, 0) + (0.1 if k == FRIENDLY else 1)
        at = {k: i for i, k in enumerate([*sorted({x[2][0] for v in self.club.values() for x in v}), *(("cup", k) for k in sorted(set(group))), *sorted(votes)])}
        m, v = np.zeros((len(at), len(at))), np.zeros(len(at))
        for k, i in at.items():
            if isinstance(k, str):
                m[i, i], v[i] = LEAGUE, -LEAGUE * TIER * (divisions.tier(k) - 1)
            elif k[0] == "cup":
                m[i, i], v[i] = m[i, i] + CUP, v[i] + CUP * NEWCOMER
            else:
                j = at["cup", max(votes[k], key=votes[k].get)]
                m[i, i] += CLUB
                m[j, j] += CLUB
                m[i, j] -= CLUB
                m[j, i] -= CLUB
        for ((kh, ah, dh, bh, eh), (ka, aa, da, ba, ea)), (lh, la), days in zip(sides, u, age):
            if kh != ka:
                i, j, w = at[kh], at[ka], 0.5 ** (days / HALF)
                off = w * (lh - la - (eh + ea) / 2 - ah - da + aa + dh) / 2      # how much more the bookmakers thought of the home side than the two leagues' own games say
                m[i, i] += w
                m[j, j] += w
                m[i, j] -= w
                m[j, i] -= w
                v[i] += off
                v[j] -= off
        self.level = dict(zip(at, np.linalg.solve(m, v))) if at else {}

    def predict(self, cup, home, away):
        """{h, d, a: the chances; home, away: expected goals; leagues: each side's own league or None; new: sides never seen before}. None between strangers in a cup without prices."""
        group, (kh, ah, dh, bh, eh), (ka, aa, da, ba, ea) = _group(cup), self._side(cup, home), self._side(cup, away)
        new = [t for t, k in ((home, kh), (away, ka)) if k not in self.level]
        if len(new) == 2 and self.priced.get(group, 0) < KNOWN:
            return None
        usual = self.level.get(("cup", group), NEWCOMER)
        gap = 0.0 if kh == ka else self.level.get(kh, usual) - self.level.get(ka, usual)
        u = np.array([[(bh + ba) / 2 + (eh + ea) / 2 + ah + da + gap, (bh + ba) / 2 + aa + dh - gap]])
        (h, a), more = _wins(u)[0], self.goals.get(group, GOALS)
        return {"h": float(h), "d": float(1 - h - a), "a": float(a), "home": float(math.exp(u[0, 0]) * more), "away": float(math.exp(u[0, 1]) * more),
                "leagues": tuple(None if isinstance(k, tuple) else k for k in (kh, ka)), "new": new}


def grid(p):
    """The chance of every score (home goals down): the home wins, the draws and the away wins add up to p's chances, and the goals to p's goals."""
    more, want = 1.0, p["home"] + p["away"]
    for _ in range(5):                                           # more draws than two plain goal counts give means fewer goals, so the counts are raised until the total is right
        g = np.outer(*(np.exp(-m + _N * math.log(m) - _LOGFACT) for m in (p["home"] * more, p["away"] * more)))
        for side, chance in ((1, p["h"]), (0, p["d"]), (-1, p["a"])):
            g[_SIDE == side] *= chance / g[_SIDE == side].sum()
        more *= want / float((g * np.add.outer(_N, _N)).sum())
    return g


def spellings(conn):
    """{ESPN's name of a club: ours}, for the leagues whose names come from football-data."""
    return dict(tuple(r) for r in conn.execute("SELECT theirs, ours FROM espn_names"))


def frame(conn, since=None):
    """(finished games, spellings) as Cups wants them."""
    g = pd.read_sql_query("SELECT date, league, home, away, hg, ag, odds_h, odds_d, odds_a FROM matches WHERE hg IS NOT NULL AND date >= ?", conn, params=(since or "",), parse_dates=["date"])
    for x in ODDS:
        g[x] = pd.to_numeric(g[x], errors="coerce")
    return g, spellings(conn)


def build(conn, today):
    return Cups(*frame(conn, str((pd.Timestamp(today) - pd.Timedelta(days=WINDOW)).date())), today)
