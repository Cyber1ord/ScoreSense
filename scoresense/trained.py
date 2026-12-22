"""The trained goal model. Dixon-Coles says how many goals each side should score; this corrects that number with what bookmakers thought of both teams in their past games,
and with recent goals, shots on target, corners, points, rating and rest. The price of the game itself never goes in, so the APP line stays an independent opinion on it.

The weights (goalweights.py) were learned by tools/train_goals.py from games played before 1 July 2025 and judged only on games after it. There are three sets, by what a league has:
past prices (10,557 games in 20 leagues: win/draw/win log-loss 1.0190 -> 1.0027, the market 0.9973), shots but no prices, and nothing but scores (6,819 games in 17 small leagues:
1.0288 -> 1.0246). A small league moves up to the first set by itself once enough of its prices are saved (pastprice.py)."""
import math

import numpy as np

from scoresense.form import PRICES, SHOTS
from scoresense.goalweights import WEIGHTS


def weights(row):
    """The set of weights for what is known about this game."""
    known = lambda idx: all(row[i] == row[i] for i in idx)
    return WEIGHTS["prices" if known(PRICES) else "shots" if known(SHOTS) else "goals"]


def expected(row):
    """Expected goals for one side from its Form row. A number that is missing counts as an ordinary one."""
    w = weights(row)
    return math.exp(w["base"] + sum(b * (x - m) for x, m, b in zip(row, w["mean"], w["weight"]) if x == x))


def calibrated(grid, result):
    """The score grid with its home wins, draws and away wins each scaled to the calibrated chance. Two teams' goals are not quite independent, so a plain grid has too few draws.
    result: ((c, x, y), (c, x, y)) for home and for away, where the log-odds against a draw become c + x * log(home / draw) + y * log(away / draw)."""
    n = np.arange(grid.shape[0])
    side = np.sign(np.subtract.outer(n, n))                      # 1 home win, 0 draw, -1 away win
    h, d, a = (float(grid[side == s].sum()) for s in (1, 0, -1))
    x, y = math.log(h / d), math.log(a / d)
    zh, za = (math.exp(c + bx * x + by * y) for c, bx, by in result)
    t = zh + 1 + za
    return grid * np.select([side == 1, side == 0], [zh / t / h, 1 / t / d], za / t / a)


def forecast(model, form, day, home, away):
    """(score grid, home, away): the app's own forecast for one game, and what Dixon-Coles' expected goals were multiplied by. day = the game's date (Timestamp); ask in date order."""
    lh, la = model.means(home, away)
    h, a = form.rows(day, home, away, lh, la)
    kh, ka = expected(h) / lh, expected(a) / la
    return calibrated(model.score_grid(home, away, scale_h=kh, scale_a=ka), weights(h)["result"]), kh, ka
