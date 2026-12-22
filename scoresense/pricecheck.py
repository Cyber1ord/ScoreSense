"""Price check: is the price on your slip better or worse than fair? For each leg: the fair chance (the bookmakers' price with their cut taken out),
the fair price (1 / chance), and what the leg pays back on average per 1 staked at YOUR price. Below 1.00 the bookmaker's cut is bigger than any edge.

Where the chance comes from, always said on screen:
  market    win, draw and double chance with a bookmaker price for the game (basketball winner too)
  estimate  goals, halves and 1UP / 2UP: worked out from the market's own numbers, but no bookmaker's price for that exact bet is compared
Nothing here predicts a winner; it only says what the price is worth."""
import math
import re
from difflib import SequenceMatcher
from html import escape

from scipy.optimize import brentq

from scoresense import kickoff, learn, mymodel

USUAL_CUT = 0.07         # a bookmaker's normal cut on one leg is about 3 to 7%: worse than this is a poor price
EST_MARGIN = 0.03        # an estimate must beat fair by this much before it is called good
TOO_GOOD = 0.15          # nobody gives this away: a misread price, another game, or fair prices that are out of date


# ---------------------------------------------------------------- finding the game
_KIND = {"city": "city", "united": "united", "utd": "united", "town": "town", "rovers": "rovers", "wanderers": "wanderers", "county": "county", "wednesday": "wednesday", "weds": "wednesday",
         "real": "real", "athletic": "ath", "ath": "ath", "atletico": "ath"}


def _tokens(name):
    from scoresense.loader import _clean
    return [t for t in _clean(name or "").split() if t]


def _rivals(ta, tb):
    """Both names carry a club word and they differ: Man City / Man United, Real Madrid / Atletico Madrid."""
    ka, kb = {_KIND[t] for t in ta if t in _KIND}, {_KIND[t] for t in tb if t in _KIND}
    return bool(ka and kb and ka != kb)


def same_team(a, b):
    """The slip's spelling and the app's are the same club: every word of the shorter name is in the longer one (or starts it: West Brom / West Bromwich Albion).
    Two different 'kind' words (Man City / Man United) are never the same club."""
    from scoresense.names import FILLER
    ta, tb = _tokens(a), _tokens(b)
    if not ta or not tb:
        return False
    if ta == tb:
        return True
    if _rivals(ta, tb):
        return False
    ca, cb = [t for t in ta if t not in FILLER] or ta, [t for t in tb if t not in FILLER] or tb
    short, long_ = (ca, cb) if len(ca) <= len(cb) else (cb, ca)
    fits = lambda t: any(t == u or (min(len(t), len(u)) >= 4 and (t.startswith(u) or u.startswith(t))) for u in long_)
    return all(fits(t) for t in short)


def _nearly(a, b):
    """The two spellings share a telling word (not City, Real, United...) or differ by a letter or two, as a misread screenshot does."""
    from scoresense.names import FILLER
    if _rivals(_tokens(a), _tokens(b)):
        return False
    ca, cb = ([t for t in _tokens(x) if t not in FILLER and t not in _KIND] for x in (a, b))
    if any(len(t) >= 4 and t in cb for t in ca):
        return True
    return bool(ca and cb) and SequenceMatcher(None, " ".join(ca), " ".join(cb)).ratio() >= 0.7


