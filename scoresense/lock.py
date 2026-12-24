"""Locked predictions. The first prediction for a game is kept and shown until something real changes it; a small wobble after Refresh data does not.
A new revision is added (the old ones are kept) when My model's favourite changes or any result chance moves REVISE_POINTS or more,
with a short reason: the injury list, bookmaker prices, injury news, or a model update."""
import json
import math
from datetime import datetime

REVISE_POINTS = 5.0      # percentage points
DAILY = "Daily analysis"
SCHEMA = """
CREATE TABLE IF NOT EXISTS pred_rev (
    date TEXT, home TEXT, away TEXT, rev INTEGER, made_at TEXT, res TEXT, snap TEXT, ctx TEXT, reason TEXT,
    UNIQUE(date, home, away, rev)
);
"""


def result_of(groups):
    """My model's (home, draw, away) chances from its Result group, or None."""
    for g in groups or []:
        if g.get("title") == "Result":
            by = {x["label"]: x["p"] for x in g["rows"]}
            if by.get("Home win") is not None and by.get("Away win") is not None:
                h, a = float(by["Home win"]), float(by["Away win"])
                return (h, max(0.0, 1.0 - h - a), a)       # the draw is what is left
    return None


def _ctx(row):
    ai = row.get("ai")
    return {"m": [row["m_h"], row["m_d"], row["m_a"]] if row.get("m_h") is not None else None,
            "ai": [ai["home_n"], ai["away_n"]] if ai else None, "news": row.get("news_n") or 0}


def changed(old, new):
    """Does the new (home, draw, away) deserve a revision against the last kept one?"""
    if max(range(3), key=lambda i: old[i]) != max(range(3), key=lambda i: new[i]):
        return True
    return any(abs(a - b) * 100 >= REVISE_POINTS - 1e-9 for a, b in zip(old, new))


def reason(old_ctx, row, old_res, new_res):
    """A short plain reason, from what differs in the information since the last kept prediction."""
    why = []
    ai, oai = row.get("ai"), old_ctx.get("ai")
    if ai and (not oai or [ai["home_n"], ai["away_n"]] != oai):
        side = ([f"{row['home']} {ai['home_n']}"] if ai["home_n"] else []) + ([f"{row['away']} {ai['away_n']}"] if ai["away_n"] else [])
        if side:
            why.append("injury list: key players out (" + ", ".join(side) + ")")
    om = old_ctx.get("m")
    if row.get("m_h") is not None and om and max(abs(a - b) for a, b in zip((row["m_h"], row["m_d"], row["m_a"]), om)) >= 0.03:
        why.append("bookmaker prices moved")
    elif row.get("m_h") is not None and not om:
        why.append("bookmaker prices appeared")
    if (row.get("news_n") or 0) != old_ctx.get("news", 0):
        why.append("new injury news")
    if not why:
        why.append("model update after new results")
    return "; ".join(why[:2])


def _kept(snap, now):
    """The kept card. Corner chances were counted anew on 24 Dec 2026 (signals.py), so a card that still has them the old way takes today's for those alone."""
    fresh = {g["title"]: g for g in now or []}
    return [fresh.get(g["title"], g) if any(x.get("src") == "Corner rates (rough)" for x in g["rows"]) else g for g in json.loads(snap)]


