"""Confidence grade for one pick (A to D) and the ticket summary that shows which leg is most likely to cut a slip.
The grade starts from My model's chance for the pick and takes points off for the warning signs the app already measures (risk score, data-quality review).
It ranks how much to trust a pick; it does not make any pick more likely to win, and even an A loses about one time in ten."""

LEGS_WARN = 5          # a slip longer than this gets the warning
RISK_POINT = 2.5       # score points lost per risk point (the risk engine's own score), at most RISK_MAX
RISK_MAX = 15.0
REVIEW_OK = 80         # the data-quality review score below which points start to go, 0.2 per point, at most REVIEW_MAX
REVIEW_MAX = 6.0
CUTS = ((85, "A", "Strong"), (72, "B", "Fair"), (58, "C", "Weak"))


def grade(p, risk=None, review=None):
    """{'letter', 'name', 'score', 'why'}; p is the chance My model gives the pick (0 to 1), risk the dict from risk.assess, review the 0-100 data score."""
    score = 100.0 * max(0.0, min(1.0, float(p)))
    why = []
    if risk and risk.get("score"):
        pen = min(RISK_MAX, RISK_POINT * risk["score"])
        score -= pen
        why.append(f"risk {str(risk.get('level', '')).lower()} (-{pen:.0f})")
    if review is not None and review < REVIEW_OK:
        pen = min(REVIEW_MAX, (REVIEW_OK - review) * 0.2)
        score -= pen
        why.append(f"data score {review:.0f} (-{pen:.0f})")
    score = max(0.0, score)
    for cut, letter, name in CUTS:
        if score >= cut:
            return {"letter": letter, "name": name, "score": score, "why": why}
    return {"letter": "D", "name": "Risky", "score": score, "why": why}


def ticket(legs):
    """legs: [{'id', 'p', 'score'}]. Returns the chance all win, the weakest leg (lowest grade score), the chance without it,
    the chance of keeping only the k best legs for every k, and whether the slip is longer than LEGS_WARN. None for an empty slip."""
    if not legs:
        return None
    best_first = sorted(legs, key=lambda x: (-x["score"], -x["p"]))
    by, run = [], 1.0
    for i, x in enumerate(best_first, 1):
        run *= x["p"]
        by.append({"legs": i, "chance": run})
    all_win = by[-1]["chance"]
    weakest = best_first[-1]
    return {"all_win": all_win, "weakest": weakest, "without_weakest": by[-2]["chance"] if len(legs) > 1 else None,
            "by_legs": by, "too_long": len(legs) > LEGS_WARN}
