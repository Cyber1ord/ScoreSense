"""Alternative football models for the Model test. Each is fitted on games before a date, then asked for win / draw / loss chances.
None of them changes the live app until the Model test shows it beating the market on earlier games.
  dyn    - strengths that drift game by game (an online Poisson update), learning speed picked per league on its own past
  pi     - pi-ratings: separate home and away ratings per team, updated by the goal-difference error
  adapt  - the app model with its shrinkage strength picked per league on the newest part of its own history
  bivar  - the app model's expected goals, with the two sides' goals allowed to move together (bivariate Poisson)
  stack  - the app model and Elo combined in log space, with the mix learned on earlier games"""
import math

import numpy as np
from scipy.stats import poisson

from scoresense.model import DixonColes, _tau, markets

MAXG = 8
GOALS = np.arange(MAXG + 1)


def _sorted(hist):
    return hist.sort_values("date")[["date", "home", "away", "hg", "ag"]].itertuples(index=False)


def _grid(lam, mu, rho=-0.05):
    g = np.outer(poisson.pmf(GOALS, lam), poisson.pmf(GOALS, mu))
    for i, j in ((0, 0), (0, 1), (1, 0), (1, 1)):
        g[i, j] *= float(_tau(np.array(i), np.array(j), np.array(lam), np.array(mu), rho))
    return g / g.sum()


def chances(grid):
    m = markets(grid)
    return (m["h"], m["d"], m["a"])


# ---------------------------------------------------------------- dynamic strengths
class Dyn:
    """Attack and defence per team, nudged after every game by how far the goals were from the expected goals, and relaxed towards average while a team is idle."""
    RELAX_DAYS = 500.0

    def __init__(self, eta):
        self.eta, self.att, self.dfn, self.last, self.base, self.hadv = eta, {}, {}, {}, 0.0, 0.0

    def _decay(self, team, day):
        if team in self.last:
            k = math.exp(-max(0, (day - self.last[team]).days) / self.RELAX_DAYS)
            self.att[team] *= k
            self.dfn[team] *= k
        else:
            self.att[team] = self.dfn[team] = 0.0
        self.last[team] = day

    def lams(self, home, away):
        a_h, d_h, a_a, d_a = (self.att.get(home, 0.0), self.dfn.get(home, 0.0), self.att.get(away, 0.0), self.dfn.get(away, 0.0))
        return math.exp(self.base + self.hadv + a_h + d_a), math.exp(self.base + a_a + d_h)

    def update(self, day, home, away, hg, ag):
        self._decay(home, day)
        self._decay(away, day)
        lam, mu = self.lams(home, away)
        e1, e2 = self.eta * (hg - lam), self.eta * (ag - mu)
        self.att[home] += e1
        self.dfn[away] += e1
        self.att[away] += e2
        self.dfn[home] += e2


def _dyn_run(rows, eta):
    """Replay games in order; returns (model, log-loss of the predictions made on the way). Only the newer half counts towards the score."""
    h = np.array([r[3] for r in rows], dtype=float)
    a = np.array([r[4] for r in rows], dtype=float)
    m = Dyn(eta)
    m.base = math.log(max(a.mean(), 0.2))
    m.hadv = math.log(max(h.mean(), 0.2) / max(a.mean(), 0.2))
    ll, n, half = 0.0, 0, len(rows) // 2
    for i, (day, home, away, hg, ag) in enumerate(rows):
        if i >= half:
            lam, mu = m.lams(home, away)
            p = chances(_grid(lam, mu))
            y = 0 if hg > ag else 1 if hg == ag else 2
            ll += -math.log(max(p[y], 1e-9))
            n += 1
        m.update(day, home, away, int(hg), int(ag))
    return m, (ll / n if n else 0.0)


def fit_dyn(hist, etas=(0.02, 0.04, 0.08)):
    rows = list(_sorted(hist))
    best = None
    if len(rows) >= 120:
        for e in etas:
            _, s = _dyn_run(rows, e)
            if best is None or s < best[0]:
                best = (s, e)
    eta = best[1] if best else 0.04
    model, _ = _dyn_run(rows, eta)
    model.eta_used = eta
    return model


