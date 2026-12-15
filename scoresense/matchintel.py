"""Match Intelligence score: 0 to 100, how much a game's data and forecast deserve a careful look BEFORE acting on it.
It is NOT the chance of anything happening, and it is not a tip. High means the inputs are complete, fresh and agree;
low means something is missing, stale, split or thinly tested. Every deduction is listed with its reason."""

from scoresense import dataquality

# Most points each part can take off. They add to 100 so the score cannot go below 0.
MAX_PENALTY = {"data": 30, "freshness": 10, "agreement": 20, "history": 15, "market": 10, "news": 10, "uncertainty": 5}
MIN_LEAGUE_GAMES = 30      # graded games a league needs before its track record counts as known


def league_history(conn):
    """Graded games per league, from the saved predictions. Used for the track-record part."""
    try:
        return {r[0]: r[1] for r in conn.execute(
            "SELECT p.league, COUNT(*) FROM predictions p JOIN matches x ON x.home=p.home AND x.away=p.away "
            "AND x.date BETWEEN date(p.fixture_date,'-1 day') AND date(p.fixture_date,'+1 day') WHERE x.hg IS NOT NULL GROUP BY p.league")}
    except Exception:
        return {}


def score(r, league_n=None, ctx=None):
    """{"score": int, "label": str, "parts": [(name, points_lost, reason)]} for one game row."""
    parts = []

    def lose(key, pts, why):
        pts = min(pts, MAX_PENALTY[key])
        if pts > 0:
            parts.append((key, pts, why))

    fnd = r.get("dq") or []
    blocks = [t for l, t in fnd if l == "block"]
    warns = [t for l, t in fnd if l == "warn" and "hours ago" not in t]
    if blocks:
        lose("data", 30, "data problem: " + blocks[0])
    elif warns:
        lose("data", 8 * len(warns), "; ".join(warns[:2]))
    age = (ctx or {}).get("feed_age_h")
    if age is not None and age > dataquality.STALE_HOURS:
        lose("freshness", 10, f"odds last refreshed {age:.0f} hours ago")
    elif age is not None and age > 12:
        lose("freshness", 4, f"odds last refreshed {age:.0f} hours ago")
    # agreement between the sources
    gap = r.get("gap_top")
    if gap is not None and abs(gap) >= 10:
        lose("agreement", 12, f"App and Market are {abs(gap):.0f} points apart")
    elif gap is not None and abs(gap) >= 5:
        lose("agreement", 6, f"App and Market are {abs(gap):.0f} points apart")
    if r.get("split"):
        lose("agreement", 8, "the outside sources split on the favourite")
    elif r.get("viti") and r.get("markets") and max("hda", key=r["viti"].get) != max("hda", key=lambda k: r["markets"][k]):
        lose("agreement", 4, "Vitibet picks a different result")
    # track record of this league
    if league_n is not None:
        n = league_n.get(r.get("league"), 0)
        if n < MIN_LEAGUE_GAMES:
            lose("history", 15 if n < 10 else 8, f"only {n} graded games saved for this league")
    # price movement
    mv = r.get("move")
    if mv:
        size = abs(mv["to"] - mv["from"]) * 100
        lose("market", 10 if size >= 6 else 5, f"a price moved {size:.0f} points since first seen")
    if not r.get("odds"):
        lose("market", 6, "no bookmaker price to compare with")
    # team news and lineups
    ai = r.get("ai")
    out = (ai["home_n"] + ai["away_n"]) if ai else 0
    if out >= 2 or (r.get("news_n") or 0) >= 2:
        lose("news", 10 if out >= 4 else 6, "key players are reported out")
    # how open the game is
    bl = r.get("blend") or ((r["markets"]["h"], r["markets"]["d"], r["markets"]["a"]) if r.get("markets") else None)
    top = max(bl) if bl else None
    if top is not None and top < 0.40:
        lose("uncertainty", 5, "a three-way toss-up")
    lost = sum(p for _, p, _ in parts)
    s = max(0, 100 - lost)
    label = "Clear" if s >= 80 else "Check" if s >= 60 else "Careful"
    return {"score": s, "label": label, "parts": [(k, p, w) for k, p, w in parts]}
