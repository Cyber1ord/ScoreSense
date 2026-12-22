"""Risk engine: how much to trust one prediction. Each warning sign adds points; the total gives Low, Medium or High,
and the reasons are shown in words. It measures uncertainty about the line, it does not make the pick more accurate."""


def assess(row, news_n=0):
    """{'score', 'level', 'reasons'} for a fixture row from fixtures.fixture_rows."""
    pts, why = 0, []

    def add(n, text):
        nonlocal pts
        pts += n
        why.append(text)
    mk = row.get("markets")
    # The chance shown is the market's, so the app model's own history says nothing about this pick's price.
    # Thin history is shown as a label (no points) and never lowers the grade.
    if mk is None:
        why.append("thin history: no model for this competition" + (" (rough Elo line only)" if row.get("elo") else ""))
    elif row.get("unseen"):
        why.append("thin history: the model has never seen " + ", ".join(row["unseen"]))
    elif min(row.get("recent_h") or 0, row.get("recent_a") or 0) < 10:
        why.append("thin history: little recent data on one team")
    if mk is not None and row.get("viti") and max("hda", key=mk.get) != max("hda", key=row["viti"].get):
        add(1, "Vitibet picks a different result")
    if mk is not None and max(mk.values()) < 0.40:
        add(1, "a three-way toss-up (no result above 40%)")
    rests = [x for x in (row.get("rest_h"), row.get("rest_a")) if x is not None]
    if rests and min(rests) <= 2:
        add(1, "a team played within the last 2 days")
    odds, best = row.get("odds") or {}, row.get("best") or {}
    if any(odds.get(k) and v[1] and v[0] / odds[k] > 1.08 for k, v in best.items()):      # named bookmakers only: football-data's nameless highest price would flag 3 games in 10
        add(1, "bookmakers disagree on the price")
    if not row.get("odds"):
        add(1, "no bookmaker odds to cross-check")
    if news_n >= 2:
        add(1, f"{news_n} key players flagged in the team news")
    ai = row.get("ai")
    if ai and ai["home_n"] + ai["away_n"] >= 2:
        out = [f"{n} key players out for {side}" for n, side in ((ai["home_n"], "the home side"), (ai["away_n"], "the away side")) if n]
        add(2 if ai["home_n"] + ai["away_n"] >= 4 else 1, "injury list: " + " and ".join(out))
    if row.get("split"):
        add(1, "the sources split on this game (their chances for the favourite are 8+ points apart)")
    level = "Low" if pts <= 1 else "Medium" if pts <= 3 else "High"
    return {"score": pts, "level": level, "reasons": why}