def dyn_chances(model, home, away):
    lam, mu = model.lams(home, away)
    return chances(_grid(lam, mu))


# ---------------------------------------------------------------- pi-ratings
def _psi(r):
    return math.copysign(10 ** (abs(r) / 3.0) - 1, r)


def _psi_err(e):
    return math.copysign(3.0 * math.log10(1 + abs(e)), e)


class Pi:
    LAMBDA, GAMMA = 0.06, 0.6

    def __init__(self):
        self.rh, self.ra, self.s, self.c = {}, {}, 0.6, 0.45

    def expected(self, home, away):
        return _psi(self.rh.get(home, 0.0)) - _psi(self.ra.get(away, 0.0))

    def update(self, home, away, hg, ag):
        err = (hg - ag) - self.expected(home, away)
        w = _psi_err(err)
        self.rh[home] = self.rh.get(home, 0.0) + self.LAMBDA * w
        self.ra[home] = self.ra.get(home, 0.0) + self.LAMBDA * self.GAMMA * w
        self.ra[away] = self.ra.get(away, 0.0) - self.LAMBDA * w
        self.rh[away] = self.rh.get(away, 0.0) - self.LAMBDA * self.GAMMA * w

    def probs_from(self, d):
        z = self.s * d
        ph, pa = 1 / (1 + math.exp(-(z - self.c))), 1 / (1 + math.exp(z + self.c))
        pd = max(1e-6, 1 - ph - pa)
        t = ph + pd + pa
        return (ph / t, pd / t, pa / t)

    def chances(self, home, away):
        return self.probs_from(self.expected(home, away))


