"""Self-learning from his own slips. Each leg is lined up with the chance My model gave it, then graded. Per kind of pick,
once there are enough graded legs, the app moves its chances a few points toward what really happened. It is deliberately
slow: a handful of results must not rewrite a model."""
import re
import unicodedata

MIN_PICKS = 100       # graded legs of one kind before anything moves (at 20 legs the hit rate is only known to about 10 points: that is noise)
MAX_SHIFT = 0.05      # never move a chance by more than 5 points

KINDS = ("Result", "1UP", "Team to score", "Match goals", "Halves")


def _norm(s):
    s = unicodedata.normalize("NFKD", s or "")
    return re.sub(r"\s+", " ", "".join(ch for ch in s if not unicodedata.combining(ch))).strip().lower()


def _side(team, home, away):
    t = _norm(re.sub(r"\s+(O|Over|U|Under)\s?\d(\.\d)?$", "", (team or "").strip(), flags=re.I))
    if t == _norm(home):
        return "Home"
    if t == _norm(away):
        return "Away"
    return None


def leg_label(market, pick, home, away):
    """The My model option a slip leg corresponds to, or None when the app has no chance for that kind of leg."""
    m, p = (market or "").strip(), (pick or "").strip()
    if m in ("Win/Draw/Win", "Win with 1UP", "Win with 2UP"):
        return {"home": "Home win", "away": "Away win"}.get(p.lower())
    if m in ("Double chance", "Double chance 1UP"):
        return {"home or away": "Home or away", "away or home": "Home or away", "home or draw": "Home or draw", "draw or home": "Home or draw",
                "draw or away": "Draw or away", "away or draw": "Draw or away"}.get(p.lower())
    if m in ("Home lead by 1", "Away lead by 1"):
        return f"{m.split()[0]} leads by 1 at any time" if p.lower() == "yes" else None
    if m == "Team over 0.5":
        side = _side(p, home, away)
        return f"{side} team to score" if side else None
    if m == "Team over 1.5":
        side = _side(p, home, away)
        return f"{side} team over 1.5" if side else None
    over = re.match(r"^Over (\d\.5)(?: early goals)?$", m)
    if over and over.group(1) in ("1.5", "2.5", "3.5", "4.5"):
        return f"Over {over.group(1)} goals"
    if m == "Match over 0.5":
        return "Over 0.5 goals"
    under = re.match(r"^Under (\d\.5)$", m)
    if under:
        return f"Under {under.group(1)} goals"
    if m == "Both halves under 1.5":
        return "Both halves under 1.5: No" if p.lower() == "no" else None
    if m in ("Home win either half", "Away win either half"):
        return f"{m.split()[0]} wins either half" if p.lower() == "yes" else None
    if m == "Both teams to score":
        return {"yes": "Both teams to score: Yes", "no": "Both teams to score: No"}.get(p.lower())
    if m == "Draw no bet":
        return {"home": "Home draw no bet", "away": "Away draw no bet"}.get(p.lower())
    half = re.match(r"^(First|Second) half over (\d\.5)$", m)
    if half:
        return f"{half.group(1)} half over {half.group(2)}"
    return None


def kind_of(label):
    if label is None or label.startswith("Basketball"):
        return None
    if "leads by 1" in label:
        return "1UP"
    if "either half" in label or label.startswith("Both halves") or "half over" in label:
        return "Halves"
    if label.startswith("Both teams to score"):
        return "Match goals"
    if "draw no bet" in label:
        return "Result"
    if label.endswith("cards"):
        return "Cards"
    if label.endswith("goals"):
        return "Match goals"
    if "team" in label:
        return "Team to score"
    return "Result"


def _phi(x):
    import math
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def basketball_chance(bb, home, away, market, pick):
    """The Basketball page's chance for a ticket leg ('Basketball winner' Home/Away, or 'Basketball over/under 154.5'), or None when the game is not forecast.
    A total is a normal curve round the app's expected total points, with the spread its own forecast gives."""
    from difflib import SequenceMatcher
    m = re.match(r"^Basketball (winner|over|under)(?: (\d{2,3}(?:\.\d)?))?$", (market or "").strip())
    if not m or not bb:
        return None
    h, a = _norm(home), _norm(away)
    best, score = None, 0.0
    for (_, gh, ga), f in bb.items():
        sc = min(SequenceMatcher(None, _norm(gh), h).ratio(), SequenceMatcher(None, _norm(ga), a).ratio())
        if sc > score:
            best, score = f, sc
    if best is None or score < 0.82:
        return None
    if m.group(1) == "winner":
        p = best.get("p_home")
        side = (pick or "").strip().lower()
        return p if side == "home" and p is not None else (1 - p) if side == "away" and p is not None else None
    sd = best.get("sd_total") or 0
    if not sd or best.get("total") is None:
        return None
    over = 1 - _phi((float(m.group(2)) - best["total"]) / sd)
    return over if m.group(1) == "over" else 1 - over


