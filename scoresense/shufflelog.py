"""The log of every set the phone's picker widget made: when, why, its games, its total odds and its chance that all win.
The phone appends one line per set to widget_shuffles.jsonl; this reads them in (once each), scores each set from the final scores,
and reports how many times you shuffled each day and whether the sets actually win. Shuffled sets that lose are the proof that
'high confidence' is not the same as 'will win'."""
import json
from html import escape

from scoresense import gradelog

SCHEMA = """
CREATE TABLE IF NOT EXISTS shuffle_log (
    key TEXT PRIMARY KEY, day TEXT, time TEXT, why TEXT, total REAL, chance REAL, picks TEXT
);
"""
MIN_JUDGE = 30         # settled sets before the hit rate is more than noise


def ensure(conn):
    conn.executescript(SCHEMA)


def sync(conn, path):
    """Reads the phone's file; every set is saved once. Returns how many were new. A missing or damaged file is not an error."""
    ensure(conn)
    try:
        lines = open(path, encoding="utf-8").read().splitlines()
    except OSError:
        return 0
    n = 0
    for ln in lines:
        try:
            s = json.loads(ln)
            key = f"{s['day']} {s['time']} {s['why']}"
            cur = conn.execute("INSERT OR IGNORE INTO shuffle_log (key, day, time, why, total, chance, picks) VALUES (?,?,?,?,?,?,?)",
                               (key, s["day"], s["time"], s["why"], float(s["total"]), float(s["chance"]), json.dumps(s["picks"])))
            n += cur.rowcount
        except (ValueError, KeyError, TypeError):
            continue
    conn.commit()
    return n


def _won(conn, p):
    """True / False / None (not finished) for one pick of a set."""
    label = p.get("label")
    if p.get("sport") == "basketball":
        try:
            r = conn.execute("SELECT hp, ap FROM bb_games WHERE date=? AND home=? AND away=? AND hp IS NOT NULL", (p["d"], p["h"], p["a"])).fetchone()
        except Exception:
            return None
        if not r:
            return None
        return {"Home win": r[0] > r[1], "Away win": r[1] > r[0]}.get(label)
    r = conn.execute("SELECT hg, ag FROM matches WHERE date=? AND home=? AND away=? AND hg IS NOT NULL", (p["d"], p["h"], p["a"])).fetchone()
    return gradelog.leg_won(label, r[0], r[1]) if r else None


def settle(conn):
    """Every logged set with its result: won (all games won), lost (any game lost, even if others are still to play), or waiting."""
    ensure(conn)
    out = []
    for r in conn.execute("SELECT * FROM shuffle_log ORDER BY day, time"):
        res = [_won(conn, p) for p in json.loads(r["picks"])]
        result = "lost" if any(x is False for x in res) else "won" if res and all(x is True for x in res) else "waiting"
        out.append({"day": r["day"], "time": r["time"], "why": r["why"], "total": r["total"], "chance": r["chance"], "result": result})
    return out


def _summary(sets):
    done = [s for s in sets if s["result"] != "waiting"]
    won = sum(1 for s in done if s["result"] == "won")
    return {"n": len(done), "won": won, "lost": len(done) - won, "expected": sum(s["chance"] for s in done),
            "units": sum((s["total"] - 1) if s["result"] == "won" else -1.0 for s in done), "waiting": len(sets) - len(done)}


def report(conn):
    """{"sets", "settled", "by_day": Shuffle-button presses per day, "all": summary of every set, "button": summary of the Shuffle-button sets}.
    units = profit if one unit was staked on each settled set at the total odds shown."""
    sets = settle(conn)
    by_day = {}
    for s in sets:
        if s["why"] == "shuffle":
            by_day[s["day"]] = by_day.get(s["day"], 0) + 1
    return {"sets": len(sets), "settled": sum(1 for s in sets if s["result"] != "waiting"), "by_day": by_day,
            "all": _summary(sets), "button": _summary([s for s in sets if s["why"] == "shuffle"])}


def card(conn):
    head = "<div class='card'><h3>Do the shuffled sets win?</h3>"
    r = report(conn)
    if not r["sets"]:
        return head + "<p class='mut'>No shuffled sets saved yet. Open the picker widget's Menu, or press Shuffle, then open ProofPick: every set is saved and scored when its games finish.</p></div>"
    a, b = r["all"], r["button"]

    def row(name, x):
        if not x["n"]:
            return f"<tr><td>{name}</td><td colspan='4' class='mut'>none finished yet ({x['waiting']} waiting)</td></tr>"
        return (f"<tr><td>{name}</td><td>{x['won']} of {x['n']}</td><td><b>{x['won'] / x['n'] * 100:.0f}%</b></td>"
                f"<td class='mut'>{x['expected'] / x['n'] * 100:.0f}%</td><td><b>{x['units']:+.1f}</b></td></tr>")
    days = ", ".join(f"{d[5:]}: {n}" for d, n in sorted(r["by_day"].items(), reverse=True)[:7])
    note = ("Won = every game in the set won. 'Chance given' is what My model said; if the hit rate sits below it, the confidence is too high. "
            "Units = profit if you had staked 1 on each finished set at its total odds. ")
    if a["n"] < MIN_JUDGE:
        note += f"Only {a['n']} sets are finished: too few to judge, a real read starts at about {MIN_JUDGE}."
    return (head + "<table class='pt'><tr><th></th><th>Won</th><th>Hit rate</th><th>Chance given</th><th>Units</th></tr>"
            + row("All sets", a) + row("Shuffle button only", b) + "</table>"
            f"<p class='mut'>Shuffle presses per day: {escape(days or 'none')}.</p><p class='mut'>{escape(note)}</p></div>")
