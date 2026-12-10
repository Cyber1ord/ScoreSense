"""My Model: the kinds of pick Raphael actually makes (favourite to win or not lose, a team to score, over 1.5,
at least 2 goals in one half), each with a chance. Result and double-chance chances lean on the market, which was
the more accurate line in the benchmarks; goal chances come from the app's score grid."""
import math

from scipy.optimize import brentq

from scoresense import mypicks

W_MARKET = 1.0          # result and double-chance picks come from the market: blending APP in never beat it (5,913 games, 2023-27)
DEFAULT_BAR = 0.70      # his picks are mostly ones the line already rates at 70% or more


def _poisson_le1(mean):
    return math.exp(-mean) * (1 + mean)


def poisson_over(mean, line):
    """Chance of `line` or more goals when the average is `mean` (independent Poisson)."""
    return 1.0 - sum(math.exp(-mean) * mean ** k / math.factorial(k) for k in range(line))


def over_chance(over_odds, under_odds):
    """Over 2.5 chance from the bookmaker's two prices, margin shared out evenly. None if a price is missing."""
    if not over_odds or not under_odds or over_odds <= 1 or under_odds <= 1:
        return None
    return (1 / over_odds) / (1 / over_odds + 1 / under_odds)


def anchor_factor(total_mean, p_over25):
    """How much to scale the app's expected goals so that Over 2.5 matches the bookmaker line. 1.0 if it cannot be solved."""
    try:
        return brentq(lambda c: poisson_over(c * total_mean, 3) - p_over25, 0.3, 3.0)
    except ValueError:
        return 1.0


def _opt(family, label, p, src):
    return {"family": family, "label": label, "p": float(p), "src": src}


def options(grid, share, market=None, over25=None):
    """Every pick of his kinds for one match, with its chance. grid = score grid (home goals down the rows) or None;
    market = fair (home, draw, away) chances from the bookmaker odds, or None.
    over25 = the bookmaker's Over 2.5 chance, or None: goal picks are then scaled to agree with that line (it was clearly
    better than the grid alone: +0.007 log loss on Over 1.5, +0.003 on a team to score)."""
    res = mypicks.F_RESULT
    if grid is None and market is None:
        return []
    out = []
    if grid is not None:
        n = grid.shape[0]
        h = float(sum(grid[i, j] for i in range(n) for j in range(n) if i > j))
        d = float(sum(grid[i, i] for i in range(n)))
        a = 1.0 - h - d
        eh = float(sum(i * grid[i, :].sum() for i in range(n)))
        ea = float(sum(j * grid[:, j].sum() for j in range(n)))
    else:
        h = d = a = None
    if market is not None:
        mh, md, ma = market
        probs = {"h": (h, mh), "d": (d, md), "a": (a, ma)}
    else:
        probs = {k: (v, None) for k, v in (("h", h), ("d", d), ("a", a))}

    def mix(keys):
        app = sum(probs[k][0] for k in keys) if grid is not None else None
        mkt = sum(probs[k][1] for k in keys) if market is not None else None
        if app is not None and mkt is not None:
            return (1 - W_MARKET) * app + W_MARKET * mkt, ("Market" if W_MARKET >= 1 else "App + Market")
        return (app, "App") if app is not None else (mkt, "Market")
    for label, keys in (("Home win", "h"), ("Away win", "a"), ("Home or draw", "hd"), ("Draw or away", "da"), ("Home or away", "ha")):
        p, src = mix(keys)
        out.append(_opt(res, label, p, src))
    if grid is not None:
        tot = eh + ea
        k = anchor_factor(tot, over25) if over25 is not None else 1.0
        src = "App + O/U line" if over25 is not None else "App"
        if over25 is not None:
            p_h, p_a, p_o15, tot = 1 - math.exp(-k * eh), 1 - math.exp(-k * ea), poisson_over(k * tot, 2), k * tot
        else:
            p_h, p_a = 1 - grid[0, :].sum(), 1 - grid[:, 0].sum()
            p_o15 = sum(grid[i, j] for i in range(n) for j in range(n) if i + j >= 2)
        two_halves = _poisson_le1(tot * share) * _poisson_le1(tot * (1 - share))
        out += [_opt(mypicks.F_TEAM, "Home team to score", p_h, src),
                _opt(mypicks.F_TEAM, "Away team to score", p_a, src),
                _opt(mypicks.F_O15, "Over 1.5 goals", p_o15, src),
                _opt(mypicks.F_BH, "Both halves under 1.5: No", 1 - two_halves, src)]
    return out


def shortlist(opts, bar=DEFAULT_BAR):
    return sorted((o for o in opts if o["p"] >= bar), key=lambda o: -o["p"])
