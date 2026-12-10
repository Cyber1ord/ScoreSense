"""My Model: the kinds of pick Raphael actually makes (favourite to win or not lose, a team to score, over 1.5,
at least 2 goals in one half), each with a chance. Result and double-chance chances lean on the market, which was
the more accurate line in the benchmarks; goal chances come from the app's score grid."""
import math

from scoresense import mypicks

W_MARKET = 0.6          # weight on the market for result and double-chance picks
DEFAULT_BAR = 0.70      # his picks are mostly ones the line already rates at 70% or more


def _poisson_le1(mean):
    return math.exp(-mean) * (1 + mean)


def _opt(family, label, p, src):
    return {"family": family, "label": label, "p": float(p), "src": src}


def options(grid, share, market=None):
    """Every pick of his kinds for one match, with its chance. grid = score grid (home goals down the rows) or None;
    market = fair (home, draw, away) chances from the bookmaker odds, or None."""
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
            return (1 - W_MARKET) * app + W_MARKET * mkt, "App + Market"
        return (app, "App") if app is not None else (mkt, "Market")
    for label, keys in (("Home win", "h"), ("Away win", "a"), ("Home or draw", "hd"), ("Draw or away", "da"), ("Home or away", "ha")):
        p, src = mix(keys)
        out.append(_opt(res, label, p, src))
    if grid is not None:
        tot = eh + ea
        two_halves = _poisson_le1(tot * share) * _poisson_le1(tot * (1 - share))
        goals = [(i + j, grid[i, j]) for i in range(n) for j in range(n)]
        out += [_opt(mypicks.F_TEAM, "Home team to score", 1 - grid[0, :].sum(), "App"),
                _opt(mypicks.F_TEAM, "Away team to score", 1 - grid[:, 0].sum(), "App"),
                _opt(mypicks.F_O15, "Over 1.5 goals", sum(p for g, p in goals if g >= 2), "App"),
                _opt(mypicks.F_BH, "Both halves under 1.5: No", 1 - two_halves, "App")]
    return out


def shortlist(opts, bar=DEFAULT_BAR):
    return sorted((o for o in opts if o["p"] >= bar), key=lambda o: -o["p"])
