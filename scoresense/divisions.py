"""Division strength: how much stronger a top-flight club is than a second-tier one, learned from the games where they meet (cups, European ties).

The old way predicted a cup tie from a model fitted on that cup's few results alone, so a second-tier champion looked as strong as the top-flight side it
was drawing, because each league's ratings are measured against its own league. Here:
  * every club has a rating built ONLY from its own league's games (Elo, so opponent strength counts);
  * every league has a strength offset (in rating points), started from its tier and then LEARNED: each cup game between clubs of different leagues
    nudges the two leagues' offsets by how far the result was from what was expected. A lower-division win moves its league up, so the offsets are
    never a fixed rule: a strong second tier closes the gap, a weak one widens it.
The replay is one pass over the results in date order, so every prediction uses only what was known before the game (the walk-forward test just reads it)."""
import math
import re

from scoresense import elo as elomod

START, K, HOME_ADV, NU = elomod.START, elomod.K, elomod.HOME_ADV, elomod.NU
TIER_STEP = 100.0        # starting gap between tiers, in rating points (about one tier = a clear but beatable gap)
K_OFFSET = 4.0           # how fast a league's strength moves after a cross-league game (many clubs share one offset, so small)
MIN_DOM = 5              # league games a club needs before its rating means anything
CUP_SLUGS = {"afc.champions", "afc.cup", "arg.copa", "bra.copa_do_brazil", "caf.champions", "caf.confed", "conmebol.libertadores", "conmebol.sudamericana",
             "eng.fa", "eng.league_cup", "eng.trophy", "esp.copa_del_rey", "fra.coupe_de_france", "ger.dfb_pokal", "ita.coppa_italia", "ned.cup",
             "por.taca.portugal", "sco.challenge", "sco.cis", "uefa.champions", "uefa.europa", "uefa.europa.conf", "uefa.nations", "club.friendly", "fifa.friendly"}
FD_TIERS = {"E0": 1, "E1": 2, "E2": 3, "E3": 4, "EC": 5, "SC0": 1, "SC1": 2, "SC2": 3, "SC3": 4, "D1": 1, "D2": 2, "I1": 1, "I2": 2, "SP1": 1, "SP2": 2,
            "F1": 1, "F2": 2, "N1": 1, "B1": 1, "P1": 1, "T1": 1, "G1": 1}
MIN_PRICED = 100         # priced cross-league games needed before the division model can earn a share (single leagues need 200; these are rarer)
XKEY = "XDIV"            # the Learned blend's per-league weight key for cross-division games


def tier(code):
    """The tier of a division (1 = top flight), or None when the code is not a division (a cup, or something unknown)."""
    code = str(code or "")
    if code in FD_TIERS:
        return FD_TIERS[code]
    if not code.startswith("EX:"):
        return None
    slug = code[3:]
    if slug in CUP_SLUGS:
        return None
    if slug == "usa.usl.1":
        return 2
    if slug == "usa.usl.l1":
        return 3
    m = re.fullmatch(r"[a-z]+\.(\d)", slug)
    return int(m.group(1)) if m else None


def is_domestic(code):
    return tier(code) is not None


def is_cup(code):
    code = str(code or "")
    return code.startswith("EX:") and code[3:] in CUP_SLUGS


def prior_offset(code):
    t = tier(code)
    return -TIER_STEP * (t - 1) if t else 0.0


class State:
    """Ratings, learned offsets and each club's league, as of a moment in the replay."""
    def __init__(self):
        self.rating, self.dom, self.n_dom, self.off, self.goals = {}, {}, {}, {}, {}

    def offset(self, league):
        if league not in self.off:
            self.off[league] = prior_offset(league)
        return self.off[league]

    def strength(self, team):
        """The club's strength on the common scale: its own-league rating plus its league's learned offset. None when the league is unknown."""
        lg = self.dom.get(team)
        if lg is None:
            return None
        return self.rating.get(team, START) + self.offset(lg)

    def total_goals(self, lh, la):
        v = [self.goals[x][0] / self.goals[x][1] for x in (lh, la) if x in self.goals and self.goals[x][1] >= 30]
        return max(2.2, min(3.3, sum(v) / len(v))) if v else 2.7

    def known(self, home, away):
        return (self.dom.get(home) is not None and self.dom.get(away) is not None
                and self.n_dom.get(home, 0) >= MIN_DOM and self.n_dom.get(away, 0) >= MIN_DOM)

    def predict(self, home, away, neutral=False):
        """None when a club has no league games on record; else the chances and why."""
        if not self.known(home, away):
            return None
        lh, la = self.dom[home], self.dom[away]
        sh, sa = self.strength(home), self.strength(away)
        ph, pd_, pa = elomod.outcome_probs(sh, sa, HOME_ADV, NU, neutral)
        plain = elomod.outcome_probs(self.rating.get(home, START), self.rating.get(away, START), HOME_ADV, NU, neutral)
        return {"h": ph, "d": pd_, "a": pa, "plain": plain, "home_league": lh, "away_league": la, "cross": lh != la,
                "gap": sh - sa, "total": self.total_goals(lh, la), "tier_h": tier(lh), "tier_a": tier(la)}