def fit_pi(hist):
    p = Pi()
    seen = []
    for day, home, away, hg, ag in _sorted(hist):
        seen.append((p.expected(home, away), 0 if hg > ag else 1 if hg == ag else 2))
        p.update(home, away, int(hg), int(ag))
    tail = seen[len(seen) // 3:]
    if len(tail) >= 60:                  # map goal-difference to W/D/L chances with the sequential predictions made on the way
        best = None
        for s in (0.3, 0.45, 0.6, 0.8, 1.0, 1.3):
            for c in (0.2, 0.3, 0.45, 0.6, 0.8):
                p.s, p.c = s, c
                ll = sum(-math.log(max(p.probs_from(d)[y], 1e-9)) for d, y in tail)
                if best is None or ll < best[0]:
                    best = (ll, s, c)
        p.s, p.c = best[1], best[2]
    return p


# ---------------------------------------------------------------- adaptive shrinkage
def _holdout_ll(model, rows):
    ll = 0.0
    for day, home, away, hg, ag in rows:
        p = chances(model.score_grid(home, away))
        ll += -math.log(max(p[0 if hg > ag else 1 if hg == ag else 2], 1e-9))
    return ll / max(1, len(rows))


def fit_adapt(hist, as_of, half_life, ridge0):
    """The app model, refitted with whichever shrinkage (usual or three times stronger) predicted the newest quarter of this league's history better."""
    h = hist.sort_values("date")
    cut = int(len(h) * 0.75)
    cands = [ridge0, max(3 * ridge0, 0.3)]
    pick = ridge0
    if len(h) >= 160:
        late = list(_sorted(h.iloc[cut:]))
        score = []
        for r in cands:
            try:
                m = DixonColes().fit(h.iloc[:cut], as_of=h.iloc[cut]["date"], half_life_days=half_life, ridge=r)
                score.append(_holdout_ll(m, late))
            except Exception:
                score.append(1e9)
        pick = cands[int(np.argmin(score))]
    return DixonColes().fit(hist, as_of=as_of, half_life_days=half_life, ridge=pick), pick


# ---------------------------------------------------------------- bivariate goals
def _lams(model, home, away):
    a_h, d_h = model._strength(home)
    a_a, d_a = model._strength(away)
    return math.exp(model.base + model.home_adv + a_h + d_a), math.exp(model.base + a_a + d_h)


def estimate_cov(model, hist, last=400):
    """How much more the two sides' goals move together than the model expects, from the newest games: the average of (home goals - expected) x (away goals - expected)."""
    rows = list(_sorted(hist.tail(last)))
    if len(rows) < 80:
        return 0.0
    cv = [(hg - lam) * (ag - mu) for (day, home, away, hg, ag) in rows for lam, mu in [_lams(model, home, away)]]
    return max(0.0, min(0.25, float(np.mean(cv))))


def bivar_grid(lam, mu, cov):
    """Bivariate Poisson: goals = own part + a shared part with mean `cov`."""
    l3 = min(cov, 0.9 * min(lam, mu))
    l1, l2 = lam - l3, mu - l3
    g = np.zeros((MAXG + 1, MAXG + 1))
    p3 = poisson.pmf(GOALS, l3) if l3 > 1e-9 else np.array([1.0] + [0.0] * MAXG)
    for k in range(MAXG + 1):
        a = np.concatenate([np.zeros(k), poisson.pmf(GOALS[:MAXG + 1 - k], l1)])
        b = np.concatenate([np.zeros(k), poisson.pmf(GOALS[:MAXG + 1 - k], l2)])
        g += p3[k] * np.outer(a, b)
    return g / g.sum()


def bivar_chances(model, home, away, cov):
    lam, mu = _lams(model, home, away)
    return chances(bivar_grid(lam, mu, cov))


# ---------------------------------------------------------------- stacking with Elo
GRID = tuple(i / 10 for i in range(0, 11))


def stack_mix(app, elo, w):
    """Weighted geometric mean of two chance triples (w = share of the app model)."""
    p = [max(a, 1e-9) ** w * max(e, 1e-9) ** (1 - w) for a, e in zip(app, elo)]
    t = sum(p)
    return tuple(x / t for x in p)


def best_stack_weight(past, min_games=150):
    """past: [(app, elo, outcome)] from earlier games. The app share with the lowest log-loss on them; 0.5 until there are enough."""
    if len(past) < min_games:
        return 0.5
    best = min(GRID, key=lambda w: sum(-math.log(max(stack_mix(a, e, w)[y], 1e-9)) for a, e, y in past))
    return best


# ---------------------------------------------------------------- App + Elo + Market combined
COMBO_GRID = [(a / 10, e / 10) for a in range(0, 11) for e in range(0, 11 - a)]


def combo_mix(app, elo, mk, wa, we):
    """Weighted geometric mean of the app model, Elo and the market (the market gets what is left: 1 - wa - we)."""
    wm = max(0.0, 1.0 - wa - we)
    p = [max(a, 1e-9) ** wa * max(e, 1e-9) ** we * max(m, 1e-9) ** wm for a, e, m in zip(app, elo, mk)]
    t = sum(p)
    return tuple(x / t for x in p)


def best_combo(past, min_games=150):
    """past: [(app, elo, market, outcome)] from EARLIER games. The (app share, Elo share) with the lowest log-loss on them; plain market until there are enough games."""
    if len(past) < min_games:
        return (0.0, 0.0)
    la = np.log(np.maximum(np.array([p[0] for p in past], dtype=float), 1e-9))
    le = np.log(np.maximum(np.array([p[1] for p in past], dtype=float), 1e-9))
    lm = np.log(np.maximum(np.array([p[2] for p in past], dtype=float), 1e-9))
    y = np.array([p[3] for p in past])
    idx = np.arange(len(past))
    best, pick = None, (0.0, 0.0)
    for wa, we in COMBO_GRID:
        z = wa * la + we * le + max(0.0, 1.0 - wa - we) * lm
        z = z - np.log(np.exp(z).sum(axis=1, keepdims=True))
        ll = -float(z[idx, y].mean())
        if best is None or ll < best - 1e-12:             # on a tie the earlier entry (more market) wins
            best, pick = ll, (wa, we)
    return pick
