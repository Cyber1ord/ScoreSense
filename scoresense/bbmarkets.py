"""Basketball bet options for one game: the app's chance, the bookmaker's chance (margin removed) and the gap between them.
Winner, total points and handicap use the model's expected score and margin with their usual spread; team totals have no bookmaker price, so they show the model only."""
from math import erf, sqrt
from statistics import NormalDist

SHRINK = 0.5          # the gap shown is half of the app's distance from the market. The chance itself is the market's wherever a price exists:
                      # on 218 priced games every share given to the app made it worse (0.515 market, 0.521 half and half, 0.539 app)
MISS_MIN_ODDS, MISS_MIN_EDGE, MISS_MIN_P = 2.5, 0.04, 0.25
TEAM_SD = 0.62        # a team's points spread, as a share of the spread of the two teams' total


def _phi(x):
    return 0.5 * (1 + erf(x / sqrt(2)))


def _no_vig(a, b):
    ia, ib = 1 / a, 1 / b
    return ia / (ia + ib)


def anchored(conn, bb):
    """The basketball forecasts with each game's expected total points moved to what the bookmaker's own over/under price says, where there is one."""
    out = {}
    for (day, home, away), m in (bb or {}).items():
        m = dict(m)
        try:
            r = conn.execute("SELECT line, price_a, price_b FROM bb_lines WHERE date=? AND home=? AND away=? AND kind='total'", (day, home, away)).fetchone()
            if r and m.get("sd_total"):
                m["total"] = r[0] + m["sd_total"] * NormalDist().inv_cdf(_no_vig(r[1], r[2]))
        except Exception:
            pass
        out[(day, home, away)] = m
    return out


def _row(group, label, p_model, odds=None, p_market=None):
    p = p_model if p_market is None else p_market
    return dict(group=group, label=label, p=p, p_model=p_model, p_market=p_market, odds=odds,
                edge=None if p_market is None else SHRINK * (p_model - p_market), fair=1 / p if p > 0 else None)


def options(m, odds=None, lines=None):
    """m is the model line (p_home, pts_h, pts_a, total, sd_total, margin, sd_margin). odds is the winner price row (odds_h, odds_a) or None.
    lines is {'total': (line, over, under), 'spread': (home line, home price, away price)}. Returns rows grouped by 'group'."""
    if not m:
        return []
    lines = lines or {}
    out = []
    ph = m["p_home"]
    mh = _no_vig(odds["odds_h"], odds["odds_a"]) if odds and odds.get("odds_h") and odds.get("odds_a") else None
    out.append(_row("Winner", "Home win", ph, odds["odds_h"] if mh is not None else None, mh))
    out.append(_row("Winner", "Away win", 1 - ph, odds["odds_a"] if mh is not None else None, None if mh is None else 1 - mh))
    if "total" in lines:
        line, po, pu = lines["total"]
        mk = _no_vig(po, pu)
    else:
        line, po, pu, mk = round(m["total"] - 0.5) + 0.5, None, None, None
    over = 1 - _phi((line - m["total"]) / m["sd_total"])
    out.append(_row("Total points", f"Over {line:g}", over, po, mk))
    out.append(_row("Total points", f"Under {line:g}", 1 - over, pu, None if mk is None else 1 - mk))
    if "spread" in lines:
        s, ph_, pa_ = lines["spread"]
        mk = _no_vig(ph_, pa_)
    else:
        s, ph_, pa_, mk = -(round(m["margin"] - 0.5) + 0.5), None, None, None
    cover = 1 - _phi((-s - m["margin"]) / m["sd_margin"])          # home margin + home line must beat 0
    out.append(_row("Handicap", f"Home {s:+g}", cover, ph_, mk))
    out.append(_row("Handicap", f"Away {-s:+g}", 1 - cover, pa_, None if mk is None else 1 - mk))
    sd = m["sd_total"] * TEAM_SD
    for side, pts in (("Home", m["pts_h"]), ("Away", m["pts_a"])):
        ln = round(pts - 0.5) + 0.5
        o = 1 - _phi((ln - pts) / sd)
        out.append(_row("Team totals", f"{side} over {ln:g}", o))
        out.append(_row("Team totals", f"{side} under {ln:g}", 1 - o))
    return out


def is_miss(r):
    """A long-odds pick the bookmaker's price seems to undervalue: it needs a real bookmaker price."""
    return bool(r["odds"] and r["odds"] >= MISS_MIN_ODDS and r["edge"] is not None and r["edge"] >= MISS_MIN_EDGE and r["p"] >= MISS_MIN_P)