def model_chance(rows, home, away, market, pick, bb=None):
    """The chance My model gave this leg (from the match rows), or None when the match or the kind of leg is unknown."""
    if (market or "").startswith("Basketball"):
        return basketball_chance(bb, home, away, market, pick)
    label = leg_label(market, pick, home, away)
    if not label:
        return None
    h, a = _norm(home), _norm(away)
    for r in rows or []:
        if _norm(r.get("home")) == h and _norm(r.get("away")) == a:
            for g in r.get("breakdown") or []:
                for x in g["rows"]:
                    if x["label"] == label:
                        return x["p"]
    return None


def report(conn, odds_fallback=False):
    """Per kind of pick: graded legs that have a model chance, the model's average chance, how often they really won, the shift in use.
    odds_fallback=True (the Model report's slips page only, which just shows how the picks did) lets a leg with no saved chance stand in with its own odds
    less about 5% margin; learning never does."""
    acc = {k: [0, 0, 0.0, 0] for k in KINDS}
    for r in conn.execute("SELECT home, away, market, pick, result, model_p, odds FROM my_picks WHERE result IN ('Won','Lost')"):
        k = kind_of(leg_label(r["market"], r["pick"], r["home"], r["away"]))
        ref = r["model_p"]          # learning uses only legs with the chance My model really gave: a pick's own odds are the bookmaker's view, not My model's
        if ref is None and odds_fallback and r["odds"] and r["odds"] > 1:
            ref = min(0.99, 1 / r["odds"] / 1.05)
        if k and ref is not None:
            a = acc[k]
            a[0] += 1
            a[1] += r["result"] == "Won"
            a[2] += ref
    out = []
    for k in KINDS:
        n, wins, s, fo = acc[k]
        rate, mean = (wins / n, s / n) if n else (None, None)
        sure = n >= MIN_PICKS and abs(rate - mean) > 2 * (max(mean * (1 - mean), 1e-6) / n) ** 0.5      # further off than luck explains
        shift = max(-MAX_SHIFT, min(MAX_SHIFT, rate - mean)) if sure else 0
        out.append({"kind": k, "n": n, "rate": rate, "model": mean, "shift": shift, "from_odds": 0})
    return out


def adjustments(conn):
    return {r["kind"]: r["shift"] for r in report(conn) if r["shift"]}


def apply(p, kind, adj):
    return max(0.01, min(0.99, p + adj.get(kind, 0.0)))


# ---------------------------------------------------------------------------------------------------------------------------------
# The retrain: a small calibration model fitted on every graded leg. It learns, for each kind of pick and each side, how far the chance
# My model gave was off from what really happened, and it is used only if it beats the plain chances on legs it never saw.
# ---------------------------------------------------------------------------------------------------------------------------------
import json
import math
from datetime import datetime

import numpy as np
from scipy.optimize import minimize

from scoresense.sources import get_setting, set_setting

RETRAIN_KEY = "retrain"
RETRAIN_MIN = 300         # graded legs before it even tries
MIN_GAIN = 0.005          # it must lower the average error (log loss) by this much on legs it never saw, and win in at least 2 of 3 tests
MAX_MOVE = 0.08           # never move a chance by more than 8 points
FULL_WEIGHT_AT = 150      # legs at which it gets its full say; below that it is blended in
L2 = 3.0                  # pull towards "no change", so a few legs cannot swing it


def _side_of(label):
    l = (label or "").lower()
    if l.startswith("draw or away") or l.startswith("away"):
        return "Away"
    if l.startswith("home") and " or away" not in l:
        return "Home"
    return "Either"


def _logit(p):
    p = min(0.995, max(0.005, p))
    return math.log(p / (1 - p))


def _features(kind, ref, side, from_odds):
    return [_logit(ref)] + [1.0 if kind == k else 0.0 for k in KINDS] + [1.0 if side == "Home" else 0.0, 1.0 if side == "Away" else 0.0, float(from_odds)]


def _dataset(conn):
    """Graded legs, oldest first: (features, won, reference chance)."""
    out = []
    for r in conn.execute("SELECT home, away, market, pick, result, model_p, odds FROM my_picks WHERE result IN ('Won','Lost') ORDER BY rowid"):
        label = leg_label(r["market"], r["pick"], r["home"], r["away"])
        kind = kind_of(label)
        ref = r["model_p"]
        if kind and ref is not None:
            out.append((_features(kind, ref, _side_of(label), 0), 1.0 if r["result"] == "Won" else 0.0, ref))
    return out