def find_game(conn, rows, home, away):
    """The app's row for a game on the slip, or None. In order: the same names; the same clubs under another spelling; one club for certain and the other
    nearly (a club has one game against a like-named side). Two possible games is no match."""
    alias = {}
    if conn is not None:
        alias = {learn._norm(r[0]): r[1] for r in conn.execute("SELECT alias, canonical FROM aliases")}
    canon = lambda t: alias.get(learn._norm(t), t)
    n = learn._norm
    h, a = canon(home), canon(away)
    for hh, aa in ((home, away), (h, a)):
        for r in rows or []:
            if (n(r.get("home")), n(r.get("away"))) == (n(hh), n(aa)) or (n(canon(r.get("home"))), n(canon(r.get("away")))) == (n(hh), n(aa)):
                return r
    same = lambda x, y, t: same_team(x, t) or same_team(y, t) or same_team(y, canon(t))
    near = lambda x, y, t: _nearly(x, t) or _nearly(y, t) or _nearly(y, canon(t))
    word = lambda x, y, t: bool(_tokens(t)) and _tokens(t) in (_tokens(x), _tokens(y))      # equal once FC and the like are dropped
    tests = (lambda r: word(home, h, r["home"]) and word(away, a, r["away"]),
             lambda r: same(home, h, r["home"]) and same(away, a, r["away"]),
             lambda r: (same(home, h, r["home"]) and near(away, a, r["away"])) or (near(home, h, r["home"]) and same(away, a, r["away"])))
    for ok in tests:
        hit = [r for r in rows or [] if ok(r)]
        if len({(r["home"], r["away"]) for r in hit}) == 1:
            return hit[0]
        if hit:
            return None
    return None


# ---------------------------------------------------------------- 1UP and 2UP
def _score_probs(lh, la, n=11):
    ph, pa = [mymodel._pois(lh, i) for i in range(n)], [mymodel._pois(la, i) for i in range(n)]
    return ph, pa


def _hda(lh, la):
    ph, pa = _score_probs(lh, la)
    h = sum(ph[i] * pa[j] for i in range(len(ph)) for j in range(i))
    d = sum(x * y for x, y in zip(ph, pa))
    return h, d, 1 - h - d


def goal_means(market, over25=None):
    """The two teams' expected goals that the market's own prices imply: the total from its over 2.5 line (or from its draw price when there is no line),
    split so that home and away win in the market's proportion."""
    h, d, a = market
    share = h / (h + a)

    def split(total):
        def off(s):
            x = _hda(total * s, total * (1 - s))
            return x[0] / (x[0] + x[2]) - share
        if off(0.995) <= 0 or off(0.005) >= 0:             # so lopsided that this few goals cannot show it: all of them go to the favourite
            return 0.995 if share > 0.5 else 0.005
        return brentq(off, 0.005, 0.995)

    def solve(f, lo, hi):
        a_, b_ = f(lo), f(hi)
        return brentq(f, lo, hi) if a_ * b_ < 0 else (lo if abs(a_) < abs(b_) else hi)
    if over25:
        total = solve(lambda m: mymodel.poisson_over(m, 3) - over25, 0.3, 8.0)
    else:
        total = solve(lambda m: _hda(m * split(m), m * (1 - split(m)))[1] - d, 0.6, 7.0)
    s = split(total)
    return total * s, total * (1 - s)


def led_but_failed(mean_for, mean_against, target, ok_final, max_goals=12):
    """Chance that a team is `target` goals up at some time and the game still does NOT end with an accepted final lead (ok_final(lead) False).
    This is what an early-payout bet adds on top of the normal one. Goals arrive in random order, each one the team's with chance mean_for / total."""
    total = mean_for + mean_against
    if total <= 0:
        return 0.0
    p, state, out = mean_for / total, {(0, False): 1.0}, 0.0
    for n in range(1, max_goals + 1):
        nxt = {}
        for (lead, led), pr in state.items():
            for step, q in ((1, p), (-1, 1 - p)):
                k = (lead + step, led or lead + step >= target)
                nxt[k] = nxt.get(k, 0.0) + pr * q
        state = nxt
        out += mymodel._pois(total, n) * sum(pr for (lead, led), pr in state.items() if led and not ok_final(lead))
    return out


_UP = re.compile(r"^(Win|Double chance)(?: with)? ([12])UP$", re.I)
_SIDES = {"home": "h", "away": "a", "home or draw": "hd", "draw or home": "hd", "draw or away": "ad", "away or draw": "ad"}


