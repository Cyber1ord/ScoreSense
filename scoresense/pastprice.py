"""How strong each team is, read from the closing prices of its PAST games. A bookmaker's price already holds line-ups, injuries and form that results show only slowly,
so what a team was priced at in its last games says more about it than the scores did. The price of the game being forecast is never used: the APP line stays a second opinion on it.

Every past price is turned into the goals it expected from both sides. Then each team in the league gets one attack and one defence number that fit all those goals best
(weighted least squares: a game counts half as much after MEMORY days)."""
import math

import numpy as np

from scoresense.backtest import shin_many

MEMORY, WINDOW = 30.0, 400          # days. 30 was the best of 15 to 240 on the 2024/25 season
PULL = 0.1                          # holds a team with few priced games near the league average
NEW_CLUB = (-0.09, 0.05)            # attack, defence of a club before its first priced game in a league, against an average team (125 such games before July 2025; the 121 since: -0.10, 0.06)
# A league needs MIN_GAMES priced games, MIN_EACH a club on average, and prices for MIN_SHARE of what counts (newer games count more). Leagues that football-data
# has no file for have results but only the prices the app has saved itself since December 2026: replayed that way on 16 of them, past prices helped from a share of 0.8 up (about 10 weeks of saved prices) and not before.
MIN_GAMES, MIN_EACH, MIN_SHARE = 30, 4, 0.8
_K = np.arange(12)
_LOGFACT = np.array([math.lgamma(k + 1) for k in _K])


def _wins(u):
    """(home win, away win) chances for rows of (log home goals, log away goals)."""
    a, b = (np.exp(_K * u[:, [i]] - np.exp(u[:, [i]]) - _LOGFACT) for i in (0, 1))
    ca, cb = np.cumsum(a, 1), np.cumsum(b, 1)
    return np.stack([(a[:, 1:] * cb[:, :-1]).sum(1), (b[:, 1:] * ca[:, :-1]).sum(1)], 1) / (ca[:, -1] * cb[:, -1])[:, None]


def implied(p):
    """Rows of (home, draw, away) chances -> rows of (log home goals, log away goals) that produce them. nan where no goals do."""
    want, e = np.asarray(p, dtype=float)[:, [0, 2]], 1e-5
    u = np.tile(np.log([1.4, 1.1]), (len(want), 1))
    for _ in range(30):                                              # Newton, all games at once
        off = _wins(u) - want
        dh, da = ((_wins(u + step) - want - off) / e for step in ([e, 0.0], [0.0, e]))
        det = dh[:, 0] * da[:, 1] - da[:, 0] * dh[:, 1]
        step = np.stack([off[:, 0] * da[:, 1] - da[:, 0] * off[:, 1], dh[:, 0] * off[:, 1] - dh[:, 1] * off[:, 0]], 1) / det[:, None]
        u = np.clip(u - np.clip(step, -0.4, 0.4), -3, 2)
        if np.abs(step).max() < 1e-6:
            break
    u[np.abs(_wins(u) - want).max(1) > 0.004] = np.nan
    return u


def _solve(h, a, y, w, n):
    """log goals = base + home edge + attack of the scorer + defence of the other side. h, a: team numbers; y: log goals (home, away); w: weights. Returns (attack, defence, base, home edge)."""
    m, r = len(h), np.arange(2 * len(h))
    x = np.zeros((2 * m, 2 * n + 2))
    x[r, np.concatenate([h, a])] = 1.0
    x[r, n + np.concatenate([a, h])] = 1.0
    x[:, 2 * n] = 1.0
    x[:m, 2 * n + 1] = 1.0
    xw = x * np.concatenate([w, w])[:, None]
    pull = np.concatenate([np.full(2 * n, PULL), [1e-9, 1e-9]])
    b = np.linalg.solve(x.T @ xw + np.diag(pull), xw.T @ np.concatenate([y[:, 0], y[:, 1]]))
    return b[:n], b[n:2 * n], b[2 * n], b[2 * n + 1]


class Strengths:
    """One league's finished games (a frame with date, home, away and, where known, odds_h / odds_d / odds_a)."""

    def __init__(self, games):
        self.known, self.fit = None, None
        cols = ["odds_h", "odds_d", "odds_a"]
        if not len(games) or any(c not in games for c in cols):
            self.day = np.zeros(0, int)
            return
        g = games.sort_values("date", kind="stable")
        self.day = g["date"].to_numpy(dtype="datetime64[D]").astype(int)
        self.home, self.away = g["home"].to_numpy(), g["away"].to_numpy()
        self.odds = g[cols].to_numpy(dtype=float)
        real = (np.nan_to_num(self.odds) > 1).all(1)
        self.ok = real & ((1 / np.where(real[:, None], self.odds, 1.0)).sum(1) > 1)       # a real set of prices always adds up to more than 100%
        self.y = np.full((len(g), 2), np.nan)
        self.done = ~self.ok

    def _strengths(self, k):
        """Every team's numbers from the first k games, or None when the league has too few prices."""
        i = np.arange(np.searchsorted(self.day, self.day[k - 1] - WINDOW), k) if k else np.zeros(0, int)
        if self.ok[i].sum() < MIN_GAMES:
            return None
        w = 0.5 ** ((self.day[k - 1] - self.day[i]) / MEMORY)
        if w[self.ok[i]].sum() < MIN_SHARE * w.sum():
            return None
        new = i[~self.done[i]]
        if len(new):
            self.y[new] = implied(shin_many(self.odds[new]))
            self.done[new] = True
        good = ~np.isnan(self.y[i]).any(1)
        i, w = i[good], w[good]
        teams = {t: j for j, t in enumerate(sorted(set(self.home[i]) | set(self.away[i])))}
        if 2 * len(i) < MIN_EACH * len(teams):
            return None
        h, a = (np.array([teams[t] for t in side[i]]) for side in (self.home, self.away))
        att, dfn, base, edge = _solve(h, a, self.y[i], w, len(teams))
        return {t: (att[j], dfn[j]) for t, j in teams.items()}, base, edge

    def latest(self):
        """(every team's (attack, defence), league average, home edge) from all its games, or None when it has too few prices."""
        return self._strengths(len(self.day)) if len(self.day) else None

    def goals(self, day, home, away):
        """(log home goals, log away goals) that past prices expect, from games before that day only. None when the league has too few prices."""
        k = int(np.searchsorted(self.day, np.datetime64(day, "D").astype(int)))
        if k != self.known:                                          # every coming game is worked out from the same past games, so this runs once for all of them
            self.known, self.fit = k, self._strengths(k) if k else None
        if self.fit is None:
            return None
        teams, base, edge = self.fit
        (ah, dh), (aa, da) = teams.get(home, NEW_CLUB), teams.get(away, NEW_CLUB)
        return float(base + edge + ah + da), float(base + aa + dh)