def _fit(X, y):
    """Logistic regression with an intercept, starting from 'trust the chance as it is' and pulled back towards it."""
    X = np.asarray(X, float)
    y = np.asarray(y, float)
    n, k = X.shape
    start = np.zeros(k + 1)
    start[1] = 1.0                      # coefficient on the chance's logit: 1 = unchanged

    def nll(b):
        z = b[0] + X @ b[1:]
        p = 1 / (1 + np.exp(-z))
        p = np.clip(p, 1e-9, 1 - 1e-9)
        ll = -(y * np.log(p) + (1 - y) * np.log(1 - p)).sum()
        d = b - start
        return ll + L2 * float(d @ d), np.concatenate([[ (p - y).sum() + 2 * L2 * d[0]], X.T @ (p - y) + 2 * L2 * d[1:]])
    return minimize(nll, start, jac=True, method="L-BFGS-B").x


def _predict(beta, X):
    X = np.asarray(X, float)
    return 1 / (1 + np.exp(-(beta[0] + X @ beta[1:])))


def _logloss(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    return float(-(y * np.log(p) + (1 - y) * np.log(1 - p)).mean())


def retrain(conn):
    """Fit on all graded legs, test on the newest fifth (fitted without them), save the result. It is only switched on if it did better there."""
    data = _dataset(conn)
    n = len(data)
    now = datetime.now().isoformat(timespec="seconds")
    res = {"n": n, "enabled": False, "holdout": 0, "ll_plain": None, "ll_model": None, "beta": None, "trained_at": now, "why": ""}
    if n < RETRAIN_MIN:
        res["why"] = f"needs at least {RETRAIN_MIN} graded legs ({n} so far)"
    else:
        X = [d[0] for d in data]
        y = [d[1] for d in data]
        ref = [d[2] for d in data]
        # forward testing: three times, fit on the older legs and score the next block of legs it has never seen
        edges = [int(n * f) for f in (0.55, 0.70, 0.85, 1.0)]
        gains, plain_ll, model_ll, tested = [], 0.0, 0.0, 0
        for lo, hi in zip(edges, edges[1:]):
            beta_k = _fit(X[:lo], y[:lo])
            lp, lm = _logloss(ref[lo:hi], y[lo:hi]), _logloss(_predict(beta_k, X[lo:hi]), y[lo:hi])
            gains.append(lp - lm)
            plain_ll += lp * (hi - lo)
            model_ll += lm * (hi - lo)
            tested += hi - lo
        res["holdout"] = tested
        res["ll_plain"], res["ll_model"] = plain_ll / tested, model_ll / tested
        res["beta"] = [float(b) for b in _fit(X, y)]
        res["enabled"] = (res["ll_plain"] - res["ll_model"]) >= MIN_GAIN and sum(g > 0 for g in gains) >= 2
        res["why"] = ("beat the plain chances on the newest legs it had not seen" if res["enabled"]
                      else "did not beat the plain chances on the newest legs, so the simple per-kind nudge is used")
    set_setting(conn, RETRAIN_KEY, json.dumps(res))
    return res


def retrain_status(conn):
    try:
        return json.loads(get_setting(conn, RETRAIN_KEY, "") or "null")
    except ValueError:
        return None


def ensure_retrained(conn):
    """Refit only when the graded legs changed since the last fit."""
    st = retrain_status(conn)
    n = conn.execute("SELECT COUNT(*) FROM my_picks WHERE result IN ('Won','Lost')").fetchone()[0]
    if st is None or st.get("n") != len(_dataset(conn)) or (n and st.get("n") == 0):
        return retrain(conn)
    return st


def adjuster(conn):
    """A function (chance, label) -> adjusted chance. The retrained calibration when it passed its test, otherwise the per-kind nudge."""
    from scoresense import switches
    st = ensure_retrained(conn)
    if st and st.get("enabled") and st.get("beta") and switches.on(conn, "retrain"):
        beta, w = np.asarray(st["beta"]), min(1.0, st["n"] / FULL_WEIGHT_AT)

        def f(p, label):
            kind = kind_of(label)
            if kind is None or kind not in KINDS:      # cards and anything else he has never graded: left as the model made them
                return p
            cal = float(_predict(beta, [_features(kind, p, _side_of(label), 0)])[0])
            return max(0.01, min(0.99, p + max(-MAX_MOVE, min(MAX_MOVE, w * (cal - p)))))
        return f
    if not switches.on(conn, "nudge"):
        return lambda p, label: p
    adj = adjustments(conn)
    return lambda p, label: apply(p, kind_of(label), adj)
