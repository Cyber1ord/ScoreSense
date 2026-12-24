"""My Model: the kinds of pick Raphael actually makes (favourite to win or not lose, a team to score, over 1.5,
at least 2 goals in one half), each with a chance. Result and double-chance chances lean on the market, which was
the more accurate line in the benchmarks; goal chances come from the app's score grid."""
import math

import numpy as np
from scipy.optimize import brentq

from scoresense import mypicks, sidecal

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


_GOALS = np.arange(16)
_FACT = np.array([math.factorial(k) for k in _GOALS], dtype=float)


def split_by_price(total, market):
    """(home goals, away goals): the expected total shared out so that home and away win in the proportion the win price gives them. The price knows better than the app who
    will do the scoring (7,321 games of 2024/25: better on both team-to-score picks and on both teams to score, with or without an over/under price)."""
    want, lo, hi = market[0] / (market[0] + market[2]), 0.005, 0.995          # a game so lopsided that this few goals cannot show it stops at 0.995
    for _ in range(4):                                                         # try 25 shares at once, then zoom in around the right one
        s = np.linspace(lo, hi, 25)
        x, y = (np.exp(-m) * m ** _GOALS / _FACT for m in ((total * s)[:, None], (total * (1 - s))[:, None]))
        home, away = (x[:, 1:] * np.cumsum(y, 1)[:, :-1]).sum(1), (y[:, 1:] * np.cumsum(x, 1)[:, :-1]).sum(1)
        best, step = float(np.interp(want, home / (home + away), s)), s[1] - s[0]
        lo, hi = max(lo, best - step), min(hi, best + step)
    return total * best, total * (1 - best)


def blend_hda(grid, market, w_market=None):
    """My model's win / draw / away chances: the market and the app's grid mixed with the learned weight (1 = all market).
    Returns ((h, d, a), market_weight_used), or (None, None) when there is neither a grid nor a price."""
    wm = W_MARKET if w_market is None else w_market
    app = None
    if grid is not None:
        n = grid.shape[0]
        h = float(sum(grid[i, j] for i in range(n) for j in range(n) if i > j))
        d = float(sum(grid[i, i] for i in range(n)))
        app = (h, d, 1.0 - h - d)
    if app is not None and market is not None:
        mix = tuple((1 - wm) * a_ + wm * m_ for a_, m_ in zip(app, market))
        tot = sum(mix)
        return tuple(x / tot for x in mix), wm
    if market is not None:
        return tuple(market), 1.0
    if app is not None:
        return app, 0.0
    return None, None


def _opt(family, label, p, src):
    return {"family": family, "label": label, "p": float(p), "src": src}


def options(grid, share, market=None, over25=None, w_market=None):
    """Every pick of his kinds for one match, with its chance. grid = score grid (home goals down the rows) or None;
    market = fair (home, draw, away) chances from the bookmaker odds, or None.
    over25 = the bookmaker's Over 2.5 chance, or None: goal picks are then scaled to agree with that line (it was clearly
    better than the grid alone: +0.007 log loss on Over 1.5, +0.003 on a team to score)."""
    res = mypicks.F_RESULT
    wm = W_MARKET if w_market is None else w_market      # 1 = the market's chances, 0 = the app's own, between = a mix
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
            return (1 - wm) * app + wm * mkt, ("Market" if wm >= 1 else "App" if wm <= 0 else "App + Market")
        return (app, "App") if app is not None else (mkt, "Market")
    for label, keys in (("Home win", "h"), ("Away win", "a"), ("Home or draw", "hd"), ("Draw or away", "da"), ("Home or away", "ha")):
        p, src = mix(keys)
        out.append(_opt(res, label, p, src))
    if grid is not None:
        tot = eh + ea
        k = anchor_factor(tot, over25) if over25 is not None else 1.0
        src = "App + O/U line" if over25 is not None else "App"
        p_h, p_a = 1 - grid[0, :].sum(), 1 - grid[:, 0].sum()
        p_o15 = sum(grid[i, j] for i in range(n) for j in range(n) if i + j >= 2)
        if market is not None and wm > 0:
            eh, ea = split_by_price(tot, market)
        if over25 is not None or (market is not None and wm > 0):
            p_h, p_a = 1 - math.exp(-k * eh), 1 - math.exp(-k * ea)
        if over25 is not None:
            p_o15, tot = poisson_over(k * tot, 2), k * tot
        two_halves = _poisson_le1(tot * share) * _poisson_le1(tot * (1 - share))
        out += [_opt(mypicks.F_TEAM, "Home team to score", p_h, src),
                _opt(mypicks.F_TEAM, "Away team to score", p_a, src),
                _opt(mypicks.F_O15, "Over 1.5 goals", p_o15, src),
                _opt(mypicks.F_BH, "Both halves under 1.5: No", 1 - two_halves, src)]
    return out