def early_payout(row, market, pick):
    """The chance of a 'Win with 1UP / 2UP' or 'Double chance 1UP' leg from the market's chances, or None."""
    m = _UP.match((market or "").strip())
    keys = _SIDES.get((pick or "").strip().lower())
    b = row.get("blend")
    if not m or not keys or not b or b[0] is None:
        return None
    means = goal_means(b, row.get("over25_mkt"))
    side = keys[0]
    mf, ma = means if side == "h" else means[::-1]
    base = (b[0] if side == "h" else b[2]) + (b[1] if "d" in keys else 0.0)
    return min(0.99, base + led_but_failed(mf, ma, int(m.group(2)), lambda lead: lead > 0 or (lead == 0 and "d" in keys)))


# ---------------------------------------------------------------- one leg
def chance(conn, rows, home, away, market, pick, bb=None, bb_price=None):
    """{"p", "kind": 'market' | 'estimate', "row"} for a slip leg, or None when the app has nothing to compare it with.
    bb_price(home, away) gives the bookmakers' home-win chance for a basketball game."""
    if (market or "").startswith("Basketball"):
        if market.strip() == "Basketball winner" and bb_price:
            p = bb_price(home, away)
            side = (pick or "").strip().lower()
            if p is not None and side in ("home", "away"):
                return {"p": p if side == "home" else 1 - p, "kind": "market", "row": None}
        p = learn.basketball_chance(bb, home, away, market, pick)
        return None if p is None else {"p": p, "kind": "estimate", "row": None}
    row = find_game(conn, rows, home, away)
    if row is None:
        return None
    if _UP.match((market or "").strip()):
        p = early_payout(row, market, pick)
        return None if p is None else {"p": p, "kind": "estimate", "row": row}
    label = learn.leg_label(market, pick, home, away)
    for g in row.get("breakdown") or []:
        for x in g["rows"]:
            if x["label"] == label:
                priced = row.get("m_h") is not None and learn.kind_of(label) == "Result"
                return {"p": x["p"], "kind": "market" if priced else "estimate", "row": row}
    return None


def leg_chance(conn, rows, home, away, market, pick, bb=None):
    """Just the number, for saving beside a logged leg."""
    c = chance(conn, rows, home, away, market, pick, bb)
    return c["p"] if c else None


def _verdict(edge, kind):
    if edge > TOO_GOOD:
        return "check", "Check this price"
    if kind == "market":
        if edge >= 0:
            return "good", "Good price"
    elif edge >= EST_MARGIN:
        return "good", "Looks good"
    if edge > -USUAL_CUT:
        return ("usual", f"Usual cut, {edge * 100:+.0f}%") if edge < -0.005 else ("fair", "About fair")
    return "poor", f"Poor price, {edge * 100:+.0f}%"


def check(conn, rows, legs, bb=None, bb_price=None, now=None):
    """legs: [(home, away, market, pick, price)]. Returns {"legs": [...], "known", "back", "win", "without": (name, back) or None}.
    back = what the priced legs together pay back per 1 staked on average; without = the same after dropping the leg that costs most."""
    out = []
    for home, away, market, pick, price in legs:
        leg = {"home": home, "away": away, "market": market, "pick": pick, "price": price, "p": None, "fair": None, "edge": None, "kind": None,
               "state": "none", "label": "No fair price", "why": "This game or this kind of bet has no price in the app."}
        c = chance(conn, rows, home, away, market, pick, bb, bb_price)
        r = c and c["row"]
        if r:
            leg.update(home=r["home"], away=r["away"], date=r["date"])      # the app's own names, so a wrong match shows
        if r and conn is not None and kickoff.started(conn, r["date"], r["home"], r["away"], now):
            leg.update(label="Already started", why="The price has moved on since kick-off.")
        elif c and 0 < c["p"] < 1:
            edge = c["p"] * price - 1
            state, label = _verdict(edge, c["kind"])
            leg.update(p=c["p"], fair=1 / c["p"], edge=edge, kind=c["kind"], state=state, label=label,
                       why="" if state != "check" else "Far better than fair: check the price was read right and press Refresh.")
        out.append(leg)
    known = [x for x in out if x["edge"] is not None and x["state"] != "check"]
    back = math.prod(1 + x["edge"] for x in known) if known else None
    worst = min(known, key=lambda x: x["edge"]) if len(known) > 1 else None
    return {"legs": out, "known": len(known), "back": back, "win": math.prod(x["p"] for x in known) if known else None,
            "without": (worst, back / (1 + worst["edge"])) if worst and worst["edge"] < 0 else None}