def _expected_score(r_h, r_a, neutral=False):
    p = elomod.outcome_probs(r_h, r_a, HOME_ADV, NU, neutral)
    return p[0] + 0.5 * p[1]


def _mult(gd):
    return 1.0 if gd <= 1 else 1.5 if gd == 2 else (11 + gd) / 8.0


def games_for_replay(conn, today=None):
    """(date, league, home, away, hg, ag, odds or None) oldest first, one spelling per club. League games, cup games and the European cup table."""
    rows = [tuple(r) for r in conn.execute("SELECT date, league, home, away, hg, ag, odds_h, odds_d, odds_a FROM matches WHERE hg IS NOT NULL")]
    cups = []
    try:
        cups = [tuple(r) for r in conn.execute("SELECT date, league, home, away, hg, ag FROM cup_games")]
    except Exception:
        pass
    names = elomod.Names({x for g in rows if is_domestic(g[1]) for x in g[2:4]})
    out = []
    for d, lg, h, a, hg, ag, *o in rows:
        out.append((d, lg, names.canon(h), names.canon(a), hg, ag, tuple(o) if o and all(x for x in o) else None))
    for d, lg, h, a, hg, ag in cups:
        out.append((d, lg, names.canon(h), names.canon(a), hg, ag, None))
    seen, uniq = set(), []
    for g in sorted(out, key=lambda g: g[0]):
        key = (g[0], g[2], g[3])
        if key in seen:
            continue
        seen.add(key)
        uniq.append(g)
    if today:
        uniq = [g for g in uniq if g[0] < today]
    return uniq, names


def replay(games, on_cross=None):
    """One pass in date order. Domestic games update the two clubs' ratings; a game between clubs of different leagues (a cup tie) updates the two LEAGUES' offsets.
    on_cross(game, prediction made before the game) is called for every cross-league game, for scoring. Returns the final State."""
    st = State()
    for g in games:
        d, lg, h, a, hg, ag = g[:6]
        o = 0 if hg > ag else 1 if hg == ag else 2
        s = 1.0 if o == 0 else 0.5 if o == 1 else 0.0
        mult = _mult(abs(hg - ag))
        if is_domestic(lg):
            rh, ra = st.rating.get(h, START), st.rating.get(a, START)
            delta = K * mult * (s - _expected_score(rh, ra))
            st.rating[h], st.rating[a] = rh + delta, ra - delta
            st.dom[h], st.dom[a] = lg, lg
            st.n_dom[h] = st.n_dom.get(h, 0) + 1
            st.n_dom[a] = st.n_dom.get(a, 0) + 1
            tot, n = st.goals.get(lg, (0, 0))
            st.goals[lg] = (tot + hg + ag, n + 1)
            continue
        # a cup / cross-league game
        pred = st.predict(h, a, neutral=False)
        if pred is None:
            continue
        if on_cross:
            on_cross(g, pred)
        if not pred["cross"]:
            continue                               # same league: tells nothing about the gap between leagues
        e = _expected_score(st.strength(h), st.strength(a))
        step = K_OFFSET * mult * (s - e)
        st.off[pred["home_league"]] = st.offset(pred["home_league"]) + step
        st.off[pred["away_league"]] = st.offset(pred["away_league"]) - step
    return st


def state(conn, today=None):
    games, names = games_for_replay(conn, today)
    st = replay(games)
    st.names = names
    return st


