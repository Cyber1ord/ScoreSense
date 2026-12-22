"""Calibration of My model's goal markets. Fitted once on 3,055 finished games from 28 ESPN leagues (expected goals from the model as it was
when each game was played), with a walk-forward check: the newest 35% of games were scored with a fit that never saw them. All 11 markets
were overconfident (the model's chances spread wider than reality: slope about 0.7 to 0.8); the fitted correction lowered the error
on unseen games in 10 of 11 and left the other flat, though by a small amount (average log-loss 0.002 to 0.005). It is applied as a logistic
correction: p -> sigmoid(a + b * logit(p)). Where the goal chances were already tied to the bookmaker's over/under line, only half the
correction is used, because that line already removes part of the over-spread. The same half is used on the trained goal model's chances
(17,375 unseen games plus 6,523 from the app's own small leagues: half was the best overall against all of it or none)."""
import math

PARAMS = {   # label of the "yes / over" row -> (a, b)
    "Both teams to score: Yes": (0.124, 0.625), "Over 1.5 goals": (0.316, 0.713), "Over 2.5 goals": (0.023, 0.683), "Over 3.5 goals": (-0.230, 0.760),
    "Home team to score": (0.377, 0.794), "Away team to score": (0.235, 0.763), "First half over 0.5": (0.197, 0.777), "First half over 1.5": (-0.172, 0.738),
    "Second half over 0.5": (0.417, 0.797), "Second half over 1.5": (-0.025, 0.796), "Both halves under 1.5: No": (0.132, 0.713),
}
COMPLEMENT = {"Both teams to score: No": "Both teams to score: Yes", "Under 1.5 goals": "Over 1.5 goals", "Under 2.5 goals": "Over 2.5 goals",
              "Under 3.5 goals": "Over 3.5 goals"}


def _logit(p):
    p = min(0.995, max(0.005, p))
    return math.log(p / (1 - p))


def _cal(p, ab):
    a, b = ab
    return 1 / (1 + math.exp(-(a + b * _logit(p))))


def calibrate(label, p, anchored=False):
    """The corrected chance for one goal-market row, or p unchanged for any label it has no fit for."""
    w = 0.5 if anchored else 1.0
    if label in PARAMS:
        return p + w * (_cal(p, PARAMS[label]) - p)
    if label in COMPLEMENT:
        yes = 1 - p
        return 1 - (yes + w * (_cal(yes, PARAMS[COMPLEMENT[label]]) - yes))
    return p
