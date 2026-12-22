"""Learned blend: how much My model should trust the market's price and how much its own model (which already includes the AI news check and
what it learned from your slips). Nobody sets this by hand and it does not follow who disagrees with whom: it is whatever weight gave the smallest
error on finished games, starting from the weight the earlier offline test found best and moving toward the app's own saved record as that record grows.
The first offline test (2,858 games) favoured about 15% own model; the larger one (10,822 games, 2022-26, walk-forward) put the best own-model weight at 0%: a 15% mix scored
0.9894 against 0.9887 for the market alone (gap +0.0007, error bar 0.0002). So the starting weight is 0 and the app's own record has to earn any share."""
import math
from statistics import NormalDist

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


# ---- per-league weights: the app's model gets a share of a league's result chances only where a test PROVED it beats the market there ----
LEAGUE_KEY = "league_weights"
LEAGUE_MIN_GAMES = 200


def league_weights(conn):
    """{league: {"w": own-model share, "n": games, "gain": log-loss gain vs market on the confirming games, "ci": its error bar}} saved by the Model test."""
    import json
    from scoresense.sources import get_setting
    try:
        d = json.loads(get_setting(conn, LEAGUE_KEY, "") or "{}")
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def save_league_weights(conn, d):
    import json
    from scoresense.sources import set_setting
    set_setting(conn, LEAGUE_KEY, json.dumps(d))
    conn.commit()


def app_weight_for(league, lw, default):
    """Own-model share for this league: the proven one if the test found it, else the global learned weight."""
    e = lw.get(league)
    return float(e["w"]) if e and e.get("w") is not None else default


def _bar(tests):
    """How many standard errors a league must win by. One league tried alone: 1.96 (95%). With many leagues tried at once some would pass by luck
    (20 leagues at 95% = about one false find every other run), so the 5% is shared out between them."""
    return NormalDist().inv_cdf(1 - 0.025 / max(1, tests))


def prove_league(rows, min_games=None, tests=1):
    """rows: [(app chances, market chances, outcome index)] for one league, oldest first. Chooses the own-model share on the first 60% of games,
    then requires it to beat the market on the newest 40% (95% bar shared between `tests` leagues, own-model share must be above 0). Returns (weight, n, gain, ci), weight 0.0 if not proven."""
    n = len(rows)
    if n < (LEAGUE_MIN_GAMES if min_games is None else min_games):
        return 0.0, n, None, None
    cut = int(n * 0.6)

    def gaps(w, part):
        out = []
        for a, m, y in part:
            p = [(1 - w) * mi + w * ai for ai, mi in zip(a, m)]
            t = sum(p)
            out.append(-math.log(max(p[y] / t, 1e-9)) + math.log(max(m[y], 1e-9)))
        return out
    best_w = min(GRID, key=lambda w: sum(gaps(w, rows[:cut])))
    if best_w <= 0:
        return 0.0, n, 0.0, 0.0
    g = gaps(best_w, rows[cut:])
    mean = sum(g) / len(g)
    sd = math.sqrt(sum((x - mean) ** 2 for x in g) / (len(g) - 1))
    ci = _bar(tests) * sd / math.sqrt(len(g))
    return (best_w if mean + ci < 0 else 0.0), n, mean, ci