def apply(conn, row, now=None, frozen=False):
    """Keep or extend this game's prediction history and make the row show the LATEST KEPT prediction. Sets row['rev'].
    frozen=True (the game has kicked off): nothing new is saved, the kept history is only shown."""
    row["rev"] = None
    res = result_of(row.get("breakdown"))
    if res is None:
        return
    now = now or datetime.now().isoformat(timespec="minutes")
    k = (row["date"], row["home"], row["away"])
    revs = conn.execute("SELECT * FROM pred_rev WHERE date=? AND home=? AND away=? ORDER BY rev", k).fetchall()

    def save(n, why):
        conn.execute("INSERT OR IGNORE INTO pred_rev VALUES (?,?,?,?,?,?,?,?,?)",
                     (*k, n, now, json.dumps(res), json.dumps(row["breakdown"], default=float), json.dumps(_ctx(row)), why))
        conn.execute("UPDATE pred_rev SET snap=NULL WHERE date=? AND home=? AND away=? AND rev<? AND snap IS NOT NULL", (*k, n))      # only the newest full card is ever shown

    if frozen:
        if not revs:
            return
        if revs[-1]["snap"]:
            row["breakdown"] = json.loads(revs[-1]["snap"])
    elif not revs:
        save(1, "First prediction")
        revs = [{"rev": 1, "made_at": now, "res": json.dumps(res), "snap": None, "ctx": json.dumps(_ctx(row)), "reason": "First prediction"}]
    else:
        last = revs[-1]
        old_res = tuple(json.loads(last["res"]))
        today = now[:10]
        if last["made_at"][:10] < today:          # the first look on a new day: a fresh prediction, whether or not anything moved. This is the day's locked one
            why = DAILY + (": " + reason(json.loads(last["ctx"] or "{}"), row, old_res, res) if changed(old_res, res) else "")
            save(last["rev"] + 1, why)
            revs = list(revs) + [{"rev": last["rev"] + 1, "made_at": now, "res": json.dumps(res), "snap": None, "ctx": "{}", "reason": why}]
        elif changed(old_res, res):               # later the same day: an extra entry, marked new
            why = reason(json.loads(last["ctx"] or "{}"), row, old_res, res)
            save(last["rev"] + 1, why)
            revs = list(revs) + [{"rev": last["rev"] + 1, "made_at": now, "res": json.dumps(res), "snap": None, "ctx": "{}", "reason": why}]
        elif last["snap"]:
            row["breakdown"] = _kept(last["snap"], row["breakdown"])         # no real change: keep showing what was said, not today's wobble
    first, latest = revs[0], revs[-1]
    row["rev"] = {"n": len(revs), "first": tuple(json.loads(first["res"])), "first_at": first["made_at"], "latest": tuple(json.loads(latest["res"])),
                  "latest_at": latest["made_at"], "reason": latest["reason"],
                  "history": [{"rev": r["rev"], "at": r["made_at"], "res": tuple(json.loads(r["res"])), "reason": r["reason"],
                               "kind": "daily" if r["rev"] == 1 or r["reason"].startswith(DAILY) else "new"} for r in revs]}
    row["rev"]["daily"] = locked_for_day(row["rev"]["history"], now[:10])
    row["rev"]["new_today"] = sum(1 for h in row["rev"]["history"] if h["kind"] == "new" and h["at"][:10] == now[:10])


def locked_for_day(history, day):
    """The day's locked prediction: the daily entry made on that day, or the latest daily one before it."""
    best = None
    for h in history:
        if h["kind"] == "daily" and h["at"][:10] <= day:
            best = h
    return best


def effect(conn):
    """Finished games that were revised: My model's FIRST line against its LAST line, same games, log-loss."""
    sql = ("SELECT r.date, r.home, r.away, r.rev, r.res, x.hg, x.ag FROM pred_rev r "
           "JOIN matches x ON x.home=r.home AND x.away=r.away AND x.date BETWEEN date(r.date,'-1 day') AND date(r.date,'+1 day') "
           "WHERE x.hg IS NOT NULL ORDER BY r.date, r.home, r.away, r.rev")
    by = {}
    for r in conn.execute(sql).fetchall():
        by.setdefault((r["date"], r["home"], r["away"]), []).append(r)
    d, first_ll, last_ll = [], [], []
    for rs in by.values():
        if len(rs) < 2:
            continue
        res = 0 if rs[0]["hg"] > rs[0]["ag"] else 1 if rs[0]["hg"] == rs[0]["ag"] else 2
        a = -math.log(max(json.loads(rs[0]["res"])[res], 1e-9)); b = -math.log(max(json.loads(rs[-1]["res"])[res], 1e-9))
        first_ll.append(a); last_ll.append(b); d.append(b - a)
    n = len(d)
    if not n:
        return {"n": 0}
    m = sum(d) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in d) / (n - 1)) if n > 1 else 0.0
    return {"n": n, "first": sum(first_ll) / n, "last": sum(last_ll) / n, "diff": m, "ci": 1.96 * sd / math.sqrt(n)}