def grid(p, max_goals=8):
    """A score grid (home goals down, away goals across) whose win / draw / away chances follow the division-aware chances p, with the league's usual goals."""
    import numpy as np
    from scipy.optimize import brentq
    from scipy.stats import poisson
    tot = p.get("total", 2.7)
    g = np.arange(max_goals + 1)

    def build(sup):
        lh, la = max(0.05, (tot + sup) / 2), max(0.05, (tot - sup) / 2)
        return np.outer(poisson.pmf(g, lh), poisson.pmf(g, la))

    def win_gap(sup):
        m = build(sup)
        return float(np.tril(m, -1).sum() - np.triu(m, 1).sum())
    target = p["h"] - p["a"]
    lim = tot - 0.2
    sup = brentq(lambda s: win_gap(s) - target, -lim, lim) if win_gap(-lim) < target < win_gap(lim) else (lim if target > 0 else -lim)
    m = build(sup)
    return m / m.sum()


def label(pred):
    """The words on the card for a cross-league game: 'Cross-division: Eredivisie (tier 1) v Eerste Divisie (tier 2)'."""
    if not pred or not pred.get("cross"):
        return None
    return f"Cross-division · tier {pred['tier_h']} v tier {pred['tier_a']}"


# ------------------------------------------------------------------ the walk-forward test
def evaluate(conn, since=None):
    """Score every cross-league game that had both clubs' league records, using only what was known before it:
    the division-aware chances, the same ratings with NO division offsets, and the market price when there was one.
    Returns {"n", "n_market", "rows": [{key, label, n, ll, ...}], "weight": proven own share vs the market or 0.0, "offsets": [...]}"""
    from scoresense import stack
    from scoresense.backtest import shin
    import numpy as np
    games, _ = games_for_replay(conn)
    recs = []

    def grab(g, pred):
        if not pred["cross"]:
            return
        if since and g[0] < since:
            return
        o = 0 if g[4] > g[5] else 1 if g[4] == g[5] else 2
        mk = shin(*g[6]) if g[6] else None
        recs.append((g[0], g[1], pred, o, mk))
    st = replay(games, on_cross=grab)
    out = {"n": len(recs), "n_market": sum(1 for r in recs if r[4]), "rows": [], "weight": 0.0, "offsets": []}
    if not recs:
        return out

    def ll(p, o):
        return -math.log(max(p[o] / sum(p), 1e-9))
    both = [r for r in recs if r[4]]
    for key, lab, rs, pick in (("xdiv", "Division-aware ratings", recs, lambda r: (r[2]["h"], r[2]["d"], r[2]["a"])),
                               ("plain", "Same ratings, no division offsets", recs, lambda r: r[2]["plain"]),
                               ("market", "Market price", both, lambda r: r[4]),
                               ("xdiv_m", "Division-aware ratings (games with a price)", both, lambda r: (r[2]["h"], r[2]["d"], r[2]["a"])),
                               ("plain_m", "No division offsets (games with a price)", both, lambda r: r[2]["plain"])):
        lls = [ll(pick(r), r[3]) for r in rs]
        out["rows"].append({"key": key, "label": lab, "n": len(lls), "ll": float(np.mean(lls)),
                            "right": float(np.mean([int(int(np.argmax(pick(r))) == r[3]) for r in rs]))})
    if both:
        gap = np.array([ll((r[2]["h"], r[2]["d"], r[2]["a"]), r[3]) - ll(r[4], r[3]) for r in both])
        out["gap"], out["ci"] = float(gap.mean()), float(1.96 * gap.std(ddof=1) / math.sqrt(len(gap))) if len(gap) > 1 else 0.0
        w, n, g_, ci = stack.prove_league([((r[2]["h"], r[2]["d"], r[2]["a"]), r[4], r[3]) for r in both], min_games=MIN_PRICED)
        out["weight"], out["prove"] = float(w), {"n": n, "gain": g_, "ci": ci}
    leagues = sorted(((lg, st.off[lg], prior_offset(lg), tier(lg)) for lg in st.off), key=lambda x: (x[3] or 9, -x[1]))
    out["offsets"] = [{"league": lg, "learned": round(v), "start": round(p), "tier": t} for lg, v, p, t in leagues]
    return out



# ------------------------------------------------------------------ the proven share the Learned blend gives it
WEIGHT_KEY = "xdiv_weight_v1"


def weight(conn):
    """The share of a cross-division game's chances Learned blend takes from the division model: only what the Model test proved against the market, else 0."""
    import json
    from scoresense.sources import get_setting
    try:
        d = json.loads(get_setting(conn, WEIGHT_KEY, "") or "{}")
        return max(0.0, min(1.0, float(d.get("w", 0.0))))
    except Exception:
        return 0.0


def save_weight(conn, w, info=None):
    import json
    from scoresense.sources import set_setting
    set_setting(conn, WEIGHT_KEY, json.dumps({"w": float(w), **(info or {})}))
    conn.commit()
