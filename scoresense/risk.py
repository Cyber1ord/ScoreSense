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
    if mk is None:
        add(3 if not row.get("elo") else 2, "no model for this competition" + (" (only a rough Elo line)" if row.get("elo") else ""))
    if row.get("unseen"):
        add(3, "the model has never seen " + ", ".join(row["unseen"]))
    thin = min(row.get("recent_h") or 0, row.get("recent_a") or 0)
    if mk is not None and not row.get("unseen"):
        if thin < 10:
            add(2, "very little recent data on one team")
        elif thin < 25:
            add(1, "limited recent data on one team")
    gap = row.get("gap_top")
    if gap is not None and abs(gap) >= 10:
        add(2, f"APP and MARKET are {abs(gap):.0f} points apart on the top pick")
    elif gap is not None and abs(gap) >= 5:
        add(1, f"APP and MARKET are {abs(gap):.0f} points apart on the top pick")
    if mk is not None and row.get("m_h") is not None and max("hda", key=mk.get) != max(("h", "d", "a"), key=lambda k: row[f"m_{k}"]):
        add(1, "APP and MARKET pick different results")
    if mk is not None and row.get("viti") and max("hda", key=mk.get) != max("hda", key=row["viti"].get):
        add(1, "Vitibet picks a different result")
    if mk is not None and max(mk.values()) < 0.40:
        add(1, "a three-way toss-up (no result above 40%)")
    rests = [x for x in (row.get("rest_h"), row.get("rest_a")) if x is not None]
    if rests and min(rests) <= 2:
        add(1, "a team played within the last 2 days")
    odds, best = row.get("odds") or {}, row.get("best") or {}
    if any(odds.get(k) and v[0] / odds[k] > 1.08 for k, v in best.items()):
        add(1, "bookmakers disagree on the price")
    if not row.get("odds"):
        add(1, "no bookmaker odds to cross-check")
    if news_n >= 2:
        add(1, f"{news_n} key players flagged in the team news")
    ai = row.get("ai")
    if ai and ai["home_n"] + ai["away_n"] >= 2:
        out = [f"{n} key players out for {side}" for n, side in ((ai["home_n"], "the home side"), (ai["away_n"], "the away side")) if n]
        add(2 if ai["home_n"] + ai["away_n"] >= 4 else 1, "AI news check: " + " and ".join(out))
    if row.get("split"):
        add(1, "the sources split on this game (their chances for the favourite are 8+ points apart)")
    level = "Low" if pts <= 1 else "Medium" if pts <= 3 else "High"
    return {"score": pts, "level": level, "reasons": why}
