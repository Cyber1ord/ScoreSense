"""Self-learning from his own slips. Each leg is lined up with the chance My model gave it, then graded. Per kind of pick,
once there are enough graded legs, the app moves its chances a few points toward what really happened. It is deliberately
slow: a handful of results must not rewrite a model."""
import re
import unicodedata

MIN_PICKS = 20        # graded legs of one kind before anything moves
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
    if m in ("Over 1.5", "Over 1.5 early goals"):
        return "Over 1.5 goals"
    if m == "Match over 0.5":
        return "Over 0.5 goals"
    if m == "Over 3.5":
        return "Over 3.5 goals"
    if m == "Both halves under 1.5":
        return "Both halves under 1.5: No" if p.lower() == "no" else None
    if m in ("Home win either half", "Away win either half"):
        return f"{m.split()[0]} wins either half" if p.lower() == "yes" else None
    return None


def kind_of(label):
    if label is None:
        return None
    if "leads by 1" in label:
        return "1UP"
    if "either half" in label or label.startswith("Both halves"):
        return "Halves"
    if label.endswith("goals"):
        return "Match goals"
    if "team" in label:
        return "Team to score"
    return "Result"


def model_chance(rows, home, away, market, pick):
    """The chance My model gave this leg (from the match rows), or None when the match or the kind of leg is unknown."""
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


def report(conn):
    """Per kind of pick: graded legs that have a model chance, the model's average chance, how often they really won, the shift in use."""
    acc = {k: [0, 0, 0.0, 0] for k in KINDS}
    for r in conn.execute("SELECT home, away, market, pick, result, model_p, odds FROM my_picks WHERE result IN ('Won','Lost')"):
        k = kind_of(leg_label(r["market"], r["pick"], r["home"], r["away"]))
        ref, from_odds = r["model_p"], 0
        if ref is None and r["odds"] and r["odds"] > 1:        # no chance saved (slip added after the game, or an old one): what its own odds said, less ~5% margin
            ref, from_odds = min(0.99, 1 / r["odds"] / 1.05), 1
        if k and ref is not None:
            a = acc[k]
            a[0] += 1
            a[1] += r["result"] == "Won"
            a[2] += ref
            a[3] += from_odds
    out = []
    for k in KINDS:
        n, wins, s, fo = acc[k]
        rate, mean = (wins / n, s / n) if n else (None, None)
        shift = max(-MAX_SHIFT, min(MAX_SHIFT, rate - mean)) if n >= MIN_PICKS else 0
        out.append({"kind": k, "n": n, "rate": rate, "model": mean, "shift": shift, "from_odds": fo})
    return out


def adjustments(conn):
    return {r["kind"]: r["shift"] for r in report(conn) if r["shift"]}


def apply(p, kind, adj):
    return max(0.01, min(0.99, p + adj.get(kind, 0.0)))