def _pois(mean, k):
    return math.exp(-mean) * mean ** k / math.factorial(k)


def ever_leads_by(mean_for, mean_against, target=1, max_goals=14):
    """Chance a team is ever `target` goals up (1UP, 2UP), given each side's expected goals. The goals arrive as a Poisson number,
    each one the team's with chance mean_for / (both), so this is a random walk that stops the first time it reaches +target."""
    total = mean_for + mean_against
    if total <= 0:
        return 0.0
    p = mean_for / total
    dist, hit_by_n, out = {0: 1.0}, 0.0, 0.0
    for n in range(1, max_goals + 1):
        nxt = {}
        for lead, pr in dist.items():
            if lead + 1 == target:
                hit_by_n += pr * p
            else:
                nxt[lead + 1] = nxt.get(lead + 1, 0.0) + pr * p
            nxt[lead - 1] = nxt.get(lead - 1, 0.0) + pr * (1 - p)
        dist = nxt
        out += _pois(total, n) * hit_by_n
    return out


def _wins_a_half(mean_for, mean_against):
    """Chance of more goals than the other side in one half (independent Poisson)."""
    return sum(_pois(mean_for, i) * _pois(mean_against, j) for i in range(12) for j in range(i))


def _row(label, p, src):
    return {"label": label, "p": float(p), "src": src}


def goal_means(grid, market=None, over25=None, w_market=None):
    """The (home, away) goals to expect, or None with nothing to go on: the score grid's total, shared out as the win price says and scaled to the bookmaker's over/under 2.5 line.
    Without a grid (no past results for the teams) that line itself says how many goals, and the win price who scores them."""
    if grid is None:
        if market is None or over25 is None:
            return None
        try:
            return split_by_price(brentq(lambda m: poisson_over(m, 3) - over25, 0.2, 9.0), market)
        except ValueError:
            return None
    n = grid.shape[0]
    eh = float(sum(i * grid[i, :].sum() for i in range(n)))
    ea = float(sum(j * grid[:, j].sum() for j in range(n)))
    if market is not None and (w_market is None or w_market > 0):
        eh, ea = split_by_price(eh + ea, market)
    k = anchor_factor(eh + ea, over25) if over25 is not None else 1.0
    return k * eh, k * ea


def _groups_from_line_only(market, over25):
    """A game with bookmaker prices but no score grid: rougher than the grid, so it is labelled, and 1UP and halves are skipped."""
    means = goal_means(None, market, over25)
    if means is None:
        return []
    lh, la = means
    tot = lh + la
    src = "Market line only (rough)"
    return [{"title": "Team to score", "note": "Over 0.5 and over 1.5 for each team",
             "rows": [_row("Home team to score", poisson_over(lh, 1), src), _row("Away team to score", poisson_over(la, 1), src),
                      _row("Home team over 1.5", poisson_over(lh, 2), src), _row("Away team over 1.5", poisson_over(la, 2), src)]},
            {"title": "Match goals", "note": "Total goals in the game",
             "rows": [_row("Over 0.5 goals", poisson_over(tot, 1), src), _row("Over 1.5 goals", poisson_over(tot, 2), src),
                      _row("Over 2.5 goals", poisson_over(tot, 3), "Market"), _row("Over 3.5 goals", poisson_over(tot, 4), src)]}]


