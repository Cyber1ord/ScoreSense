"""Data-quality check: a free, rule-based inspector (no AI, no network) that looks at every game's data before the app trusts it.
Each game gets a list of findings, each either "block" (do not rely on this game) or "warn" (use with care). A summary
card on the Model report shows the same checks for the whole feed."""
from datetime import datetime, timedelta

STALE_HOURS = 36           # an odds feed that has not run for this long is called stale
SUM_TOLERANCE = 0.02       # chances of home, draw and away must add to 1 within this
FEED_NAMES = ("oddsapi", "football-data")


def context(conn, today):
    """Facts about the whole database, looked up once per rebuild: how old the odds feed is, which games appear twice."""
    ctx = {"feed_age_h": None, "dups": set()}
    try:
        rows = conn.execute("SELECT name, last_run FROM sources WHERE enabled=1 AND last_run IS NOT NULL").fetchall()
        ages = []
        for name, last in rows:
            if any(k in (name or "").lower() for k in ("odds", "football-data", "fixtures")):
                try:
                    ages.append((datetime.now() - datetime.strptime(last[:16], "%Y-%m-%d %H:%M")).total_seconds() / 3600)
                except ValueError:
                    pass
        ctx["feed_age_h"] = min(ages) if ages else None
    except Exception:
        pass
    try:
        for d, h, a, n in conn.execute("SELECT date, home, away, COUNT(*) FROM fixtures WHERE date>=? GROUP BY date, home, away HAVING COUNT(*)>1", (today,)).fetchall():
            ctx["dups"].add((d, h, a))
    except Exception:
        pass
    return ctx


def _sum_bad(vals):
    vals = [v for v in vals]
    return all(v is not None for v in vals) and abs(sum(vals) - 1.0) > SUM_TOLERANCE


def check_row(r, today, ctx=None):
    """Findings for one game row: [(level, text)], most serious first."""
    out = []
    odds = r.get("odds") or {}
    if r.get("date") and r["date"] < today:
        out.append(("block", "the game is dated in the past"))
    if (r["date"], r["home"], r["away"]) in (ctx or {}).get("dups", ()):
        out.append(("block", "the game is listed more than once"))
    if r["home"] == r["away"]:
        out.append(("block", "home and away are the same team"))
    if not odds:
        out.append(("warn", "no bookmaker price for this game"))
    elif any(v is None or v <= 1.0 for v in odds.values()):
        out.append(("block", "a bookmaker price is 1.00 or lower, which cannot be right"))
    elif max(odds.values()) > 60:
        out.append(("warn", "a bookmaker price above 60 looks like a typing error"))
    for name, vals in (("Market", (r.get("m_h"), r.get("m_d"), r.get("m_a"))), ("App", (r.get("p_h"), r.get("p_d"), r.get("p_a"))),
                       ("My model", r.get("blend") or (None, None, None))):
        if _sum_bad(vals):
            out.append(("block", f"{name} chances do not add up to 100%"))
        elif any(v is not None and not (0 <= v <= 1) for v in vals):
            out.append(("block", f"{name} has a chance outside 0 to 100%"))
    if r.get("unseen"):
        out.append(("warn", "no past results for " + " and ".join(r["unseen"]) + " (the name may not match the results feed)"))
    elif r.get("p_h") is None:
        out.append(("warn", "no App prediction for this game"))
    age = (ctx or {}).get("feed_age_h")
    if age is not None and age > STALE_HOURS and odds:
        out.append(("warn", f"odds were last refreshed {age:.0f} hours ago"))
    if r.get("rest_h") is None or r.get("rest_a") is None:
        out.append(("warn", "rest days unknown for one team"))
    out.sort(key=lambda x: x[0] != "block")
    return out


def status(findings):
    return "block" if any(l == "block" for l, _ in findings) else "warn" if findings else "pass"


def summary(rows):
    """Counts for the Data Health card: games passed, with warnings, blocked, and how often each finding appears."""
    n = {"pass": 0, "warn": 0, "block": 0}
    why = {}
    for r in rows:
        f = r.get("dq") or []
        n[status(f)] += 1
        for _, t in f:
            key = t.split(" for ")[0] if t.startswith("no past results") else t
            why[key] = why.get(key, 0) + 1
    return {"games": len(rows), **n, "why": sorted(why.items(), key=lambda x: -x[1])}
