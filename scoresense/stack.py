"""Learned blend: how much My model should trust the market's price and how much its own model (which already includes the AI news check and
what it learned from your slips). Nobody sets this by hand and it does not follow who disagrees with whom: it is whatever weight gave the smallest
error on finished games, starting from the weight the earlier offline test found best and moving toward the app's own saved record as that record grows.
The first offline test (2,858 games) favoured about 15% own model; the larger one (10,822 games, 2022-26, walk-forward) put the best own-model weight at 0%: a 15% mix scored
0.9894 against 0.9887 for the market alone (gap +0.0007, error bar 0.0002). So the starting weight is 0 and the app's own record has to earn any share."""
import math
from scoresense.feedback import _ll

from scoresense import feedback

PRIOR_MODEL_WEIGHT = 0.0       # share given to the app's own model before it has a record of its own
PRIOR_GAMES = 2000             # the offline test counts as this many games when mixing it with the live record
GRID = [i / 20 for i in range(21)]


def fit(items):
    """Best own-model weight on these graded games (each has p_h/p_d/p_a for the app, m_h/m_d/m_a for the market, res): (weight, games used)."""
    use = [t for t in items if t.get("m_h") is not None and t.get("p_h") is not None]
    if not use:
        return PRIOR_MODEL_WEIGHT, 0
    best, best_ll = PRIOR_MODEL_WEIGHT, None
    for w in GRID:
        tot = 0.0
        for t in use:
            p = [(1 - w) * m + w * a for m, a in zip((t["m_h"], t["m_d"], t["m_a"]), (t["p_h"], t["p_d"], t["p_a"]))]
            tot += _ll(p, t["res"])
        if best_ll is None or tot < best_ll - 1e-12:
            best, best_ll = w, tot
    return best, len(use)


def model_weight(conn):
    """(share for the app's own model, games behind it, how it was reached). The live record's weight counts for as many games as it has."""
    try:
        w_live, n = fit(feedback.graded_predictions(conn))
    except Exception:
        return PRIOR_MODEL_WEIGHT, 0, "offline test"
    w = (n * w_live + PRIOR_GAMES * PRIOR_MODEL_WEIGHT) / (n + PRIOR_GAMES)
    return w, n, ("offline test" if n == 0 else f"offline test + {n} of the app's own graded games")
