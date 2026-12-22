"""What each team has been doing lately, worked out game by game in date order, so nothing from after a game can leak into it.
The trained goal model (trained.py) and the script that trained it (tools/train_goals.py) both use exactly this code."""
import math
from collections import defaultdict, deque

from scoresense.pastprice import Strengths

NAN = float("nan")
RECENT, AT_VENUE, MIN_GAMES = 8, 6, 3
ELO_K, ELO_HOME = 20.0, 60.0
# one side: goals for and against, shots on target for and against, points, corners for and against (last 8 games); goals for, against and points at this venue (last 6)
SIDE = ("gf", "ga", "sf", "sa", "pts", "cf", "ca", "vgf", "vga", "vpts")
# own / opp: log of the goals Dixon-Coles expects from this side and from the other. o_ = this side's numbers, p_ = the opponent's.
# price_own / price_opp: the same two goals as the teams' past closing prices put them (pastprice.py)
NAMES = ("own", "opp", "home", "elo") + tuple("o_" + s for s in SIDE) + tuple("p_" + s for s in SIDE) + ("rest_o", "rest_p", "price_own", "price_opp")
SHOTS = tuple(i for i, n in enumerate(NAMES) if n[2:] in ("sf", "sa", "cf", "ca"))      # unknown in leagues that only publish scores
PRICES = (NAMES.index("price_own"), NAMES.index("price_opp"))                          # unknown in leagues without saved closing prices


def _pair(a, b):
    """Two counts, or nan for both when either is missing or the feed filled a blank with 0-0."""
    if a is None or b is None or a != a or b != b or (a == 0 and b == 0):
        return NAN, NAN
    return float(a), float(b)


def _mean(games, i):
    v = [g[i] for g in games if g[i] == g[i]]
    return sum(v) / len(v) if len(v) >= MIN_GAMES else NAN


class Form:
    """One league's finished games (a frame with date, home, away, hg, ag and, when known, sot_h/a, c_h/a and odds_h/d/a). Ask rows() about games in date order:
    it first takes in every game played before that date, and only those."""

    def __init__(self, games):
        g = games.sort_values("date", kind="stable")
        blank = [None] * len(g)
        self.todo = deque(zip(g["date"], g["home"], g["away"], g["hg"], g["ag"], *(g[c] if c in g else blank for c in ("sot_h", "sot_a", "c_h", "c_a"))))
        self.prices = Strengths(games)
        self.elo = defaultdict(lambda: 1500.0)
        self.all = defaultdict(lambda: deque(maxlen=RECENT))
        self.venue = defaultdict(lambda: deque(maxlen=AT_VENUE))
        self.last = {}

    def _add(self, day, home, away, hg, ag, sot_h, sot_a, c_h, c_a):
        (sh, sa), (ch, ca) = _pair(sot_h, sot_a), _pair(c_h, c_a)
        want = 1 / (1 + 10 ** ((self.elo[away] - self.elo[home] - ELO_HOME) / 400))
        move = ELO_K * (1 + math.log1p(abs(hg - ag)) / 2) * ((1.0 if hg > ag else 0.5 if hg == ag else 0.0) - want)
        self.elo[home] += move
        self.elo[away] -= move
        ph, pa = (3, 0) if hg > ag else (1, 1) if hg == ag else (0, 3)
        for team, at, game in ((home, "h", (hg, ag, sh, sa, ph, ch, ca)), (away, "a", (ag, hg, sa, sh, pa, ca, ch))):
            self.all[team].append(game)
            self.venue[team, at].append(game)
            self.last[team] = day

    def _side(self, team, at):
        g, v = self.all[team], self.venue[team, at]
        return [_mean(g, i) for i in range(7)] + [_mean(v, 0), _mean(v, 1), _mean(v, 4)]

    def _rest(self, team, day):
        return float(min(14, max(2, (day - self.last[team]).days))) if team in self.last else 14.0

    def rows(self, day, home, away, lh, la):
        """Two lists of NAMES: one for the home side's goals, one for the away side's. lh, la = the goals Dixon-Coles expects."""
        while self.todo and self.todo[0][0] < day:
            self._add(*self.todo.popleft())
        h, a = self._side(home, "h"), self._side(away, "a")
        gap, rh, ra = (self.elo[home] - self.elo[away]) / 400, self._rest(home, day), self._rest(away, day)
        ph, pa = self.prices.goals(day, home, away) or (NAN, NAN)
        return ([math.log(lh), math.log(la), 1.0, gap] + h + a + [rh, ra, ph, pa], [math.log(la), math.log(lh), 0.0, -gap] + a + h + [ra, rh, pa, ph])