def breakdown(grid, share, market=None, over25=None, cards=None, w_market=None, cards_team=None, corners_team=None, trained=False):
    """The expanded view of a match: every option grouped, each with a chance. Result chances are the market's when there
    is one. Goal chances come from the score grid, scaled to the bookmaker's over/under 2.5 line when there is one.
    1UP, win-either-half and the half chances are estimates the model has not been backtested on."""
    res = [_row(o["label"], o["p"], o["src"]) for o in options(grid, share, market, over25, w_market) if o["family"] == mypicks.F_RESULT]
    if not res:
        return []
    by = {r["label"]: r["p"] for r in res}
    src_of = {r["label"]: r["src"] for r in res}
    if "Home win" in by and "Away win" in by and by["Home win"] + by["Away win"] > 0:   # money back on a draw, so only the two wins count
        t = by["Home win"] + by["Away win"]
        res = res + [_row("Home draw no bet", by["Home win"] / t, src_of["Home win"]), _row("Away draw no bet", by["Away win"] / t, src_of["Away win"])]
    groups = [{"title": "Result", "note": "Who wins, or who does not lose", "rows": res}]
    if grid is None:
        return groups + _groups_from_line_only(market, over25)
    lh, la = goal_means(grid, market, over25, w_market)
    tot = lh + la
    src = "App + O/U line" if over25 is not None else "App"
    est = "Estimate"
    pr = lambda name, hl, al: (name, hl, al)

    def side_rows(fmt, fn, src_):
        return [_row(fmt.format("Home"), fn(lh, la), src_), _row(fmt.format("Away"), fn(la, lh), src_)]
    ts = []
    pairs = []
    for name, lab, fn, s_ in (("Scores (over 0.5)", "{} team to score", lambda a, b: poisson_over(a, 1), src), ("Over 1.5", "{} team over 1.5", lambda a, b: poisson_over(a, 2), src),
                              ("Over 2.5", "{} team over 2.5", lambda a, b: poisson_over(a, 3), est), ("Under 1.5", "{} team under 1.5", lambda a, b: 1 - poisson_over(a, 2), src),
                              ("Under 2.5", "{} team under 2.5", lambda a, b: 1 - poisson_over(a, 3), est)):
        ts += side_rows(lab, fn, s_)
        pairs.append(pr(name, lab.format("Home"), lab.format("Away")))
    groups.append({"title": "Team to score", "note": "Goals for each team: over and under lines", "rows": ts, "pairs": pairs})
    cs = side_rows("{} clean sheet", lambda a, b: math.exp(-b), est) + side_rows("{} win to nil", lambda a, b: (1 - math.exp(-a)) * math.exp(-b), est)
    groups.append({"title": "Clean sheet and win to nil", "note": "Clean sheet = the other team does not score. Win to nil = wins and concedes none (estimates)", "rows": cs,
                   "pairs": [pr("Clean sheet", "Home clean sheet", "Away clean sheet"), pr("Win to nil", "Home win to nil", "Away win to nil")]})
    goals = [_row("Over 0.5 goals", poisson_over(tot, 1), src), _row("Over 1.5 goals", poisson_over(tot, 2), src),
             _row("Over 2.5 goals", poisson_over(tot, 3), "Market" if over25 is not None else src), _row("Over 3.5 goals", poisson_over(tot, 4), src),
             _row("Over 4.5 goals", poisson_over(tot, 5), src),
             _row("Under 1.5 goals", 1 - poisson_over(tot, 2), src), _row("Under 2.5 goals", 1 - poisson_over(tot, 3), "Market" if over25 is not None else src),
             _row("Under 3.5 goals", 1 - poisson_over(tot, 4), src)]
    p_btts = poisson_over(lh, 1) * poisson_over(la, 1)   # both score, goals treated as independent
    goals += [_row("Both teams to score: Yes", p_btts, est), _row("Both teams to score: No", 1 - p_btts, est)]
    groups.append({"title": "Match goals", "note": "Total goals in the game, and both teams to score", "rows": goals})
    first, second = share, 1 - share
    home_half = 1 - (1 - _wins_a_half(lh * first, la * first)) * (1 - _wins_a_half(lh * second, la * second))
    away_half = 1 - (1 - _wins_a_half(la * first, lh * first)) * (1 - _wins_a_half(la * second, lh * second))
    groups.append({"title": "Halves", "note": "Goals and wins by half",
                   "rows": [_row("Both halves under 1.5: No", 1 - _poisson_le1(tot * first) * _poisson_le1(tot * second), est),
                            _row("Home wins either half", home_half, est), _row("Away wins either half", away_half, est),
                            _row("First half over 0.5", poisson_over(tot * first, 1), est), _row("First half over 1.5", poisson_over(tot * first, 2), est),
                            _row("Second half over 0.5", poisson_over(tot * second, 1), est), _row("Second half over 1.5", poisson_over(tot * second, 2), est)]})
    th = side_rows("{} team to score in 1st half", lambda a, b: poisson_over(a * first, 1), est) + side_rows("{} team to score in 2nd half", lambda a, b: poisson_over(a * second, 1), est)
    groups.append({"title": "Team to score by half", "note": "Each team scores at least one goal in that half (estimates)", "rows": th,
                   "pairs": [pr("1st half", "Home team to score in 1st half", "Away team to score in 1st half"), pr("2nd half", "Home team to score in 2nd half", "Away team to score in 2nd half")]})
    up = (side_rows("{} leads by 1 at any time", lambda a, b: ever_leads_by(a, b, 1), est) + side_rows("{} leads by 2 at any time", lambda a, b: ever_leads_by(a, b, 2), est))
    groups.append({"title": "1UP and 2UP", "note": "Pays as soon as the team goes 1 or 2 goals up", "rows": up,
                   "pairs": [pr("Leads by 1 (1UP)", "Home leads by 1 at any time", "Away leads by 1 at any time"), pr("Leads by 2 (2UP)", "Home leads by 2 at any time", "Away leads by 2 at any time")]})
    anchored = over25 is not None      # half the correction: a bookmaker line has already taken out part of the over-spread
    for g in groups[1:]:      # goal markets: pull the old model's over-confident chances back; the trained one needs it only for both teams to score (sidecal.py)
        if g["title"] != "Cards":
            for r in g["rows"]:
                if r["src"] != "Market":
                    r["p"] = float(sidecal.calibrate(r["label"], r["p"], anchored, trained))
    by_l = {r["label"]: r for g in groups for r in g["rows"]}
    for side, other in (("Home", "Away"), ("Away", "Home")):     # keep the clean sheet in step with the (calibrated) chance the other team scores
        cs = 1 - by_l[f"{other} team to score"]["p"]
        by_l[f"{side} clean sheet"]["p"] = cs
        by_l[f"{side} win to nil"]["p"] = by_l[f"{side} team to score"]["p"] * cs
    if cards:
        from scoresense.signals import cards_over
        groups.append({"title": "Cards", "note": f"Expected yellow cards {cards:.1f} (reds count double), from both teams' recent cards",
                       "rows": [_row(f"Over {ln} cards", cards_over(cards, ln), "Team card rates (rough)") for ln in (2.5, 3.5, 4.5)]
                       + [_row(f"Under {ln} cards", 1 - cards_over(cards, ln), "Team card rates (rough)") for ln in (2.5, 3.5, 4.5)]})
        if cards_team:       # the same two options for each team on its own
            rows, pairs = [], []
            for ln in (0.5, 1.5, 2.5):
                for kind, fn in (("over", lambda m: cards_over(m, ln)), ("under", lambda m: 1 - cards_over(m, ln))):
                    for side, m in zip(("Home", "Away"), cards_team):
                        rows.append(_row(f"{side} team {kind} {ln} cards", fn(m), "Team card rates (rough)"))
                    pairs.append(pr(f"{kind.capitalize()} {ln}", f"Home team {kind} {ln} cards", f"Away team {kind} {ln} cards"))
            groups.append({"title": "Team cards", "note": f"Expected cards: home {cards_team[0]:.1f}, away {cards_team[1]:.1f} (league average plus a small team difference)", "rows": rows, "pairs": pairs})
    if corners_team:
        from scoresense.signals import corners_over
        tot_c = corners_team[0] + corners_team[1]
        crow = [_row(f"Over {ln} corners", corners_over(tot_c, ln), "Corner rates (rough)") for ln in (8.5, 9.5, 10.5)] + \
               [_row(f"Under {ln} corners", 1 - corners_over(tot_c, ln), "Corner rates (rough)") for ln in (8.5, 9.5, 10.5)]
        groups.append({"title": "Corners", "note": f"Expected corners in the game: {tot_c:.1f} (estimate)", "rows": crow})
        rows, pairs = [], []
        for ln in (3.5, 4.5, 5.5):
            for kind, fn in (("over", lambda m: corners_over(m, ln)), ("under", lambda m: 1 - corners_over(m, ln))):
                for side, m in zip(("Home", "Away"), corners_team):
                    rows.append(_row(f"{side} team {kind} {ln} corners", fn(m), "Corner rates (rough)"))
                pairs.append(pr(f"{kind.capitalize()} {ln}", f"Home team {kind} {ln} corners", f"Away team {kind} {ln} corners"))
        groups.append({"title": "Team corners", "note": f"Expected corners: home {corners_team[0]:.1f}, away {corners_team[1]:.1f} (estimate, not a bookmaker line)", "rows": rows, "pairs": pairs})
    return groups