# ---------------------------------------------------------------- the card
_STYLE = {"good": "background:rgba(74,222,128,.16);color:var(--ok)", "usual": "background:rgba(251,146,60,.16);color:#fb923c",
          "poor": "background:rgba(248,113,113,.16);color:var(--no)", "check": "background:rgba(248,113,113,.16);color:var(--no)",
          "fair": "background:var(--chip);color:inherit", "none": "background:var(--chip);color:inherit"}


def _title(x):
    m, pick, low = x["market"], x["pick"], (x["pick"] or "").lower()
    up = _UP.match(m)
    if low in ("home", "away") and (m in ("Win/Draw/Win", "Basketball winner") or up):
        return f"{x['home'] if low == 'home' else x['away']} to win" + (f" ({up.group(2)}UP)" if up else "")
    if m == "Win/Draw/Win":
        return "Draw"
    return m if low == m.lower() else f"{m}: {pick}"


def render(res, feed_age_h=None):
    """The card from the agreed mockup: every leg with your price, the fair price and a verdict, then what the whole ticket pays back."""
    n = len(res["legs"])
    out = f"<div class='pcheck' style='margin-top:12px'><b>Price check</b><div class='mut' style='font-size:12px'>{n} leg{'s' if n != 1 else ''}, against the fair price</div>"
    if feed_age_h is not None and feed_age_h > 12:
        out += f"<div class='msg err' style='margin-top:8px'>The app's prices are {feed_age_h:.0f} hours old. Press Refresh, then check again.</div>"
    for x in res["legs"]:
        out += (f"<div style='padding:10px 0;border-bottom:1px solid var(--line)'><div style='display:flex;justify-content:space-between;gap:8px;align-items:flex-start'>"
                f"<b>{escape(_title(x))}</b><span style='{_STYLE[x['state']]};border-radius:8px;padding:2px 8px;font-size:12px;white-space:nowrap'>{escape(x['label'])}</span></div>"
                f"<div class='mut' style='font-size:12px'>{escape(x['home'])} v {escape(x['away'])}</div>")
        if x["fair"]:
            out += (f"<div class='mut' style='display:flex;justify-content:space-between;font-size:13px;margin-top:4px'><span>Yours {x['price']:.2f} · fair {x['fair']:.2f}</span>"
                    f"<span>{'estimate' if x['kind'] == 'estimate' else 'chance'} {x['p'] * 100:.0f}%</span></div>")
        if x["why"]:
            out += f"<div class='mut' style='font-size:12px'>{escape(x['why'])}</div>"
        out += "</div>"
    if res["back"] is not None:
        some = "" if res["known"] == n else f" ({res['known']} of {n} legs)"
        box = "<div class='card' style='margin:0;padding:12px'><div class='k mut'>{}</div><div class='big' style='color:{}'>{:.0f}%</div><div class='mut' style='font-size:12px'>{}</div></div>"
        tone = lambda v: "var(--ok)" if v >= 1 else "inherit"          # green only when the price is on your side
        out += ("<div style='display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px;margin-top:12px'>"
                + box.format("Whole ticket pays back" + some, tone(res["back"]), res["back"] * 100, "of stake, on average"))
        if res["without"]:
            w, b = res["without"]
            out += box.format("Without " + escape(_title(w)), tone(b), b * 100, "of stake, on average")
        else:
            out += box.format("Chance all win" + some, "inherit", res["win"] * 100, "if the chances are right")
        out += "</div>"
    return out + ("<p class='mut' style='font-size:12px'>Under 100% means the bookmaker's cut is bigger than any edge. Estimate = worked out from the market's goals and win prices; "
                  "no bookmaker's price for that exact bet was compared.</p></div>")
