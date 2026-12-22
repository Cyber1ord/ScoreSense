"""The trained goal model. Dixon-Coles says how many goals each side should score; this corrects that number with the teams' recent goals, shots on target,
corners, points, rating and rest. No bookmaker price goes in, so the APP line stays an independent opinion.

The weights (goalweights.py) were learned by tools/train_goals.py from games played before 1 July 2025 and judged only on games after it:
10,556 games in 20 leagues, win/draw/win log-loss 1.0187 -> 1.0118 (the market: 0.9973), and 6,523 games from the smaller leagues in the app's own data, 1.0406 -> 1.0362."""
import math

from scoresense.form import SHOTS
from scoresense.goalweights import WEIGHTS


def expected(row):
    """Expected goals for one side from its Form row. A number that is missing counts as an ordinary one."""
    w = WEIGHTS["shots" if all(row[i] == row[i] for i in SHOTS) else "goals"]
    return math.exp(w["base"] + sum(b * (x - m) for x, m, b in zip(row, w["mean"], w["weight"]) if x == x))


def scales(form, day, home, away, lh, la):
    """(home, away): what to multiply Dixon-Coles' expected goals by. day = the game's date (Timestamp); ask in date order."""
    h, a = form.rows(day, home, away, lh, la)
    return expected(h) / lh, expected(a) / la
